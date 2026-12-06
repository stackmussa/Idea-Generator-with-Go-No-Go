import { useEffect, useRef, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { useWorkspace } from "../app/Workspace";
import { ActivityPreview } from "./ActivityPreview";
import { AppLink, Button, ErrorState, PageHeading, Panel, Status } from "../components/ui";
import { evaluationMetricsSchema, runEventsSchema, runMetricsSchema, runSchema,
  traceSchema, type ProductRun, type TraceReport } from "../services/product-contracts";

const terminal = (status: string) => ["completed", "failed", "cancelled"].includes(status);
const display = (value: number | null | undefined, suffix = "") =>
  value == null ? "Unavailable" : `${value.toLocaleString()}${suffix}`;
const money = (value: number | null | undefined) => value == null ? "Unavailable" : `$${value.toFixed(4)}`;
const percent = (value: number | null | undefined) => value == null ? "Unavailable" : `${(value * 100).toFixed(1)}%`;
const date = (value: string) => new Date(value).toLocaleString();

export function RunActivity({ runId }: { runId: string }) {
  const { call, demo } = useWorkspace();
  const [run, setRun] = useState<ProductRun | null>(null);
  const [trace, setTrace] = useState<TraceReport | null>(null);
  const [metrics, setMetrics] = useState<ReturnType<typeof runMetricsSchema.parse> | null>(null);
  const [events, setEvents] = useState<ProductRun["events"]>([]);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const [connected, setConnected] = useState(true);
  const [expanded, setExpanded] = useState<number | null>(null);
  const [checkedAt, setCheckedAt] = useState(0);
  const sequence = useRef(0);
  useEffect(() => {
    if (demo) return;
    let active = true;
    let timer: number | undefined;
    sequence.current = 0;
    async function poll() {
      try {
        const current = await call(`/runs/${runId}`, runSchema);
        const delta = await call(`/runs/${runId}/events?after=${sequence.current}`, runEventsSchema);
        const [detail, measures] = await Promise.all([
          call(`/runs/${runId}/trace`, traceSchema),
          call(`/runs/${runId}/metrics`, runMetricsSchema),
        ]);
        if (!active) return;
        if (current.run_id !== runId || delta.run_id !== runId || detail.run_id !== runId || measures.run_id !== runId)
          throw new Error("Run identity changed in the response.");
        setRun(current); setTrace(detail); setMetrics(measures); setCheckedAt(Date.now());
        setEvents(previous => {
          const merged = new Map(previous.map(event => [event.sequence, event]));
          for (const event of current.events) merged.set(event.sequence, event);
          for (const event of delta.events) merged.set(event.sequence, event);
          const ordered = [...merged.values()].sort((a, b) => a.sequence - b.sequence);
          sequence.current = ordered.at(-1)?.sequence ?? 0;
          return ordered;
        });
        setError(null);
        if (!terminal(current.status) && !delta.terminal)
          timer = window.setTimeout(() => void poll(), current.status === "awaiting_approval" ? 5000 : 2000);
      } catch (failure) {
        if (!active) return;
        setError(failure);
        timer = window.setTimeout(() => void poll(), 5000);
      }
    }
    if (connected) void poll();
    return () => { active = false; window.clearTimeout(timer); };
  }, [call, runId, connected, demo]);

  async function decide(action: "approve" | "decline") {
    const approval = run?.budget_approval;
    if (!approval || busy || !run || terminal(run.status)) return;
    setBusy(true);
    try {
      const updated = await call(`/runs/${runId}/${action}`, runSchema, {
        method: "POST", data: { approval_id: approval.approval_id },
      });
      setRun(updated); setError(null);
      setConnected(false);
      window.setTimeout(() => setConnected(true), 0);
    } catch (failure) { setError(failure); }
    finally { setBusy(false); }
  }
  if (demo) return <Panel><Status state="demo" /><p>Live telemetry is unavailable in demo mode.</p></Panel>;
  const budget = trace?.budget ?? run?.usage;
  const approval = run?.status === "awaiting_approval" ? run.budget_approval : null;
  const validApproval = approval && !approval.approved && !approval.declined && Date.parse(approval.expires_at) > checkedAt;
  const modelCalls = trace?.entries.filter(entry => entry.kind === "model_call") ?? [];
  return <div className="activity-layout">
    <div className="stack">
      <Panel>
        <div className="panel-heading"><h2>Run timeline</h2><span className="tag">{run?.status.replaceAll("_", " ") ?? "Loading"}</span></div>
        {error != null && <ErrorState error={error} retry={() => { setConnected(false); window.setTimeout(() => setConnected(true), 0); }} />}
        <p role="status">{trace?.current_agent ? `Current agent: ${trace.current_agent}` : run ? "No agent currently running" : "Loading run"}</p>
        {trace && <p>Service reported progress: {percent(trace.progress)}</p>}
        <Button variant="secondary" onClick={() => setConnected(value => !value)}>{connected ? "Pause updates" : "Reconnect"}</Button>
        <ol className="run-events" aria-live="polite">
          {events.map(event => <li key={event.sequence}><strong>{event.stage}</strong> · {event.message}<small className="block">{date(event.at)}</small></li>)}
        </ol>
        {events.length === 0 && <p>No saved workflow events yet.</p>}
      </Panel>
      <Panel>
        <h2>Agent trace</h2><p className="metadata">Saved service events; measurements appear only when recorded.</p>
        <ol className="run-events">
          {trace?.entries.map(entry => <li key={entry.sequence}>
            <button type="button" aria-expanded={expanded === entry.sequence} onClick={() => setExpanded(expanded === entry.sequence ? null : entry.sequence)}>
              {entry.agent} · {entry.kind.replaceAll("_", " ")} · {entry.status}
            </button>
            <small className="block">{date(entry.at)} · latency {display(entry.latency_ms, " ms")}</small>
            {expanded === entry.sequence && <dl className="detail-list">
              <div><dt>Provider / model</dt><dd>{entry.provider ?? "Unavailable"} / {entry.model ?? "Unavailable"}</dd></div>
              <div><dt>Input / output tokens</dt><dd>{display(entry.input_tokens)} / {display(entry.output_tokens)}</dd></div>
              <div><dt>Measured cost</dt><dd>{money(entry.cost_usd)}</dd></div>
              {entry.attempt_id && <div><dt>Attempt</dt><dd>{entry.attempt_id}</dd></div>}
              {entry.error && <div><dt>Failure</dt><dd>{entry.error}</dd></div>}
            </dl>}
          </li>)}
        </ol>
        {trace && !trace.entries.length && <p>No model or tool trace is stored for this run.</p>}
      </Panel>
    </div>
    <div className="stack">
      <Panel className="budget-panel">
        <h2>Runtime budget</h2>
        {budget ? <dl className="detail-list">
          <div><dt>Accounting</dt><dd>{budget.accounting_status}</dd></div>
          <div><dt>Measured input / output</dt><dd>{display(budget.measured_input_tokens)} / {display(budget.measured_output_tokens)} tokens</dd></div>
          <div><dt>Reserved / limit</dt><dd>{display(budget.reserved_tokens)} / {display(budget.token_limit)} tokens</dd></div>
          <div><dt>Remaining tokens</dt><dd>{display(budget.remaining_tokens)}</dd></div>
          <div><dt>Measured cost</dt><dd>{money(budget.measured_cost_usd)}</dd></div>
          <div><dt>Reserved / cost limit</dt><dd>{money(budget.reserved_cost_usd)} / {money(budget.cost_limit_usd)}</dd></div>
          <div><dt>Remaining cost</dt><dd>{money(budget.remaining_cost_usd)}</dd></div>
          <div><dt>Tool calls / limit</dt><dd>{budget.tool_calls} / {budget.tool_call_limit}</dd></div>
          <div><dt>Steps / limit</dt><dd>{budget.steps} / {budget.step_limit}</dd></div>
          <div><dt>Model attempts</dt><dd>{modelCalls.length}</dd></div>
        </dl> : <p>Budget data unavailable.</p>}
      </Panel>
      {approval && <Panel><div role="dialog" aria-label="Budget approval">
        <h2>Additional budget requested</h2>
        <p>{events.at(-1)?.message ?? "This run is paused awaiting owner approval."}</p>
        <p>Requested estimates are not measured consumption. Approval permits the backend to continue within its limits.</p>
        <dl className="detail-list">
          <div><dt>Additional tokens</dt><dd>{approval.estimated_tokens}</dd></div>
          <div><dt>Additional tool calls</dt><dd>{approval.estimated_tool_calls}</dd></div>
          <div><dt>Additional steps</dt><dd>{approval.estimated_steps}</dd></div>
          <div><dt>Estimated additional cost</dt><dd>{money(approval.estimated_cost_usd)}</dd></div>
          <div><dt>Expires</dt><dd>{date(approval.expires_at)}</dd></div>
        </dl>
        {!validApproval && <p role="alert">This approval is stale or expired. Refresh the run.</p>}
        <div className="row wrap"><Button disabled={busy || !validApproval} onClick={() => void decide("approve")}>Approve</Button>
          <Button variant="secondary" disabled={busy || !validApproval} onClick={() => void decide("decline")}>Decline</Button></div>
      </div></Panel>}
      <Panel><h2>Run metrics</h2><dl className="detail-list">
        <div><dt>Execution latency</dt><dd>{display(metrics?.latency_ms, " ms")}</dd></div>
        <div><dt>Retries / fallbacks</dt><dd>{metrics ? `${metrics.retries} / ${metrics.fallbacks}` : "Unavailable"}</dd></div>
        <div><dt>Model output validity</dt><dd>{percent(metrics?.model_output_validity)}</dd></div>
        <div><dt>Citation validity</dt><dd>{percent(metrics?.citation_validity)}</dd></div>
        <div><dt>Measured cost</dt><dd>{money(metrics?.measured_cost_usd)}</dd></div>
      </dl></Panel>
    </div>
  </div>;
}

export function ActivityPage() {
  const [params, setParams] = useSearchParams();
  const [input, setInput] = useState(params.get("run") ?? "");
  const runId = params.get("run");
  const { demo, setDemo, call } = useWorkspace();
  const [history, setHistory] = useState<ReturnType<typeof evaluationMetricsSchema.parse> | null>(null);
  const [error, setError] = useState<unknown>(null);
  useEffect(() => {
    if (demo) return;
    let active = true;
    void call("/metrics/evaluation", evaluationMetricsSchema).then(result => {
      if (active) { setHistory(result); setError(null); }
    }).catch(failure => { if (active) setError(failure); });
    return () => { active = false; };
  }, [call, demo]);
  function select(event: FormEvent) {
    event.preventDefault();
    if (/^[0-9a-f-]{36}$/i.test(input)) setParams({ run: input });
  }
  if (demo) return <ActivityPreview />;
  return <>
    <PageHeading eyebrow="The work behind the answer" title="Agent activity" description="Saved run events, usage and evaluation history."><Status state={demo ? "demo" : "connected"} /></PageHeading>
    {demo ? <Panel><p>Demo mode contains no live telemetry.</p><Button onClick={() => setDemo(false)}>View live activity</Button></Panel> : <>
      <Panel><form onSubmit={select} className="row wrap"><label>Run ID <input value={input} onChange={event => setInput(event.target.value)} placeholder="Run UUID" /></label><Button type="submit">Inspect run</Button></form>
        <AppLink to="/app/history" className="text-link">Find a saved evaluation</AppLink></Panel>
      {runId && <RunActivity key={runId} runId={runId} />}
      <Panel><h2>Evaluation history and drift</h2>
        {error != null && <ErrorState error={error} />}
        {history ? <dl className="detail-list">
          <div><dt>Evaluations</dt><dd>{history.evaluations}</dd></div><div><dt>Scored dimensions</dt><dd>{history.scored_dimensions}</dd></div>
          <div><dt>Abstention rate</dt><dd>{percent(history.abstention_rate)}</dd></div>
          <div><dt>Citation ID validity</dt><dd>{percent(history.citation_id_validity)}</dd></div>
          <div><dt>Scoring performance</dt><dd>Unavailable pending evaluation</dd></div>
          <div><dt>Drift status</dt><dd>{history.drift_status.replaceAll("_", " ")}</dd></div>
          <div><dt>Recent / prior abstention</dt><dd>{percent(history.recent_abstention_rate)} / {percent(history.prior_abstention_rate)}</dd></div>
        </dl> : !error && <p>Loading evaluation history…</p>}
        <p className="metadata">Run retries, fallbacks, latency and cost appear in each run’s metrics above.</p>
      </Panel>
    </>}
  </>;
}
