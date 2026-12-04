import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { LiveWorkflow, RunPage } from "../features/LiveWorkflow";
import {
  decisionSchema,
  readySchema,
  runSchema,
} from "../services/product-contracts";

const state = vi.hoisted(() => ({
  call: vi.fn(),
  profile: {
    goal: "portfolio",
    team_size: 2,
    hours_per_week: 10,
    weeks_available: 12,
    skills: ["Python"],
  },
}));
vi.mock("../app/Workspace", () => ({ useWorkspace: () => state }));
const id = "c26ef82c-c00a-442e-9c3b-69a342741de0";
describe("Step 5 live integration boundaries", () => {
  it("disables submission while the required model is offline", async () => {
    state.call.mockReset().mockRejectedValue(new Error("offline"));
    render(
      <MemoryRouter>
        <LiveWorkflow />
      </MemoryRouter>,
    );
    expect(await screen.findByText(/Model unavailable/)).toBeVisible();
    expect(
      screen.getByRole("button", { name: "Request verdict" }),
    ).toBeDisabled();
    expect(screen.queryByText(/GO ·/)).not.toBeInTheDocument();
  });
  it("sends only the idea and opens the accepted run", async () => {
    state.call
      .mockReset()
      .mockResolvedValueOnce({
        status: "ready",
        mode: "step5",
        model: {
          contract: "scorer-model.v1",
          status: "ready",
          loaded: true,
          fine_tuned: false,
          provider: "ollama",
          tag: "qwen2.5:3b-instruct-q8_0",
          dtype: "int8",
          quantization: "Q8_0",
          model: "Qwen/Qwen2.5-3B-Instruct",
          digest:
            "cd6aa8b25d7af6e11b3d06e0b5f318ab1cd6c9da19813f4bf21a33e1e278ce9a",
          revision:
            "ollama:cd6aa8b25d7af6e11b3d06e0b5f318ab1cd6c9da19813f4bf21a33e1e278ce9a",
          parameter_count: 3085938688,
          size_bytes: 3285485678,
          architecture: "qwen2",
          context: 2048,
          max_new_tokens: 256,
        },
      })
      .mockResolvedValueOnce({ run_id: id, status: "queued" });
    render(
      <MemoryRouter initialEntries={["/validate"]}>
        <Routes>
          <Route path="/validate" element={<LiveWorkflow />} />
          <Route path="/app/runs/:id" element={<p>Accepted run view</p>} />
        </Routes>
      </MemoryRouter>,
    );
    await screen.findByText(/Qwen2.5-3B-Instruct Q8_0 is ready/);
    fireEvent.change(screen.getByLabelText("Idea title"), {
      target: { value: "Offline planner" },
    });
    fireEvent.change(
      screen.getByLabelText("Problem, first users and proposed scope"),
      {
        target: {
          value:
            "Schedules for students to export and use without internet access",
        },
      },
    );
    fireEvent.click(screen.getByRole("button", { name: "Request verdict" }));
    expect(await screen.findByText("Accepted run view")).toBeVisible();
    const options = state.call.mock.calls[1][2];
    expect(options.data).toEqual({
      idea: {
        title: "Offline planner",
        text: "Schedules for students to export and use without internet access",
        source: "own",
      },
    });
    expect(options.idempotencyKey).toMatch(/^[a-f0-9-]{36}$/);
    const { value } = state.call.mock.results[0];
    const ready = await value;
    expect(readySchema.safeParse(ready).success).toBe(true);
    expect(
      readySchema.safeParse({
        ...ready,
        model: { ...ready.model, provider: "mock" },
      }).success,
    ).toBe(false);
    expect(
      readySchema.safeParse({
        ...ready,
        model: { ...ready.model, revision: "ollama:" + "0".repeat(64) },
      }).success,
    ).toBe(false);
  });
  it("shows saved clarification events without inventing agent progress", async () => {
    state.call.mockReset().mockResolvedValue({
      run_id: id,
      status: "awaiting_clarification",
      kind: "validate",
      events: [
        {
          sequence: 1,
          stage: "awaiting_clarification",
          message: "More scope detail is needed",
          at: "2026-12-02T00:00:00Z",
        },
      ],
      results: [],
      discarded: [],
      question: "Who is the first user?",
      error: null,
    });
    render(
      <MemoryRouter initialEntries={[`/app/runs/${id}`]}>
        <Routes>
          <Route path="/app/runs/:id" element={<RunPage />} />
        </Routes>
      </MemoryRouter>,
    );
    expect(
      await screen.findByText("More scope detail is needed", { exact: false }),
    ).toBeVisible();
    expect(screen.getByLabelText("Who is the first user?")).toBeVisible();
    expect(screen.queryByText(/scoring/)).not.toBeInTheDocument();
  });
  it("rejects non-finite verdicts and fabricated event order", () => {
    expect(
      decisionSchema.safeParse({ verdict: "GO", score: Infinity }).success,
    ).toBe(false);
    expect(
      runSchema.safeParse({
        contract_version: "step5.v1",
        events: [{ sequence: 8 }],
      }).success,
    ).toBe(false);
  });
});
