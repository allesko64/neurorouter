export type NavHref =
  | { kind: "hash"; href: `/#${string}`; label: string; sectionId: string }
  | { kind: "external"; href: string; label: string; external: true }
  | { kind: "disabled"; label: string; reason: string };

/**
 * In-page destinations for the landing shell.
 * Hash hrefs are rooted at `/` so they work from `/demo` too.
 * Social links (X / GitHub / LinkedIn) live in SocialPill.
 */
export const primaryNav: NavHref[] = [
  { kind: "hash", href: "/#product", label: "Product", sectionId: "product" },
  {
    kind: "hash",
    href: "/#how-to-use",
    label: "Package",
    sectionId: "how-to-use",
  },
  {
    kind: "hash",
    href: "/#evaluations",
    label: "Evaluations",
    sectionId: "evaluations",
  },
  {
    kind: "hash",
    href: "/#how-it-works",
    label: "How it works",
    sectionId: "how-it-works",
  },
  {
    kind: "hash",
    href: "/#capabilities",
    label: "Capabilities",
    sectionId: "capabilities",
  },
];

export const primaryCta = {
  href: "/demo",
  label: "Explore Neuro",
} as const;

export const sectionIds = [
  "product",
  "how-to-use",
  "evaluations",
  "how-it-works",
  "capabilities",
  "cta",
] as const;

export type SectionId = (typeof sectionIds)[number];
