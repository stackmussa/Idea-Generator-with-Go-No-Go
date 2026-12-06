import { useEffect, useState, type FormEvent } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { z } from "zod";
import { ideaSchema, versionSchema } from "../services/contracts";
import { useWorkspace } from "../app/Workspace";
import {
  AppLink,
  Button,
  EmptyState,
  ErrorState,
  PageHeading,
  Panel,
  Skeleton,
  Status,
} from "../components/ui";
import {
  acceptedSchema,
  compareSchema,
  dimensions,
  evaluationSchema,
  readySchema,
  runSchema,
  type Evaluation,
  type ProductRun,
} from "../services/product-contracts";

export function LiveWorkflow({ discover = false }: { discover?: boolean }) {
  const { call, profile, loadIdeas } = useWorkspace();
  const navigate = useNavigate();
  const [ready, setReady] = useState(false);
  const [modelDescription, setModelDescription] = useState("");
  const [checking, setChecking] = useState(true);
  const [title, setTitle] = useState("");
  const [text, setText] = useState("");
  const [query, setQuery] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [savedId, setSavedId] = useState<string | null>(null);
  const [message, setMessage] = useState("");
  async function saveDraft() {
    setBusy(true);
    setError(null);
    setMessage("");
    try {
      if (savedId) {
        const version = await call(
          `/ideas/${savedId}/versions`,
          versionSchema,
          { method: "POST", data: { text } },
        );
        setMessage(
          `Text version ${version.version} saved. No evaluation was run.`,
        );
      } else {
        const idea = await call("/ideas", ideaSchema, {
          method: "POST",
          data: { title, text, source: "own" },
        });
        setSavedId(idea.id);
        setMessage("Draft saved. No evaluation was run.");
      }
      void loadIdeas().catch(() => {});
    } catch (failure) {
      setError(failure);
    } finally {
      setBusy(false);
    }
  }
  async function check() {
    setChecking(true);
    setError(null);
    setReady(false);
    try {
      const status = await call("/workflows/ready", readySchema);
      setModelDescription(
        `${status.model.model.split("/").at(-1)} ${status.model.provider === "ollama" ? status.model.quantization : "BF16"} is ready`,
      );
      setReady(true);
    } catch (failure) {
      setError(failure);
    } finally {
      setChecking(false);
    }
  }
  useEffect(() => {
    let active = true;
    call("/workflows/ready", readySchema)
      .then((status) => {
        if (active) {
          setModelDescription(
            `${status.model.model.split("/").at(-1)} ${status.model.provider === "ollama" ? status.model.quantization : "BF16"} is ready`,
          );
          setReady(true);
        }
      })
      .catch((failure) => {
        if (active) setError(failure);
      })
      .finally(() => {
        if (active) setChecking(false);
      });
    return () => {
      active = false;
    };
  }, [call]);
  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const result = await call(
        discover ? "/discover" : "/validate",
        acceptedSchema,
        {
          method: "POST",
          data: discover
            ? { niche: query || null }
            : {
                idea: { title, text, source: "own" },
                ...(savedId ? { idea_id: savedId } : {}),
              },
          idempotencyKey: crypto.randomUUID(),
        },
      );
      navigate(`/app/runs/${result.run_id}`);
    } catch (failure) {
      setError(failure);
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <PageHeading
        eyebrow="Evidence before confidence"
        title={discover ? "Discover ideas" : "Validate an idea"}
        description="Uses your saved profile, public evidence and the configured Qwen model."
      />
      <p className="callout">
        Step 5 integration is under review. Real-model end-to-end verification
        is pending.
      </p>
      <div className="workflow-layout">
        <Panel>
          {checking ? (
            <Skeleton lines={2} />
          ) : (
            <p className="callout" role="status">
              {ready
                ? `${modelDescription}. Results will show their evidence and uncertainty.`
                : "Model unavailable. Live evaluation is paused; no scores have been invented."}
            </p>
          )}
          {error != null && <ErrorState error={error} />}
          {!ready && (
            <Button
              variant="secondary"
              onClick={() => void check()}
              disabled={checking}
            >
              Recheck model
            </Button>
          )}
          <form className="form-stack" onSubmit={(event) => void submit(event)}>
            {discover ? (
              <label>
                Explore a niche
                <input
                  maxLength={500}
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  placeholder="Leave empty to explore your profile interests"
                />
              </label>
            ) : (
              <>
                <label>
                  Idea title
                  <input
                    required
                    maxLength={160}
                    value={title}
                    disabled={!!savedId}
                    onChange={(event) => setTitle(event.target.value)}
                  />
                </label>
                <label>
                  Problem, first users and proposed scope
                  <textarea
                    required
                    rows={7}
                    maxLength={10000}
                    value={text}
                    onChange={(event) => setText(event.target.value)}
                  />
                </label>
              </>
            )}
            <Button type="submit" disabled={!ready || !profile || busy}>
              {busy
                ? "Starting…"
                : discover
                  ? "Discover ideas"
                  : "Request verdict"}
            </Button>
            {!discover && (
              <div className="row wrap">
                <Button
                  type="button"
                  variant="secondary"
                  disabled={busy || !title.trim() || !text.trim()}
                  onClick={() => void saveDraft()}
                >
                  {savedId ? "Save new text version" : "Save draft"}
                </Button>
                {savedId && (
                  <Button
                    type="button"
                    variant="ghost"
                    onClick={() => {
                      setSavedId(null);
                      setTitle("");
                      setText("");
                      setMessage("");
                    }}
                  >
                    Start another draft
                  </Button>
                )}
                <AppLink to="/app/history" className="text-link">
                  Open history
                </AppLink>
              </div>
            )}
            {message && (
              <p role="status" className="callout">
                {message}
              </p>
            )}
          </form>
        </Panel>
        <Panel>
          <h2>Your saved context</h2>
          {profile ? (
            <>
              <p>
                {profile.goal.replaceAll("_", " ")} · {profile.team_size} people
                · {profile.hours_per_week} hours per person/week ·{" "}
                {profile.weeks_available} weeks
              </p>
              <div className="chips">
                {profile.skills.map((skill) => (
                  <span className="tag" key={skill}>
                    {skill}
                  </span>
                ))}
              </div>
            </>
          ) : (
            <p>Save your profile before starting.</p>
          )}
          <AppLink to="/profile" className="text-link">
            Edit profile
          </AppLink>
          <p className="muted">
            Discovery uses stored evidence and up to three debate rounds per
            candidate. No paid search is started.
          </p>
        </Panel>
      </div>
    </>
  );
}

export function EvaluationCard({ result }: { result: Evaluation }) {
  const { call } = useWorkspace();
  const navigate = useNavigate();
  const [scope, setScope] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const decision = result.decision;
  async function apply(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const run = await call(
        `/ideas/${result.idea_id}/whatif`,
        acceptedSchema,
        {
          method: "POST",
          data: { baseline_version: result.version, text: scope },
          idempotencyKey: crypto.randomUUID(),
        },
      );
      navigate(`/app/runs/${run.run_id}`);
    } catch (failure) {
      setError(failure);
    } finally {
      setBusy(false);
    }
  }
  return (
    <Panel>
      <div className="panel-heading">
        <h2>{result.title}</h2>
        <span className="tag">Version {result.version}</span>
      </div>
      <div className="row wrap">
        <strong
          className={`verdict-tag ${decision.verdict === "GO" ? "go" : decision.verdict === "PIVOT" ? "pivot" : "insufficient"}`}
        >
          {decision.verdict.replaceAll("_", " ")}
          {decision.score !== null ? ` · ${decision.score.toFixed(1)}/100` : ""}
        </strong>
        <span className="tag">{decision.stability}</span>
        <span>Confidence {(decision.confidence * 100).toFixed(0)}%</span>
      </div>
      <p>{decision.reason}</p>
      <AppLink className="text-link" to={`/app/challenges?run=${result.run_id}`}>Challenge a cited claim</AppLink>
      <p className="saved-text">{result.text}</p>
      <h3>Hard gates</h3>
      <dl className="detail-list">
        {decision.gates.map((gate) => (
          <div key={gate.name}>
            <dt>
              {gate.name} · {gate.status}
            </dt>
            <dd>{gate.reason}</dd>
          </div>
        ))}
      </dl>
      <h3>Six dimensions</h3>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Dimension</th>
              <th>Score / 5</th>
              <th>Weight</th>
              <th>Confidence</th>
              <th>Rationale</th>
            </tr>
          </thead>
          <tbody>
            {dimensions.map((dimension) => {
              const value = decision.scores.find(
                (score) => score.dimension === dimension,
              )!;
              return (
                <tr key={dimension}>
                  <th>{dimension.replaceAll("_", " ")}</th>
                  <td>
                    {value.abstained ? "Abstained" : value.score?.toFixed(2)}
                  </td>
                  <td>{decision.weights[dimension]}%</td>
                  <td>{(value.confidence * 100).toFixed(0)}%</td>
                  <td>
                    {value.reason}
                    <small className="block">
                      {value.model} · {value.rubric_version}
                      {value.mock ? " · MOCK" : ""}
                    </small>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <h3>Supporting evidence</h3>
      {result.snapshot.evidence.items.length ? (
        result.snapshot.evidence.items.map((item) => (
          <blockquote key={item.evidence_id}>
            <p>{item.quote}</p>
            <a href={item.url} target="_blank" rel="noopener noreferrer">
              {item.source} · {item.evidence_id}
            </a>
            <small className="block">Retrieved {item.retrieved_at}</small>
          </blockquote>
        ))
      ) : (
        <p>No supporting public evidence was found.</p>
      )}
      <details>
        <summary>Sensitivity, thresholds and provenance</summary>
        <p>
          Weakest dimension:{" "}
          {decision.weakest_dimension?.replaceAll("_", " ") || "Not assessed"}
        </p>
        {decision.sensitivity.map((scenario) => (
          <p key={scenario.change}>
            {scenario.change}: {scenario.verdict} {scenario.score?.toFixed(2)}
          </p>
        ))}
        <pre>
          {JSON.stringify(
            { thresholds: decision.thresholds, versions: decision.versions },
            null,
            2,
          )}
        </pre>
        {decision.adjustments.map((objection, index) => (
          <p key={index}>
            Accepted objection: {objection.claim} [{objection.evidence_id}]
          </p>
        ))}
      </details>
      <h3>What would make it GO?</h3>
      {decision.what_would_make_go.length ? (
        decision.what_would_make_go.map((projection) => (
          <p key={projection.dimension} className="callout">
            Hypothetical: {projection.change} (
            {projection.from_score.toFixed(1)} →{" "}
            {projection.to_score.toFixed(1)}; projected total{" "}
            {projection.projected_score.toFixed(1)}). This has not changed your
            evaluation.
          </p>
        ))
      ) : (
        <p>
          No single supported score projection resolves this result. Address
          failed or unknown gates and collect stronger evidence first.
        </p>
      )}
      <form className="form-stack" onSubmit={(event) => void apply(event)}>
        <label>
          Apply a concrete scope change
          <textarea
            required
            minLength={8}
            maxLength={10000}
            rows={4}
            value={scope}
            onChange={(event) => setScope(event.target.value)}
            placeholder="Describe the revised problem, users and scope. All six scorers will run again."
          />
        </label>
        <Button type="submit" variant="secondary" disabled={busy}>
          {busy ? "Starting re-evaluation…" : "Re-evaluate as a new version"}
        </Button>
      </form>
      {error != null && <ErrorState error={error} />}
    </Panel>
  );
}

export function RunPage() {
  const { id } = useParams();
  const { call } = useWorkspace();
  const [run, setRun] = useState<ProductRun | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [answer, setAnswer] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let active = true;
    let timer: number | undefined;
    async function poll() {
      try {
        const value = await call(`/runs/${id}`, runSchema);
        if (!active) return;
        setRun(value);
        setError(null);
        if (!["completed", "failed", "cancelled"].includes(value.status))
          timer = window.setTimeout(
            () => void poll(),
            value.status === "awaiting_clarification" ? 5000 : 1500,
          );
      } catch (failure) {
        if (active) {
          setError(failure);
          timer = window.setTimeout(() => void poll(), 5000);
        }
      }
    }
    void poll();
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [id, call]);
  async function action(kind: "answer" | "cancel") {
    setBusy(true);
    try {
      setRun(
        await call(`/runs/${id}/${kind}`, runSchema, {
          method: "POST",
          ...(kind === "answer" ? { data: { text: answer } } : {}),
        }),
      );
      setAnswer("");
      setError(null);
    } catch (failure) {
      setError(failure);
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <PageHeading
        eyebrow="Actual workflow events"
        title={
          run
            ? `${run.kind === "whatif" ? "What-if" : run.kind} · ${run.status.replaceAll("_", " ")}`
            : "Loading evaluation"
        }
        description="Progress is read from durable server events. Stages advance when work is recorded."
      />
      {error != null && (
        <ErrorState error={error} retry={() => window.location.reload()} />
      )}
      {!run && !error && <Skeleton lines={5} />}
      {run && (
        <>
          <Panel>
            <ol className="run-events" aria-live="polite">
              {run.events.map((event) => (
                <li key={event.sequence}>
                  <strong>{event.stage}</strong> · {event.message}
                  <small className="block">{event.at}</small>
                </li>
              ))}
            </ol>
            {run.error && (
              <p role="alert">
                Technical failure: {run.error}. Check model and service
                readiness; no replacement results were generated.
              </p>
            )}
            {run.question && (
              <form
                className="form-stack"
                onSubmit={(event) => {
                  event.preventDefault();
                  void action("answer");
                }}
              >
                <label>
                  {run.question}
                  <textarea
                    required
                    minLength={8}
                    maxLength={2000}
                    value={answer}
                    onChange={(event) => setAnswer(event.target.value)}
                  />
                </label>
                <span className="field-help">
                  Provide 8–300 words describing the actual scope.
                </span>
                <Button type="submit" disabled={busy}>
                  Continue with clarification
                </Button>
              </form>
            )}
            {!["completed", "failed", "cancelled"].includes(run.status) && (
              <Button
                variant="secondary"
                disabled={busy}
                onClick={() => void action("cancel")}
              >
                Cancel run
              </Button>
            )}
            {run.discarded.map((note, index) => (
              <p className="muted" key={index}>
                {note}
              </p>
            ))}
          </Panel>
          {run.results.map((result) => (
            <EvaluationCard
              key={`${result.idea_id}-${result.version}`}
              result={result}
            />
          ))}
          {run.status === "completed" && !run.results.length && (
            <EmptyState icon="search" title="No supported recommendations">
              Collect relevant independent public evidence or narrow the
              requested niche.
            </EmptyState>
          )}
          <AppLink to="/app/history" className="text-link">
            Open history
          </AppLink>
          <AppLink to={`/app/activity?run=${run.run_id}`} className="text-link">
            Inspect agent activity and budget
          </AppLink>
        </>
      )}
    </>
  );
}

export function EvaluationHistory() {
  const { call } = useWorkspace();
  const [values, setValues] = useState<Evaluation[] | null>(null);
  const [error, setError] = useState<unknown>(null);
  useEffect(() => {
    let active = true;
    call("/evaluations?limit=100", z.array(evaluationSchema))
      .then((data) => {
        if (active) setValues(data);
      })
      .catch((failure) => {
        if (active) setError(failure);
      });
    return () => {
      active = false;
    };
  }, [call]);
  return (
    <section className="stack">
      <h2>Stored evaluations</h2>
      {error != null && <ErrorState error={error} />}
      {values?.length === 0 && <p>No stored evaluations yet.</p>}
      {!values && !error && <Skeleton lines={2} />}
      {values?.map((value) => (
        <details key={`${value.run_id}-${value.idea_id}`}>
          <summary>
            {value.title} · v{value.version} · {value.decision.verdict}
          </summary>
          <EvaluationCard result={value} />
        </details>
      ))}
    </section>
  );
}

export function StoredVerdictPage() {
  const { id } = useParams();
  const { call } = useWorkspace();
  const [values, setValues] = useState<Evaluation[] | null>(null);
  const [error, setError] = useState<unknown>(null);
  useEffect(() => {
    let active = true;
    call(`/ideas/${id}/evaluations`, z.array(evaluationSchema))
      .then((data) => {
        if (active) setValues(data);
      })
      .catch((failure) => {
        if (active) setError(failure);
      });
    return () => {
      active = false;
    };
  }, [call, id]);
  return (
    <>
      <PageHeading
        eyebrow="Immutable evaluations"
        title="Verdict review"
        description="Each result retains its original profile, evidence, rubric and verdict configuration."
      />
      {error != null && <ErrorState error={error} />}
      {!values && !error && <Skeleton lines={3} />}
      {values?.length === 0 && (
        <p>
          This idea has no stored evaluation yet. Open Validate to request one.
        </p>
      )}
      {values?.map((result) => (
        <EvaluationCard key={result.run_id} result={result} />
      ))}
    </>
  );
}

export function ModelAvailability() {
  const { call, demo } = useWorkspace();
  const [ready, setReady] = useState(false);
  useEffect(() => {
    if (demo) return;
    let active = true;
    call("/workflows/ready", readySchema)
      .then(() => {
        if (active) setReady(true);
      })
      .catch(() => {
        if (active) setReady(false);
      });
    return () => {
      active = false;
    };
  }, [call, demo]);
  return (
    <span>
      <Status
        state={demo ? "demo" : ready ? "not_integrated" : "unavailable"}
      />
      {!demo && (
        <small className="block">
          {ready
            ? "Model ready; live E2E pending"
            : "Model offline; live E2E pending"}
        </small>
      )}
    </span>
  );
}

export function LiveCompare() {
  const { call, ideas, loadIdeas } = useWorkspace();
  const [first, setFirst] = useState("");
  const [second, setSecond] = useState("");
  const [drafts, setDrafts] = useState<z.infer<typeof versionSchema>[][]>([]);
  const [result, setResult] = useState<z.infer<typeof compareSchema> | null>(
    null,
  );
  const [error, setError] = useState<unknown>(null);
  useEffect(() => {
    void loadIdeas().catch(setError);
  }, [loadIdeas]);
  useEffect(() => {
    if (!first || !second) return;
    let active = true;
    Promise.all([
      call(`/ideas/${first}/versions`, z.array(versionSchema)),
      call(`/ideas/${second}/versions`, z.array(versionSchema)),
    ])
      .then((values) => {
        if (active) setDrafts(values);
      })
      .catch((failure) => {
        if (active) setError(failure);
      });
    return () => {
      active = false;
    };
  }, [call, first, second]);
  async function compare(event: FormEvent) {
    event.preventDefault();
    setResult(null);
    setError(null);
    try {
      setResult(
        await call(`/compare?first=${first}&second=${second}`, compareSchema),
      );
    } catch (failure) {
      setError(failure);
    }
  }
  return (
    <>
      <PageHeading
        eyebrow="Stored verdicts"
        title="Compare ideas"
        description="Compare each idea’s latest stored evaluation and its configuration."
      />
      <Panel>
        <form className="form-stack" onSubmit={(event) => void compare(event)}>
          {[first, second].map((value, index) => (
            <label key={index}>
              {index ? "Second saved idea" : "First saved idea"}
              <select
                required
                value={value}
                onChange={(event) => {
                  (index ? setSecond : setFirst)(event.target.value);
                  setResult(null);
                  setDrafts([]);
                  setError(null);
                }}
              >
                <option value="">Select an idea</option>
                {ideas.map((idea) => (
                  <option key={idea.id} value={idea.id}>
                    {idea.title}
                  </option>
                ))}
              </select>
            </label>
          ))}
          <Button
            type="submit"
            disabled={!first || !second || first === second}
          >
            Compare evaluations
          </Button>
        </form>
        {error != null && <ErrorState error={error} />}
      </Panel>
      {drafts.length === 2 && (
        <div className="two-grid">
          {drafts.map((versions, index) => (
            <Panel key={index}>
              <h2>{index ? "Second draft" : "First draft"}</h2>
              <p className="tag">
                Text version {versions.at(-1)?.version} · no score calculation
              </p>
              <p className="saved-text">{versions.at(-1)?.text}</p>
            </Panel>
          ))}
        </div>
      )}
      {result && (
        <>
          <p className="callout">
            {result.compatible_configuration
              ? "Both evaluations use the same verdict configuration."
              : "Configurations differ. Scores should be interpreted in their original context."}
          </p>
          <div className="two-grid">
            <EvaluationCard result={result.first} />
            <EvaluationCard result={result.second} />
          </div>
        </>
      )}
    </>
  );
}
