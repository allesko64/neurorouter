export const STRATEGIES = [
  "Always-small",
  "Always-medium",
  "Always-large",
  "NeuroRoute",
] as const;

export type Strategy = (typeof STRATEGIES)[number];

export const accuracyByStrategy = [
  {
    strategy: "Always-small",
    hard: 53.6,
    soft: 80.4,
  },
  {
    strategy: "Always-medium",
    hard: 57.2,
    soft: 78.2,
  },
  {
    strategy: "Always-large",
    hard: 56.5,
    soft: 85.0,
  },
  {
    strategy: "NeuroRoute",
    hard: 59.4,
    soft: 85.0,
  },
] as const;

export const costVsLarge = [
  {
    strategy: "Always-small",
    hard: 15,
    soft: 8,
  },
  {
    strategy: "Always-medium",
    hard: 30,
    soft: 17,
  },
  {
    strategy: "Always-large",
    hard: 100,
    soft: 100,
  },
  {
    strategy: "NeuroRoute",
    hard: 81,
    soft: 63,
  },
] as const;

export const costPerQuery = {
  hard: [0.000086, 0.000175, 0.00058, 0.000472],
  soft: [0.000022, 0.000046, 0.000275, 0.000173],
} as const;

export const logicMathAccuracy = [
  {
    strategy: "Always-small",
    hard: 72.2,
    soft: 16.7,
  },
  {
    strategy: "Always-medium",
    hard: 83.3,
    soft: 20.0,
  },
  {
    strategy: "Always-large",
    hard: 69.4,
    soft: 23.3,
  },
  {
    strategy: "NeuroRoute",
    hard: 88.9,
    soft: 26.7,
  },
] as const;

export const evaluationStats = {
  liveCheck: "55.0%",
  liveCheckNote: "within 1 point of replay",
  routerOverheadP50: "19 ms",
  routerOverheadP99: "42 ms",
} as const;

export const evaluationFootnote =
  "Same models for every strategy. NeuroRoute only chooses the route. Locked test of public-benchmark samples (BBH, AIME, HumanEval, SimpleQA) plus local multi-turn. Public sets may overlap with pretraining data.";

/** Series fills: muted for baselines; NeuroRoute bars are recolored via overlay. */
export const chartSeriesColors = {
  hard: "#94a3b8",
  soft: "#64748b",
  neuroHard: "#2563eb",
  neuroSoft: "#38bdf8",
} as const;
