"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { NeuroMark } from "@/components/layout/NeuroMark";
import { SocialPill } from "@/components/layout/SocialPill";
import { primaryCta, primaryNav } from "@/data/navigation";

export function Footer() {
  const pathname = usePathname();
  const dark = pathname === "/demo";

  return (
    <footer className={dark ? "demo-footer" : "border-t border-border bg-background-soft"}>
      <div className="container-page py-12 sm:py-14">
        <div className="grid gap-10 md:grid-cols-[minmax(0,1.2fr)_repeat(2,minmax(0,1fr))]">
          <div>
            <Link href="/#product" className="inline-flex items-center gap-2.5">
              <NeuroMark
                className={dark ? "h-7 w-7 text-sky-200" : "h-7 w-7"}
                title=""
              />
              <span
                className={[
                  "font-[family-name:var(--font-space-grotesk)] text-lg font-semibold tracking-tight",
                  dark ? "text-white" : "text-text",
                ].join(" ")}
                style={dark ? { color: "#ffffff" } : undefined}
              >
                NEURO
              </span>
            </Link>
            <p
              className={[
                "mt-3 max-w-sm text-sm leading-relaxed",
                dark ? "text-white/70" : "text-text-muted",
              ].join(" ")}
              style={dark ? { color: "rgba(255,255,255,0.72)" } : undefined}
            >
              The right model. Every request. Close to big-model accuracy at a
              fraction of the cost — without under-routing risky questions.
            </p>
          </div>

          <div>
            <p
              className={[
                "text-xs font-semibold tracking-[0.1em] uppercase",
                dark ? "text-white/55" : "text-text-muted",
              ].join(" ")}
              style={dark ? { color: "rgba(255,255,255,0.55)" } : undefined}
            >
              Product
            </p>
            <ul className="mt-3 space-y-2">
              {primaryNav
                .filter(
                  (item): item is Extract<typeof item, { kind: "hash" }> =>
                    item.kind === "hash",
                )
                .map((item) => (
                  <li key={item.label}>
                    <Link
                      href={item.href}
                      className={[
                        "text-sm transition-colors",
                        dark
                          ? "text-white/85 hover:text-white"
                          : "text-text hover:text-primary",
                      ].join(" ")}
                      style={dark ? { color: "rgba(255,255,255,0.85)" } : undefined}
                    >
                      {item.label}
                    </Link>
                  </li>
                ))}
            </ul>
          </div>

          <div>
            <p
              className={[
                "text-xs font-semibold tracking-[0.1em] uppercase",
                dark ? "text-white/55" : "text-text-muted",
              ].join(" ")}
              style={dark ? { color: "rgba(255,255,255,0.55)" } : undefined}
            >
              Try it
            </p>
            <ul className="mt-3 space-y-2">
              <li>
                <Link
                  href={primaryCta.href}
                  className={[
                    "text-sm transition-colors",
                    dark
                      ? "text-white/85 hover:text-white"
                      : "text-text hover:text-primary",
                  ].join(" ")}
                  style={dark ? { color: "rgba(255,255,255,0.85)" } : undefined}
                >
                  {primaryCta.label}
                </Link>
              </li>
              <li>
                <Link
                  href="/#evaluations"
                  className={[
                    "text-sm transition-colors",
                    dark
                      ? "text-white/85 hover:text-white"
                      : "text-text hover:text-primary",
                  ].join(" ")}
                  style={dark ? { color: "rgba(255,255,255,0.85)" } : undefined}
                >
                  Benchmark results
                </Link>
              </li>
            </ul>
          </div>
        </div>

        <div
          className={[
            "mt-10 flex flex-col gap-4 border-t pt-6 text-xs sm:flex-row sm:items-center sm:justify-between",
            dark
              ? "border-white/15 text-white/55"
              : "border-border text-text-muted",
          ].join(" ")}
          style={dark ? { color: "rgba(255,255,255,0.55)" } : undefined}
        >
          <p>© 2026 NeuroRoute · NEURO</p>
          <SocialPill tone={dark ? "demo" : "solid"} />
        </div>
      </div>
    </footer>
  );
}
