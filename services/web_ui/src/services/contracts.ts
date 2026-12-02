import { z } from "zod";

const id = z.uuid();
const timestamp = z.iso.datetime({ offset: true });
const label = z.string().trim().min(1).max(64);
const labels = (max: number) =>
  z
    .array(label)
    .max(max)
    .refine(
      (list) =>
        new Set(list.map((item) => item.toLowerCase())).size === list.length,
      "Use each label once.",
    );
export const profileInput = z
  .object({
    skills: labels(20).min(5, "Select at least 5 skills."),
    interests: labels(30),
    hours_per_week: z.number().min(0).max(168),
    weeks_available: z.number().int().min(1).max(104),
    team_size: z.number().int().min(1).max(100),
    compute: z.enum(["laptop", "free_gpu", "paid"]),
    goal: z.enum(["startup", "portfolio", "course_project"]),
  })
  .strict();
export const profileSchema = profileInput.extend({
  skills: labels(50),
  user_id: id,
  profile_version: z.number().int().positive(),
  updated_at: timestamp,
});
export const userSchema = z
  .object({ id, email: z.email(), created_at: timestamp })
  .strict();
export const sessionSchema = z
  .object({
    access_token: z.string().min(32).max(512),
    token_type: z.literal("bearer"),
    expires_in: z.number().int().positive(),
  })
  .strict();
export const healthSchema = z
  .object({ status: z.string(), service: z.literal("gateway") })
  .strict();
export const ideaSchema = z
  .object({
    id,
    user_id: id,
    title: z.string(),
    source: z.enum(["own", "generated"]),
    created_at: timestamp,
  })
  .strict();
export const versionSchema = z
  .object({
    idea_id: id,
    version: z.number().int().positive(),
    text: z.string(),
    created_at: timestamp,
  })
  .strict();
export const evidenceSchema = z
  .object({
    evidence_id: z.string().regex(/^[A-Za-z0-9_-]{1,80}#c\d+$/),
    card_id: z.string(),
    quote: z.string(),
    source: z.string(),
    url: z
      .url()
      .refine((url) => ["http:", "https:"].includes(new URL(url).protocol)),
    retrieved_at: timestamp,
    synthetic: z.boolean(),
  })
  .strict()
  .refine(
    (item) => item.evidence_id.split("#")[0] === item.card_id,
    "Citation does not match card.",
  );
export const searchResponseSchema = z
  .object({
    items: z.array(evidenceSchema).max(20),
    method: z.string(),
  })
  .strict();
const counts = z.record(z.string(), z.number().int().nonnegative());
export const nicheIds = [
  "education",
  "developer_tools",
  "automation",
  "privacy_security",
  "data_analytics",
  "productivity",
  "accessibility",
  "commerce",
  "unclassified",
] as const;
const trend = z
  .object({
    label: z.enum(["rising", "flat", "saturated", "insufficient_data"]),
    monthly: z.array(
      z
        .object({
          month: z.string().regex(/^\d{4}-\d{2}$/),
          count: z.number().int().nonnegative(),
          sources: counts,
        })
        .strict(),
    ),
    slope: z.number(),
    recent_count: z.number().nonnegative(),
    previous_count: z.number().nonnegative(),
    growth: z.number().nullable(),
    reason: z.string(),
    evidence: z.array(evidenceSchema),
  })
  .strict();
export const gapSchema = z
  .object({
    id: z.string(),
    need: z.string(),
    opportunity: z.string(),
    status: z.enum(["single_observation", "recurring_observation"]),
    evidence: z.array(evidenceSchema).min(1).max(5),
  })
  .strict();
export const nicheSchema = z
  .object({
    id: z.enum(nicheIds),
    name: z.string(),
    card_ids: z.array(z.string()),
    count: z.number().int().nonnegative(),
    trend,
    gaps: z.array(gapSchema),
  })
  .strict();
export const analysisSchema = z
  .object({
    analysis_id: z.string().regex(/^analysis_[a-f0-9]{64}$/),
    version: z.literal("m7-rules-v1.1"),
    corpus_revision: z.string().regex(/^[a-f0-9]{64}$/),
    as_of: z.iso.date(),
    months: z.number().int(),
    total_cards: z.number().int().nonnegative(),
    classified_cards: z.number().int().nonnegative(),
    excluded_synthetic: z.number().int().nonnegative(),
    excluded_future: z.number().int().nonnegative(),
    sources: counts,
    niches: z.array(nicheSchema),
    limitations: z.array(z.string()),
  })
  .strict();
export type ProfileInput = z.infer<typeof profileInput>;
export type Profile = z.infer<typeof profileSchema>;
export type Idea = z.infer<typeof ideaSchema>;
export type IdeaVersion = z.infer<typeof versionSchema>;
export type Evidence = z.infer<typeof evidenceSchema>;
export type Analysis = z.infer<typeof analysisSchema>;
export type Niche = z.infer<typeof nicheSchema>;
export type Gap = z.infer<typeof gapSchema>;
