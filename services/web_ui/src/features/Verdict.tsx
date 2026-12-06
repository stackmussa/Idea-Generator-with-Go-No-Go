import { useEffect, useState, type FormEvent } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import { z } from "zod";
import { useWorkspace } from "../app/Workspace";
import { EvaluationHistory, StoredVerdictPage } from "./LiveWorkflow";
import { challengeResultSchema, evaluationSchema, dimensions, type Evaluation } from "../services/product-contracts";
import {
  demoDimensions,
  demoEvidence,
  fixtureVersion,
} from "../fixtures/preview";
import {
  AppLink,
  Button,
  Dialog,
  ErrorState,
  Icon,
  NotIntegrated,
  PageHeading,
  Panel,
  Status,
} from "../components/ui";

type Verdict = "GO" | "PIVOT" | "NO-GO" | "INSUFFICIENT EVIDENCE";
const classFor = (value: Verdict) =>
  value === "GO"
    ? "go"
    : value === "PIVOT"
      ? "pivot"
      : value === "NO-GO"
        ? "no-go"
        : "insufficient";
export function ScoreBars({
  compare = false,
  outcome = "PIVOT",
}: {
  compare?: boolean;
  outcome?: Verdict;
}) {
  return (
    <div className="score-bars">
      {demoDimensions.map((dimension) => (
        <div className="dimension" key={dimension.id}>
          <div className="row between">
            <strong>{dimension.label}</strong>
            <span>
              {(outcome === "GO"
                ? dimension.next
                : outcome === "NO-GO"
                  ? 2.1
                  : dimension.value
              ).toFixed(1)}
              {compare && ` / ${dimension.next.toFixed(1)}`} <small>/ 5</small>
            </span>
          </div>
          <div className="score-track">
            <span
              style={{
                width: `${((outcome === "GO" ? dimension.next : outcome === "NO-GO" ? 2.1 : dimension.value) / 5) * 100}%`,
              }}
            />
          </div>
          {compare && (
            <div className="score-track alternate">
              <span style={{ width: `${(dimension.next / 5) * 100}%` }} />
            </div>
          )}
          <p>
            {dimension.weight}% weight · {dimension.reason}
          </p>
        </div>
      ))}
    </div>
  );
}
export function VerdictPage() {
  const { demo } = useWorkspace();
  return demo ? <VerdictPreview /> : <StoredVerdictPage />;
}
function VerdictPreview() {
  const { demo, setDemo } = useWorkspace();
  const { id } = useParams();
  const [override, setOverride] = useState<Verdict | null>(null);
  const [tab, setTab] = useState("overview");
  const [reference, setReference] = useState<string | null>(null);
  const verdict: Verdict =
    override || (id === "demo-lab" ? "INSUFFICIENT EVIDENCE" : "PIVOT");
  const insufficient = verdict === "INSUFFICIENT EVIDENCE";
  const weighted: Record<Verdict, string> = {
    GO: "72.0",
    PIVOT: "67.5",
    "NO-GO": "42.0",
    "INSUFFICIENT EVIDENCE": "—",
  };
  return (
    <>
      <PageHeading
        eyebrow="The reasons behind a direction"
        title="Verdict review"
        description="Scores inform a decision. The deterministic verdict engine will make it."
      >
        <Status state={demo ? "demo" : "not_integrated"} />
      </PageHeading>
      {!demo ? (
        <>
          <NotIntegrated
            dependency="M11 deterministic gates, score aggregation and sensitivity"
            step={5}
            onPreview={() => setDemo(true)}
          />
          <Panel>
            <div className="verdict-skeleton">
              <Icon name="shield" size={40} />
              <h2>No live verdict available</h2>
              <p>
                Saving an idea does not evaluate it. Gates, six dimensions,
                confidence and stability appear here only when a real evaluation
                is integrated.
              </p>
            </div>
            <div className="three-grid">
              {["Weighted score / 100", "Confidence / 1", "Stability"].map(
                (label) => (
                  <div className="placeholder-metric" key={label}>
                    <span>{label}</span>
                    <strong>—</strong>
                  </div>
                ),
              )}
            </div>
          </Panel>
        </>
      ) : (
        <>
          <Panel className={`verdict-hero ${classFor(verdict)}`}>
            <div>
              <p className="eyebrow">DEMO IDEA · Study planning</p>
              <div className="row wrap">
                <span className={`verdict-tag large ${classFor(verdict)}`}>
                  {verdict}
                </span>
                <span className="tag">
                  {verdict === "PIVOT" ? "BORDERLINE" : "STABLE"} · illustrative
                  stability
                </span>
              </div>
              <h2>
                {insufficient
                  ? "There isn’t enough to conclude."
                  : verdict === "GO"
                    ? "A smaller scope. A clearer direction."
                    : verdict === "NO-GO"
                      ? "Reconsider the current approach."
                      : "A promising direction. Refine the scope."}
              </h2>
              <p>
                {insufficient
                  ? "This fixture is missing independent source coverage. It does not guess a score."
                  : "A synthetic review for interface inspection. These values are not a live evaluation or a recommendation."}
              </p>
              <label className="compact-label">
                Preview another outcome
                <select
                  value={verdict}
                  onChange={(e) => setOverride(e.target.value as Verdict)}
                >
                  {(
                    ["GO", "PIVOT", "NO-GO", "INSUFFICIENT EVIDENCE"] as const
                  ).map((value) => (
                    <option key={value}>{value}</option>
                  ))}
                </select>
              </label>
            </div>
            <div className="verdict-total">
              <span>Illustrative weighted score</span>
              <strong>
                {weighted[verdict]}
                <small>/ 100</small>
              </strong>
              <span>Confidence {insufficient ? "0.00" : ".68"} / 1</span>
              <small>{fixtureVersion} · fixed sample outcome</small>
            </div>
          </Panel>
          <div className="tabs" role="tablist" aria-label="Verdict sections">
            {["overview", "evidence", "sensitivity"].map((value) => (
              <button
                role="tab"
                aria-selected={tab === value}
                aria-controls={`verdict-${value}`}
                id={`tab-${value}`}
                key={value}
                tabIndex={tab === value ? 0 : -1}
                onKeyDown={(event) => {
                  const tabs = ["overview", "evidence", "sensitivity"];
                  const index = tabs.indexOf(value);
                  const next =
                    event.key === "ArrowRight"
                      ? tabs[(index + 1) % 3]
                      : event.key === "ArrowLeft"
                        ? tabs[(index + 2) % 3]
                        : event.key === "Home"
                          ? tabs[0]
                          : event.key === "End"
                            ? tabs[2]
                            : null;
                  if (next) {
                    event.preventDefault();
                    setTab(next);
                    document.getElementById(`tab-${next}`)?.focus();
                  }
                }}
                onClick={() => setTab(value)}
              >
                {value}
              </button>
            ))}
          </div>
          <div
            role="tabpanel"
            id={`verdict-${tab}`}
            aria-labelledby={`tab-${tab}`}
            tabIndex={0}
          >
            {tab === "overview" ? (
              <div className="two-grid">
                <Panel>
                  <div className="panel-heading">
                    <h2>Six dimensions</h2>
                    <span className="metadata">Score 0–5 · sample weights</span>
                  </div>
                  {insufficient ? (
                    <div className="callout">
                      Scoring abstained. At least three independent sources
                      across two platforms are missing in this fictional case.
                    </div>
                  ) : (
                    <ScoreBars outcome={verdict} />
                  )}
                </Panel>
                <div className="stack">
                  <Panel>
                    <h2>Hard gates</h2>
                    {[
                      [
                        "Evidence coverage",
                        insufficient ? "Missing" : "Sample pass",
                      ],
                      [
                        "Available hours",
                        insufficient ? "Not assessed" : "Sample pass",
                      ],
                      [
                        "Legal & safety",
                        insufficient ? "Not assessed" : "Sample pass",
                      ],
                      [
                        "Duplicate/differentiation",
                        insufficient ? "Not assessed" : "Sample pass",
                      ],
                    ].map(([name, state]) => (
                      <div className="gate-row" key={name}>
                        <Icon
                          name={state === "Sample pass" ? "check" : "info"}
                        />
                        <span>{name}</span>
                        <strong>{state}</strong>
                      </div>
                    ))}
                  </Panel>
                  <Panel>
                    <h2>What could change the direction?</h2>
                    <p>
                      A narrower scope is illustrated in the paired version
                      fixture. A real what-if requires M11 recomputation.
                    </p>
                    <AppLink className="button secondary" to="/app/what-if">
                      Open what-if workspace
                    </AppLink>
                    <AppLink className="text-link block" to="/app/challenges">
                      Inspect a claim challenge
                    </AppLink>
                  </Panel>
                </div>
              </div>
            ) : tab === "evidence" ? (
              <Panel>
                <h2>Synthetic references</h2>
                <p className="muted">
                  No real source or publication date is implied by these
                  fixtures.
                </p>
                {demoEvidence.map((item) => (
                  <button
                    className="reference-row"
                    key={item.id}
                    onClick={() => setReference(item.id)}
                  >
                    <Icon name="layers" />
                    <span>
                      <strong>{item.title}</strong>
                      <small>{item.id} · Synthetic reference</small>
                    </span>
                    <Icon name="chevron" />
                  </button>
                ))}
              </Panel>
            ) : (
              <Panel>
                <h2>Stability & sensitivity</h2>
                <p>
                  BORDERLINE describes sensitivity, not a fifth verdict
                  category.
                </p>
                <div className="sensitivity-illustration">
                  <span className="tag">Base fixture · PIVOT</span>
                  <div className="sensitivity-line" />
                  <span className="tag">Reduced-scope fixture · GO</span>
                </div>
                <p className="callout">
                  Illustrative version pair only. No weight perturbation,
                  confidence calculation or verdict engine runs in this
                  frontend.
                </p>
                <AppLink className="button secondary" to="/app/compare">
                  Inspect side-by-side scores
                </AppLink>
              </Panel>
            )}
          </div>
        </>
      )}
      {reference && (
        <Dialog
          title="Synthetic reference detail"
          onClose={() => setReference(null)}
        >
          <Status state="demo" />
          <p className="large-quote">
            {demoEvidence.find((e) => e.id === reference)?.quote}
          </p>
          <code>{reference}</code>
          <p>No source URL exists for this fictional reference.</p>
          <Button disabled variant="secondary">
            Open source · unavailable in synthetic fixtures
          </Button>
        </Dialog>
      )}
    </>
  );
}
export function WhatIfPage() {
  const { demo } = useWorkspace();
  return demo ? (
    <WhatIfPreview />
  ) : (
    <>
      <PageHeading
        eyebrow="Re-evaluate a concrete change"
        title="What would make this GO?"
        description="Open a stored result, review its hypothetical projections and apply a real scope change as a new evaluation version."
      />
      <EvaluationHistory />
    </>
  );
}
function WhatIfPreview() {
  const { demo, setDemo } = useWorkspace();
  const [scenario, setScenario] = useState("scope");
  const [show, setShow] = useState(false);
  return (
    <>
      <PageHeading
        eyebrow="Explore the trade-off"
        title="What would make this GO?"
        description="Change an assumption. Keep the original. Compare the reasoning."
      >
        <Status state={demo ? "demo" : "not_integrated"} />
      </PageHeading>
      {!demo && (
        <NotIntegrated
          dependency="M11 what-if recalculation and versioned verdicts"
          step={5}
          onPreview={() => setDemo(true)}
        />
      )}
      <div className="two-grid">
        <Panel>
          <h2>A proposed change</h2>
          <label>
            Scenario
            <select
              value={scenario}
              onChange={(e) => {
                setScenario(e.target.value);
                setShow(false);
              }}
            >
              <option value="scope">Narrow the first release</option>
              <option value="schedule">Adjust the schedule</option>
            </select>
          </label>
          <label>
            Your proposed scope
            <textarea
              rows={5}
              placeholder="What would change?"
              defaultValue={
                demo
                  ? "Keep a local study planner. Defer team collaboration and integrations."
                  : ""
              }
            />
          </label>
          <p className="field-help">
            This editor is a draft. A changed input is not evidence of a changed
            verdict.
          </p>
          <Button disabled={!demo} onClick={() => setShow(true)}>
            {demo
              ? "Preview paired fixture"
              : "Compute change · Not integrated yet"}
          </Button>
        </Panel>
        <Panel>
          <h2>Version comparison</h2>
          {demo && show ? (
            <>
              <div className="version-pair">
                <div>
                  <span>Original fixture</span>
                  <strong className="pivot">PIVOT · 67.5</strong>
                </div>
                <div>
                  <span>
                    {scenario === "scope"
                      ? "Reduced-scope fixture"
                      : "Schedule fixture (no recalculation)"}
                  </span>
                  <strong className={scenario === "scope" ? "go" : "pivot"}>
                    {scenario === "scope" ? "GO · 72.0" : "PIVOT · 67.5"}
                  </strong>
                </div>
              </div>
              <ScoreBars compare={scenario === "scope"} />
              <p className="metadata">
                Pre-authored synthetic values, not an engine calculation.
              </p>
            </>
          ) : (
            <div className="verdict-skeleton">
              <Icon name="compare" size={36} />
              <p>
                Version 1 and a computed version 2 will appear here. A labeled
                fixture pair is available in demo mode.
              </p>
            </div>
          )}
        </Panel>
      </div>
    </>
  );
}
export function ChallengePage() {
  const { demo, call } = useWorkspace();
  const [params] = useSearchParams();
  const [evaluations, setEvaluations] = useState<Evaluation[]>([]);
  const [selection, setSelection] = useState(params.get("run") ?? "");
  const [dimension, setDimension] = useState<(typeof dimensions)[number]>("demand_pain");
  const [evidenceId, setEvidenceId] = useState("");
  const [claim, setClaim] = useState("");
  const [question, setQuestion] = useState("");
  const [challengeId, setChallengeId] = useState(() => crypto.randomUUID());
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [result, setResult] = useState<z.infer<typeof challengeResultSchema> | null>(null);
  useEffect(() => {
    if (demo) return;
    let active = true;
    void call("/evaluations?limit=100", z.array(evaluationSchema)).then(values => {
      if (active) { setEvaluations(values); setError(null); }
    }).catch(failure => { if (active) setError(failure); });
    return () => { active = false; };
  }, [call, demo]);
  const selected = evaluations.find(value => `${value.run_id}:${value.idea_id}:${value.version}` === selection)
    ?? (params.get("run") ? evaluations.find(value => value.run_id === params.get("run")) : undefined);
  const allowed = selected?.snapshot.evidence.items.filter(item =>
    selected.decision.scores.find(score => score.dimension === dimension)?.evidence_ids.includes(item.evidence_id)) ?? [];
  const evidence = allowed.find(item => item.evidence_id === evidenceId) ?? allowed[0];
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!selected || !evidence || busy || result) return;
    setBusy(true); setError(null);
    try {
      const response = await call(`/runs/${selected.run_id}/challenge`, challengeResultSchema, {
        method: "POST",
        data: { challenge_id: challengeId, idea_id: selected.idea_id, version: selected.version,
          question: question.trim(), objection: { dimension, claim: claim.trim(),
            evidence_id: evidence.evidence_id, quote: evidence.quote } },
      });
      if (response.challenge_id !== challengeId || response.run_id !== selected.run_id ||
          response.idea_id !== selected.idea_id || response.version !== selected.version)
        throw new Error("Challenge provenance changed in the response.");
      setResult(response);
    } catch (failure) { setError(failure); }
    finally { setBusy(false); }
  }
  return (
    <>
      <PageHeading
        eyebrow="Good claims welcome questions"
        title="Challenge a claim"
        description="Select saved evidence, state an objection, and inspect the Critic result."
      >
        <Status state={demo ? "demo" : "connected"} />
      </PageHeading>
      {demo && <Panel><Status state="demo" /><p>Claim challenges require a saved live evaluation.</p></Panel>}
      {!demo && <>
      {error != null && <ErrorState error={error} />}
      <Panel>
        <h2>Saved evaluation</h2>
        <label>Choose evaluation
          <select value={selection || (selected ? `${selected.run_id}:${selected.idea_id}:${selected.version}` : "")}
            onChange={event => { setSelection(event.target.value); setResult(null); setChallengeId(crypto.randomUUID()); setEvidenceId(""); }}>
            <option value="">Select an evaluation</option>
            {evaluations.map(value => <option key={`${value.run_id}:${value.idea_id}:${value.version}`}
              value={`${value.run_id}:${value.idea_id}:${value.version}`}>{value.title} · version {value.version}</option>)}
          </select>
        </label>
        {!evaluations.length && <p>No saved evaluations are available to challenge.</p>}
        {selected && <><p>Original saved verdict: <strong>{selected.decision.verdict}</strong>. This record is unchanged by a challenge.</p>
          <form className="form-stack" onSubmit={event => void submit(event)}>
            <label>Score dimension
              <select value={dimension} onChange={event => { setDimension(event.target.value as (typeof dimensions)[number]); setEvidenceId(""); setResult(null); setChallengeId(crypto.randomUUID()); }}>
                {dimensions.map(value => <option key={value} value={value}>{value.replaceAll("_", " ")}</option>)}
              </select>
            </label>
            <label>Canonical evidence
              <select value={evidence?.evidence_id ?? ""} onChange={event => { setEvidenceId(event.target.value); setResult(null); setChallengeId(crypto.randomUUID()); }}>
                {!allowed.length && <option value="">No cited evidence for this dimension</option>}
                {allowed.map(item => <option key={item.evidence_id} value={item.evidence_id}>{item.evidence_id} · {item.source}</option>)}
              </select>
            </label>
            {evidence && <blockquote>{evidence.quote} <a href={evidence.url} target="_blank" rel="noopener noreferrer">Source</a></blockquote>}
            <label>Claim being challenged
              <textarea required minLength={12} maxLength={1000} value={claim} onChange={event => setClaim(event.target.value)} />
            </label>
            <label>Your question
              <textarea required minLength={8} maxLength={1000} value={question} onChange={event => setQuestion(event.target.value)} />
            </label>
            <Button type="submit" disabled={busy || !evidence || !!result}>{busy ? "Checking…" : "Submit challenge"}</Button>
          </form>
          <p className="metadata">The Critic checks exact selected evidence; semantic paraphrase verification is unavailable.</p>
        </>}
      </Panel>
      {result && <Panel><div role="status"><h2>Critic result: {result.status.replaceAll("_", " ")}</h2>
        <p>Evidence IDs: {result.evidence_ids.length ? result.evidence_ids.join(", ") : "None"}</p>
        <dl className="detail-list">
          <div><dt>Original saved verdict</dt><dd>{result.original_decision.verdict} · {result.original_decision.reason}</dd></div>
          <div><dt>Derived reviewed decision</dt><dd>{result.reviewed_decision
            ? `${result.reviewed_decision.verdict} · ${result.reviewed_decision.reason}`
            : "Unavailable; no recomputed verdict was returned"}</dd></div>
        </dl>
        <p>This challenge result does not create or approve a new idea version.</p>
      </div></Panel>}
      </>}
    </>
  );
}
