"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { PipelineNode } from "@/components/how-it-works/PipelineNode";
import {
  type NodeStatus,
  type PipelineNodeId,
  type RoutingPreset,
  routingPresets,
} from "@/data/routing-presets";
import { useReducedMotion } from "@/hooks/useReducedMotion";
import "@/styles/pipeline.css";
import "@/styles/pipeline-connectors.css";

type RunPhase = "idle" | "running" | "done";
type Tone = "default" | "warn";

const ALL_NODES: PipelineNodeId[] = [
  "request",
  "analysis",
  "route",
  "small",
  "medium",
  "rag",
  "large",
  "verifier",
  "confidence",
  "answer",
];

const cx = (...parts: Array<string | false | null | undefined>) =>
  parts.filter(Boolean).join(" ");

function emptyStatuses(): Record<PipelineNodeId, NodeStatus> {
  return Object.fromEntries(ALL_NODES.map((id) => [id, "idle"])) as Record<
    PipelineNodeId,
    NodeStatus
  >;
}

function applyStep(
  prev: Record<PipelineNodeId, NodeStatus>,
  step: RoutingPreset["steps"][number]
): Record<PipelineNodeId, NodeStatus> {
  const next = { ...prev };
  for (const id of ALL_NODES) {
    if (next[id] === "active") next[id] = "done";
  }
  for (const id of step.skip ?? []) next[id] = "skipped";
  for (const id of step.activate) next[id] = "active";
  for (const id of step.escalate ?? []) next[id] = "escalated";
  for (const id of step.verify ?? []) next[id] = "verified";
  return next;
}

export function RoutingPipeline() {
  const reducedMotion = useReducedMotion();
  const rootRef = useRef<HTMLDivElement>(null);
  const timersRef = useRef<number[]>([]);
  const [presetId, setPresetId] = useState(routingPresets[0].id);
  const [statuses, setStatuses] = useState(emptyStatuses);
  const [caption, setCaption] = useState(
    "Pick an example to watch NEURO choose a route."
  );
  const [phase, setPhase] = useState<RunPhase>("idle");
  const [paused, setPaused] = useState(false);

  const preset = useMemo(
    () => routingPresets.find((p) => p.id === presetId) ?? routingPresets[0],
    [presetId]
  );

  const clearTimers = useCallback(() => {
    for (const id of timersRef.current) window.clearTimeout(id);
    timersRef.current = [];
  }, []);

  const reset = useCallback(() => {
    clearTimers();
    setStatuses(emptyStatuses());
    setCaption("Pick an example to watch NEURO choose a route.");
    setPhase("idle");
  }, [clearTimers]);

  const runPreset = useCallback(
    (nextPreset: RoutingPreset) => {
      clearTimers();
      setPresetId(nextPreset.id);
      setStatuses(emptyStatuses());
      setPhase("running");
      setCaption(`Starting example: ${nextPreset.label}`);

      let delay = reducedMotion ? 0 : 180;
      let rolling = emptyStatuses();

      nextPreset.steps.forEach((step, index) => {
        const wait = reducedMotion ? delay + index * 40 : delay;
        const timer = window.setTimeout(() => {
          rolling = applyStep(rolling, step);
          setStatuses({ ...rolling });
          setCaption(step.caption);
          if (index === nextPreset.steps.length - 1) {
            const finished = { ...rolling };
            for (const id of ALL_NODES) {
              if (finished[id] === "active") finished[id] = "done";
            }
            for (const id of step.escalate ?? []) finished[id] = "escalated";
            for (const id of step.verify ?? []) finished[id] = "verified";
            setStatuses(finished);
            setPhase("done");
          }
        }, wait);
        timersRef.current.push(timer);
        delay += reducedMotion ? 0 : step.ms;
      });
    },
    [clearTimers, reducedMotion]
  );

  useEffect(() => () => clearTimers(), [clearTimers]);

  useEffect(() => {
    const node = rootRef.current;
    if (!node) return;
    let inView = true;
    const sync = () => setPaused(document.hidden || !inView);
    const io = new IntersectionObserver(
      ([entry]) => {
        inView = entry.isIntersecting;
        sync();
      },
      { threshold: 0.1 }
    );
    io.observe(node);
    document.addEventListener("visibilitychange", sync);
    return () => {
      io.disconnect();
      document.removeEventListener("visibilitychange", sync);
    };
  }, []);

  const isLit = (id: PipelineNodeId) => {
    const s = statuses[id];
    return (
      s === "active" || s === "done" || s === "escalated" || s === "verified"
    );
  };

  const linkActive = (from: PipelineNodeId, to: PipelineNodeId) =>
    isLit(from) && statuses[to] !== "idle" && statuses[to] !== "skipped";

  const branchActive = (tier: "small" | "medium" | "large") => {
    if (tier === "small") {
      return (
        isLit("small") ||
        (preset.escalates && statuses.small === "escalated")
      );
    }
    if (tier === "medium") {
      return isLit("medium") || isLit("rag");
    }
    return isLit("large") || isLit("verifier");
  };

  const mergeActive = (tier: "small" | "medium" | "large") => {
    if (!isLit("confidence") && statuses.confidence !== "active") {
      // Still show merge when confidence is upcoming from an active tier.
      if (tier === "small") return isLit("small") && !preset.escalates;
      if (tier === "medium") return isLit("medium") || isLit("rag");
      return isLit("large") || isLit("verifier");
    }
    if (tier === "small") return isLit("small") && statuses.small !== "escalated";
    if (tier === "medium") return isLit("medium") || isLit("rag");
    return isLit("large") || isLit("verifier");
  };

  const smallWarn = statuses.small === "escalated";

  return (
    <div ref={rootRef} className="relative">
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <p className="inline-flex items-center gap-2 rounded-full border border-slate-500/30 bg-[rgba(13,27,49,0.7)] px-3 py-1 text-xs font-medium text-slate-300">
          <span className="h-1.5 w-1.5 rounded-full bg-sky-400" aria-hidden />
          Interactive demo · not a live model call
        </p>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            className="rounded-lg border border-slate-500/35 bg-transparent px-3 py-1.5 text-xs font-semibold text-slate-200 transition-colors hover:border-sky-400/50 hover:text-white disabled:opacity-40"
            onClick={() => runPreset(preset)}
            disabled={phase === "running"}
          >
            {phase === "done" ? "Replay" : "Run example"}
          </button>
          <button
            type="button"
            className="rounded-lg border border-slate-500/35 bg-transparent px-3 py-1.5 text-xs font-semibold text-slate-300 transition-colors hover:border-slate-400/50 hover:text-white disabled:opacity-40"
            onClick={reset}
            disabled={phase === "idle"}
          >
            Reset
          </button>
        </div>
      </div>

      <div
        className="mb-6 flex flex-wrap gap-2"
        role="tablist"
        aria-label="Example presets"
      >
        {routingPresets.map((item) => {
          const selected = item.id === presetId;
          return (
            <button
              key={item.id}
              type="button"
              role="tab"
              aria-selected={selected}
              className={cx(
                "rounded-full border px-3 py-1.5 text-xs font-semibold transition-colors",
                selected
                  ? "border-sky-400/60 bg-sky-400/15 text-sky-100"
                  : "border-slate-500/30 bg-transparent text-slate-300 hover:border-slate-400/50 hover:text-white"
              )}
              onClick={() => {
                setPresetId(item.id);
                runPreset(item);
              }}
            >
              {item.label}
            </button>
          );
        })}
      </div>

      <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_18rem]">
        <div
          className={cx(
            "pipeline-flow rounded-2xl border border-slate-500/20 p-4 sm:p-5",
            "bg-gradient-to-b from-[rgba(10,22,44,0.85)] to-[rgba(6,14,30,0.85)]",
            "shadow-[inset_0_1px_0_rgba(255,255,255,0.04),0_24px_60px_-32px_rgba(14,165,233,0.3)]",
            paused && "is-paused",
            reducedMotion && "is-reduced"
          )}
        >
          {/* Desktop / tablet flow */}
          <div className="hidden md:block">
            <div className="grid grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)_auto_minmax(0,1fr)] items-center gap-x-1.5 sm:gap-x-2">
              <div className="min-w-0 justify-self-stretch">
                <PipelineNode id="request" status={statuses.request} />
              </div>
              <Connector
                active={linkActive("request", "analysis")}
                label="ingest"
              />
              <div className="min-w-0 justify-self-stretch">
                <PipelineNode id="analysis" status={statuses.analysis} />
              </div>
              <Connector
                active={linkActive("analysis", "route")}
                label="signals"
              />
              <div className="min-w-0 justify-self-stretch">
                <PipelineNode id="route" status={statuses.route} />
              </div>
            </div>

            {/* Fan-out into route tiers */}
            <RouteFan
              left={branchActive("small")}
              mid={branchActive("medium")}
              right={branchActive("large")}
              warnLeft={smallWarn}
            />
            <div className="grid grid-cols-3 gap-3">
              <BranchDown
                active={branchActive("small")}
                label="Route 1"
                tone={smallWarn ? "warn" : "default"}
                arrow
              />
              <BranchDown
                active={branchActive("medium")}
                label="Route 2"
                arrow
              />
              <BranchDown
                active={branchActive("large")}
                label="Route 3"
                arrow
              />
            </div>

            <div className="mt-1 grid grid-cols-3 gap-3">
              <div
                className={cx(
                  "flex flex-col items-center gap-1 transition-opacity",
                  branchActive("small") ? "opacity-100" : "opacity-50"
                )}
              >
                <PipelineNode id="small" status={statuses.small} compact />
              </div>
              <div
                className={cx(
                  "flex flex-col items-center gap-1 transition-opacity",
                  branchActive("medium") ? "opacity-100" : "opacity-50"
                )}
              >
                <PipelineNode id="medium" status={statuses.medium} compact />
                <Connector
                  active={
                    linkActive("medium", "rag") ||
                    (isLit("rag") && isLit("medium"))
                  }
                  vertical
                  compact
                />
                <PipelineNode id="rag" status={statuses.rag} optional compact />
              </div>
              <div
                className={cx(
                  "flex flex-col items-center gap-1 transition-opacity",
                  branchActive("large") ? "opacity-100" : "opacity-50"
                )}
              >
                <PipelineNode id="large" status={statuses.large} compact />
                <Connector
                  active={
                    linkActive("large", "verifier") ||
                    (isLit("verifier") && isLit("large"))
                  }
                  vertical
                  compact
                />
                <PipelineNode
                  id="verifier"
                  status={statuses.verifier}
                  optional
                  compact
                />
              </div>
            </div>

            {/* Merge back to confidence */}
            <div className="mt-1 grid grid-cols-3 gap-3">
              <BranchDown
                active={mergeActive("small")}
                label={smallWarn ? "escalated" : "result"}
                tone={smallWarn ? "warn" : "default"}
              />
              <BranchDown active={mergeActive("medium")} label="result" />
              <BranchDown active={mergeActive("large")} label="result" />
            </div>
            <RouteFan
              left={mergeActive("small")}
              mid={mergeActive("medium")}
              right={mergeActive("large")}
              warnLeft={smallWarn}
              merge
            />
            <Connector
              vertical
              compact
              active={mergeActive("small") || mergeActive("medium") || mergeActive("large")}
            />

            <div className="mx-auto grid max-w-xl grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-center gap-x-1.5 sm:gap-x-2">
              <div className="min-w-0 justify-self-stretch">
                <PipelineNode id="confidence" status={statuses.confidence} />
              </div>
              <Connector
                active={linkActive("confidence", "answer")}
                label="return"
              />
              <div className="min-w-0 justify-self-stretch">
                <PipelineNode id="answer" status={statuses.answer} />
              </div>
            </div>
          </div>

          {/* Mobile vertical */}
          <ol className="flex flex-col gap-1 md:hidden">
            {(
              [
                "request",
                "analysis",
                "route",
                "small",
                "medium",
                "rag",
                "large",
                "verifier",
                "confidence",
                "answer",
              ] as PipelineNodeId[]
            ).map((id, index, arr) => (
              <li key={id} className="flex flex-col items-stretch gap-1">
                <PipelineNode
                  id={id}
                  status={statuses[id]}
                  optional={id === "rag" || id === "verifier"}
                />
                {index < arr.length - 1 ? (
                  <Connector active={linkActive(id, arr[index + 1])} vertical />
                ) : null}
              </li>
            ))}
          </ol>

        </div>

        <aside className="rounded-2xl border border-slate-500/20 bg-gradient-to-b from-[rgba(10,22,44,0.85)] to-[rgba(6,14,30,0.85)] p-4 shadow-[inset_0_1px_0_rgba(255,255,255,0.04)] sm:p-5">
          <p className="text-xs font-semibold tracking-[0.08em] text-slate-400 uppercase">
            Try an example
          </p>
          <p className="mt-3 rounded-xl border border-slate-500/20 bg-[rgba(13,27,49,0.65)] px-3 py-3 text-sm leading-relaxed text-slate-200">
            {preset.prompt}
          </p>

          <p className="mt-5 text-xs font-semibold tracking-[0.08em] text-slate-400 uppercase">
            Why this route?
          </p>
          <dl className="mt-3 space-y-2 text-sm">
            <div className="flex justify-between gap-3">
              <dt className="text-slate-400">Rule</dt>
              <dd className="font-medium text-sky-200">{preset.rule}</dd>
            </div>
            <div className="flex justify-between gap-3">
              <dt className="text-slate-400">Route</dt>
              <dd className="font-medium text-white">Route {preset.route}</dd>
            </div>
            <div className="flex justify-between gap-3">
              <dt className="text-slate-400">Difficulty</dt>
              <dd className="font-medium text-slate-200">
                {preset.signals.difficulty}
              </dd>
            </div>
            <div className="flex justify-between gap-3">
              <dt className="text-slate-400">Risk</dt>
              <dd className="font-medium text-slate-200">
                {preset.signals.risk === 1 ? "Flagged" : "None"}
              </dd>
            </div>
          </dl>
          <p className="mt-3 text-sm leading-relaxed text-slate-300">
            {preset.reason}
          </p>
          <ul className="mt-4 space-y-1.5 text-xs text-slate-400">
            <li>RAG: {preset.usesRag ? "Used in this example" : "Not used"}</li>
            <li>
              Verifier:{" "}
              {preset.usesVerifier ? "Used in this example" : "Not used"}
            </li>
            <li>
              Escalation:{" "}
              {preset.escalates ? "Shown in this example" : "Not required"}
            </li>
          </ul>
        </aside>
      </div>

      <p className="sr-only" role="status" aria-live="polite">
        {caption}
      </p>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Connectors                                                          */
/* ------------------------------------------------------------------ */

function ChevronRight() {
  return (
    <svg
      className="pl-conn-head"
      width="8"
      height="12"
      viewBox="0 0 8 12"
      fill="none"
      aria-hidden
    >
      <path
        d="M1.5 1.5 L6 6 L1.5 10.5"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function ChevronDown({ className }: { className?: string }) {
  return (
    <svg
      className={className}
      width="12"
      height="8"
      viewBox="0 0 12 8"
      fill="none"
      aria-hidden
    >
      <path
        d="M1.5 1.5 L6 6 L10.5 1.5"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

/** Thin line + small chevron + a soft light that travels along it. */
function Connector({
  active,
  vertical = false,
  compact = false,
  label,
}: {
  active: boolean;
  vertical?: boolean;
  compact?: boolean;
  label?: string;
}) {
  if (vertical) {
    return (
      <div className={cx("pl-conn pl-conn-v", active && "is-on")} aria-hidden>
        <div className={cx("pl-conn-col", compact && "is-compact")}>
          <span className="pl-conn-line">
            <span className="pl-conn-dot" />
          </span>
          <ChevronDown className="pl-conn-head -mt-px" />
        </div>
      </div>
    );
  }

  return (
    <div className={cx("pl-conn pl-conn-h", active && "is-on")} aria-hidden>
      {label ? <span className="pl-conn-label">{label}</span> : null}
      <div className="pl-conn-row">
        <span className="pl-conn-line">
          <span className="pl-conn-dot" />
        </span>
        <ChevronRight />
      </div>
    </div>
  );
}

/**
 * Curved split / merge lines drawn as one SVG.
 * x positions 50 / 150 / 250 match the centres of a 3-column grid.
 */
function RouteFan({
  left,
  mid,
  right,
  warnLeft = false,
  merge = false,
}: {
  left: boolean;
  mid: boolean;
  right: boolean;
  warnLeft?: boolean;
  merge?: boolean;
}) {
  const paths = merge
    ? {
        l: "M50 0 C50 30, 150 26, 150 56",
        m: "M150 0 L150 56",
        r: "M250 0 C250 30, 150 26, 150 56",
      }
    : {
        l: "M150 0 C150 30, 50 26, 50 56",
        m: "M150 0 L150 56",
        r: "M150 0 C150 30, 250 26, 250 56",
      };

  const items = [
    { key: "l", d: paths.l, active: left, warn: warnLeft && left },
    { key: "m", d: paths.m, active: mid, warn: false },
    { key: "r", d: paths.r, active: right, warn: false },
  ] as const;

  return (
    <div className="pl-fan" aria-hidden>
      <svg viewBox="0 0 300 56" preserveAspectRatio="none">
        {/* idle lines first, active lines on top */}
        {items.map((p) => (
          <path key={`base-${p.key}`} d={p.d} className="pl-path" />
        ))}
        {items
          .filter((p) => p.active)
          .map((p) => (
            <g key={`on-${p.key}`}>
              <path
                d={p.d}
                className={cx("pl-path", p.warn ? "is-warn" : "is-on")}
              />
              <path d={p.d} className="pl-flow is-on" />
            </g>
          ))}
      </svg>
    </div>
  );
}

function BranchDown({
  active,
  label,
  tone = "default",
  arrow = false,
}: {
  active: boolean;
  label: string;
  tone?: Tone;
  arrow?: boolean;
}) {
  return (
    <div
      className={cx(
        "pl-branch",
        active && (tone === "warn" ? "is-warn" : "is-on"),
        active ? "opacity-100" : "opacity-60"
      )}
      aria-hidden
    >
      <span className="pl-branch-label">{label}</span>
      {arrow ? <ChevronDown className="pl-branch-chevron" /> : null}
    </div>
  );
}