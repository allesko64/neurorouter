"use client";

import type { ReactNode } from "react";
import { Bar } from "@/components/charts/bar";
import { BarChart } from "@/components/charts/bar-chart";
import { BarXAxis } from "@/components/charts/bar-x-axis";
import { Grid } from "@/components/charts/grid";
import {
  Legend,
  LegendItem,
  LegendLabel,
  LegendMarker,
} from "@/components/charts/legend";
import { ChartTooltip } from "@/components/charts/tooltip";
import { YAxis } from "@/components/charts/y-axis";
import { BarValueLabels } from "@/components/evaluations/BarValueLabels";
import { BaselineLabel } from "@/components/evaluations/BaselineLabel";
import { NeuroRouteAccentBars } from "@/components/evaluations/NeuroRouteAccentBars";
import { NeuroRouteColumnGlow } from "@/components/evaluations/NeuroRouteColumnGlow";
import { chartSeriesColors } from "@/data/evaluations";

export type StrategyChartRow = {
  strategy: string;
  hard: number;
  soft: number;
};

type StrategyGroupedChartProps = {
  title: string;
  subtitle: string;
  yAxisLabel: string;
  data: readonly StrategyChartRow[] | StrategyChartRow[];
  hardLegend: string;
  softLegend: string;
  valueStyle?: "decimal" | "integer";
  showBaseline?: boolean;
  footer?: ReactNode;
};

function formatChartValue(value: number, style: "decimal" | "integer") {
  if (style === "integer") {
    return String(Math.round(value));
  }
  return Number.isInteger(value)
    ? String(value)
    : value.toFixed(1).replace(/\.0$/, "");
}

export function StrategyGroupedChart({
  title,
  subtitle,
  yAxisLabel,
  data,
  hardLegend,
  softLegend,
  valueStyle = "decimal",
  showBaseline = false,
  footer,
}: StrategyGroupedChartProps) {
  const rows = data as StrategyChartRow[];
  const formatValue = (value: number) => formatChartValue(value, valueStyle);

  const legendItems = [
    { label: hardLegend, value: 1, color: chartSeriesColors.hard },
    { label: softLegend, value: 1, color: chartSeriesColors.soft },
    {
      label: "NeuroRoute",
      value: 1,
      color: chartSeriesColors.neuroHard,
    },
  ];

  return (
    <article className="evaluations-chart-card flex flex-col rounded-[var(--radius-lg)] border border-border bg-white p-5 sm:p-6">
      <header className="mb-4">
        <h3 className="text-lg font-semibold tracking-tight text-text sm:text-xl">
          {title}
        </h3>
        <p className="mt-1.5 max-w-2xl text-sm text-text-muted">{subtitle}</p>
      </header>

      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <p className="text-xs font-medium uppercase tracking-[0.06em] text-text-muted">
          {yAxisLabel}
        </p>
        <Legend
          items={legendItems}
          className="flex-row flex-wrap items-center gap-x-4 gap-y-2"
        >
          <LegendItem className="flex items-center gap-2">
            <LegendMarker className="h-2 w-2 rounded-sm" />
            <LegendLabel className="text-xs text-text-muted" />
          </LegendItem>
        </Legend>
      </div>

      <div className="evaluations-chart-frame w-full">
        <BarChart
          data={rows}
          xDataKey="strategy"
          aspectRatio="2.35 / 1"
          barGap={0.42}
          margin={{
            top: 22,
            right: 12,
            bottom: 30,
            left: showBaseline ? 44 : 32,
          }}
          className="w-full max-w-3xl mx-auto"
        >
          <NeuroRouteColumnGlow />
          <Grid
            horizontal
            stroke="var(--chart-grid)"
            strokeOpacity={0.9}
            strokeDasharray="3,6"
            fadeHorizontal
            {...(showBaseline
              ? {
                  highlightRowValues: [100],
                  highlightRowStroke: "var(--chart-foreground-muted)",
                  highlightRowStrokeDasharray: "5,5",
                  highlightRowStrokeWidth: 1.25,
                  highlightRowStrokeOpacity: 0.85,
                }
              : {})}
          />
          <Bar
            dataKey="hard"
            fill={chartSeriesColors.hard}
            lineCap={3}
            groupGap={6}
          />
          <Bar
            dataKey="soft"
            fill={chartSeriesColors.soft}
            lineCap={3}
            groupGap={6}
          />
          <NeuroRouteAccentBars groupGap={6} lineCap={3} />
          <BarValueLabels
            groupGap={6}
            series={[
              {
                dataKey: "hard",
                colorFor: (s) =>
                  s === "NeuroRoute"
                    ? chartSeriesColors.neuroHard
                    : "var(--chart-foreground-muted)",
              },
              {
                dataKey: "soft",
                colorFor: (s) =>
                  s === "NeuroRoute"
                    ? chartSeriesColors.neuroSoft
                    : "var(--chart-foreground-muted)",
              },
            ]}
            formatValue={formatValue}
          />
          {showBaseline ? <BaselineLabel /> : null}
          <YAxis
            formatValue={(v) =>
              showBaseline ? `${Math.round(v)}%` : `${Math.round(v)}`
            }
          />
          <BarXAxis showAllLabels />
          <ChartTooltip showDatePill={false} showDots={false} />
        </BarChart>
      </div>

      {footer ? <div className="mt-4">{footer}</div> : null}
    </article>
  );
}
