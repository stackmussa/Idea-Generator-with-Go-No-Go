export const capabilityVersion = "ui-capabilities.v1";
export type Integration =
  "connected" | "not_integrated" | "demo" | "unavailable";
export const statusText: Record<Integration, string> = {
  connected: "Connected",
  not_integrated: "Not integrated yet",
  demo: "Demo / Mock mode",
  unavailable: "Unavailable / Error",
};
export const navigation = [
  {
    section: "Workspace",
    items: [
      { path: "/app", label: "Overview", icon: "grid" },
      { path: "/app/discover", label: "Discover ideas", icon: "spark" },
      { path: "/app/validate", label: "Validate an idea", icon: "shield" },
    ],
  },
  {
    section: "Research",
    items: [
      { path: "/app/niches", label: "Niches & trends", icon: "chart" },
      { path: "/app/evidence", label: "Evidence library", icon: "layers" },
    ],
  },
  {
    section: "Your work",
    items: [
      { path: "/app/history", label: "Ideas & history", icon: "clock" },
      { path: "/app/compare", label: "Compare ideas", icon: "compare" },
      { path: "/app/activity", label: "Agent activity", icon: "activity" },
    ],
  },
];
export const future = {
  discover: {
    owner: "Nisar",
    step: 5,
    dependency: "M8 generation and debate agents with M3 orchestration",
  },
  validate: {
    owner: "Nisar & Mussa",
    step: 5,
    dependency: "M9 scoring agents and the deterministic M11 verdict engine",
  },
  verdict: {
    owner: "Mussa",
    step: 5,
    dependency: "M11 gates, weighted scoring and sensitivity",
  },
  whatif: {
    owner: "Mussa",
    step: 5,
    dependency: "M11 selective recalculation and versioned verdicts",
  },
  challenge: {
    owner: "Nisar",
    step: 6,
    dependency: "M12 claim critic and challenge responses",
  },
  activity: {
    owner: "Nisar",
    step: 6,
    dependency: "M13 live events, costs and traces; M12 approvals",
  },
  evidence: {
    owner: "Nisar & Mussa",
    step: 4,
    dependency:
      "An agreed public gateway route for M6 search (explicitly deferred)",
  },
};
