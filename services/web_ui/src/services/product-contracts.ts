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
