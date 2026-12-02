import { RoutingPipeline } from "@/components/how-it-works/RoutingPipeline";
import { SectionContainer } from "@/components/layout/SectionContainer";
import { howItWorksCopy } from "@/data/routing-presets";

export function HowItWorksSection() {
  return (
    <section
      id="how-it-works"
      className="section-pad relative overflow-hidden bg-[var(--color-dark)] text-white"
      style={{
        backgroundImage:
          "linear-gradient(rgba(148,163,184,0.04) 1px, transparent 1px), linear-gradient(90deg, rgba(148,163,184,0.04) 1px, transparent 1px), radial-gradient(ellipse 65% 50% at 20% 20%, rgba(37,99,235,0.18), transparent 60%)",
        backgroundSize: "28px 28px, 28px 28px, auto",
      }}
    >
      <SectionContainer as="div" padded={false} className="relative z-[1]">
        <p className="eyebrow !text-slate-400">{howItWorksCopy.eyebrow}</p>
        <h2 className="mt-3 max-w-3xl text-2xl !text-white sm:text-3xl md:text-4xl">
          {howItWorksCopy.title}
        </h2>
        <p className="mt-4 max-w-2xl text-slate-300">
          {howItWorksCopy.description}
        </p>

        <div className="mt-8 sm:mt-10">
          <RoutingPipeline />
        </div>
      </SectionContainer>
    </section>
  );
}
