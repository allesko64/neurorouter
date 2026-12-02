"use client";

import { useMemo } from "react";
import { useChartStable } from "@/components/charts/chart-context";

type SeriesSpec = {
  dataKey: string;
  /** Optional per-category fill override (e.g. NeuroRoute accent). */
  colorFor?: (strategy: string) => string | undefined;
  defaultColor?: string;
};

type BarValueLabelsProps = {
  series: SeriesSpec[];
  formatValue?: (value: number) => string;
  groupGap?: number;
};

function BarValueLabelsInner({
  series,
  formatValue = (v) => String(v),
  groupGap = 4,
}: BarValueLabelsProps) {
  const {
    data,
    yScale,
    barScale,
    bandWidth = 0,
    barXAccessor,
    innerHeight,
    lines,
    orientation,
  } = useChartStable();

  const labels = useMemo(() => {
    if (!barScale || !barXAccessor || orientation === "horizontal") {
      return [];
    }

    const seriesCount = Math.max(lines.length, series.length);
    const effectiveGroupGap = seriesCount > 1 ? groupGap : 0;
    const barWidth =
      seriesCount > 0
        ? (bandWidth - effectiveGroupGap * (seriesCount - 1)) / seriesCount
        : bandWidth;

    const zeroY = yScale(0) ?? innerHeight;
    const out: {
      key: string;
      x: number;
      y: number;
      text: string;
      fill: string;
    }[] = [];

    for (let seriesIndex = 0; seriesIndex < series.length; seriesIndex++) {
      const spec = series[seriesIndex];
      const lineIndex = lines.findIndex((line) => line.dataKey === spec.dataKey);
      const slot = lineIndex >= 0 ? lineIndex : seriesIndex;

      for (let i = 0; i < data.length; i++) {
        const d = data[i] as Record<string, unknown>;
        const value = d[spec.dataKey];
        if (typeof value !== "number") continue;

        const category = barXAccessor(d);
        const bandPos = barScale(category) ?? 0;
        const valuePos = yScale(value) ?? 0;
        const x =
          bandPos + slot * (barWidth + effectiveGroupGap) + barWidth / 2;
        const barTop = Math.min(valuePos, zeroY);
        const fill =
          spec.colorFor?.(category) ??
          spec.defaultColor ??
          "var(--chart-foreground-muted)";

        out.push({
          key: `${spec.dataKey}-${category}`,
          x,
          y: barTop - 6,
          text: formatValue(value),
          fill,
        });
      }
    }

    return out;
  }, [
    bandWidth,
    barScale,
    barXAccessor,
    data,
    formatValue,
    groupGap,
    innerHeight,
    lines,
    orientation,
    series,
    yScale,
  ]);

  return (
    <g className="bar-value-labels" aria-hidden>
      {labels.map((label) => (
        <text
          key={label.key}
          x={label.x}
          y={label.y}
          textAnchor="middle"
          dominantBaseline="auto"
          fill={label.fill}
          style={{ fontSize: "10px", fontWeight: 600 }}
        >
          {label.text}
        </text>
      ))}
    </g>
  );
}

export function BarValueLabels(props: BarValueLabelsProps) {
  return <BarValueLabelsInner {...props} />;
}

BarValueLabels.displayName = "BarValueLabels";
(BarValueLabels as typeof BarValueLabels & { __isPostOverlay?: boolean }).__isPostOverlay =
  true;
