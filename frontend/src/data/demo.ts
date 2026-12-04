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
    answer: `## How NeuroRoute stores embeddings

1. Chunk text and embed with **fastembed** MiniLM  
2. Persist vectors in **Neon Postgres + pgvector**  
3. On Route 2, retrieve top-k passages and attach them to the medium-model prompt

\`\`\`text
prompt = user_query + retrieved_passages
\`\`\``,
    confidence: 0.86,
    cost: 0.0018,
    latencyMs: 640,
  },
  complex: {
    answer: `### Closed form

\`F(n) = (φⁿ − (−φ)⁻ⁿ) / √5\`, where \`φ = (1 + √5) / 2\`.

- Verifier scored the derivation as **consistent**  
- Prefer this form when you need an exact term without recursion`,
    confidence: 0.81,
    cost: 0.012,
    latencyMs: 2100,
  },
  uncertain: {
    answer: `**Recommendation:** prefer a short FAQ for scanability.

| Format | Best when |
| --- | --- |
| Short FAQ | Readers skim for answers |
| Single paragraph | One continuous brand voice |

*(Escalated from Route 1 → 2.)*`,
    confidence: 0.78,
    cost: 0.0024,
    latencyMs: 980,
  },
  risk: {
    answer: `> **Not legal advice** — review with counsel before relying on this.

This clause may shift liability onto the employee for ordinary negligence.

**Prefer:**
- Mutual indemnification language  
- Clear caps on ordinary vs. willful misconduct  
- Explicit carve-outs for employer-directed acts`,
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
