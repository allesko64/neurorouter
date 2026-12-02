"use client";

import { useMemo } from "react";
import {
  Background,
  Controls,
  Handle,
  MarkerType,
  Position,
  ReactFlow,
  type Edge,
  type Node,
  type NodeProps,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import {
  pipelineNodeMeta,
  type NodeStatus,
  type PipelineNodeId,
} from "@/data/routing-presets";
import { GRAPH_NODES } from "@/components/demo/RouteGraph";

type LiveRouteFlowProps = {
  statuses: Record<PipelineNodeId, NodeStatus>;
  timings?: Partial<Record<PipelineNodeId, number>>;
  costs?: Partial<Record<PipelineNodeId, number>>;
};

type RouteNodeData = {
  label: string;
  hint: string;
  status: NodeStatus;
  ms?: number;
  cost?: number;
};

const NODE_POS: Record<PipelineNodeId, { x: number; y: number }> = {
  request: { x: 0, y: 140 },
  analysis: { x: 170, y: 140 },
  route: { x: 340, y: 140 },
  small: { x: 540, y: 0 },
  medium: { x: 540, y: 100 },
  rag: { x: 540, y: 200 },
  large: { x: 540, y: 300 },
  verifier: { x: 730, y: 300 },
  confidence: { x: 920, y: 140 },
  answer: { x: 1100, y: 140 },
};

const EDGE_DEFS: Array<[PipelineNodeId, PipelineNodeId]> = [
  ["request", "analysis"],
  ["analysis", "route"],
  ["route", "small"],
  ["route", "medium"],
  ["route", "rag"],
  ["route", "large"],
  ["medium", "rag"],
  ["large", "verifier"],
  ["small", "confidence"],
  ["medium", "confidence"],
  ["rag", "confidence"],
  ["verifier", "confidence"],
  ["confidence", "answer"],
];

function statusLabel(status: NodeStatus) {
  if (status === "active") return "Running";
  if (status === "done") return "Done";
  if (status === "verified") return "Verified";
  if (status === "escalated") return "Escalated";
  if (status === "skipped") return "Skip";
  return "Idle";
}

function nodeChrome(status: NodeStatus) {
  switch (status) {
    case "active":
      return {
        border: "rgba(56,189,248,0.75)",
        bg: "rgba(14,165,233,0.18)",
        glow: "0 0 0 1px rgba(56,189,248,0.35), 0 12px 28px -16px rgba(56,189,248,0.7)",
        badge: "#7dd3fc",
      };
    case "done":
    case "verified":
      return {
        border: "rgba(52,211,153,0.65)",
        bg: "rgba(16,185,129,0.14)",
        glow: "0 10px 24px -18px rgba(16,185,129,0.7)",
        badge: "#6ee7b7",
      };
    case "escalated":
      return {
        border: "rgba(251,191,36,0.7)",
        bg: "rgba(245,158,11,0.14)",
        glow: "0 10px 24px -18px rgba(245,158,11,0.7)",
        badge: "#fcd34d",
      };
    case "skipped":
      return {
        border: "rgba(148,163,184,0.25)",
        bg: "rgba(15,23,42,0.35)",
        glow: "none",
        badge: "#94a3b8",
      };
    default:
      return {
        border: "rgba(255,255,255,0.12)",
        bg: "rgba(11,26,54,0.85)",
        glow: "none",
        badge: "#94a3b8",
      };
  }
}

function RouteFlowNode({ data }: NodeProps) {
  const d = data as RouteNodeData;
  const chrome = nodeChrome(d.status);
  return (
    <div
      className="min-w-[148px] rounded-xl border px-3 py-2.5 shadow-lg backdrop-blur-md"
      style={{
        borderColor: chrome.border,
        background: chrome.bg,
        boxShadow: chrome.glow,
        opacity: d.status === "skipped" ? 0.55 : 1,
      }}
    >
      <Handle
        type="target"
        position={Position.Left}
        className="!h-2 !w-2 !border-0 !bg-sky-300"
      />
      <div className="flex items-start justify-between gap-2">
        <p className="text-[13px] font-semibold tracking-tight text-white">
          {d.label}
        </p>
        <span
          className="text-[0.6rem] font-semibold tracking-[0.08em] uppercase"
          style={{ color: chrome.badge }}
        >
          {statusLabel(d.status)}
        </span>
      </div>
      <p className="mt-1 text-[0.65rem] leading-snug text-slate-400">{d.hint}</p>
      <div className="mt-2 flex items-center justify-between gap-2 text-[0.68rem] tabular-nums text-slate-300">
        <span>
          {typeof d.ms === "number" ? `${Math.round(d.ms)} ms` : "— ms"}
        </span>
        <span>
          {typeof d.cost === "number" ? `$${d.cost.toFixed(5)}` : "$—"}
        </span>
      </div>
      <Handle
        type="source"
        position={Position.Right}
        className="!h-2 !w-2 !border-0 !bg-sky-300"
      />
    </div>
  );
}

const nodeTypes = { routeNode: RouteFlowNode };

function edgeActive(
  source: PipelineNodeId,
  target: PipelineNodeId,
  statuses: Record<PipelineNodeId, NodeStatus>,
) {
  const lit = (s: NodeStatus) =>
    s === "active" ||
    s === "done" ||
    s === "verified" ||
    s === "escalated";
  return lit(statuses[source]) && statuses[target] !== "skipped";
}

export function LiveRouteFlow({
  statuses,
  timings = {},
  costs = {},
}: LiveRouteFlowProps) {
  const nodes: Node[] = useMemo(
    () =>
      GRAPH_NODES.map((id) => {
        const meta = pipelineNodeMeta[id];
        const pos = NODE_POS[id];
        return {
          id,
          type: "routeNode",
          position: pos,
          data: {
            label: meta.label,
            hint: meta.hint,
            status: statuses[id],
            ms: timings[id],
            cost: costs[id],
          } satisfies RouteNodeData,
          draggable: false,
          selectable: false,
        };
      }),
    [statuses, timings, costs],
  );

  const edges: Edge[] = useMemo(
    () =>
      EDGE_DEFS.map(([source, target]) => {
        const on = edgeActive(source, target, statuses);
        return {
          id: `${source}-${target}`,
          source,
          target,
          animated: on && statuses[target] === "active",
          style: {
            stroke: on ? "#38bdf8" : "rgba(148,163,184,0.25)",
            strokeWidth: on ? 2 : 1.25,
          },
          markerEnd: {
            type: MarkerType.ArrowClosed,
            width: 14,
            height: 14,
            color: on ? "#38bdf8" : "rgba(148,163,184,0.35)",
          },
        };
      }),
    [statuses],
  );

  return (
    <aside
      className="overflow-hidden rounded-2xl border border-white/10 bg-[#0b1a36]/85 shadow-[0_16px_40px_-28px_rgba(2,6,23,0.9)] backdrop-blur-xl"
      style={{ color: "#e2e8f0" }}
    >
      <div className="flex flex-wrap items-end justify-between gap-2 border-b border-white/10 px-4 py-3 sm:px-5">
        <div>
          <p
            className="text-xs font-semibold tracking-[0.1em] uppercase"
            style={{ color: "#94a3b8" }}
          >
            Live route graph
          </p>
          <p className="mt-1 text-sm" style={{ color: "#94a3b8" }}>
            React Flow DAG · time and cost on each hop
          </p>
        </div>
        <p
          className="text-[0.65rem] font-semibold tracking-[0.08em] uppercase"
          style={{ color: "#7dd3fc" }}
        >
          Async hops · fail-safe up
        </p>
      </div>

      <div className="h-[420px] w-full sm:h-[460px]">
        <ReactFlow
          nodes={nodes}
          edges={edges}
          nodeTypes={nodeTypes}
          fitView
          fitViewOptions={{ padding: 0.18 }}
          minZoom={0.45}
          maxZoom={1.4}
          panOnScroll
          zoomOnScroll
          nodesDraggable={false}
          nodesConnectable={false}
          elementsSelectable={false}
          proOptions={{ hideAttribution: true }}
        >
          <Background gap={18} size={1} color="rgba(148,163,184,0.12)" />
          <Controls
            showInteractive={false}
            className="!overflow-hidden !rounded-lg !border !border-white/15 !bg-[#020617]/85 !shadow-lg"
          />
        </ReactFlow>
      </div>
    </aside>
  );
}

/** Rough per-node USD used for offline simulation. */
export const OFFLINE_NODE_COSTS: Record<PipelineNodeId, number> = {
  request: 0,
  analysis: 0.000002,
  route: 0.000001,
  small: 0.00008,
  medium: 0.00016,
  rag: 0.000025,
  large: 0.00042,
  verifier: 0.00006,
  confidence: 0.000002,
  answer: 0,
};
