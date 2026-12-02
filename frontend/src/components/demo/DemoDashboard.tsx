"use client";

import { useEffect, useMemo, useState } from "react";
import {
  loadBenchmarkResults,
  STRATEGY_LABELS,
  type BenchmarkResults,
  type ParetoPoint,
} from "@/data/benchmark";

function pct(n: number) {
  return `${(n * 100).toFixed(1)}%`;
}

function usd(n: number) {
  if (n < 0.001) return `$${n.toFixed(6)}`;
  return `$${n.toFixed(4)}`;
}

function ms(n: number) {
  return `${Math.round(n)} ms`;
}

function labelStrategy(name: string) {
  if (STRATEGY_LABELS[name]) return STRATEGY_LABELS[name];
  if (name.startsWith("neuroroute_budget_")) {
    return `NeuroRoute · budget ${name.replace("neuroroute_budget_", "")}`;
  }
  return name;
}

function ParetoChart({ points }: { points: ParetoPoint[] }) {
  const width = 560;
  const height = 260;
  const pad = { t: 20, r: 20, b: 40, l: 48 };
  const innerW = width - pad.l - pad.r;
  const innerH = height - pad.t - pad.b;

  const xs = points.map((p) => p.mean_cost);
  const ys = points.map((p) => p.accuracy);
  const minX = Math.min(...xs) * 0.85;
  const maxX = Math.max(...xs) * 1.08;
  const minY = Math.min(...ys) * 0.96;
  const maxY = Math.max(...ys) * 1.03;

  const x = (v: number) => pad.l + ((v - minX) / (maxX - minX)) * innerW;
  const y = (v: number) => pad.t + (1 - (v - minY) / (maxY - minY)) * innerH;

  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="h-auto w-full">
      <line
        x1={pad.l}
        y1={pad.t}
        x2={pad.l}
        y2={height - pad.b}
        stroke="rgba(255,255,255,0.18)"
      />
      <line
        x1={pad.l}
        y1={height - pad.b}
        x2={width - pad.r}
        y2={height - pad.b}
        stroke="rgba(255,255,255,0.18)"
      />
      <text
        x={pad.l}
        y={14}
        fill="rgba(226,232,240,0.7)"
        fontSize="11"
      >
        Accuracy
      </text>
      <text
        x={width - pad.r}
        y={height - 10}
        textAnchor="end"
        fill="rgba(226,232,240,0.7)"
        fontSize="11"
      >
        Mean cost →
      </text>
      {points.map((p) => {
        const neuro = p.name.includes("neuroroute");
        return (
          <g key={p.name}>
            <circle
              cx={x(p.mean_cost)}
              cy={y(p.accuracy)}
              r={neuro ? 7 : 5.5}
              fill={neuro ? "#38bdf8" : "#94a3b8"}
              stroke={neuro ? "#e0f2fe" : "rgba(255,255,255,0.35)"}
              strokeWidth={neuro ? 1.5 : 1}
            />
            <text
              x={x(p.mean_cost) + 8}
              y={y(p.accuracy) - 8}
              fill="rgba(226,232,240,0.85)"
              fontSize="10"
            >
              {labelStrategy(p.name)}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

function ShareBars({ share }: { share: Record<string, number> }) {
  const rows = [
    { id: "1", label: "Route 1", color: "#34d399" },
    { id: "2", label: "Route 2", color: "#38bdf8" },
    { id: "3", label: "Route 3", color: "#818cf8" },
  ];
  return (
    <div className="space-y-3">
      {rows.map((row) => {
        const value = share[row.id] ?? 0;
        return (
          <div key={row.id}>
            <div className="mb-1 flex justify-between text-xs">
              <span style={{ color: "#cbd5e1" }}>{row.label}</span>
              <span className="tabular-nums" style={{ color: "#e2e8f0" }}>
                {pct(value)}
              </span>
            </div>
            <div className="h-2.5 overflow-hidden rounded-full bg-white/10">
              <div
                className="h-full rounded-full"
                style={{
                  width: `${Math.max(value * 100, 2)}%`,
                  background: row.color,
                }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}

const panel =
  "rounded-2xl border border-white/10 bg-[#0b1a36]/80 p-5 text-slate-200 shadow-[0_16px_40px_-28px_rgba(2,6,23,0.9)] backdrop-blur-xl";

export function DemoDashboard() {
  const [data, setData] = useState<BenchmarkResults | null>(null);
  const [source, setSource] = useState<"api" | "static" | "loading" | "error">(
    "loading",
  );
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    void loadBenchmarkResults()
      .then((res) => {
        if (cancelled) return;
        setData(res.data);
        setSource(res.source);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setSource("error");
        setError(err instanceof Error ? err.message : "Failed to load");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const locked = data?.strategies.locked_test;
  const tableRows = useMemo(() => {
    if (!locked) return [];
    const order = [
      "always_small",
      "always_medium",
      "always_large",
      "neuroroute",
    ];
    return order
      .filter((k) => locked[k])
      .map((k) => ({ key: k, ...locked[k] }));
  }, [locked]);

  const groupRows = useMemo(() => {
    if (!data?.per_group) return [];
    const neuro = data.per_group.locked_test_neuroroute ?? {};
    const baselines = data.per_group.baselines_locked ?? {};
    const groups = Object.keys(neuro);
    return groups.map((group) => ({
      group,
      small: baselines.always_small?.[group],
      medium: baselines.always_medium?.[group],
      large: baselines.always_large?.[group],
      neuro: neuro[group],
    }));
  }, [data]);

  return (
    <section className="space-y-5 pt-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p
            className="text-xs font-semibold tracking-[0.12em] uppercase"
            style={{ color: "#94a3b8" }}
          >
            Benchmark dashboard
          </p>
          <h2
            className="mt-2 font-[family-name:var(--font-space-grotesk)] text-2xl font-semibold tracking-tight text-white sm:text-3xl"
            style={{ color: "#ffffff" }}
          >
            Saved results · Phase 13.6
          </h2>
          <p className="mt-2 max-w-2xl text-sm" style={{ color: "#94a3b8" }}>
            Pareto, strategy table, route share, p95 latency and accuracy by
            group — loaded from the API when available, otherwise the frozen
            JSON.
          </p>
        </div>
        <p
          className="rounded-full border px-3 py-1 text-xs font-semibold"
          style={{
            borderColor: "rgba(255,255,255,0.15)",
            color: "#e2e8f0",
            background: "rgba(255,255,255,0.05)",
          }}
        >
          {source === "loading"
            ? "Loading…"
            : source === "api"
              ? "Live API results"
              : source === "static"
                ? "Offline saved JSON"
                : "Unavailable"}
        </p>
      </div>

      {error ? (
        <p className="rounded-xl border border-red-400/30 bg-red-500/10 px-3 py-2 text-sm text-red-200">
          {error}
        </p>
      ) : null}

      {!data ? (
        <div className={`${panel} animate-pulse`}>
          <div className="h-40 rounded-xl bg-white/5" />
        </div>
      ) : (
        <>
          <p className="text-sm leading-relaxed" style={{ color: "#cbd5e1" }}>
            {data.headline}
          </p>

          <div className="grid gap-4 xl:grid-cols-[minmax(0,1.2fr)_minmax(0,0.8fr)]">
            <div className={panel}>
              <p
                className="text-xs font-semibold tracking-[0.1em] uppercase"
                style={{ color: "#94a3b8" }}
              >
                Pareto · cost vs accuracy
              </p>
              <div className="mt-3">
                <ParetoChart points={data.pareto} />
              </div>
            </div>

            <div className={panel}>
              <p
                className="text-xs font-semibold tracking-[0.1em] uppercase"
                style={{ color: "#94a3b8" }}
              >
                Route share (NeuroRoute · locked)
              </p>
              <div className="mt-4">
                <ShareBars
                  share={
                    data.strategies.locked_test.neuroroute?.route_share ??
                    data.routes.share
                  }
                />
              </div>
              <dl className="mt-6 grid grid-cols-2 gap-3 text-sm">
                <div>
                  <dt style={{ color: "#64748b" }}>p95 NeuroRoute</dt>
                  <dd className="font-semibold tabular-nums text-sky-100">
                    {ms(
                      data.strategies.locked_test.neuroroute?.p95_latency_ms ??
                        0,
                    )}
                  </dd>
                </div>
                <div>
                  <dt style={{ color: "#64748b" }}>p95 always-large</dt>
                  <dd className="font-semibold tabular-nums text-slate-100">
                    {ms(
                      data.strategies.locked_test.always_large?.p95_latency_ms ??
                        0,
                    )}
                  </dd>
                </div>
                <div>
                  <dt style={{ color: "#64748b" }}>Router overhead p50</dt>
                  <dd className="font-semibold tabular-nums text-slate-100">
                    {ms(data.routes.overhead_ms.p50)}
                  </dd>
                </div>
                <div>
                  <dt style={{ color: "#64748b" }}>Locked n</dt>
                  <dd className="font-semibold tabular-nums text-slate-100">
                    {data.n_locked}
                  </dd>
                </div>
              </dl>
            </div>
          </div>

          <div className={panel}>
            <p
              className="text-xs font-semibold tracking-[0.1em] uppercase"
              style={{ color: "#94a3b8" }}
            >
              Results table · locked test
            </p>
            <div className="mt-4 overflow-x-auto">
              <table className="w-full min-w-[560px] border-collapse text-left text-sm">
                <thead>
                  <tr className="border-b border-white/10 text-xs uppercase tracking-[0.08em]" style={{ color: "#94a3b8" }}>
                    <th className="py-2 pr-3 font-semibold">Strategy</th>
                    <th className="py-2 pr-3 font-semibold">Accuracy</th>
                    <th className="py-2 pr-3 font-semibold">Mean cost</th>
                    <th className="py-2 pr-3 font-semibold">p50</th>
                    <th className="py-2 font-semibold">p95</th>
                  </tr>
                </thead>
                <tbody>
                  {tableRows.map((row) => {
                    const isNeuro = row.key === "neuroroute";
                    return (
                      <tr
                        key={row.key}
                        className="border-b border-white/5"
                        style={{
                          color: isNeuro ? "#e0f2fe" : "#e2e8f0",
                          fontWeight: isNeuro ? 600 : 400,
                        }}
                      >
                        <td className="py-2.5 pr-3">
                          {labelStrategy(row.key)}
                        </td>
                        <td className="py-2.5 pr-3 tabular-nums">
                          {pct(row.accuracy)}
                        </td>
                        <td className="py-2.5 pr-3 tabular-nums">
                          {usd(row.mean_cost)}
                        </td>
                        <td className="py-2.5 pr-3 tabular-nums">
                          {ms(row.p50_latency_ms)}
                        </td>
                        <td className="py-2.5 tabular-nums">
                          {ms(row.p95_latency_ms)}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>

          <div className={panel}>
            <p
              className="text-xs font-semibold tracking-[0.1em] uppercase"
              style={{ color: "#94a3b8" }}
            >
              Accuracy by group · locked test
            </p>
            <div className="mt-4 overflow-x-auto">
              <table className="w-full min-w-[640px] border-collapse text-left text-sm">
                <thead>
                  <tr
                    className="border-b border-white/10 text-xs uppercase tracking-[0.08em]"
                    style={{ color: "#94a3b8" }}
                  >
                    <th className="py-2 pr-3 font-semibold">Group</th>
                    <th className="py-2 pr-3 font-semibold">Always-small</th>
                    <th className="py-2 pr-3 font-semibold">Always-medium</th>
                    <th className="py-2 pr-3 font-semibold">Always-large</th>
                    <th className="py-2 font-semibold">NeuroRoute</th>
                  </tr>
                </thead>
                <tbody>
                  {groupRows.map((row) => (
                    <tr
                      key={row.group}
                      className="border-b border-white/5"
                      style={{ color: "#e2e8f0" }}
                    >
                      <td className="py-2.5 pr-3 capitalize">{row.group}</td>
                      <td className="py-2.5 pr-3 tabular-nums">
                        {row.small != null ? pct(row.small) : "—"}
                      </td>
                      <td className="py-2.5 pr-3 tabular-nums">
                        {row.medium != null ? pct(row.medium) : "—"}
                      </td>
                      <td className="py-2.5 pr-3 tabular-nums">
                        {row.large != null ? pct(row.large) : "—"}
                      </td>
                      <td
                        className="py-2.5 font-semibold tabular-nums"
                        style={{ color: "#7dd3fc" }}
                      >
                        {row.neuro != null ? pct(row.neuro) : "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="mt-4 text-xs leading-relaxed" style={{ color: "#64748b" }}>
              {data.disclaimer}
            </p>
          </div>
        </>
      )}
    </section>
  );
}
