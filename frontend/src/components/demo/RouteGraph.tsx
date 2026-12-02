"use client";

import {
  pipelineNodeMeta,
  type NodeStatus,
  type PipelineNodeId,
} from "@/data/routing-presets";

const GRAPH_NODES: PipelineNodeId[] = [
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

type RouteGraphProps = {
  statuses: Record<PipelineNodeId, NodeStatus>;
  timings?: Partial<Record<PipelineNodeId, number>>;
};

function tone(status: NodeStatus) {
  switch (status) {
    case "active":
      return "border-sky-400 bg-sky-50 text-sky-950 shadow-[0_0_0_1px_rgba(56,189,248,0.35)]";
    case "done":
    case "verified":
      return "border-emerald-400/70 bg-emerald-50 text-emerald-950";
    case "escalated":
      return "border-amber-400 bg-amber-50 text-amber-950";
    case "skipped":
      return "border-slate-200 bg-slate-50 text-slate-400 opacity-60";
    default:
      return "border-border bg-white text-text";
  }
}

function statusText(status: NodeStatus) {
  if (status === "idle") return null;
  if (status === "active") return "Running";
  if (status === "done") return "Done";
  if (status === "verified") return "Verified";
  if (status === "escalated") return "Escalated";
  if (status === "skipped") return "Skipped";
  return null;
}

export function RouteGraph({ statuses, timings }: RouteGraphProps) {
  return (
    <div className="rounded-[var(--radius-lg)] border border-border bg-background-soft/60 p-4 sm:p-5">
      <div className="mb-4 flex items-center justify-between gap-3">
        <p className="text-xs font-semibold tracking-[0.1em] text-text-muted uppercase">
          Live route graph
        </p>
        <p className="text-xs text-text-muted">Nodes light up as the DAG runs</p>
      </div>

      <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-5">
        {GRAPH_NODES.map((id) => {
          const meta = pipelineNodeMeta[id];
          const status = statuses[id];
          const label = statusText(status);
          const ms = timings?.[id];
          return (
            <div
              key={id}
              className={[
                "rounded-[var(--radius-md)] border px-3 py-2.5 transition-[border-color,background-color,box-shadow,opacity] duration-200",
                tone(status),
              ].join(" ")}
              data-status={status}
            >
              <div className="flex items-start justify-between gap-2">
                <p className="text-sm font-semibold tracking-tight">{meta.label}</p>
                {typeof ms === "number" ? (
                  <span className="text-[0.65rem] tabular-nums text-current/70">
                    {Math.round(ms)} ms
                  </span>
                ) : null}
              </div>
              <p className="mt-1 text-[0.68rem] leading-snug opacity-75">
                {meta.hint}
              </p>
              {label ? (
                <p className="mt-2 text-[0.62rem] font-semibold tracking-[0.08em] uppercase">
                  {label}
                </p>
              ) : null}
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function emptyGraphStatuses(): Record<PipelineNodeId, NodeStatus> {
  return Object.fromEntries(GRAPH_NODES.map((id) => [id, "idle"])) as Record<
    PipelineNodeId,
    NodeStatus
  >;
}

export { GRAPH_NODES };
