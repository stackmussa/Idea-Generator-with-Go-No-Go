// ui-preview.v1: exclusively synthetic presentation fixtures. Never sent to live APIs.
import type { Niche } from "../services/contracts";
export const fixtureVersion = "ui-preview.v1";
export const demoProfile = {
  skills: ["Python", "React", "User research", "Git", "Problem solving"],
  interests: ["education", "productivity"],
  hours_per_week: 10,
  weeks_available: 12,
  team_size: 2,
  compute: "laptop" as const,
  goal: "course_project" as const,
  user_id: "DEMO_STUDENT",
  profile_version: 1,
  updated_at: "2026-01-01T12:00:00Z",
};
export const demoIdeas = [
  {
    id: "demo-study",
    title: "DEMO IDEA · A calmer way to plan study time",
    summary:
      "An illustrative, offline-first study planner for small student teams.",
    category: "Education",
    verdict: "PIVOT",
    score: 67.5,
  },
  {
    id: "demo-lab",
    title: "DEMO IDEA · Shared lab booking",
    summary: "A synthetic equipment scheduling concept for a campus lab.",
    category: "Productivity",
    verdict: "INSUFFICIENT EVIDENCE",
    score: null,
  },
];
export const demoDimensions = [
  {
    id: "demand_pain",
    label: "Demand & pain",
    value: 3.5,
    next: 3.5,
    weight: 20,
    reason: "Illustrative recurring problem, not real research.",
  },
  {
    id: "competition",
    label: "Competition",
    value: 2.5,
    next: 2.5,
    weight: 15,
    reason: "Synthetic competitor-density example.",
  },
  {
    id: "differentiation",
    label: "Differentiation",
    value: 3,
    next: 3.5,
    weight: 15,
    reason: "An illustrative offline feature, not verified differentiation.",
  },
  {
    id: "feasibility",
    label: "Feasibility",
    value: 3.5,
    next: 4,
    weight: 30,
    reason: "Example scope leaves limited room for integration.",
  },
  {
    id: "risk",
    label: "Risk",
    value: 4,
    next: 4,
    weight: 10,
    reason: "Synthetic risk assessment.",
  },
  {
    id: "learning",
    label: "Learning & portfolio",
    value: 4,
    next: 4,
    weight: 10,
    reason: "Example portfolio relevance only.",
  },
];
export const demoEvidence = [
  {
    id: "DEMO_REFERENCE_01",
    title: "Illustrative student planning problem",
    source: "Synthetic reference",
    quote: "This fictional student needs a study plan that works offline.",
    topic: "Education",
  },
  {
    id: "DEMO_REFERENCE_02",
    title: "Illustrative team coordination need",
    source: "Synthetic reference",
    quote: "This fictional team has trouble arranging shared lab time.",
    topic: "Productivity",
  },
  {
    id: "DEMO_REFERENCE_03",
    title: "Illustrative scope constraint",
    source: "Synthetic reference",
    quote: "This fictional project must fit a small weekly schedule.",
    topic: "Feasibility",
  },
];
export const demoActivity = [
  {
    name: "Profile context",
    detail: "Synthetic student constraints loaded",
    state: "Complete",
    duration: "0.2 s",
  },
  {
    name: "Evidence retrieval",
    detail: "3 synthetic references, no public-source calls",
    state: "Complete",
    duration: "1.4 s",
  },
  {
    name: "Ideator & skeptic",
    detail: "Illustrative agent exchange",
    state: "Preview stage",
    duration: "—",
  },
  {
    name: "Scoring & verdict",
    detail: "Unconnected fixture, not an executed evaluation",
    state: "Not run",
    duration: "—",
  },
];

export const demoNiches: Niche[] = [
  {
    id: "education",
    name: "DEMO · Education & learning",
    count: 12,
    card_ids: [],
    gaps: [],
    trend: {
      label: "rising",
      monthly: [2, 3, 2, 4, 3, 5, 4, 6, 7, 7, 9, 12].map((n, i) => ({
        month: `2026-${String(i + 1).padStart(2, "0")}`,
        count: n,
        sources: {},
      })),
      slope: 0.8,
      recent_count: 28,
      previous_count: 17,
      growth: 0.65,
      reason: "Synthetic chart for interface review. Not a market trend.",
      evidence: [],
    },
  },
  {
    id: "productivity",
    name: "DEMO · Team productivity",
    count: 8,
    card_ids: [],
    gaps: [],
    trend: {
      label: "flat",
      monthly: [4, 5, 4, 5, 5, 4, 5, 5, 4, 5, 5, 5].map((n, i) => ({
        month: `2026-${String(i + 1).padStart(2, "0")}`,
        count: n,
        sources: {},
      })),
      slope: 0,
      recent_count: 15,
      previous_count: 14,
      growth: 0.07,
      reason: "Synthetic chart only.",
      evidence: [],
    },
  },
];
