import { routingPresets, type RoutingPreset } from "@/data/routing-presets";

export type DemoPresetId = RoutingPreset["id"];

/** Canned answers so /demo works without a live backend. */
export const demoAnswers: Record<
  DemoPresetId,
  { answer: string; confidence: number; cost: number; latencyMs: number }
> = {
  simple: {
    answer: "Paris.",
    confidence: 0.94,
    cost: 0.00012,
    latencyMs: 180,
  },
  knowledge: {
    answer:
      "NeuroRoute stores chunk embeddings in Neon Postgres with pgvector, retrieves top-k passages for medium routes, and attaches them to the medium-model prompt.",
    confidence: 0.86,
    cost: 0.0018,
    latencyMs: 640,
  },
  complex: {
    answer:
      "The closed form is F(n) = (φⁿ − (−φ)⁻ⁿ) / √5, where φ = (1 + √5) / 2. Verifier scored the derivation as consistent.",
    confidence: 0.81,
    cost: 0.012,
    latencyMs: 2100,
  },
  uncertain: {
    answer:
      "For sales copy, a short FAQ usually scans faster; use a single paragraph when the story needs one continuous voice. (Escalated from Route 1 → 2.)",
    confidence: 0.78,
    cost: 0.0024,
    latencyMs: 980,
  },
  risk: {
    answer:
      "This clause may shift liability onto the employee for ordinary negligence. Prefer mutual indemnification language and involve counsel before relying on it. Not legal advice.",
    confidence: 0.88,
    cost: 0.015,
    latencyMs: 2400,
  },
};

export const demoPresets = routingPresets;

/** Match a canned preset only when the text clearly fits — no silent Paris default. */
export function matchDemoPreset(text: string): RoutingPreset | null {
  const normalized = text.trim().toLowerCase();
  const exact = demoPresets.find(
    (p) => p.prompt.trim().toLowerCase() === normalized
  );
  if (exact) return exact;

  if (/capital of france|paris/i.test(text)) return demoPresets[0];
  if (/embedding|retrieval|rag|pgvector/i.test(text)) return demoPresets[1];
  if (/fibonacci|closed-form|recurrence/i.test(text)) return demoPresets[2];
  if (/faq|paragraph|sales copy/i.test(text)) return demoPresets[3];
  if (/liability|employment|contract|medical|dosage|legal/i.test(text))
    return demoPresets[4];

  return null;
}

export function applyBudgetToPreset(
  preset: RoutingPreset,
  budget: number
): RoutingPreset {
  // Risk floor never under-routes.
  if (preset.signals.risk === 1) return preset;

  // Very low budget: force route 1 simulation unless already escalates/risk.
  if (budget < 0.35 && preset.route > 1 && !preset.escalates) {
    const simple = demoPresets.find((p) => p.id === "simple") ?? preset;
    return {
      ...simple,
      id: preset.id,
      label: preset.label,
      prompt: preset.prompt,
      reason: `${preset.reason} Budget ${budget.toFixed(2)} nudged execution toward Route 1 for this demo.`,
    };
  }

  return preset;
}

export const apiBaseUrl =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://127.0.0.1:8000";
