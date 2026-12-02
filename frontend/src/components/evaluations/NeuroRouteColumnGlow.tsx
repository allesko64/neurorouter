"use client";

import { useMemo } from "react";
import { useChartStable } from "@/components/charts/chart-context";

type NeuroRouteColumnGlowProps = {
  category?: string;
};

function NeuroRouteColumnGlowInner({
  category = "NeuroRoute",
}: NeuroRouteColumnGlowProps) {
  const { barScale, bandWidth = 0, innerHeight, orientation } = useChartStable();

  const rect = useMemo(() => {
    if (!barScale || orientation === "horizontal") return null;
    const x = barScale(category);
    if (x == null) return null;
    const pad = Math.max(4, bandWidth * 0.08);
    return {
      x: x - pad,
      width: bandWidth + pad * 2,
      height: innerHeight,
    };
  }, [bandWidth, barScale, category, innerHeight, orientation]);

  if (!rect) return null;

  return (
    <rect
      x={rect.x}
      y={0}
      width={rect.width}
      height={rect.height}
      rx={10}
      fill="color-mix(in srgb, #2563eb 8%, transparent)"
      aria-hidden
    />
  );
}

export function NeuroRouteColumnGlow(props: NeuroRouteColumnGlowProps) {
  return <NeuroRouteColumnGlowInner {...props} />;
}

/* Render in the underlay layer (behind bars) via chart child classification. */
NeuroRouteColumnGlow.displayName = "ReferenceArea";
