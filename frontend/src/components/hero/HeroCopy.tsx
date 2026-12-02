import Link from "next/link";
import { primaryCta } from "@/data/navigation";

type HeroCopyProps = {
  className?: string;
};

export function HeroCopy({ className = "" }: HeroCopyProps) {
  return (
    <div
      className={[
        "mx-auto flex w-full max-w-3xl flex-col items-center text-center",
        className,
      ].join(" ")}
    >
      <div className="hero-pill">
        <span>Intelligent AI model router</span>
        <a className="hero-pill-link" href="#evaluations">
          View evaluations
        </a>
      </div>

      <h1 className="mt-8 text-5xl font-bold tracking-tight sm:text-6xl md:text-7xl lg:text-[5rem]">
        NEURO
      </h1>

      <p className="hero-tagline mt-5 font-[family-name:var(--font-space-grotesk)] text-2xl font-semibold tracking-tight sm:text-3xl md:text-[2.35rem] md:leading-tight">
        The right model.
        <span className="block">Every request.</span>
      </p>

      <p className="hero-lede mt-6 text-base leading-relaxed sm:text-lg">
        NEURO intelligently routes every AI request to the most suitable model,
        balancing answer quality, response speed and API cost.
      </p>

      <div className="hero-cta-bar mt-10">
        <Link href="#how-it-works" className="hero-cta-chip">
          Explore how it works
        </Link>
        <Link
          href={primaryCta.href}
          className="hero-cta-submit"
          aria-label={primaryCta.label}
        >
          <ArrowUpIcon />
        </Link>
      </div>
    </div>
  );
}

function ArrowUpIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 18 18" fill="none" aria-hidden="true">
      <path
        d="M9 14V4M9 4l-4.5 4.5M9 4l4.5 4.5"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
