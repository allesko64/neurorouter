"use client";

import { useChartStable } from "@/components/charts/chart-context";

type BaselineLabelProps = {
  value?: number;
  label?: string;
};

function BaselineLabelInner({
  value = 100,
  label = "Always-large (baseline)",
}: BaselineLabelProps) {
  const { yScale, innerWidth } = useChartStable();
  const y = yScale(value);
  if (y == null || !Number.isFinite(y)) return null;

  return (
    <g aria-hidden>
      <text
        x={innerWidth - 4}
        y={y - 6}
        textAnchor="end"
        fill="var(--chart-foreground-muted)"
        style={{ fontSize: "10px", fontWeight: 500 }}
      >
        {label}
      </text>
      {/* Keep label clear of chart margin math for screen readers */}
      <title>{`${label} at ${value}%`}</title>
    </g>
  );
}

export function BaselineLabel(props: BaselineLabelProps) {
  return <BaselineLabelInner {...props} />;
}

BaselineLabel.displayName = "BaselineLabel";
(BaselineLabel as typeof BaselineLabel & { __isPostOverlay?: boolean }).__isPostOverlay =
  true;
