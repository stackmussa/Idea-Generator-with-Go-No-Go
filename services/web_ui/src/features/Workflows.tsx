import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useWorkspace } from "../app/Workspace";
import { future } from "../config/capabilities";
import { demoIdeas, demoProfile } from "../fixtures/preview";
import { ideaSchema, versionSchema } from "../services/contracts";
import { LiveWorkflow } from "./LiveWorkflow";
import {
  AppLink,
  Button,
  EmptyState,
  ErrorState,
  Icon,
  NotIntegrated,
  PageHeading,
  Panel,
  Status,
} from "../components/ui";

export function StudentFit() {
  const { profile, demo } = useWorkspace();
  const student = demo ? demoProfile : profile;
  return (
    <Panel className="fit-summary">
      <div className="row between">
        <span className="feature-icon">
          <Icon name="user" />
        </span>
        <AppLink className="text-link" to="/profile">
          Edit profile
        </AppLink>
      </div>
      <h3>Your starting point</h3>
      {student ? (
        <>
          <div className="chips">
            {student.skills.length ? (
              student.skills.map((skill) => (
                <span className="tag" key={skill}>
                  {skill}
                </span>
              ))
            ) : (
              <span className="tag">Skills not specified</span>
            )}
          </div>
          <dl className="detail-list">
            <div>
              <dt>Weekly time</dt>
              <dd>{student.hours_per_week} h</dd>
            </div>
            <div>
              <dt>Project window</dt>
              <dd>{student.weeks_available} weeks</dd>
            </div>
            <div>
              <dt>Team</dt>
              <dd>
                {student.team_size}{" "}
                {student.team_size === 1 ? "person" : "people"}
              </dd>
            </div>
            <div>
              <dt>Compute</dt>
              <dd>{student.compute.replace("_", " ")}</dd>
            </div>
            <div>
              <dt>Goal</dt>
              <dd>{student.goal.replace("_", " ")}</dd>
            </div>
          </dl>
        </>
      ) : (
        <p>Save a profile to put your skills and schedule in context.</p>
      )}
      <p className="metadata">
        {demo
          ? "Synthetic profile for design review."
          : "Saved context. Automated fit scoring is not integrated yet."}
      </p>
    </Panel>
  );
}
export function DiscoverPage() {
  const { demo } = useWorkspace();
  return demo ? <DiscoverPreview /> : <LiveWorkflow discover />;
}
function DiscoverPreview() {
  const { demo, setDemo } = useWorkspace();
  const [niche, setNiche] = useState("");
  const [preference, setPreference] = useState("balanced");
  const [show, setShow] = useState(true);
  return (
    <>
      <PageHeading
        eyebrow="A direction, not just an idea"
        title="Discover ideas"
        description="Explore a niche through your skills, constraints and the evidence."
      >
        <Status state={demo ? "demo" : "not_integrated"} />
      </PageHeading>
      {!demo && (
        <NotIntegrated
          dependency={future.discover.dependency}
          step={5}
          onPreview={() => setDemo(true)}
        />
      )}
      <div className="workflow-layout">
        <div className="stack">
          <Panel>
            <div className="panel-heading">
              <h2>What are you curious about?</h2>
              <Icon name="spark" />
            </div>
            <label>
              Explore a niche
              <input
                value={niche}
                onChange={(e) => setNiche(e.target.value)}
                maxLength={500}
                placeholder="Education, tools for teams, a better daily routine…"
              />
              <span className="field-help">
                Leave this open for a general exploration when generation is
                integrated.
              </span>
            </label>
            <fieldset className="preference-options">
              <legend>What matters most?</legend>
              {[
                ["balanced", "A balanced project"],
                ["feasibility", "Keep scope manageable"],
                ["learning", "Learn something new"],
              ].map(([value, label]) => (
                <label
                  className={`choice ${preference === value ? "selected" : ""}`}
                  key={value}
                >
                  <input
                    type="radio"
                    name="discovery-preference"
                    checked={preference === value}
                    onChange={() => setPreference(value)}
                  />
                  <span>{label}</span>
                </label>
              ))}
            </fieldset>
            <Button disabled={!demo} onClick={() => setShow(!show)}>
              {demo
                ? show
                  ? "Hide sample ideas"
                  : "Show sample ideas"
                : "Discover ideas · Not integrated yet"}
            </Button>
            {demo && (
              <p className="field-help">
                Sample results are fixed fixtures. Your input does not run
                agents or research.
              </p>
            )}
          </Panel>
          {demo && show ? (
            <>
              <div className="section-heading inline">
                <h2>Directions to consider</h2>
                <span className="metadata">
                  Synthetic ranking · {preference.replace("_", " ")}
                </span>
              </div>
              {demoIdeas.map((idea, index) => (
                <Panel key={idea.id} className="ranked-card">
                  <span className="rank-label">Sample {index + 1}</span>
                  <span className="tag">{idea.category}</span>
                  <h2>{idea.title}</h2>
                  <p>{idea.summary}</p>
                  <div className="row between wrap">
                    <span
                      className={`verdict-tag ${idea.verdict === "PIVOT" ? "pivot" : "insufficient"}`}
                    >
                      {idea.verdict}
                    </span>
                    <AppLink
                      className="button secondary"
                      to={`/app/verdicts/${idea.id}`}
                    >
                      Inspect sample review
                    </AppLink>
                  </div>
                </Panel>
              ))}
            </>
          ) : (
            <Panel>
              <EmptyState icon="spark" title="Ideas need more than a prompt.">
                Ranked ideas, agent debate and profile-fit reasoning will appear
                here once the generation workflow is connected. You can inspect
                real niches today.
              </EmptyState>
            </Panel>
          )}
          <Panel>
            <h3>From a question to a direction</h3>
            <div className="workflow-steps">
              {[
                "Your context",
                "Public evidence",
                "Ideator & skeptic",
                "Scored review",
              ].map((label, i) => (
                <div key={label}>
                  <span>{i + 1}</span>
                  <strong>{label}</strong>
                  <small>
                    {i < 2 ? "Existing foundations" : "Not integrated yet"}
                  </small>
                </div>
              ))}
            </div>
          </Panel>
        </div>
        <StudentFit />
      </div>
    </>
  );
}
export function ValidatePage() {
  const { demo } = useWorkspace();
  return demo ? <ValidatePreview /> : <LiveWorkflow />;
}
function ValidatePreview() {
  const { demo, setDemo, call, loadIdeas } = useWorkspace();
  const navigate = useNavigate();
  const [title, setTitle] = useState("");
  const [text, setText] = useState("");
  const [savedId, setSavedId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [message, setMessage] = useState("");
  const [clarify, setClarify] = useState(false);
  async function save(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setMessage("");
    if (!title.trim() || !text.trim()) {
      setMessage("Add a title and idea description first.");
      return;
    }
    if (demo) {
      setMessage("Synthetic draft previewed. Nothing was sent to the server.");
      return;
    }
    setBusy(true);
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
          data: { title: title.trim(), text: text.trim(), source: "own" },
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
  return (
    <>
      <PageHeading
        eyebrow="A better question makes a stronger idea"
        title="Validate an idea"
        description="Write it down. Make the assumptions visible. Keep evaluation separate from saving."
      >
        <Status state={demo ? "demo" : "not_integrated"} />
      </PageHeading>
      <div className="workflow-layout">
        <div className="stack">
          <Panel>
            <div className="panel-heading">
              <h2>Your idea, in your words</h2>
              <Status
                state={demo ? "demo" : error ? "unavailable" : "connected"}
              />
            </div>
            <p className="muted">
              Draft storage is connected. AI validation and verdicts are not
              integrated yet.
            </p>
            <form onSubmit={save} className="form-stack">
              <label>
                Idea title
                <input
                  required
                  minLength={1}
                  maxLength={160}
                  value={title}
                  disabled={!!savedId}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="What would you like to build?"
                />
              </label>
              <label>
                Describe the problem and your approach
                <textarea
                  required
                  minLength={1}
                  maxLength={10000}
                  rows={7}
                  value={text}
                  onChange={(e) => setText(e.target.value)}
                  placeholder="Who needs this? What happens today? What would change?"
                />
                <span className="field-help">
                  {text.length.toLocaleString()} / 10,000 characters. Avoid
                  personal or sensitive information.
                </span>
              </label>
              {error != null && <ErrorState error={error} />}
              <div className="row wrap">
                <Button type="submit" variant="secondary" disabled={busy}>
                  {busy
                    ? "Saving…"
                    : demo
                      ? "Preview save draft"
                      : savedId
                        ? "Save new text version"
                        : "Save draft"}
                </Button>
                {savedId && (
                  <Button
                    variant="ghost"
                    type="button"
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
              </div>
              {message && (
                <p className="callout" role="status">
                  {message}
                </p>
              )}
            </form>
          </Panel>
          {!demo && (
            <NotIntegrated
              dependency={future.validate.dependency}
              step={5}
              onPreview={() => setDemo(true)}
            />
          )}
          <Panel>
            <h2>A little clarification</h2>
            <p className="muted">
              {demo
                ? "Synthetic question layout. These answers stay in this preview."
                : "Only result-changing questions should be asked when Step 5 connects."}
            </p>
            {demo ? (
              <>
                <Button
                  variant="secondary"
                  onClick={() => setClarify(!clarify)}
                >
                  {clarify ? "Hide sample questions" : "Show sample questions"}
                </Button>
                {clarify && (
                  <div className="form-stack inset-panel">
                    <label>
                      Who is the first user?
                      <input placeholder="One student, a small class, or a team?" />
                    </label>
                    <label>
                      What is the smallest useful scope?
                      <textarea
                        rows={3}
                        placeholder="One outcome you can deliver within your schedule."
                      />
                    </label>
                  </div>
                )}
              </>
            ) : (
              <EmptyState icon="info" title="Context, only when it matters.">
                A future workflow may request clarification here. There is no
                live question-generation endpoint yet.
              </EmptyState>
            )}
          </Panel>
          <div className="row wrap">
            <Button
              disabled={!demo}
              onClick={() => navigate("/app/verdicts/demo-study?mode=demo")}
            >
              {demo
                ? "Open synthetic verdict"
                : "Request verdict · Not integrated yet"}
            </Button>
            {savedId && (
              <AppLink to="/app/history" className="text-link">
                Inspect saved versions
              </AppLink>
            )}
          </div>
        </div>
        <StudentFit />
      </div>
    </>
  );
}
