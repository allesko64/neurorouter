"use client";

import { useMemo } from "react";
import { TreeNav, type TreeNavItem } from "@/components/ui/tree-nav";
import {
  pipelineNodeMeta,
  type NodeStatus,
  type PipelineNodeId,
} from "@/data/routing-presets";
import { GRAPH_NODES } from "@/components/demo/RouteGraph";

type LiveDagExecutorProps = {
  statuses: Record<PipelineNodeId, NodeStatus>;
  timings?: Partial<Record<PipelineNodeId, number>>;
};

function badgeFor(status: NodeStatus, ms?: number): string | undefined {
  if (status === "active") return "Running";
  if (status === "done")
    return typeof ms === "number" ? `${Math.round(ms)} ms` : "Done";
  if (status === "verified") return "Verified";
  if (status === "escalated") return "Escalated";
  if (status === "skipped") return "Skip";
  return undefined;
}

function accentFor(statuses: Record<PipelineNodeId, NodeStatus>): string {
  if (Object.values(statuses).some((s) => s === "escalated")) return "#fbbf24";
  if (Object.values(statuses).some((s) => s === "active")) return "#38bdf8";
  if (Object.values(statuses).some((s) => s === "done" || s === "verified"))
    return "#34d399";
  return "#60a5fa";
}

export function LiveDagExecutor({ statuses, timings }: LiveDagExecutorProps) {
  const items: TreeNavItem[] = useMemo(
    () =>
      GRAPH_NODES.map((id) => {
        const status = statuses[id];
        const meta = pipelineNodeMeta[id];
        return {
          label: meta.label,
          href: `#dag-${id}`,
          badge: badgeFor(status, timings?.[id]),
          tone: status,
        };
      }),
    [statuses, timings],
  );

  const activeHref = useMemo(() => {
    const active = GRAPH_NODES.find((id) => statuses[id] === "active");
    if (active) return `#dag-${active}`;

    for (let i = GRAPH_NODES.length - 1; i >= 0; i--) {
      const id = GRAPH_NODES[i];
      const s = statuses[id];
      if (s === "done" || s === "verified" || s === "escalated") {
        return `#dag-${id}`;
      }
    }
    return `#dag-${GRAPH_NODES[0]}`;
  }, [statuses]);

  const accent = accentFor(statuses);
  const activeNodes = GRAPH_NODES.filter(
    (id) => statuses[id] !== "idle" && statuses[id] !== "skipped",
  );

  return (
    <aside
      className="min-w-0 overflow-hidden rounded-2xl border border-white/10 bg-[#0b1a36]/85 p-4 shadow-[0_16px_40px_-28px_rgba(2,6,23,0.9)] backdrop-blur-xl sm:p-5"
      style={{ color: "#e2e8f0" }}
    >
      <div className="mb-4 flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-end sm:justify-between">
        <div className="min-w-0">
          <p
            className="text-xs font-semibold tracking-[0.1em] uppercase"
            style={{ color: "#94a3b8" }}
          >
            Live DAG executor
          </p>
          <p className="mt-1 text-sm" style={{ color: "#94a3b8" }}>
            Tree rail tracks the hop that is running.
          </p>
        </div>
        <p
          className="text-[0.65rem] font-semibold tracking-[0.08em] uppercase"
          style={{ color: "#7dd3fc" }}
        >
          Async hops · fail-safe up
        </p>
      </div>

      <div className="min-w-0 overflow-x-auto overscroll-x-contain">
        <TreeNav
          className="w-full min-w-[16rem]"
          items={items}
          activeHref={activeHref}
          followHover
          accent={accent}
          onSelect={(_item, event) => {
            event.preventDefault();
          }}
        />
      </div>

      <div className="mt-4 min-w-0 rounded-xl border border-white/10 bg-[#020617]/55 p-3 sm:p-4">
        <p
          className="text-xs font-semibold tracking-[0.08em] uppercase"
          style={{ color: "#94a3b8" }}
        >
          Node detail
        </p>
        <ul className="mt-3 space-y-2">
          {activeNodes.length ? (
            activeNodes.map((id) => {
              const status = statuses[id];
              const meta = pipelineNodeMeta[id];
              const ms = timings?.[id];
              return (
                <li
                  key={id}
                  className="flex min-w-0 flex-col gap-1 text-sm sm:flex-row sm:items-start sm:justify-between sm:gap-3"
                >
                  <div className="min-w-0">
                    <p className="font-medium" style={{ color: "#f1f5f9" }}>
                      {meta.label}
                    </p>
                    <p className="text-xs break-words" style={{ color: "#94a3b8" }}>
                      {meta.hint}
                    </p>
                  </div>
                  <p
                    className="shrink-0 text-[0.65rem] font-semibold tracking-[0.08em] uppercase"
                    style={{ color: "#7dd3fc" }}
                  >
                    {badgeFor(status, ms) ?? status}
                  </p>
                </li>
              );
            })
          ) : (
            <li className="text-sm" style={{ color: "#94a3b8" }}>
              Send a request to watch nodes light up along the rail.
            </li>
          )}
        </ul>
      </div>
    </aside>
  );
}
