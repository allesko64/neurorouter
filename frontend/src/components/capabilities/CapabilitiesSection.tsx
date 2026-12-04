"use client";

import type { ReactNode } from "react";
import {
  ArrowUpRight,
  BrainCircuit,
  CircleDollarSign,
  Route,
  Scale,
  ShieldAlert,
} from "lucide-react";
import Link from "next/link";
import { CardDeal, type DealCard } from "@/components/ui/card-deal";
import { capabilities, capabilitiesCopy } from "@/data/capabilities";
import { primaryCta } from "@/data/navigation";

const ICONS = {
  cost: CircleDollarSign,
  quality: ArrowUpRight,
  risk: ShieldAlert,
  explain: Scale,
  learn: BrainCircuit,
} as const;

function Rise({
  children,
  delay = 0,
  className = "",
}: {
  children: ReactNode;
  delay?: number;
  className?: string;
}) {
  return (
    <div
      className={className}
      style={{
        animation: `rh-rise 1.1s cubic-bezier(0.22, 1, 0.36, 1) ${delay}s both`,
      }}
    >
      <style>{`@keyframes rh-rise { from { opacity: 0; transform: translateY(28px); } } @media (prefers-reduced-motion: reduce) { @keyframes rh-rise { from { opacity: 0; } } }`}</style>
      {children}
    </div>
  );
}

function CapabilityFace({
  id,
  title,
  body,
  points,
}: (typeof capabilities)[number] & { index?: number }) {
  const Icon = ICONS[id as keyof typeof ICONS] ?? Route;
  const index = capabilities.findIndex((c) => c.id === id);
  const numeral = String(index + 1).padStart(2, "0");

  return (
    <div className="relative h-full w-full overflow-hidden bg-[var(--deal-bg,#fff)] text-[var(--deal-ink,#0a0a0b)] [container-type:size]">
      {/* Paper depth: soft wash + bottom weight */}
      <div
        className="pointer-events-none absolute inset-0"
        style={{
          background:
            "linear-gradient(165deg, color-mix(in srgb, var(--deal-ink,#0a0a0b) 4%, transparent) 0%, transparent 42%), linear-gradient(180deg, transparent 55%, color-mix(in srgb, var(--deal-ink,#0a0a0b) 5%, transparent) 100%)",
        }}
        aria-hidden
      />
      {/* Watermark numeral for depth */}
      <span
        className="pointer-events-none absolute -right-[2cqw] -bottom-[6cqw] font-[family-name:var(--font-space-grotesk)] text-[42cqw] leading-none font-semibold tracking-[-0.06em] select-none"
        style={{
          color: "var(--deal-ink, #0a0a0b)",
          opacity: 0.06,
        }}
        aria-hidden
      >
        {numeral}
      </span>

      <div className="relative flex h-full flex-col justify-between p-[5.5cqw]">
        <div className="flex items-start justify-between gap-[3cqw]">
          <span
            className="inline-flex h-[10cqw] w-[10cqw] items-center justify-center rounded-[2.4cqw]"
            style={{
              background:
                "linear-gradient(145deg, color-mix(in srgb, var(--deal-ink, #0a0a0b) 10%, transparent), color-mix(in srgb, var(--deal-ink, #0a0a0b) 4%, transparent))",
              boxShadow:
                "inset 0 0 0 1px color-mix(in srgb, var(--deal-ink, #0a0a0b) 12%, transparent)",
            }}
          >
            <Icon
              className="h-[5cqw] w-[5cqw]"
              strokeWidth={1.75}
              aria-hidden
            />
          </span>
          <div className="text-right">
            <span className="block text-[2.8cqw] font-semibold tracking-[0.16em] text-[var(--deal-mute,#6e6e73)] uppercase">
              {id}
            </span>
            <span
              className="mt-[1cqw] block font-[family-name:var(--font-space-grotesk)] text-[4.2cqw] font-semibold tracking-[-0.03em]"
              style={{ opacity: 0.28 }}
            >
              {numeral}
            </span>
          </div>
        </div>

        <div>
          <p
            className="max-w-[94%] font-[family-name:var(--font-space-grotesk)] text-[6.2cqw] leading-[1.08] font-semibold tracking-[-0.035em]"
            style={{
              textShadow:
                "0 1px 0 color-mix(in srgb, var(--deal-ink, #0a0a0b) 8%, transparent)",
            }}
          >
            {title}
          </p>
          <p className="mt-[2.6cqw] max-w-[90%] text-[3.35cqw] leading-[1.4] font-medium text-[var(--deal-mute,#6e6e73)]">
            {body}
          </p>
          <div
            className="mt-[3.2cqw] mb-[2.4cqw] h-px w-[18cqw]"
            style={{
              background:
                "linear-gradient(90deg, color-mix(in srgb, var(--deal-ink,#0a0a0b) 35%, transparent), transparent)",
            }}
            aria-hidden
          />
          <ul className="space-y-[1.6cqw]">
            {points.map((point) => (
              <li
                key={point}
                className="flex gap-[1.8cqw] text-[2.85cqw] leading-[1.35] text-[var(--deal-mute,#6e6e73)]"
              >
                <span
                  className="mt-[1.15cqw] h-[1.35cqw] w-[1.35cqw] shrink-0 rounded-full"
                  style={{
                    background: "var(--deal-ink, #0a0a0b)",
                    opacity: 0.45,
                    boxShadow:
                      "0 0 0 2px color-mix(in srgb, var(--deal-ink,#0a0a0b) 8%, transparent)",
                  }}
                  aria-hidden
                />
                <span>{point}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}

const CARDS: DealCard[] = capabilities.map((cap) => ({
  label: `${cap.title}: ${cap.body}`,
  content: <CapabilityFace {...cap} />,
}));

export function CapabilitiesSection() {
  return (
    <section id="capabilities" className="relative bg-[#040a26] text-white">
      <CardDeal
        cards={CARDS}
        columns={2}
        aspect={0.72}
        radius={22}
        length={2.5}
        tint="#2563eb"
        tintInk="#ffffff"
        curl={96}
        headroom={0.14}
        footroom={0.12}
      >
        <div className="absolute inset-0 bg-[#040a26]" />
        <div
          className="absolute inset-x-[-20%] bottom-0 h-[110svh]"
          style={{
            opacity: "calc(0.08 + var(--form) * 0.92)",
            translate: "0 calc((1 - var(--form)) * 18svh)",
          }}
        >
          <div className="absolute inset-0 bg-[radial-gradient(55%_62%_at_50%_100%,#dfe7ff_0%,#7d9bff_16%,#2f63ff_32%,#2563eb_46%,#1e3a8a_64%,#071547_82%,transparent_96%)]" />
        </div>
        <div
          className="absolute inset-x-0 bottom-0 h-[24svh] bg-[linear-gradient(180deg,rgba(255,255,255,0)_0%,rgba(255,255,255,0.1)_25%,rgba(255,255,255,0.4)_55%,rgba(255,255,255,0.85)_82%,#fff_100%)]"
          style={{ opacity: "clamp(0, (var(--form) - 0.6) * 2.5, 1)" }}
        />

        <div
          className="pointer-events-none absolute inset-0 z-0 flex items-center justify-center px-5 pb-[6svh] text-center"
          style={{
            // Fade eyebrow + title together; gone before cards finish landing
            opacity: "clamp(0, calc(1 - var(--p) * 18), 1)",
            translate: "0 calc(clamp(0, var(--p), 0.1) * -55svh)",
            filter: "blur(calc(clamp(0, var(--p), 0.1) * 56px))",
          }}
          aria-hidden
        >
          <Rise>
            <p className="text-xs font-semibold tracking-[0.14em] text-sky-200/80 uppercase">
              {capabilitiesCopy.eyebrow}
            </p>
            <h2 className="mt-4 max-w-3xl font-[family-name:var(--font-space-grotesk)] text-[clamp(2rem,5.4vw,3.75rem)] leading-[1.05] font-semibold tracking-[-0.035em] text-balance">
              <span className="block">{capabilitiesCopy.title}</span>
              <span className="mt-3 block text-[0.55em] font-medium tracking-[-0.02em] text-white/55">
                Scroll to deal the four capabilities.
              </span>
            </h2>
          </Rise>
        </div>
      </CardDeal>

      <div className="bg-white px-5 py-16 text-[#0a0a0b] sm:py-20">
        <div className="container-page flex flex-col items-center text-center">
          <p className="max-w-xl text-[clamp(1.35rem,3vw,2rem)] leading-[1.15] font-semibold tracking-[-0.025em]">
            All dealt.{" "}
            <span className="text-[#6e6e73]">Point at the grid to feel the light.</span>
          </p>
          <p className="mt-4 max-w-2xl text-sm leading-relaxed text-slate-600 sm:text-base">
            {capabilitiesCopy.description}
          </p>
          <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
            <Link href={primaryCta.href} className="btn-primary">
              {primaryCta.label}
            </Link>
            <Link href="/#how-it-works" className="btn-secondary">
              See how it works
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}
