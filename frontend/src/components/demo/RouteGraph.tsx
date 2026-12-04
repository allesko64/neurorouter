import type { NodeStatus, PipelineNodeId } from "@/data/routing-presets";

/** Ordered DAG nodes for the interactive demo executor. */
export const GRAPH_NODES: PipelineNodeId[] = [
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

export function emptyGraphStatuses(): Record<PipelineNodeId, NodeStatus> {
  return Object.fromEntries(GRAPH_NODES.map((id) => [id, "idle"])) as Record<
    PipelineNodeId,
    NodeStatus
  >;
}
