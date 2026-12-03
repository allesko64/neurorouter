"use client";

import {
  GithubLogo,
  LinkedinLogo,
  XLogo,
} from "@phosphor-icons/react";
import type { ComponentType } from "react";
import { socialLinks, type SocialLink } from "@/data/social";
import { cn } from "@/lib/utils";

const ICONS: Record<
  SocialLink["id"],
  ComponentType<{ className?: string; weight?: "regular" | "bold" | "fill" }>
> = {
  x: XLogo,
  github: GithubLogo,
  linkedin: LinkedinLogo,
};

type SocialPillProps = {
  className?: string;
  /** Match navbar hero / solid / demo tones. */
  tone?: "hero" | "solid" | "demo";
};

export function SocialPill({ className, tone = "solid" }: SocialPillProps) {
  return (
    <div
      className={cn(
        "inline-flex items-center gap-0.5 rounded-full border px-1.5 py-1",
        tone === "hero" || tone === "demo"
          ? "border-white/15 bg-white/5 text-white/80"
          : "border-border bg-background-soft text-text-muted",
        className,
      )}
      role="group"
      aria-label="Social links"
    >
      {socialLinks.map((link) => {
        const Icon = ICONS[link.id];
        return (
          <a
            key={link.id}
            href={link.href}
            target="_blank"
            rel="noopener noreferrer"
            aria-label={link.label}
            title={link.label}
            className={cn(
              "inline-flex h-8 w-8 items-center justify-center rounded-full transition-colors",
              tone === "hero" || tone === "demo"
                ? "hover:bg-white/10 hover:text-white"
                : "hover:bg-white hover:text-primary",
            )}
          >
            <Icon className="h-4 w-4" weight="bold" />
          </a>
        );
      })}
    </div>
  );
}
