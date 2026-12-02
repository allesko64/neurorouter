import { HeroCopy } from "@/components/hero/HeroCopy";
import { RoutingLoopFilm } from "@/components/hero/RoutingLoopFilm";

export function HeroSection() {
  return (
    <section id="product" className="hero-shell">
      <div className="hero-glow" aria-hidden />
      <div className="hero-fade" aria-hidden />
      <div className="container-page relative z-10 flex min-h-[100svh] flex-col items-center justify-center pb-10 pt-[calc(var(--nav-height)+1.5rem)] sm:pb-14">
        <HeroCopy />
        <RoutingLoopFilm />
      </div>
    </section>
  );
}
