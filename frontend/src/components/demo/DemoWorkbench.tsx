"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { FeatureContributionChart } from "@/components/demo/FeatureContributionChart";
import { LiveDagExecutor } from "@/components/demo/LiveDagExecutor";
import { MarkdownAnswer } from "@/components/demo/MarkdownAnswer";
import { emptyGraphStatuses, GRAPH_NODES } from "@/components/demo/RouteGraph";
import { AnimatedAIChat } from "@/components/ui/animated-ai-chat";
import {
  apiBaseUrl,
  applyBudgetToPreset,
  demoAnswers,
  demoPresets,
  matchDemoPreset,
  type DemoPresetId,
} from "@/data/demo";
import {
  type FeatureContribution,
  type NodeStatus,
  type PipelineNodeId,
  type RoutingPreset,
} from "@/data/routing-presets";
import { useReducedMotion } from "@/hooks/useReducedMotion";
import { validateQuery } from "@/lib/input-validation";
import Link from "next/link";

type RunMode = "idle" | "running" | "done" | "error";
type ApiMode = "checking" | "live" | "offline";

type ResultState = {
  answer: string;
  route: number;
  cost: number;
  latencyMs: number;
  confidence: number;
  rule: string;
  reason: string;
  escalations: number;
  overheadMs: number;
  source: "live" | "offline";
  topFeatures: FeatureContribution[];
};

function applyStep(
  prev: Record<PipelineNodeId, NodeStatus>,
  step: RoutingPreset["steps"][number]
): Record<PipelineNodeId, NodeStatus> {
  const next = { ...prev };
  for (const id of GRAPH_NODES) {
    if (next[id] === "active") next[id] = "done";
  }
  for (const id of step.skip ?? []) next[id] = "skipped";
  for (const id of step.activate) next[id] = "active";
  for (const id of step.escalate ?? []) next[id] = "escalated";
  for (const id of step.verify ?? []) next[id] = "verified";
  return next;
}

export function DemoWorkbench() {
  const reducedMotion = useReducedMotion();
  const timersRef = useRef<number[]>([]);
  const [apiMode, setApiMode] = useState<ApiMode>("checking");
  const [text, setText] = useState(demoPresets[0].prompt);
  const [budget, setBudget] = useState(1);
  const [phase, setPhase] = useState<RunMode>("idle");
  const [statuses, setStatuses] = useState(emptyGraphStatuses);
  const [timings, setTimings] = useState<Partial<Record<PipelineNodeId, number>>>(
    {}
  );
  const [result, setResult] = useState<ResultState | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [statusLine, setStatusLine] = useState(
    "Pick a preset or write a request, then send."
  );

  const clearTimers = useCallback(() => {
    for (const id of timersRef.current) window.clearTimeout(id);
    timersRef.current = [];
  }, []);

  useEffect(() => () => clearTimers(), [clearTimers]);

  useEffect(() => {
    let cancelled = false;
    // Render free cold-starts can take 30–60s. Retry instead of locking offline.
    const attempt = (triesLeft: number) => {
      const controller = new AbortController();
      const timer = window.setTimeout(() => {
        if (!cancelled) controller.abort("timeout");
      }, triesLeft > 1 ? 10000 : 50000);

      void fetch(`${apiBaseUrl}/health`, { signal: controller.signal })
        .then((res) => {
          if (cancelled) return;
          if (res.ok) {
            setApiMode("live");
            return;
          }
          if (triesLeft > 1) attempt(triesLeft - 1);
          else setApiMode("offline");
        })
        .catch(() => {
          if (cancelled) return;
          if (triesLeft > 1) attempt(triesLeft - 1);
          else setApiMode("offline");
        })
        .finally(() => window.clearTimeout(timer));
    };

    attempt(5);
    return () => {
      cancelled = true;
    };
  }, []);

  const runOffline = useCallback(
    (preset: RoutingPreset) => {
      clearTimers();
      setPhase("running");
      setError(null);
      setResult(null);
      setStatuses(emptyGraphStatuses());
      setTimings({});
      setStatusLine(`Offline demo · ${preset.label}`);

      const canned = demoAnswers[preset.id as DemoPresetId] ?? demoAnswers.simple;
      let delay = reducedMotion ? 0 : 120;
      let rolling = emptyGraphStatuses();
      const nextTimings: Partial<Record<PipelineNodeId, number>> = {};

      preset.steps.forEach((step, index) => {
        const wait = reducedMotion ? delay + index * 40 : delay;
        const timer = window.setTimeout(() => {
          rolling = applyStep(rolling, step);
          for (const id of step.activate) {
            nextTimings[id] = step.ms * (0.55 + budget * 0.45);
          }
          setTimings({ ...nextTimings });
          setStatuses({ ...rolling });
          setStatusLine(step.caption);

          if (index === preset.steps.length - 1) {
            const finished = { ...rolling };
            for (const id of GRAPH_NODES) {
              if (finished[id] === "active") finished[id] = "done";
            }
            for (const id of step.escalate ?? []) finished[id] = "escalated";
            for (const id of step.verify ?? []) finished[id] = "verified";
            setStatuses(finished);
            setPhase("done");
            setResult({
              answer: canned.answer,
              route: preset.route,
              cost: canned.cost * (0.7 + budget * 0.5),
              latencyMs: canned.latencyMs * (1.15 - budget * 0.15),
              confidence: canned.confidence,
              rule: preset.rule,
              reason: preset.reason,
              escalations: preset.escalates ? 1 : 0,
              overheadMs: 18 + Math.round((1 - budget) * 12),
              source: "offline",
              topFeatures: preset.topFeatures ?? [],
            });
            setStatusLine("Done · offline simulation");
          }
        }, wait);
        timersRef.current.push(timer);
        delay += reducedMotion ? 0 : step.ms * (0.55 + budget * 0.35);
      });
    },
    [budget, clearTimers, reducedMotion]
  );

  const runLive = useCallback(
    async (query: string, nextBudget: number) => {
      clearTimers();
      setPhase("running");
      setError(null);
      setResult(null);
      setStatuses(emptyGraphStatuses());
      setTimings({});
      setStatusLine("Connecting to NeuroRoute API…");

      // Light up analysis path while waiting
      setStatuses((prev) => ({
        ...prev,
        request: "active",
      }));

      try {
        const res = await fetch(`${apiBaseUrl}/route`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ text: query, budget: nextBudget }),
        });

        if (!res.ok) {
          const detail = await res.text();
          throw new Error(detail || `Request failed (${res.status})`);
        }

        const data = (await res.json()) as {
          answer?: string | null;
          route?: number | null;
          cost?: number;
          latency?: number;
          reason?: string;
          confidence?: number | null;
          rule?: string | null;
          escalations?: number;
          overhead_ms?: number;
          error?: string | null;
          nodes?: Array<Record<string, unknown>>;
          top_features?: FeatureContribution[];
        };

        if (data.error) throw new Error(data.error);

        const mapped = emptyGraphStatuses();
        for (const id of GRAPH_NODES) mapped[id] = "skipped";
        mapped.request = "done";
        mapped.analysis = "done";
        mapped.route = "done";
        mapped.confidence = "done";
        mapped.answer = "done";

        const route = data.route ?? 1;
        if (route === 1) {
          mapped.small = "done";
        } else if (route === 2) {
          mapped.medium = "done";
          mapped.rag = "done";
          mapped.small = "skipped";
        } else {
          mapped.large = "done";
          mapped.verifier = "verified";
          mapped.small = "skipped";
          mapped.medium = "skipped";
          mapped.rag = "skipped";
        }
        if ((data.escalations ?? 0) > 0) mapped.small = "escalated";

        setStatuses(mapped);
        setPhase("done");
        setResult({
          answer: data.answer || "(empty answer)",
          route,
          cost: data.cost ?? 0,
          latencyMs: data.latency ?? 0,
          confidence: data.confidence ?? 0,
          rule: data.rule || "unknown",
          reason: data.reason || "Routed by NeuroRoute.",
          escalations: data.escalations ?? 0,
          overheadMs: data.overhead_ms ?? 0,
          source: "live",
          topFeatures: Array.isArray(data.top_features) ? data.top_features : [],
        });
        setStatusLine("Done · live API");
      } catch (err) {
        const message =
          err instanceof Error ? err.message : "Live request failed";
        setError(message);
        setPhase("error");
        setStatusLine("Live API unavailable — try offline demo");
        setApiMode("offline");
      }
    },
    [clearTimers]
  );

  const onSend = (queryOverride?: string) => {
    if (phase === "running") return;
    const checked = validateQuery(queryOverride ?? text);
    if (!checked.ok) {
      setError(checked.error);
      setPhase("error");
      setStatusLine("Fix the request, then try again.");
      return;
    }
    const query = checked.value;
    if (queryOverride) setText(query);
    setError(null);

    const hasRemoteApi = !/127\.0\.0\.1|localhost/i.test(apiBaseUrl);
    // Prefer live when API looks reachable, or always try remote API URL.
    if (apiMode === "live" || (hasRemoteApi && apiMode !== "offline")) {
      void runLive(query, budget);
      return;
    }

    const matched = matchDemoPreset(query);
    if (!matched) {
      if (hasRemoteApi) {
        void runLive(query, budget);
        return;
      }
      setError(
        "Offline demo only answers route presets (press /). Set NEXT_PUBLIC_API_URL to your Render URL for live answers.",
      );
      setPhase("error");
      setStatusLine("No offline preset matched.");
      return;
    }

    runOffline(applyBudgetToPreset(matched, budget));
  };

  const panel =
    "rounded-2xl border border-white/10 bg-[#0b1a36]/80 p-4 text-slate-200 shadow-[0_16px_40px_-28px_rgba(2,6,23,0.9)] backdrop-blur-xl sm:p-5";

  return (
    <div className="min-w-0 space-y-6 text-slate-200 sm:space-y-8">
      <div className="flex min-w-0 flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-center sm:justify-between">
        <div className="min-w-0">
          <p className="text-xs font-semibold tracking-[0.12em] text-slate-400 uppercase">
            Interactive demo
          </p>
          <h1
            className="mt-2 font-[family-name:var(--font-space-grotesk)] text-2xl font-semibold tracking-tight text-white sm:text-3xl md:text-4xl"
            style={{ color: "#ffffff" }}
          >
            Route a request
          </h1>
        </div>
        <div className="flex min-w-0 flex-wrap items-center gap-2">
          <p
            className={[
              "rounded-full border px-3 py-1 text-xs font-semibold",
              apiMode === "live"
                ? "border-emerald-400/40 bg-emerald-400/10 text-emerald-200"
                : apiMode === "checking"
                  ? "border-white/15 bg-white/5 text-slate-300"
                  : "border-amber-400/35 bg-amber-400/10 text-amber-100",
            ].join(" ")}
          >
            {apiMode === "live"
              ? "Live API connected"
              : apiMode === "checking"
                ? "Checking API…"
                : "Offline simulation"}
          </p>
          <button
            type="button"
            className="rounded-full border border-white/15 bg-white/5 px-3 py-1 text-xs font-semibold text-slate-200 transition-colors hover:border-sky-400/40 hover:text-white disabled:opacity-40"
            style={{ color: "#e2e8f0" }}
            disabled={phase === "idle"}
            onClick={() => {
              clearTimers();
              setPhase("idle");
              setStatuses(emptyGraphStatuses());
              setTimings({});
              setResult(null);
              setError(null);
              setStatusLine("Pick a preset or write a request, then send.");
            }}
          >
            Reset
          </button>
        </div>
      </div>

      <p className="max-w-2xl text-sm text-slate-400 sm:text-base" style={{ color: "#94a3b8" }}>
        Type a question or press <span className="text-sky-300">/</span> for
        route presets. Budget nudges compute; risk-flagged asks stay on Route 3.
      </p>

      <div className="grid min-w-0 items-start gap-4 sm:gap-5 lg:grid-cols-[minmax(0,1.2fr)_minmax(0,0.8fr)]">
        {/* Left column pieces stay separate so the tall DAG does not stretch
            a shared row and leave a hole under the budget slider. */}
        <div className="order-1 min-w-0 space-y-4 lg:col-start-1">
          <AnimatedAIChat
            embedded
            value={text}
            onChange={setText}
            onSend={(query) => onSend(query)}
            isSending={phase === "running"}
            disabled={phase === "running"}
            title="How should NEURO route this?"
            subtitle="Ask a question or pick a route preset"
            placeholder="Ask NEURO a question…"
            className="min-w-0"
          />

          <label className="block min-w-0 rounded-2xl border border-white/10 bg-[#0b1a36]/80 p-4 backdrop-blur-xl">
            <div className="flex items-center justify-between gap-3">
              <span
                className="text-xs font-semibold tracking-[0.08em] uppercase"
                style={{ color: "#94a3b8" }}
              >
                Compute budget
              </span>
              <span
                className="text-sm font-semibold tabular-nums"
                style={{ color: "#e0f2fe" }}
              >
                {budget.toFixed(2)}
              </span>
            </div>
            <input
              type="range"
              min={0}
              max={1}
              step={0.05}
              value={budget}
              onChange={(e) => setBudget(Number(e.target.value))}
              disabled={phase === "running"}
              className="mt-3 w-full accent-sky-400"
            />
            <p className="mt-2 text-xs" style={{ color: "#64748b" }}>
              Lower budgets prefer cheaper routes. Risk floor never under-routes.
            </p>
          </label>

          <p
            className="text-sm break-words"
            style={{ color: "#94a3b8" }}
            role="status"
            aria-live="polite"
          >
            {statusLine}
          </p>
          {error ? (
            <p className="rounded-xl border border-red-400/30 bg-red-500/10 px-3 py-2 text-sm break-words text-red-200">
              {error}
            </p>
          ) : null}
        </div>

        <div className="order-2 min-w-0 lg:col-start-2 lg:row-span-2 lg:sticky lg:top-[calc(var(--nav-height)+1rem)] self-start">
          <LiveDagExecutor statuses={statuses} timings={timings} />
        </div>

        <div className="order-3 min-w-0 space-y-4 lg:col-start-1">
          <section
            className={
              result
                ? "rounded-2xl border border-emerald-400/35 bg-emerald-400/10 p-4 text-slate-200 shadow-[0_16px_40px_-28px_rgba(16,185,129,0.45)] backdrop-blur-xl sm:p-5"
                : panel
            }
          >
            <p
              className="text-xs font-semibold tracking-[0.1em] uppercase"
              style={{ color: result ? "#6ee7b7" : "#94a3b8" }}
            >
              Answer
            </p>
            {result ? (
              <>
                <MarkdownAnswer content={result.answer} />
                <dl className="mt-5 grid grid-cols-2 gap-3 text-sm">
                  <div className="min-w-0">
                    <dt style={{ color: "#64748b" }}>Route</dt>
                    <dd className="font-semibold" style={{ color: "#e0f2fe" }}>
                      Route {result.route}
                    </dd>
                  </div>
                  <div className="min-w-0">
                    <dt style={{ color: "#64748b" }}>Confidence</dt>
                    <dd
                      className="font-semibold tabular-nums"
                      style={{ color: "#f1f5f9" }}
                    >
                      {(result.confidence * 100).toFixed(0)}%
                    </dd>
                  </div>
                  <div className="min-w-0">
                    <dt style={{ color: "#64748b" }}>Cost</dt>
                    <dd
                      className="font-semibold tabular-nums"
                      style={{ color: "#f1f5f9" }}
                    >
                      ${result.cost.toFixed(4)}
                    </dd>
                  </div>
                  <div className="min-w-0">
                    <dt style={{ color: "#64748b" }}>Latency</dt>
                    <dd
                      className="font-semibold tabular-nums"
                      style={{ color: "#f1f5f9" }}
                    >
                      {Math.round(result.latencyMs)} ms
                    </dd>
                  </div>
                </dl>
              </>
            ) : (
              <p className="mt-3 text-sm" style={{ color: "#94a3b8" }}>
                The answer, route, cost, latency and confidence appear here after
                you send a request.
              </p>
            )}
          </section>

          <section className={panel}>
            <p
              className="text-xs font-semibold tracking-[0.1em] uppercase"
              style={{ color: "#94a3b8" }}
            >
              Why this route?
            </p>
            {result ? (
              <dl className="mt-3 space-y-3 text-sm">
                <div className="flex flex-col gap-1 sm:flex-row sm:justify-between sm:gap-3">
                  <dt style={{ color: "#64748b" }}>Rule</dt>
                  <dd className="font-medium break-all sm:text-right" style={{ color: "#7dd3fc" }}>
                    {result.rule}
                  </dd>
                </div>
                <div className="flex flex-col gap-1 sm:flex-row sm:justify-between sm:gap-3">
                  <dt style={{ color: "#64748b" }}>Escalations</dt>
                  <dd
                    className="font-medium tabular-nums sm:text-right"
                    style={{ color: "#f1f5f9" }}
                  >
                    {result.escalations}
                  </dd>
                </div>
                <div className="flex flex-col gap-1 sm:flex-row sm:justify-between sm:gap-3">
                  <dt style={{ color: "#64748b" }}>Router overhead</dt>
                  <dd
                    className="font-medium tabular-nums sm:text-right"
                    style={{ color: "#f1f5f9" }}
                  >
                    {Math.round(result.overheadMs)} ms
                  </dd>
                </div>
                <div className="flex flex-col gap-1 sm:flex-row sm:justify-between sm:gap-3">
                  <dt style={{ color: "#64748b" }}>Source</dt>
                  <dd className="font-medium sm:text-right" style={{ color: "#f1f5f9" }}>
                    {result.source === "live" ? "Live API" : "Offline preset"}
                  </dd>
                </div>
                <p className="leading-relaxed break-words" style={{ color: "#94a3b8" }}>
                  {result.reason}
                </p>
                {result.topFeatures.length ? (
                  <div className="mt-4 border-t border-white/10 pt-4">
                    <FeatureContributionChart features={result.topFeatures} />
                  </div>
                ) : null}
              </dl>
            ) : (
              <p className="mt-3 text-sm" style={{ color: "#94a3b8" }}>
                Matched rule, feature contribution bars, and escalation detail
                show up with the answer.
              </p>
            )}
          </section>

          <section className={panel}>
            <p
              className="text-xs font-semibold tracking-[0.1em] uppercase"
              style={{ color: "#94a3b8" }}
            >
              Benchmark snapshot
            </p>
            <p
              className="mt-3 text-sm leading-relaxed"
              style={{ color: "#cbd5e1" }}
            >
              Locked eval: ~105% of always-large accuracy at ~81% of always-large
              cost. Open{" "}
              <Link
                className="font-semibold underline-offset-2 hover:underline"
                style={{ color: "#7dd3fc" }}
                href="/#evaluations"
              >
                Evaluations
              </Link>{" "}
              for the full charts.
            </p>
          </section>
        </div>
      </div>
    </div>
  );
}
