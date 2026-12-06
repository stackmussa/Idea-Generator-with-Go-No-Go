import { z } from "zod";
import { evidenceSchema } from "./contracts";

export const dimensions = [
  "demand_pain",
  "competition",
  "differentiation",
  "feasibility",
  "risk",
  "learning",
] as const;
const finite = z.number().finite();
const dimension = z.enum(dimensions);
const verdict = z.enum(["GO", "PIVOT", "NO-GO", "INSUFFICIENT_EVIDENCE"]);
const fact = z
  .object({
    kind: z.enum(["risk_blocker", "duplicate_product"]),
    value: z.string(),
    evidence_id: z.string(),
    quote: z.string(),
  })
  .strict();
const score = z
  .object({
    dimension,
    score: finite.min(0).max(5).nullable(),
    confidence: finite.min(0).max(1),
    evidence_ids: z.array(z.string()),
    features: z.record(z.string(), finite),
    reason: z.string(),
    rubric_version: z.string(),
    model: z.string(),
    mock: z.boolean(),
    abstained: z.boolean(),
    gate_facts: z.array(fact).default([]),
  })
  .strict();
const objection = z
  .object({
    dimension,
    claim: z.string(),
    evidence_id: z.string(),
    quote: z.string(),
  })
  .strict();
const optionalMeasurement = finite.nonnegative().nullable();
export const budgetSchema = z.object({
  token_limit: z.number().int().nonnegative(), tool_call_limit: z.number().int().nonnegative(),
  step_limit: z.number().int().nonnegative(), cost_limit_usd: finite.nonnegative(),
  measured_input_tokens: optionalMeasurement, measured_output_tokens: optionalMeasurement,
  measured_cost_usd: optionalMeasurement, reserved_tokens: z.number().int().nonnegative(),
  reserved_cost_usd: finite.nonnegative(), tool_calls: z.number().int().nonnegative(),
  steps: z.number().int().nonnegative(), remaining_tool_calls: z.number().int().nonnegative().nullable(),
  remaining_steps: z.number().int().nonnegative().nullable(), remaining_tokens: z.number().int().nonnegative().nullable(),
  remaining_cost_usd: optionalMeasurement,
  accounting_status: z.enum(["measured", "partial", "unavailable"]),
});
export const traceEntrySchema = z.object({
  sequence: z.number().int().positive(), agent: z.string(),
  kind: z.enum(["start", "complete", "failure", "tool_call", "model_call", "retry", "fallback"]),
  status: z.enum(["running", "completed", "failed"]), at: z.string(),
  latency_ms: optionalMeasurement, model: z.string().nullable(), provider: z.string().nullable(),
  input_tokens: optionalMeasurement, output_tokens: optionalMeasurement, cost_usd: optionalMeasurement,
  error: z.string().nullable(), attempt_id: z.uuid().nullable(), valid_output: z.boolean().nullable(),
});
export const traceSchema = z.object({
  run_id: z.uuid(), status: z.string(), current_agent: z.string().nullable(),
  progress: finite.min(0).max(1), entries: z.array(traceEntrySchema),
  budget: budgetSchema, reconstruction: z.literal("stored_events_only"),
});
export const runMetricsSchema = z.object({
  run_id: z.uuid(), model_output_validity: optionalMeasurement, citation_validity: optionalMeasurement,
  abstention_rate: optionalMeasurement, scoring_performance: optionalMeasurement,
  latency_ms: optionalMeasurement, measured_cost_usd: optionalMeasurement,
  retries: z.number().int().nonnegative(), fallbacks: z.number().int().nonnegative(),
  drift: z.literal("insufficient_data"),
});
export const evaluationMetricsSchema = z.object({
  evaluations: z.number().int().nonnegative(), scored_dimensions: z.number().int().nonnegative(),
  abstention_rate: optionalMeasurement, citation_id_validity: optionalMeasurement,
  scoring_performance: z.null(), drift_status: z.enum(["insufficient_data", "stable", "changed"]),
  recent_abstention_rate: optionalMeasurement, prior_abstention_rate: optionalMeasurement,
});
export const runEventsSchema = z.object({
  run_id: z.uuid(), events: z.array(z.object({ sequence: z.number().int().positive(),
    stage: z.string(), message: z.string(), at: z.string() })), terminal: z.boolean(),
});
export const decisionSchema = z
  .object({
    verdict,
    score: finite.nullable(),
    confidence: finite.min(0).max(1),
    stability: z.enum(["STABLE", "BORDERLINE", "NOT_ASSESSED"]),
    gates: z.array(
      z
        .object({
          name: z.enum(["evidence", "feasibility", "risk", "duplicate"]),
          status: z.enum(["pass", "fail", "unknown", "not_assessed"]),
          reason: z.string(),
        })
        .strict(),
    ),
    scores: z
      .array(score)
      .length(6)
      .refine(
        (values) => new Set(values.map((value) => value.dimension)).size === 6,
      ),
    original_scores: z.array(score).length(6),
    adjustments: z.array(objection),
    weights: z.record(z.string(), finite),
    thresholds: z.record(z.string(), finite),
    weakest_dimension: dimension.nullable(),
    reason: z.string(),
    sensitivity: z.array(
      z
        .object({ change: z.string(), verdict, score: finite.nullable() })
        .strict(),
    ),
    what_would_make_go: z.array(
      z
        .object({
          dimension,
          from_score: finite,
          to_score: finite,
          projected_score: finite,
          change: z.string(),
          hypothetical: z.literal(true),
        })
        .strict(),
    ),
    versions: z.record(z.string(), z.string()),
  })
  .strict();
export const challengeResultSchema = z.object({
  challenge_id: z.uuid(), run_id: z.uuid(), idea_id: z.uuid(), version: z.number().int().positive(),
  status: z.enum(["defend", "reject", "insufficient_support"]), evidence_ids: z.array(z.string()),
  original_decision: decisionSchema, reviewed_decision: decisionSchema.nullable(),
});
export const evaluationSchema = z
  .object({
    idea_id: z.uuid(),
    version: z.number().int().positive(),
    run_id: z.uuid(),
    title: z.string(),
    text: z.string(),
    decision: decisionSchema,
    snapshot: z
      .object({
        evidence: z.object({ items: z.array(evidenceSchema) }).passthrough(),
      })
      .passthrough(),
  })
  .strict();
export const runSchema = z
  .object({
    contract_version: z.literal("step5.v1"),
    run_id: z.uuid(),
    user_id: z.uuid(),
    kind: z.enum(["discover", "validate", "whatif"]),
    status: z.enum([
      "queued",
      "retrieving",
      "ideating",
      "debating",
      "scoring",
      "persisting",
      "awaiting_clarification",
      "awaiting_approval",
      "completed",
      "failed",
      "cancelled",
    ]),
    request: z.object({}).passthrough(),
    events: z.array(
      z
        .object({
          sequence: z.number().int().positive(),
          stage: z.string(),
          message: z.string(),
          at: z.iso.datetime({ offset: true }),
        })
        .strict(),
    ),
    results: z.array(evaluationSchema),
    discarded: z.array(z.string()),
    question: z.string().nullable(),
    error: z.string().nullable(),
    created_at: z.string(),
    updated_at: z.string(),
    revision: z.number().int().nonnegative().optional(),
    budget_approval: z.object({ approval_id: z.uuid(), user_id: z.uuid(),
      estimated_tokens: z.number().int().nonnegative(), estimated_tool_calls: z.number().int().nonnegative(),
      estimated_steps: z.number().int().nonnegative(), estimated_cost_usd: finite.nonnegative(),
      approved: z.boolean(), declined: z.boolean(), expires_at: z.string() }).nullable().optional(),
    challenges: z.array(z.object({ challenge_id: z.uuid(), idea_id: z.uuid(), version: z.number().int().positive(),
      question: z.string(), objection, status: z.enum(["defend", "reject", "insufficient_support"]),
      evidence_ids: z.array(z.string()), reviewed_decision: decisionSchema.nullable(), at: z.string() })).optional(),
    trace: z.array(traceEntrySchema).optional(), usage: budgetSchema.optional(),
  })
  .strict()
  .refine((run) =>
    run.events.every((event, index) => event.sequence === index + 1),
  );
export const acceptedSchema = z
  .object({ run_id: z.uuid(), status: z.literal("queued") })
  .strict();
// M3 verifies the exact artifact against the server's manifest before issuing
// this response. The browser validates the version and provider/revision shape.
const modelReadiness = z.object({
  contract: z.literal("scorer-model.v1"),
  status: z.literal("ready"),
  loaded: z.literal(true),
  fine_tuned: z.literal(false),
  model: z.string().regex(/^Qwen\/[A-Za-z0-9._-]+$/),
  parameter_count: z.number().int().positive(),
  context: z.number().int().positive(),
  max_new_tokens: z.number().int().positive(),
});
export const readySchema = z
  .object({
    status: z.literal("ready"),
    mode: z.literal("step5"),
    model: z.union([
      modelReadiness.extend({
        provider: z.literal("bf16"),
        dtype: z.literal("bfloat16"),
        quantization: z.literal("none"),
        revision: z.string().regex(/^[a-f0-9]{40}$/),
      }),
      modelReadiness
        .extend({
          provider: z.literal("ollama"),
          tag: z.string().regex(/^[a-z0-9._/-]+:[a-z0-9._-]+$/),
          dtype: z.literal("int8"),
          quantization: z.literal("Q8_0"),
          digest: z.string().regex(/^[a-f0-9]{64}$/),
          revision: z.string(),
          size_bytes: z.number().int().positive(),
          architecture: z.literal("qwen2"),
        })
        .refine(
          (artifact) => artifact.revision === `ollama:${artifact.digest}`,
        ),
    ]),
  })
  .strict();
export const compareSchema = z
  .object({
    first: evaluationSchema,
    second: evaluationSchema,
    compatible_configuration: z.boolean(),
  })
  .strict();
export type Evaluation = z.infer<typeof evaluationSchema>;
export type ProductRun = z.infer<typeof runSchema>;
export type TraceReport = z.infer<typeof traceSchema>;
