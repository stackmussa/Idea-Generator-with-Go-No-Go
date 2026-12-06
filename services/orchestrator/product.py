"""Durable Step 5 state machine. Step 2 remains an explicit separate test/demo mode."""

import asyncio
import logging
import os
import re
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4, uuid5

import httpx

from shared.contracts import IdeaInput
from shared.agentops import BudgetReport, ModelAttempt, TraceEntry, local_rates
from shared.decision import (
    BudgetApproval,
    Decision,
    DecisionInput,
    EvaluatedIdea,
    EvidenceSnapshot,
    ModelContext,
    Objection,
    PersistEvaluation,
    ProductRun,
    RunEvent,
    Step5Request,
)
from shared.evidence import IdeaCard, SearchRequest, SearchResponse
from shared.niches import CardPage, NicheAnalysis
from shared.grounding import select_evidence
from services.ideation.app import IdeasInput, IdeasResult
from services.validation.app import ValidationInput
from services.critic.app import CheckRequest, CheckResponse, Claim

TERMINAL = {"completed", "failed", "cancelled"}
MODEL_ATTEMPT_TOKEN_CEILING = 2048 + 256


def attempt_cost_ceiling() -> float:
    input_rate, output_rate = local_rates()
    return (2048 * input_rate + 256 * output_rate) / 1_000_000
logger = logging.getLogger("uvicorn.error.orchestrator")
NEXT = {
    "queued": {"retrieving", "awaiting_clarification", "awaiting_approval", "cancelled", "failed"},
    "awaiting_approval": {"retrieving", "awaiting_clarification", "cancelled", "failed"},
    "awaiting_clarification": {"retrieving", "cancelled", "failed"},
    "retrieving": {"ideating", "scoring", "failed", "cancelled"},
    "ideating": {"debating", "failed", "cancelled"},
    "debating": {"scoring", "completed", "failed", "cancelled"},
    "scoring": {"persisting", "failed", "cancelled"},
    "persisting": {"completed", "failed", "cancelled"},
}


def now() -> str:
    return datetime.now(UTC).isoformat()


_RETRIEVAL_FILLER = {
    "and", "app", "build", "create", "for", "from", "need", "needs",
    "of", "that", "the", "this", "tool", "users", "who", "with",
}


def retrieval_query(idea: IdeaInput, scope: str) -> str:
    """Keep the title and a few distinct scope terms for ranked evidence search."""
    title_terms = set(re.findall(r"\w+", idea.title.casefold()))
    additions: list[str] = []
    seen = set(title_terms)
    for word in re.findall(r"\w+", scope):
        term = word.casefold()
        if len(term) < 3 or term in seen or term in _RETRIEVAL_FILLER:
            continue
        seen.add(term)
        additions.append(word)
        if len(additions) == 3:
            break
    return (idea.title + " " + " ".join(additions)).strip()[:500]


class ProductDependencies:
    def __init__(self, clients: dict[str, httpx.AsyncClient]) -> None:
        self.clients = clients

    async def save(self, run: ProductRun) -> None:
        run.revision += 1
        try:
            response = await self.clients["profile"].put(
                f"/internal/workflows/{run.run_id}", json=run.model_dump(mode="json")
            )
            response.raise_for_status()
        except Exception:
            run.revision -= 1
            raise

    async def load(self, run_id: UUID, user_id: UUID) -> ProductRun | None:
        response = await self.clients["profile"].get(
            f"/internal/workflows/{run_id}", params={"user_id": str(user_id)}
        )
        if response.status_code == 404:
            return None
        response.raise_for_status()
        run = ProductRun.model_validate(response.json())
        if run.user_id != user_id or run.run_id != run_id:
            raise ValueError("Run owner mismatch")
        return run

    async def retrieve(
        self, query: str, profile_interests: list[str]
    ) -> tuple[EvidenceSnapshot, list[str]]:
        client = self.clients["knowledge"]
        result = await client.post(
            "/search",
            json=SearchRequest(
                query=query or " ".join(profile_interests) or "student project", limit=12
            ).model_dump(mode="json"),
        )
        result.raise_for_status()
        evidence = SearchResponse.model_validate(result.json())
        real = [e for e in evidence.items if not e.synthetic]
        required = {e.card_id for e in real}
        cards: list[IdeaCard] = []
        revision = ""
        offset = 0
        for _ in range(10):
            response = await client.get("/cards", params={"limit": 200, "offset": offset})
            response.raise_for_status()
            page = CardPage.model_validate(response.json())
            if revision and revision != page.revision:
                raise ValueError("Corpus changed during snapshot acquisition")
            revision = page.revision
            cards.extend(c for c in page.items if c.id in required)
            offset += len(page.items)
            if required <= {c.id for c in cards} or offset >= page.total:
                break
        if required != {c.id for c in cards}:
            raise ValueError("Evidence metadata could not be verified within the bounded scan")
        limitations = []
        if evidence.items and not real:
            limitations.append(
                "Only synthetic knowledge records were returned; none can support a live verdict."
            )
        return EvidenceSnapshot(
            items=real, cards=cards, corpus_revision=revision, as_of=datetime.now(UTC).date()
        ), limitations

    async def niche_context(self) -> NicheAnalysis:
        response = await self.clients["niches"].post("/analyze", json={"months": 12})
        response.raise_for_status()
        return NicheAnalysis.model_validate(response.json())

    async def ideas(self, request: IdeasInput) -> IdeasResult:
        response = await self.clients["ideation"].post(
            "/discover", json=request.model_dump(mode="json")
        )
        response.raise_for_status()
        return IdeasResult.model_validate(response.json())

    async def assess(self, request: ValidationInput) -> DecisionInput:
        response = await self.clients["validation"].post(
            "/assess", json=request.model_dump(mode="json")
        )
        response.raise_for_status()
        return DecisionInput.model_validate(response.json())

    async def verdict(self, request: DecisionInput) -> Decision:
        response = await self.clients["verdict"].post(
            "/verdict", json=request.model_dump(mode="json")
        )
        response.raise_for_status()
        return Decision.model_validate(response.json())

    async def critic_check(self, objections: list[Objection], snapshot: EvidenceSnapshot) -> CheckResponse:
        if not objections:
            return CheckResponse(results=[])
        request = CheckRequest(
            claims=[Claim(text=item.claim, evidence_ids=[item.evidence_id], quote=item.quote)
                    for item in objections],
            evidence=snapshot.items,
            snapshot=snapshot,
        )
        response = await self.clients["critic"].post(
            "/check", json=request.model_dump(mode="json")
        )
        response.raise_for_status()
        checked = CheckResponse.model_validate(response.json())
        if len(checked.results) != len(objections):
            raise ValueError("Critic omitted an objection")
        for objection, result in zip(objections, checked.results, strict=True):
            if (result.text != objection.claim
                    or result.supported != (result.status == "defend")
                    or not set(result.evidence_ids) <= {objection.evidence_id}):
                raise ValueError("Critic response provenance mismatch")
        return checked

    async def check_objections(self, objections: list[Objection], snapshot: EvidenceSnapshot) -> list[Objection]:
        checked = await self.critic_check(objections, snapshot)
        return [item for item, result in zip(objections, checked.results)
                if result.status == "defend" and result.evidence_ids == [item.evidence_id]]

    async def persist(self, request: PersistEvaluation) -> EvaluatedIdea:
        response = await self.clients["profile"].post(
            "/internal/evaluations", json=request.model_dump(mode="json")
        )
        response.raise_for_status()
        return EvaluatedIdea.model_validate(response.json())

    async def verify_model_ceiling(self) -> None:
        response = await self.clients["scorer"].get("/ready")
        response.raise_for_status()
        model = response.json()
        if (model.get("provider") != "ollama"
                or not isinstance(model.get("context"), int)
                or not isinstance(model.get("max_new_tokens"), int)
                or model["context"] > 2048 or model["max_new_tokens"] > 256
                or model.get("hosted_fallback_enabled") is not False
                or model.get("token_rates_usd_per_million") != list(local_rates())):
            raise ValueError("Configured model exceeds the reserved token ceiling")


class ProductRuntime:
    def __init__(
        self, dependencies: ProductDependencies, timeout: float = 600,
        *, capacity: int = 2, discover_candidates: int = 2,
    ) -> None:
        self.deps = dependencies
        self.timeout = timeout
        self.capacity = capacity
        self.discover_candidates = discover_candidates
        self.tasks: dict[UUID, asyncio.Task[None]] = {}
        self.start_lock = asyncio.Lock()

    async def event(self, run: ProductRun, status: str, message: str) -> ProductRun:
        if status != run.status and status not in NEXT.get(run.status, set()):
            raise ValueError("Invalid Step 5 transition")
        next_run = ProductRun.model_validate(
            run.model_dump()
            | {
                "status": status,
                "events": [
                    *run.events,
                    RunEvent(sequence=len(run.events) + 1, stage=status, message=message, at=now()),
                ],
                "updated_at": now(),
            }
        )
        await self.deps.save(next_run)
        return next_run

    async def start(self, request: Step5Request, key: UUID | None = None) -> ProductRun:
        async with self.start_lock:
            return await self._start(request, key)

    async def _start(self, request: Step5Request, key: UUID | None = None) -> ProductRun:
        run_id = uuid5(request.profile.user_id, str(key)) if key else uuid4()
        existing = await self.deps.load(run_id, request.profile.user_id) if key else None
        if existing:
            if existing.request != request:
                raise ValueError("Idempotency key was reused with a different request")
            return existing
        if len(self.tasks) >= self.capacity:
            raise RuntimeError("Workflow capacity is full")
        run = ProductRun(
            run_id=run_id,
            user_id=request.profile.user_id,
            kind=request.kind,
            status="queued",
            request=request,
            created_at=now(),
            updated_at=now(),
            usage=BudgetReport(
                token_limit=int(os.getenv("M12_TOKEN_BUDGET", "60000")),
                tool_call_limit=int(os.getenv("M12_TOOL_CALL_BUDGET", "30")),
                step_limit=int(os.getenv("M12_STEP_BUDGET", "15")),
                cost_limit_usd=float(os.getenv("M12_COST_BUDGET_USD", "0.05")),
            ),
        )
        if os.getenv("HOSTED_FALLBACK_ENABLED", "false").lower() == "true":
            raise RuntimeError("Hosted fallback has no configured guaranteed cost ceiling")
        await self.deps.save(run)
        candidate_count = self.discover_candidates if request.kind == "discover" else 1
        model_attempts = 12 * candidate_count + (
            14 * candidate_count if request.kind == "discover" else 0)
        estimate = (model_attempts * MODEL_ATTEMPT_TOKEN_CEILING, 25, 12,
                    model_attempts * attempt_cost_ceiling())
        limits = (int(os.getenv("M12_TOKEN_BUDGET", "60000")),
                  int(os.getenv("M12_TOOL_CALL_BUDGET", "30")),
                  int(os.getenv("M12_STEP_BUDGET", "15")),
                  float(os.getenv("M12_COST_BUDGET_USD", "0.05")))
        if any(required > available for required, available in zip(estimate, limits)):
            from datetime import timedelta
            run.budget_approval = BudgetApproval(
                approval_id=uuid4(), user_id=run.user_id,
                estimated_tokens=estimate[0], estimated_tool_calls=estimate[1],
                estimated_steps=estimate[2], estimated_cost_usd=estimate[3],
                expires_at=(datetime.now(UTC) + timedelta(minutes=15)).isoformat(),
            )
            return await self.event(run, "awaiting_approval", "Budget approval required before work starts.")
        if (
            request.kind != "discover"
            and request.idea
            and len(request.idea.text.split()) < 8
            and not request.clarification
        ):
            run.question = "Who is the first user, what concrete outcome is in scope, and which integrations/data are required? These details affect effort and risk."
            return await self.event(
                run,
                "awaiting_clarification",
                "More scope detail is needed before effort/risk assessment.",
            )
        self.launch(run)
        return run

    def launch(self, run: ProductRun) -> None:
        task = asyncio.create_task(self.execute(run))
        self.tasks[run.run_id] = task
        task.add_done_callback(lambda done: self.tasks.pop(run.run_id, None))

    async def resolve_approval(self, run_id: UUID, user_id: UUID, approval_id: UUID,
                               approve: bool) -> ProductRun:
        async with self.start_lock:
            run = await self.deps.load(run_id, user_id)
            approval = run.budget_approval if run is not None else None
            if (run is None or run.status != "awaiting_approval" or approval is None
                    or approval.approval_id != approval_id or approval.user_id != user_id
                    or approval.approved or approval.declined):
                raise ValueError("Approval is unavailable")
            if datetime.now(UTC) >= datetime.fromisoformat(approval.expires_at):
                raise ValueError("Approval expired")
            if not approve:
                approval.declined = True
                return await self.event(run, "cancelled", "Budget request declined by the owner.")
            if len(self.tasks) >= self.capacity:
                raise RuntimeError("Workflow capacity is full")
            approval.approved = True
            run.usage.token_limit = max(run.usage.token_limit, approval.estimated_tokens)
            run.usage.tool_call_limit = max(run.usage.tool_call_limit,
                                             approval.estimated_tool_calls)
            run.usage.step_limit = max(run.usage.step_limit, approval.estimated_steps)
            run.usage.cost_limit_usd = max(run.usage.cost_limit_usd,
                                           approval.estimated_cost_usd)
            if (run.request.kind != "discover" and run.request.idea
                    and len(run.request.idea.text.split()) < 8 and not run.request.clarification):
                run.question = "Who is the first user, what outcome is in scope, and which integrations/data are required?"
                return await self.event(run, "awaiting_clarification", "Budget approved; scope clarification required.")
            run = await self.event(run, "retrieving", "Budget approved by the owner; workflow resumed.")
            self.launch(run)
            return run

    async def answer(self, run_id: UUID, user_id: UUID, text: str) -> ProductRun:
        async with self.start_lock:
            run = await self.deps.load(run_id, user_id)
            if not run or run.status != "awaiting_clarification":
                raise ValueError("Run is not awaiting clarification")
            if not 8 <= len(text.split()) <= 300:
                raise ValueError("Provide 8–300 words of result-changing scope detail")
            if len(self.tasks) >= self.capacity:
                raise RuntimeError("Workflow capacity is full")
            run.request.clarification = text
            run.question = None
            run = await self.event(
                run, "retrieving", "Clarification received; retrieving evidence."
            )
            self.launch(run)
            return run

    async def cancel(self, run_id: UUID, user_id: UUID) -> ProductRun | None:
        async with self.start_lock:
            return await self._cancel(run_id, user_id)

    async def _cancel(self, run_id: UUID, user_id: UUID) -> ProductRun | None:
        run = await self.deps.load(run_id, user_id)
        if run is None or run.status in TERMINAL:
            return run
        task = self.tasks.get(run_id)
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        latest = await self.deps.load(run_id, user_id)
        if latest is not None and latest.status in TERMINAL:
            return latest
        return await self.event(
            latest or run, "cancelled", "Cancelled by the owner; no fabricated result."
        )

    async def get(self, run_id: UUID, user_id: UUID) -> ProductRun | None:
        async with self.start_lock:
            return await self._get(run_id, user_id)

    async def _get(self, run_id: UUID, user_id: UUID) -> ProductRun | None:
        run = await self.deps.load(run_id, user_id)
        if (
            run
            and run.status not in TERMINAL | {"awaiting_clarification", "awaiting_approval"}
            and run_id not in self.tasks
        ):
            # A worker can finish while the storage read is in flight. Its task
            # disappears only after the terminal event is saved; read again before
            # labeling the durable run as interrupted by a restart.
            latest = await self.deps.load(run_id, user_id)
            if latest is None or latest.status in TERMINAL | {"awaiting_clarification", "awaiting_approval"}:
                return latest
            run = latest
            run.error = "runtime_restarted"
            return await self.event(run, "failed", "Runtime restarted; safely start a new run.")
        return run

    async def execute(self, run: ProductRun) -> None:
        try:
            async with asyncio.timeout(self.timeout):
                if type(self.deps) is ProductDependencies:
                    await self.deps.verify_model_ceiling()
                def record_attempts(agent: str, attempts: list[ModelAttempt],
                                    reserve_tokens: int, reserve_cost: float,
                                    succeeded: bool) -> None:
                    if not reserve_tokens:
                        return
                    if len({item.attempt_id for item in attempts}) != len(attempts):
                        raise ValueError("Duplicate model attempt accounting")
                    for item in attempts:
                        if any(entry.attempt_id == item.attempt_id for entry in run.trace):
                            raise ValueError("Model attempt was already recorded")
                        run.trace.append(TraceEntry(sequence=len(run.trace) + 1, agent=agent,
                            kind="fallback" if item.fallback else "retry" if item.retry else "model_call",
                            status="completed" if item.valid_output else "failed",
                            at=datetime.now(UTC), attempt_id=item.attempt_id,
                            model=item.model, provider=item.provider,
                            input_tokens=item.input_tokens, output_tokens=item.output_tokens,
                            cost_usd=item.cost_usd, latency_ms=item.latency_ms,
                            valid_output=item.valid_output))
                    complete_tokens = all(item.input_tokens is not None and
                                          item.output_tokens is not None for item in attempts)
                    complete_cost = all(item.cost_usd is not None for item in attempts)
                    actual_tokens = sum(item.input_tokens + item.output_tokens
                                        for item in attempts if item.input_tokens is not None
                                        and item.output_tokens is not None) if complete_tokens else None
                    actual_cost = sum(item.cost_usd for item in attempts
                                      if item.cost_usd is not None) if complete_cost else None
                    if succeeded:
                        run.usage.reconcile(reserve_tokens, actual_tokens,
                                            reserve_cost, actual_cost)
                    if attempts:
                        known_input = [item.input_tokens for item in attempts
                                       if item.input_tokens is not None]
                        known_output = [item.output_tokens for item in attempts
                                        if item.output_tokens is not None]
                        if known_input:
                            run.usage.measured_input_tokens = (
                                (run.usage.measured_input_tokens or 0) + sum(known_input))
                        if known_output:
                            run.usage.measured_output_tokens = (
                                (run.usage.measured_output_tokens or 0) + sum(known_output))
                        if complete_cost and actual_cost is not None:
                            run.usage.measured_cost_usd = (
                                (run.usage.measured_cost_usd or 0) + actual_cost)
                        run.usage.accounting_status = (
                            "measured" if succeeded and complete_tokens and complete_cost and
                            run.usage.accounting_status != "partial" else "partial")

                async def call(agent: str, operation: Callable[[], Awaitable[Any]],
                               reserve_tokens: int = 0,
                               reserve_cost: float = 0.0) -> Any:
                    if (run.usage.tool_calls >= run.usage.tool_call_limit
                            or run.usage.steps >= run.usage.step_limit):
                        raise ValueError("Runtime tool or step budget exhausted")
                    run.usage.reserve(reserve_tokens, reserve_cost)
                    run.usage.tool_calls += 1
                    run.usage.steps += 1
                    started = datetime.now(UTC)
                    run.trace.append(TraceEntry(sequence=len(run.trace) + 1, agent=agent,
                        kind="tool_call", status="running", at=started))
                    await self.deps.save(run)
                    try:
                        result = await operation()
                    except Exception as error:
                        attempts: list[ModelAttempt] = []
                        if isinstance(error, httpx.HTTPStatusError):
                            try:
                                attempts = [ModelAttempt.model_validate(item) for item in
                                            error.response.json().get("model_attempts", [])]
                            except (ValueError, TypeError):
                                attempts = []
                        record_attempts(agent, attempts, reserve_tokens, reserve_cost, False)
                        if reserve_tokens and not attempts:
                            run.usage.accounting_status = "partial"
                        run.trace.append(TraceEntry(sequence=len(run.trace) + 1, agent=agent,
                            kind="failure", status="failed", at=datetime.now(UTC),
                            latency_ms=round((datetime.now(UTC) - started).total_seconds() * 1000),
                            error=type(error).__name__))
                        await self.deps.save(run)
                        raise
                    record_attempts(agent, getattr(result, "model_attempts", []),
                                    reserve_tokens, reserve_cost, True)
                    run.trace.append(TraceEntry(sequence=len(run.trace) + 1, agent=agent,
                        kind="complete", status="completed", at=datetime.now(UTC),
                        latency_ms=round((datetime.now(UTC) - started).total_seconds() * 1000)))
                    await self.deps.save(run)
                    return result

                request = run.request
                if run.status != "retrieving":
                    run = await self.event(
                        run,
                        "retrieving",
                        "Reading stored real evidence; paid/deep search is disabled.",
                    )
                idea = request.idea.model_copy() if request.idea else None
                if idea is not None and request.clarification:
                    idea.text += "\nClarified scope: " + request.clarification
                query = request.query or (
                    retrieval_query(idea, request.clarification or idea.text)
                    if idea else " ".join(request.profile.interests)
                )
                snapshot, notes = await call("M6 retrieval", lambda: self.deps.retrieve(query, request.profile.interests))
                run.discarded.extend(notes)
                candidates: list[IdeaInput] = []
                objections: dict[str, list[object]] = {}
                if request.kind == "discover":
                    run = await self.event(
                        run, "ideating", "Ideator is using the verified evidence snapshot."
                    )
                    niche = await call("M7 niches", self.deps.niche_context)
                    run.discarded.extend(niche.limitations[:3])
                    context = ModelContext(
                        profile=request.profile,
                        idea=IdeaInput(
                            title="Discovery request",
                            text=request.query or "Explore profile interests",
                        ),
                        evidence=select_evidence(snapshot.items, snapshot.cards),
                        features={
                            "classified_cards": float(niche.classified_cards),
                            "observed_gaps": float(sum(len(n.gaps) for n in niche.niches)),
                            "trend_assessed": float(
                                any(n.trend.label != "insufficient_data" for n in niche.niches)
                            ),
                        },
                    )
                    generated = await call("M8 ideation", lambda: self.deps.ideas(
                        IdeasInput(context=context, candidates=self.discover_candidates)),
                        reserve_tokens=14 * self.discover_candidates * MODEL_ATTEMPT_TOKEN_CEILING,
                        reserve_cost=14 * self.discover_candidates * attempt_cost_ceiling())
                    run = await self.event(
                        run,
                        "debating",
                        f"Bounded Ideator/Gap Analyst/Skeptic debate completed in at most {generated.rounds} rounds per candidate.",
                    )
                    candidates = [c.idea() for c in generated.candidates]
                    objections = {
                        key: list(value) for key, value in generated.candidate_objections.items()
                    }
                    run.discarded.extend(generated.discarded)
                    if not candidates:
                        await self.event(
                            run,
                            "completed",
                            "No evidence-supported candidates survived; no recommendations invented.",
                        )
                        return
                else:
                    assert idea is not None
                    candidates = [idea]
                run = await self.event(
                    run,
                    "scoring",
                    "Four validation agents are assessing six dimensions; M10 serializes local model inference.",
                )
                pending = []
                for idea in candidates:
                    assert idea is not None
                    validation_request = ValidationInput(
                        idea=idea, profile=request.profile, evidence=snapshot)
                    assessed = await call("M9 validation and M10 scoring", lambda: self.deps.assess(
                        validation_request), reserve_tokens=12 * MODEL_ATTEMPT_TOKEN_CEILING,
                        reserve_cost=12 * attempt_cost_ceiling())
                    logger.info("M9 assessment received for run %s", run.run_id)
                    proposed = [Objection.model_validate(o) for o in objections.get(idea.title, [])]
                    assessed.objections = await call("M12 critic", lambda: self.deps.check_objections(proposed, snapshot))
                    logger.info("Requesting M11 verdict for run %s", run.run_id)
                    decision = await call("M11 verdict", lambda: self.deps.verdict(assessed))
                    logger.info("M11 verdict received for run %s", run.run_id)
                    pending.append((idea, assessed, decision))
                run = await self.event(
                    run, "persisting", "Persisting immutable idea/evaluation snapshots in M2."
                )
                for idea, assessed, decision in pending:
                    result = await call("M2 persistence", lambda: self.deps.persist(
                        PersistEvaluation(
                            user_id=run.user_id,
                            run_id=run.run_id,
                            idea=idea,
                            idea_id=request.idea_id if request.kind != "discover" else None,
                            baseline_version=request.baseline_version,
                            append_version=request.kind == "whatif",
                            snapshot=assessed,
                            decision=decision,
                        )))
                    run.results.append(result)
                order: dict[str, int] = {
                    "GO": 0,
                    "PIVOT": 1,
                    "NO-GO": 2,
                    "INSUFFICIENT_EVIDENCE": 3,
                }
                run.results.sort(
                    key=lambda result: (
                        order[result.decision.verdict],
                        -(result.decision.score or 0),
                        result.title.casefold(),
                        str(result.idea_id),
                    )
                )
                await self.event(
                    run,
                    "completed",
                    "Actual stored results are ready; insufficient evidence is never replaced with a guess.",
                )
        except asyncio.CancelledError:
            raise
        except (TimeoutError, httpx.HTTPError, ValueError, AssertionError) as error:
            upstream = "local"
            if isinstance(error, httpx.HTTPError):
                try:
                    upstream = error.request.url.path
                except RuntimeError:
                    upstream = "unavailable"
            logger.warning(
                "Step 5 run %s failed at %s: %s upstream=%s",
                run.run_id, run.status, type(error).__name__, upstream,
            )
            run.error = "model_or_dependency_unavailable"
            try:
                await self.event(
                    run,
                    "failed",
                    "Technical failure: check model/service readiness. No substitute scores or results were created.",
                )
            except (httpx.HTTPError, ValueError):
                pass

    async def close(self) -> None:
        tasks = list(self.tasks.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


def service_origins() -> dict[str, str]:
    return {
        "profile": os.getenv("PROFILE_SERVICE_URL", "http://profile:8000"),
        "knowledge": os.getenv("KNOWLEDGE_SERVICE_URL", "http://knowledge-live:8000"),
        "niches": os.getenv("NICHE_SERVICE_URL", "http://niche-analyst:8000"),
        "ideation": os.getenv("IDEATION_SERVICE_URL", "http://ideation:8000"),
        "validation": os.getenv("VALIDATION_SERVICE_URL", "http://validation-agents:8000"),
        "verdict": os.getenv("VERDICT_SERVICE_URL", "http://verdict-engine:8000"),
        "scorer": os.getenv("SCORER_SERVICE_URL", "http://scorer:8000"),
        "critic": os.getenv("CRITIC_SERVICE_URL", "http://critic:8000"),
    }
