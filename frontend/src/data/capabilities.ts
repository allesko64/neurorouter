export const capabilitiesCopy = {
  eyebrow: "Capabilities",
  title: "Built to make every model call count.",
  description:
    "Cost-aware routing, quality-aware escalation, risk-aware execution, and explainable decisions — in one request path.",
} as const;

export type Capability = {
  id: string;
  title: string;
  body: string;
  points: string[];
};

export const capabilities: Capability[] = [
  {
    id: "cost",
    title: "Cost-aware routing",
    body: "Easy asks stay on the small tier. Harder work only pays for the models it needs.",
    points: [
      "Route 1 / 2 / 3 from a priority decision table",
      "Budget slider can nudge compute without under-routing risk",
      "Token cost logged on every hop",
    ],
  },
  {
    id: "quality",
    title: "Quality-aware escalation",
    body: "When confidence is low, NEURO moves up a level instead of guessing.",
    points: [
      "Self-consistency checks on uncertain paths",
      "Fail-safe: unsure always routes up, never down",
      "Live escalation visible in the route graph",
    ],
  },
  {
    id: "risk",
    title: "Risk-aware execution",
    body: "Medical, legal, and finance language hits a risk floor that never under-routes.",
    points: [
      "Risk rule sits at the top of the policy table",
      "Verifier path on high-risk and hard routes",
      "Benchmarked risk-route rate vs budget",
    ],
  },
  {
    id: "explain",
    title: "Explainable decisions",
    body: "Every response carries the matched rule, signals, confidence, and router overhead.",
    points: [
      "Why-this-route panel with feature contribution bars",
      "x-neuroroute-* style metadata for operators",
      "Replayable benchmark curves without extra API spend",
    ],
  },
  {
    id: "learn",
    title: "Learns when unsure",
    body: "An optional bandit only adjusts uncertain table matches — risk floor stays above it.",
    points: [
      "YAML rules stay primary; bandit only on rule uncertain",
      "Reward ≈ quality − cost; feedback updates the policy",
      "Risk-flagged asks always stay on Route 3",
    ],
  },
];
