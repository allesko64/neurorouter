import { apiBaseUrl } from "@/data/demo";

export type StrategyStats = {
  accuracy: number;
  mean_cost: number;
  p50_latency_ms: number;
  p95_latency_ms: number;
  route_share?: Record<string, number>;
  optimality?: number;
};

export type ParetoPoint = {
  name: string;
  mean_cost: number;
  accuracy: number;
  budget?: number;
};

export type BenchmarkResults = {
  title: string;
  frozen_version: string;
  disclaimer: string;
  headline: string;
  n_locked: number;
  n_live: number;
  strategies: {
    locked_test: Record<string, StrategyStats>;
    development_set: Record<string, StrategyStats>;
  };
  pareto: ParetoPoint[];
  per_group: {
    locked_test_neuroroute: Record<string, number>;
    baselines_locked?: Record<string, Record<string, number>>;
    development_set_neuroroute?: Record<string, number>;
  };
  routes: {
    share: Record<string, number>;
    accuracy_per_route: Record<string, number>;
    overhead_ms: { p50: number; p99: number; n: number };
  };
  risk_floor?: {
    risk_route_rate: Record<string, number>;
    false_alarm_rate: Record<string, number>;
  };
};

export const STRATEGY_LABELS: Record<string, string> = {
  always_small: "Always-small",
  always_medium: "Always-medium",
  always_large: "Always-large",
  neuroroute: "NeuroRoute",
};

export async function loadBenchmarkResults(): Promise<{
  data: BenchmarkResults;
  source: "api" | "static";
}> {
  try {
    const res = await fetch(`${apiBaseUrl}/benchmark/results`, {
      signal: AbortSignal.timeout(2500),
    });
    if (res.ok) {
      const data = (await res.json()) as BenchmarkResults;
      if (data?.strategies?.locked_test) {
        return { data, source: "api" };
      }
    }
  } catch {
    // fall through to static file
  }

  const res = await fetch("/benchmark_results.json");
  if (!res.ok) {
    throw new Error("Could not load benchmark results");
  }
  const data = (await res.json()) as BenchmarkResults;
  return { data, source: "static" };
}
