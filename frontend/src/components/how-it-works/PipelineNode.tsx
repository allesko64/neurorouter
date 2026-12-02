"use client";

import type { NodeStatus, PipelineNodeId } from "@/data/routing-presets";
import { pipelineNodeMeta } from "@/data/routing-presets";

const statusLabel: Partial<Record<NodeStatus, string>> = {
  active: "Running",
  done: "Done",
  skipped: "Skipped",
  escalated: "Escalated",
  verified: "Verified",
};

type PipelineNodeProps = {
  id: PipelineNodeId;
  status: NodeStatus;
  optional?: boolean;
  compact?: boolean;
};

export function PipelineNode({
  id,
  status,
  optional = false,
  compact = false,
}: PipelineNodeProps) {
  const meta = pipelineNodeMeta[id];
  const label = statusLabel[status];

  const tone =
    status === "active"
      ? "border-sky-400/70 bg-[rgba(30,64,120,0.55)] text-white pipeline-node-active"
      : status === "done" || status === "verified"
        ? "border-emerald-400/45 bg-[rgba(6,40,30,0.55)] text-emerald-50"
        : status === "escalated"
          ? "border-amber-400/55 bg-[rgba(60,40,10,0.55)] text-amber-50"
          : status === "skipped"
            ? "border-slate-600/40 bg-[rgba(13,27,49,0.35)] text-slate-500"
            : "border-slate-500/25 bg-[rgba(13,27,49,0.72)] text-slate-200";

  return (
    <div
      className={[
        "h-full w-full min-w-0 rounded-xl border px-3 py-2.5 shadow-[0_8px_20px_rgba(2,6,23,0.28)] transition-[border-color,background-color,opacity,transform] duration-200",
        compact ? "max-w-[11rem]" : "",
        tone,
        status === "idle" ? "opacity-80" : "",
      ]
        .filter(Boolean)
        .join(" ")}
      title={meta.hint}
      data-status={status}
    >
      <div className="flex items-start justify-between gap-2">
        <p className="font-[family-name:var(--font-space-grotesk)] text-sm font-semibold tracking-tight">
          {meta.label}
        </p>
        {optional ? (
          <span className="text-[0.58rem] font-semibold tracking-[0.06em] text-slate-400 uppercase">
            Optional
          </span>
        ) : null}
      </div>
      <p className="mt-1 text-[0.68rem] leading-snug text-slate-400">
        {meta.hint}
      </p>
      {label ? (
        <p
          className={[
            "mt-2 text-[0.62rem] font-semibold tracking-[0.08em] uppercase",
            status === "escalated"
              ? "text-amber-300"
              : status === "verified" || status === "done"
                ? "text-emerald-300"
                : "text-sky-300",
          ].join(" ")}
        >
          {label}
        </p>
      ) : null}
    </div>
  );
}
