"use client";

import { StrategyGroupedChart } from "@/components/evaluations/StrategyGroupedChart";
import {
  accuracyByStrategy,
  costPerQuery,
  costVsLarge,
  logicMathAccuracy,
  STRATEGIES,
} from "@/data/evaluations";

function formatUsd(value: number) {
  return `$${value.toFixed(6)}`;
}

function CostPerQueryFooter() {
  return (
    <div className="rounded-[var(--radius-md)] bg-background-soft/80 px-3 py-3 text-xs leading-relaxed text-text-muted sm:px-4">
      <p className="font-medium text-text">Cost per query</p>
      <p className="mt-1.5">
        Hard test:{" "}
        {costPerQuery.hard.map((v, i) => (
          <span key={`hard-${STRATEGIES[i]}`}>
            {i > 0 ? ", " : ""}
            <span className="tabular-nums">{formatUsd(v)}</span>
          </span>
        ))}
      </p>
      <p className="mt-1">
        Dev set:{" "}
        {costPerQuery.soft.map((v, i) => (
          <span key={`soft-${STRATEGIES[i]}`}>
            {i > 0 ? ", " : ""}
            <span className="tabular-nums">{formatUsd(v)}</span>
          </span>
        ))}
      </p>
      <p className="mt-2 text-[11px] text-text-muted/80">
        Order: {STRATEGIES.join(" · ")}
      </p>
    </div>
  );
}

export function EvaluationsCharts() {
  return (
    <div className="mt-10 grid gap-6 lg:gap-8">
      <StrategyGroupedChart
        title="Accuracy by strategy"
        subtitle="NeuroRoute is best on the hard test and ties always-large on the dev set."
        yAxisLabel="Accuracy (%)"
        data={accuracyByStrategy}
        hardLegend="Hard test (n = 138)"
        softLegend="Dev set (n ≈ 280)"
      />

      <StrategyGroupedChart
        title="Cost compared to always-large"
        subtitle="NeuroRoute costs 81% of large on the hard test and 63% on the dev set."
        yAxisLabel="Cost vs large (%)"
        data={costVsLarge}
        hardLegend="Hard test"
        softLegend="Dev set"
        valueStyle="integer"
        showBaseline
        footer={<CostPerQueryFooter />}
      />

      <StrategyGroupedChart
        title="Logic and Maths accuracy"
        subtitle="NeuroRoute is first on both."
        yAxisLabel="Accuracy (%)"
        data={logicMathAccuracy}
        hardLegend="Logic (BBH)"
        softLegend="Maths (AIME)"
      />
    </div>
  );
}
