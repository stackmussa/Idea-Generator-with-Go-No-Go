import { useState } from "react";
import { useWorkspace } from "../app/Workspace";
import { demoActivity, fixtureVersion } from "../fixtures/preview";
import {
  Button,
  Dialog,
  Icon,
  NotIntegrated,
  PageHeading,
  Panel,
  Status,
} from "../components/ui";

export function ActivityPreview() {
  const { demo, setDemo } = useWorkspace();
  const [approval, setApproval] = useState(false);
  const [trace, setTrace] = useState(false);
  const [decision, setDecision] = useState<string | null>(null);
  const [expanded, setExpanded] = useState<string | null>(null);
  const [previewState, setPreviewState] = useState("complete");
  return (
    <>
      <PageHeading
        eyebrow="The work behind the answer"
        title="Agent activity"
        description="Steps, sources, tools and spending—visible when real telemetry is available."
      >
        <Status state={demo ? "demo" : "not_integrated"} />
      </PageHeading>
      {!demo && (
        <NotIntegrated
          dependency="M13 live events, traces and cost telemetry; M12 budget approvals"
          step={6}
          onPreview={() => setDemo(true)}
        />
      )}
      {demo && (
        <Panel className="preview-state-panel">
          <label className="compact-label">
            Preview run state
            <select
              value={previewState}
              onChange={(event) => setPreviewState(event.target.value)}
            >
              <option value="complete">Completed fixture</option>
              <option value="running">Running layout (static)</option>
              <option value="failed">Failed fixture</option>
              <option value="stopped">Stopped fixture</option>
            </select>
          </label>
          <p role="status">
            {previewState === "failed"
              ? "DEMO failure: a fictional evidence request timed out. Existing draft text is preserved."
              : previewState === "running"
                ? "DEMO running layout: evidence stage selected. No task is executing and no cost is accumulating."
                : previewState === "stopped"
                  ? "DEMO stopped state: no server action was sent."
                  : "Completed presentation fixture. No live agent ran."}
          </p>
          {previewState === "failed" && (
            <Button
              variant="secondary"
              onClick={() => setPreviewState("complete")}
            >
              Preview retry recovery
            </Button>
          )}
          {previewState === "running" && (
            <Button
              variant="secondary"
              onClick={() => setPreviewState("stopped")}
            >
              Preview stop
            </Button>
          )}
        </Panel>
      )}
      <div className="activity-layout">
        <Panel>
          <div className="panel-heading">
            <h2>{demo ? "Synthetic run timeline" : "Run timeline"}</h2>
            <span className="tag">
              {demo ? "Static fixture · not running" : "No live event stream"}
            </span>
          </div>
          <div className="timeline">
            {(demo
              ? demoActivity
              : [
                  {
                    name: "Profile context",
                    detail: "Awaiting a connected workflow",
                    state: "Not integrated yet",
                    duration: "—",
                  },
                  {
                    name: "Evidence & agents",
                    detail: "Live tool/model events will appear here",
                    state: "Not integrated yet",
                    duration: "—",
                  },
                  {
                    name: "Review & decision",
                    detail: "Step 5–6 backend dependencies",
                    state: "Not integrated yet",
                    duration: "—",
                  },
                ]
            ).map((step, index) => (
              <article
                key={step.name}
                className={demo && index < 2 ? "complete" : ""}
              >
                <span className="timeline-node">
                  <Icon
                    name={demo && index < 2 ? "check" : "clock"}
                    size={16}
                  />
                </span>
                <button
                  onClick={() =>
                    setExpanded(expanded === step.name ? null : step.name)
                  }
                  aria-expanded={expanded === step.name}
                >
                  <span>
                    <strong>{step.name}</strong>
                    <small>{step.detail}</small>
                  </span>
                  <span className="metadata">{step.duration}</span>
                  <Icon name="down" size={16} />
                </button>
                <span className="tag">{step.state}</span>
                {expanded === step.name && (
                  <div className="timeline-detail">
                    {demo
                      ? "Presentation fixture only. No agent/model/tool call was executed."
                      : "No underlying event record exists yet. This panel is ready for the future trace contract."}
                  </div>
                )}
              </article>
            ))}
          </div>
          <Button
            variant="secondary"
            disabled={!demo}
            onClick={() => setTrace(true)}
          >
            Inspect sample trace
          </Button>
        </Panel>
        <div className="stack">
          <Panel className="budget-panel">
            <div className="panel-heading">
              <h2>Budget context</h2>
              <Icon name="shield" />
            </div>
            <p className="budget-number">
              {demo ? "$1.24" : "—"}
              <small>
                {demo ? " / $1.50 fixture cap" : " Actual spend unavailable"}
              </small>
            </p>
            <div className="budget-track">
              <span style={{ width: demo ? "82.7%" : "0%" }} />
            </div>
            <p>
              {demo
                ? "Synthetic cost display. No money has been spent or authorized."
                : "Cost appears only when telemetry reports an actual value."}
            </p>
            <Button
              variant="secondary"
              disabled={!demo}
              onClick={() => setApproval(true)}
            >
              Preview search approval
            </Button>
            {decision && (
              <p role="status" className="callout">
                Demo decision: {decision}. No real search or spending was
                authorized.
              </p>
            )}
          </Panel>
          <Panel>
            <h3>Nothing is silently live.</h3>
            <p>
              There are no simulated background calls or rising cost counters
              here. A future run will report its actual events, timestamps and
              failures.
            </p>
          </Panel>
        </div>
      </div>
      {approval && (
        <Dialog
          title="An expensive search needs your approval"
          onClose={() => setApproval(false)}
        >
          <Status state="demo" />
          <p>A fictional deeper search would exceed this example run’s cap.</p>
          <dl className="detail-list">
            <div>
              <dt>Current fixture spend</dt>
              <dd>$1.24</dd>
            </div>
            <div>
              <dt>Estimated additional cost</dt>
              <dd>$0.60</dd>
            </div>
            <div>
              <dt>Fixture budget cap</dt>
              <dd>$1.50</dd>
            </div>
          </dl>
          <p className="callout">
            Preview only. These buttons record a local demo choice; no real work
            is approved.
          </p>
          <div className="row wrap">
            <Button
              onClick={() => {
                setDecision("approved");
                setApproval(false);
              }}
            >
              Preview approve
            </Button>
            <Button
              variant="secondary"
              onClick={() => {
                setDecision("declined");
                setApproval(false);
              }}
            >
              Preview decline
            </Button>
          </div>
        </Dialog>
      )}
      {trace && (
        <Dialog
          wide
          title="Synthetic trace detail"
          onClose={() => setTrace(false)}
        >
          <Status state="demo" />
          <pre className="trace-code">
            {JSON.stringify(
              {
                fixture_version: fixtureVersion,
                synthetic: true,
                run_id: "DEMO_RUN_ONLY",
                actual_requests: 0,
                illustrative_cost_usd: 1.24,
                stages: demoActivity,
              },
              null,
              2,
            )}
          </pre>
        </Dialog>
      )}
    </>
  );
}
