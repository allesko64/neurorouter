import { CapabilitiesSection } from "@/components/capabilities/CapabilitiesSection";
import { EvaluationsSection } from "@/components/evaluations/EvaluationsSection";
import { HeroSection } from "@/components/hero/HeroSection";
import { HowItWorksSection } from "@/components/how-it-works/HowItWorksSection";
import { HowToUseSection } from "@/components/how-to-use/HowToUseSection";
import { PageShell } from "@/components/layout/PageShell";
import { SectionContainer } from "@/components/layout/SectionContainer";
import { primaryCta } from "@/data/navigation";
import Link from "next/link";

export default function Home() {
  return (
    <PageShell>
      <main>
        <HeroSection />

        <HowToUseSection />

        <EvaluationsSection />

        <HowItWorksSection />

        <CapabilitiesSection />

        <SectionContainer id="cta" className="bg-background-soft pb-[var(--section-pad-y)]">
          <div className="relative overflow-hidden rounded-[var(--radius-xl)] bg-primary px-6 py-10 text-white sm:px-10 sm:py-14">
            <div
              className="pointer-events-none absolute inset-0 opacity-40"
              style={{
                backgroundImage:
                  "radial-gradient(ellipse 70% 80% at 85% 20%, rgba(255,255,255,0.22), transparent 55%), radial-gradient(ellipse 50% 60% at 10% 90%, rgba(14,165,233,0.35), transparent 50%)",
              }}
              aria-hidden
            />
            <div className="relative">
              <p className="text-xs font-semibold tracking-[0.12em] text-blue-100 uppercase">
                Next step
              </p>
              <h2 className="mt-3 max-w-2xl text-2xl !text-white sm:text-3xl md:text-4xl">
                Ready to route smarter?
              </h2>
              <p className="mt-3 max-w-xl text-blue-50">
                Open the interactive demo — presets for easy, knowledge, hard,
                uncertain and high-risk requests, with a live route graph and
                why-this-route panel.
              </p>
              <div className="mt-8 flex flex-wrap gap-3">
                <Link
                  href={primaryCta.href}
                  className="inline-flex min-h-11 items-center justify-center rounded-[var(--radius-md)] bg-white px-5 text-sm font-semibold transition-[transform,box-shadow] duration-[var(--motion-fast)] hover:-translate-y-px hover:shadow-[var(--shadow-md)]"
                  style={{ color: "#000000" }}
                >
                  {primaryCta.label}
                </Link>
                <Link
                  href="/#evaluations"
                  className="inline-flex min-h-11 items-center justify-center gap-1.5 rounded-[var(--radius-md)] border border-white/35 bg-transparent px-5 text-sm font-semibold text-white transition-colors hover:bg-white/10"
                >
                  View here
                  <span aria-hidden="true">→</span>
                </Link>
              </div>
            </div>
          </div>
        </SectionContainer>
      </main>
    </PageShell>
  );
}
