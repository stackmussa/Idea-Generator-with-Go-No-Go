import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import { ActivityPage } from "../features/Activity";
import { ChallengePage } from "../features/Verdict";

const state = vi.hoisted(() => ({ call: vi.fn(), demo: false, setDemo: vi.fn() }));
vi.mock("../app/Workspace", () => ({ useWorkspace: () => state }));
const runId = "c26ef82c-c00a-442e-9c3b-69a342741de0";
const ideaId = "c26ef82c-c00a-442e-9c3b-69a342741de1";
const approvalId = "c26ef82c-c00a-442e-9c3b-69a342741de2";
const at = "2026-12-06T08:00:00Z";
const event = { sequence: 1, stage: "scoring", message: "Scoring started", at };
const budget = { token_limit: 6000, tool_call_limit: 30, step_limit: 15, cost_limit_usd: 0.05,
  measured_input_tokens: null, measured_output_tokens: null, measured_cost_usd: null,
  reserved_tokens: 512, reserved_cost_usd: 0.01, tool_calls: 1, steps: 2,
  remaining_tokens: 5488, remaining_cost_usd: 0.04, remaining_tool_calls: 29,
  remaining_steps: 13, accounting_status: "unavailable" };
const approval = { approval_id: approvalId, user_id: ideaId, estimated_tokens: 1000,
  estimated_tool_calls: 2, estimated_steps: 1, estimated_cost_usd: 0.02,
  approved: false, declined: false, expires_at: "2099-01-01T00:00:00Z" };
const run = { run_id: runId, status: "awaiting_approval", events: [event],
  budget_approval: approval, usage: budget };
const trace = { run_id: runId, status: run.status, current_agent: "M10", progress: 0.4,
  entries: [{ sequence: 1, agent: "M10", kind: "model_call", status: "running", at,
    latency_ms: null, provider: "ollama", model: "qwen", input_tokens: null,
    output_tokens: null, cost_usd: null, error: null, attempt_id: null, valid_output: null }],
  budget, reconstruction: "stored_events_only" };
const metrics = { run_id: runId, model_output_validity: null, citation_validity: null,
  abstention_rate: null, scoring_performance: null, latency_ms: null, measured_cost_usd: null,
  retries: 1, fallbacks: 0, drift: "insufficient_data" };
const history = { evaluations: 1, scored_dimensions: 6, abstention_rate: 0.5,
  citation_id_validity: null, scoring_performance: null, drift_status: "insufficient_data",
  recent_abstention_rate: null, prior_abstention_rate: null };
function activity(action?: "approve" | "decline") {
  state.call.mockImplementation((path: string) => {
    if (path === "/metrics/evaluation") return Promise.resolve(history);
    if (path === `/runs/${runId}`) return Promise.resolve(run);
    if (path.startsWith(`/runs/${runId}/events`))
      return Promise.resolve({ run_id: runId, events: [event], terminal: true });
    if (path.endsWith("/trace")) return Promise.resolve(trace);
    if (path.endsWith("/metrics")) return Promise.resolve(metrics);
    if (path.endsWith(`/${action}`)) return Promise.resolve({ ...run, status: "cancelled", budget_approval: null });
    throw new Error(path);
  });
  render(<MemoryRouter initialEntries={[`/app/activity?run=${runId}`]}><ActivityPage /></MemoryRouter>);
}
beforeEach(() => { state.call.mockReset(); state.demo = false; });

describe("Step 6G controlled gateway integration", () => {
  it("deduplicates saved event and cursor responses and marks absent measurements unavailable", async () => {
    activity();
    expect(await screen.findAllByText("Scoring started", { exact: false })).toHaveLength(2);
    expect(within(screen.getAllByRole("list")[0]).getAllByRole("listitem")).toHaveLength(1);
    expect(screen.getByText("Current agent: M10")).toBeVisible();
    expect(screen.getByText("512 / 6,000 tokens")).toBeVisible();
    expect(screen.getAllByText("Unavailable").length).toBeGreaterThan(1);
    expect(screen.getByText("insufficient data")).toBeVisible();
  });
  it.each(["approve", "decline"] as const)("submits the actual approval ID for %s once", async action => {
    activity(action);
    fireEvent.click(await screen.findByRole("button", { name: action === "approve" ? "Approve" : "Decline" }));
    await waitFor(() => expect(state.call.mock.calls.filter(([path]) => path.endsWith(`/${action}`))).toHaveLength(1));
    expect(state.call.mock.calls.find(([path]) => path.endsWith(`/${action}`))?.[2].data)
      .toEqual({ approval_id: approvalId });
  });
  it("shows a genuine challenge result beside the unchanged original verdict", async () => {
    const evidence = { evidence_id: "card_1#c1", card_id: "card_1",
      quote: "A sufficiently long exact source quotation", source: "public",
      url: "https://example.com", retrieved_at: at, synthetic: false };
    const decision = { verdict: "PIVOT", reason: "Original saved reasoning",
      scores: [{ dimension: "demand_pain", evidence_ids: [evidence.evidence_id] }] };
    const evaluation = { run_id: runId, idea_id: ideaId, version: 1, title: "Saved idea",
      decision, snapshot: { evidence: { items: [evidence] } } };
    const response = { challenge_id: approvalId, run_id: runId, idea_id: ideaId, version: 1,
      status: "defend", evidence_ids: [evidence.evidence_id],
      original_decision: decision, reviewed_decision: { ...decision, verdict: "GO", reason: "Derived reasoning" } };
    vi.spyOn(globalThis.crypto, "randomUUID").mockReturnValue(approvalId);
    state.call.mockImplementation((path: string) => path.startsWith("/evaluations")
      ? Promise.resolve([evaluation]) : Promise.resolve(response));
    render(<MemoryRouter><ChallengePage /></MemoryRouter>);
    fireEvent.change(await screen.findByLabelText("Choose evaluation"), {
      target: { value: `${runId}:${ideaId}:1` } });
    fireEvent.change(screen.getByLabelText("Claim being challenged"), {
      target: { value: "This exact claim should be reconsidered" } });
    fireEvent.change(screen.getByLabelText("Your question"), {
      target: { value: "Does the exact evidence support this claim?" } });
    fireEvent.click(screen.getByRole("button", { name: "Submit challenge" }));
    expect(await screen.findByText("Critic result: defend")).toBeVisible();
    expect(screen.getByText("PIVOT · Original saved reasoning")).toBeVisible();
    expect(screen.getByText("GO · Derived reasoning")).toBeVisible();
    expect(state.call.mock.calls.at(-1)?.[2].data).toMatchObject({
      challenge_id: approvalId, idea_id: ideaId, version: 1,
      objection: { evidence_id: evidence.evidence_id, quote: evidence.quote } });
    vi.restoreAllMocks();
  });
});
