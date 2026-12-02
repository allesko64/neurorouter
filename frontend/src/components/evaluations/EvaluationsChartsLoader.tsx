"use client";

import dynamic from "next/dynamic";

const EvaluationsCharts = dynamic(
  () =>
    import("@/components/evaluations/EvaluationsCharts").then(
      (mod) => mod.EvaluationsCharts
    ),
  {
    ssr: false,
    loading: () => (
      <div className="mt-10 grid gap-6 lg:gap-8" aria-hidden>
        {[0, 1, 2].map((i) => (
          <div
            key={i}
            className="h-[22rem] animate-pulse rounded-[var(--radius-lg)] border border-border bg-white"
          />
        ))}
      </div>
    ),
  }
);

export function EvaluationsChartsLoader() {
  return <EvaluationsCharts />;
}
