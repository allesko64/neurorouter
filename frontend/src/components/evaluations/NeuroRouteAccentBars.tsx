"use client";

import { useMemo } from "react";
import { useChartStable } from "@/components/charts/chart-context";
import { chartSeriesColors } from "@/data/evaluations";

type NeuroRouteAccentBarsProps = {
  hardKey?: string;
  softKey?: string;
  groupGap?: number;
  lineCap?: number;
  highlightCategory?: string;
};

function NeuroRouteAccentBarsInner({
  hardKey = "hard",
  softKey = "soft",
  groupGap = 4,
  lineCap = 4,
  highlightCategory = "NeuroRoute",
}: NeuroRouteAccentBarsProps) {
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

  const bars = useMemo(() => {
    if (!barScale || !barXAccessor || orientation === "horizontal") {
      return [];
    }

    const seriesCount = lines.length;
    const effectiveGroupGap = seriesCount > 1 ? groupGap : 0;
    const barWidth =
      seriesCount > 0
        ? (bandWidth - effectiveGroupGap * (seriesCount - 1)) / seriesCount
        : bandWidth;
    const zeroY = yScale(0) ?? innerHeight;

    const specs = [
      { dataKey: hardKey, fill: chartSeriesColors.neuroHard },
      { dataKey: softKey, fill: chartSeriesColors.neuroSoft },
    ] as const;

    const out: {
      key: string;
      x: number;
      y: number;
      width: number;
      height: number;
      fill: string;
      rx: number;
    }[] = [];

    for (const spec of specs) {
      const seriesIndex = lines.findIndex((line) => line.dataKey === spec.dataKey);
      if (seriesIndex < 0) continue;

      for (let i = 0; i < data.length; i++) {
        const d = data[i] as Record<string, unknown>;
        const category = barXAccessor(d);
        if (category !== highlightCategory) continue;

        const value = d[spec.dataKey];
        if (typeof value !== "number") continue;

        const bandPos = barScale(category) ?? 0;
        const valuePos = yScale(value) ?? 0;
        const height = Math.abs(zeroY - valuePos);
        const y = Math.min(valuePos, zeroY);
        const x = bandPos + seriesIndex * (barWidth + effectiveGroupGap);

        out.push({
          key: `${spec.dataKey}-${category}`,
          x,
          y,
          width: barWidth,
          height,
          fill: spec.fill,
          rx: lineCap,
        });
      }
    }

    return out;
  }, [
    bandWidth,
    barScale,
    barXAccessor,
    data,
    groupGap,
    hardKey,
    highlightCategory,
    innerHeight,
    lineCap,
    lines,
    orientation,
    softKey,
    yScale,
  ]);

  return (
    <g className="neuroroute-accent-bars" aria-hidden>
      {bars.map((bar) => (
        <rect
          key={bar.key}
          x={bar.x}
          y={bar.y}
          width={bar.width}
          height={bar.height}
          rx={bar.rx}
          ry={bar.rx}
          fill={bar.fill}
        />
      ))}
    </g>
  );
}

export function NeuroRouteAccentBars(props: NeuroRouteAccentBarsProps) {
  return <NeuroRouteAccentBarsInner {...props} />;
}

NeuroRouteAccentBars.displayName = "NeuroRouteAccentBars";
(
  NeuroRouteAccentBars as typeof NeuroRouteAccentBars & {
    __isPostOverlay?: boolean;
  }
).__isPostOverlay = true;
