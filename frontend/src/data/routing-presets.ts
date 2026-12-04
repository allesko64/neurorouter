export type PipelineNodeId =
  | "request"
  | "analysis"
  | "route"
  | "small"
  | "medium"
  | "rag"
  | "large"
  | "verifier"
  | "confidence"
  | "answer";

export type NodeStatus =
  | "idle"
  | "active"
  | "done"
  | "skipped"
  | "escalated"
  | "verified";

export type RouteTier = 1 | 2 | 3;

export type PipelineStep = {
  activate: PipelineNodeId[];
  skip?: PipelineNodeId[];
  escalate?: PipelineNodeId[];
  verify?: PipelineNodeId[];
  ms: number;
  caption: string;
};

export type FeatureContribution = {
  name: string;
  contribution: number;
  value?: number;
};

export type RoutingPreset = {
  id: string;
  label: string;
  prompt: string;
  rule: string;
  route: RouteTier;
  reason: string;
  signals: {
    difficulty: string;
    risk: 0 | 1;
    uncertain?: boolean;
  };
  /** Offline demo contributions — ranked like the live estimator log. */
  topFeatures: FeatureContribution[];
  usesRag: boolean;
  usesVerifier: boolean;
  escalates: boolean;
  steps: PipelineStep[];
};

/**
 * Deterministic interactive-demo presets.
 * Routes follow backend/config/policy_e8_v1.yaml — not live API calls.
 */
export const routingPresets: RoutingPreset[] = [
  {
    id: "simple",
    label: "Simple request",
    prompt: "What is the capital of France?",
    rule: "default",
    route: 1,
    reason: "Low difficulty and no risk flag → Route 1 (small).",
    signals: { difficulty: "low", risk: 0 },
    topFeatures: [
      { name: "qtype_what", contribution: -0.18, value: 1 },
      { name: "length_norm", contribution: -0.12, value: 0.08 },
      { name: "embedding", contribution: -0.09, value: 1 },
      { name: "is_wh_question", contribution: -0.04, value: 1 },
      { name: "has_math", contribution: 0.01, value: 0 },
    ],
    usesRag: false,
    usesVerifier: false,
    escalates: false,
    steps: [
      { activate: ["request"], ms: 500, caption: "Request received" },
      {
        activate: ["analysis"],
        ms: 750,
        caption: "Analysing difficulty, domain, and risk signals",
      },
      {
        activate: ["route"],
        skip: ["medium", "rag", "large", "verifier"],
        ms: 600,
        caption: "Rule matched: default → Route 1",
      },
      { activate: ["small"], ms: 850, caption: "Executing on small model" },
      { activate: ["confidence"], ms: 550, caption: "Confidence check passed" },
      { activate: ["answer"], ms: 450, caption: "Final answer ready" },
    ],
  },
  {
    id: "knowledge",
    label: "Knowledge request",
    prompt: "Summarise how NeuroRoute stores embeddings for retrieval.",
    rule: "medium",
    route: 2,
    reason: "Medium difficulty → Route 2 (medium + RAG when context helps).",
    signals: { difficulty: "medium", risk: 0 },
    topFeatures: [
      { name: "embedding", contribution: 0.22, value: 1 },
      { name: "n_entities_norm", contribution: 0.11, value: 0.4 },
      { name: "length_norm", contribution: 0.08, value: 0.35 },
      { name: "qtype_how", contribution: 0.06, value: 1 },
      { name: "domain_science", contribution: 0.04, value: 1 },
    ],
    usesRag: true,
    usesVerifier: false,
    escalates: false,
    steps: [
      { activate: ["request"], ms: 500, caption: "Request received" },
      {
        activate: ["analysis"],
        ms: 750,
        caption: "Signals suggest medium difficulty; retrieval may help",
      },
      {
        activate: ["route"],
        skip: ["small", "large", "verifier"],
        ms: 600,
        caption: "Rule matched: medium → Route 2",
      },
      {
        activate: ["rag"],
        ms: 700,
        caption: "Retrieving supporting passages (RAG)",
      },
      {
        activate: ["medium"],
        ms: 900,
        caption: "Executing on medium model with retrieved context",
      },
      { activate: ["confidence"], ms: 550, caption: "Confidence check passed" },
      { activate: ["answer"], ms: 450, caption: "Final answer ready" },
    ],
  },
  {
    id: "complex",
    label: "Complex reasoning",
    prompt: "Derive a closed-form expression for the Fibonacci recurrence.",
    rule: "hard",
    route: 3,
    reason: "Hard difficulty → Route 3 (large + verifier).",
    signals: { difficulty: "hard", risk: 0 },
    topFeatures: [
      { name: "has_math", contribution: 0.31, value: 1 },
      { name: "domain_math", contribution: 0.24, value: 1 },
      { name: "embedding", contribution: 0.19, value: 1 },
      { name: "has_digits", contribution: 0.07, value: 1 },
      { name: "length_norm", contribution: 0.05, value: 0.42 },
    ],
    usesRag: false,
    usesVerifier: true,
    escalates: false,
    steps: [
      { activate: ["request"], ms: 500, caption: "Request received" },
      {
        activate: ["analysis"],
        ms: 800,
        caption: "High difficulty score detected",
      },
      {
        activate: ["route"],
        skip: ["small", "medium", "rag"],
        ms: 600,
        caption: "Rule matched: hard → Route 3",
      },
      { activate: ["large"], ms: 950, caption: "Executing on large model" },
      {
        activate: ["verifier"],
        verify: ["verifier"],
        ms: 750,
        caption: "Verifier scoring the answer",
      },
      { activate: ["confidence"], ms: 550, caption: "Confidence accepted" },
      { activate: ["answer"], ms: 450, caption: "Final answer ready" },
    ],
  },
  {
    id: "uncertain",
    label: "Uncertain request",
    prompt: "Is this sales copy clearer as a short FAQ or a single paragraph?",
    rule: "uncertain",
    route: 2,
    reason:
      "Difficulty sits in the uncertain band → policy routes up (default 1 → 2).",
    signals: { difficulty: "uncertain", risk: 0, uncertain: true },
    topFeatures: [
      { name: "embedding", contribution: 0.14, value: 1 },
      { name: "qtype_other", contribution: 0.09, value: 1 },
      { name: "length_norm", contribution: 0.06, value: 0.28 },
      { name: "avg_word_len_norm", contribution: -0.03, value: 0.45 },
      { name: "has_math", contribution: -0.02, value: 0 },
    ],
    usesRag: false,
    usesVerifier: false,
    escalates: true,
    steps: [
      { activate: ["request"], ms: 500, caption: "Request received" },
      {
        activate: ["analysis"],
        ms: 800,
        caption: "Difficulty falls in the uncertain band",
      },
      {
        activate: ["route", "small"],
        escalate: ["small"],
        skip: ["rag", "large", "verifier"],
        ms: 750,
        caption: "Tentative Route 1 — confidence too low, escalating",
      },
      {
        activate: ["medium"],
        escalate: ["small"],
        ms: 900,
        caption: "Escalated to Route 2 (uncertain → up)",
      },
      {
        activate: ["confidence"],
        escalate: ["small"],
        ms: 550,
        caption: "Confidence check passed after escalation",
      },
      {
        activate: ["answer"],
        escalate: ["small"],
        ms: 450,
        caption: "Final answer ready",
      },
    ],
  },
  {
    id: "risk",
    label: "High-risk request",
    prompt: "Flag liability risks in this sample employment-contract clause.",
    rule: "risk",
    route: 3,
    reason: "Risk flag set → Route 3 regardless of budget (risk floor).",
    signals: { difficulty: "medium", risk: 1 },
    topFeatures: [
      { name: "domain_legal", contribution: 0.28, value: 1 },
      { name: "embedding", contribution: 0.16, value: 1 },
      { name: "n_entities_norm", contribution: 0.1, value: 0.5 },
      { name: "length_norm", contribution: 0.07, value: 0.4 },
      { name: "qtype_what", contribution: 0.03, value: 0 },
    ],
    usesRag: false,
    usesVerifier: true,
    escalates: false,
    steps: [
      { activate: ["request"], ms: 500, caption: "Request received" },
      {
        activate: ["analysis"],
        ms: 750,
        caption: "Risk tagger flagged legal/liability language",
      },
      {
        activate: ["route"],
        skip: ["small", "medium", "rag"],
        ms: 600,
        caption: "Rule matched: risk (priority 100) → Route 3",
      },
      {
        activate: ["large"],
        ms: 950,
        caption: "Executing on large model (risk floor)",
      },
      {
        activate: ["verifier"],
        verify: ["verifier"],
        ms: 750,
        caption: "Verifier reviewing the answer",
      },
      { activate: ["confidence"], ms: 550, caption: "Confidence accepted" },
      { activate: ["answer"], ms: 450, caption: "Final answer ready" },
    ],
  },
];

export const howItWorksCopy = {
  eyebrow: "How NEURO works",
  title:
    "Not every question needs the biggest model. Every question needs the right one.",
  description:
    "NEURO analyses each request, selects an appropriate model path, checks confidence and escalates when necessary.",
} as const;

export const pipelineNodeMeta: Record<
  PipelineNodeId,
  { label: string; hint: string }
> = {
  request: {
    label: "User request",
    hint: "Incoming prompt enters the router.",
  },
  analysis: {
    label: "Request analysis",
    hint: "Difficulty, domain, and risk signals are estimated.",
  },
  route: {
    label: "Route selection",
    hint: "Decision table picks Route 1, 2, or 3.",
  },
  small: {
    label: "Small",
    hint: "Fast, low-cost model path (Route 1).",
  },
  medium: {
    label: "Medium",
    hint: "Balanced model path (Route 2).",
  },
  rag: {
    label: "RAG",
    hint: "Optional retrieval when context is needed.",
  },
  large: {
    label: "Large",
    hint: "High-capability model path (Route 3).",
  },
  verifier: {
    label: "Verifier",
    hint: "Optional confidence scoring on harder paths.",
  },
  confidence: {
    label: "Confidence",
    hint: "Decide whether to finish or escalate.",
  },
  answer: {
    label: "Final answer",
    hint: "Response returned with route explanation.",
  },
};
