"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useCallback, useEffect, useId, useRef, useState } from "react";
import { NeuroMark } from "@/components/layout/NeuroMark";
import { SocialPill } from "@/components/layout/SocialPill";
import { primaryCta, primaryNav } from "@/data/navigation";

const SECTION_WATCH = [
  "product",
  "evaluations",
  "how-it-works",
  "capabilities",
] as const;

export function Navbar() {
  const pathname = usePathname();
  const onLanding = pathname === "/";
  const onDemo = pathname === "/demo";
  const [open, setOpen] = useState(false);
  const [overHero, setOverHero] = useState(onLanding);
  const [activeHash, setActiveHash] = useState<string>("");
  const panelId = useId();
  const openButtonRef = useRef<HTMLButtonElement>(null);
  const panelRef = useRef<HTMLDivElement>(null);
  const firstFocusRef = useRef<HTMLAnchorElement>(null);

  const closeMenu = useCallback(() => setOpen(false), []);
  // Demo stays on the dark lab nav for the whole page; landing flips after the hero.
  const tone = onDemo
    ? "demo"
    : open || !onLanding || !overHero
      ? "solid"
      : "hero";

  useEffect(() => {
    if (!onLanding) {
      setOverHero(false);
      return;
    }

    const update = () => {
      const hero = document.getElementById("product");
      if (!hero) return;

      const rect = hero.getBoundingClientRect();
      const navBottom = 72;
      // Flip while still over the darker upper hero. The gradient lightens
      // well before the white fade band, so switch early (~45% down).
      const darkZoneBottom = rect.top + rect.height * 0.45;
      setOverHero(darkZoneBottom > navBottom);
    };

    update();
    window.addEventListener("scroll", update, { passive: true });
    window.addEventListener("resize", update);
    return () => {
      window.removeEventListener("scroll", update);
      window.removeEventListener("resize", update);
    };
  }, [onLanding]);

  useEffect(() => {
    const nodes = SECTION_WATCH.map((id) => document.getElementById(id)).filter(
      (el): el is HTMLElement => Boolean(el),
    );
    if (!nodes.length) return;

    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((entry) => entry.isIntersecting)
          .sort((a, b) => b.intersectionRatio - a.intersectionRatio);
        if (visible[0]?.target.id) {
          setActiveHash(`#${visible[0].target.id}`);
        }
      },
      {
        rootMargin: "-30% 0px -55% 0px",
        threshold: [0.08, 0.25, 0.5],
      },
    );

    nodes.forEach((node) => observer.observe(node));
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (!open) return;

    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    firstFocusRef.current?.focus();

    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        closeMenu();
        openButtonRef.current?.focus();
        return;
      }

      if (event.key !== "Tab" || !panelRef.current) return;

      const focusable = panelRef.current.querySelectorAll<HTMLElement>(
        'a[href], button:not([disabled]), [tabindex]:not([tabindex="-1"])',
      );
      if (!focusable.length) return;

      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      const active = document.activeElement;

      if (event.shiftKey && active === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && active === last) {
        event.preventDefault();
        first.focus();
      }
    };

    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.body.style.overflow = previousOverflow;
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open, closeMenu]);

  return (
    <header className="site-header" data-tone={tone}>
      <div className="site-header-inner container-page">
        <Link
          href="/#product"
          className="site-brand group"
          onClick={closeMenu}
        >
          <span className="site-brand-mark">
            <NeuroMark className="h-7 w-7" title="" />
          </span>
          <span className="site-brand-text">NEURO</span>
        </Link>

        <nav aria-label="Primary" className="site-nav-desktop">
          {primaryNav.map((item) => {
            if (item.kind === "disabled") {
              return (
                <span
                  key={item.label}
                  className="nav-link nav-link-disabled"
                  title={item.reason}
                  aria-disabled="true"
                >
                  {item.label}
                </span>
              );
            }

            if (item.kind === "external") {
              return (
                <a
                  key={item.label}
                  href={item.href}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="nav-link"
                >
                  {item.label}
                </a>
              );
            }

            const isActive = activeHash === `#${item.sectionId}`;
            return (
              <a
                key={item.label}
                href={item.href}
                aria-current={isActive ? "true" : undefined}
                className="nav-link"
              >
                {item.label}
              </a>
            );
          })}
        </nav>

        <div className="site-header-actions">
          <SocialPill
            className="hidden sm:inline-flex"
            tone={tone === "hero" || tone === "demo" ? tone : "solid"}
          />
          <Link href={primaryCta.href} className="nav-cta">
            {primaryCta.label}
            <span aria-hidden="true">→</span>
          </Link>

          <button
            ref={openButtonRef}
            type="button"
            className="nav-menu-btn lg:hidden"
            aria-expanded={open}
            aria-controls={panelId}
            aria-label={open ? "Close menu" : "Open menu"}
            onClick={() => setOpen((value) => !value)}
          >
            <span className="sr-only">{open ? "Close menu" : "Open menu"}</span>
            <MenuIcon open={open} />
          </button>
        </div>
      </div>

      {open ? (
        <div
          id={panelId}
          ref={panelRef}
          className="site-mobile-panel"
          role="dialog"
          aria-modal="true"
          aria-label="Mobile navigation"
        >
          <nav className="container-page flex flex-col gap-1 py-4" aria-label="Mobile">
            {primaryNav.map((item, index) => {
              if (item.kind === "disabled") {
                return (
                  <span
                    key={item.label}
                    className="mobile-nav-disabled cursor-not-allowed rounded-[var(--radius-md)] px-3 py-3 text-base font-medium opacity-70"
                    title={item.reason}
                    aria-disabled="true"
                  >
                    {item.label}
                    <span className="mt-0.5 block text-xs font-normal opacity-80">
                      {item.reason}
                    </span>
                  </span>
                );
              }

              const href = item.kind === "external" ? item.href : item.href;
              return (
                <a
                  key={item.label}
                  ref={index === 0 ? firstFocusRef : undefined}
                  href={href}
                  {...(item.kind === "external"
                    ? { target: "_blank", rel: "noopener noreferrer" }
                    : {})}
                  className="mobile-nav-link rounded-[var(--radius-md)] px-3 py-3 text-base font-medium"
                  onClick={closeMenu}
                >
                  {item.label}
                </a>
              );
            })}

            <div className="mt-3 flex justify-center sm:hidden">
              <SocialPill
                tone={tone === "hero" || tone === "demo" ? tone : "solid"}
              />
            </div>

            <Link
              href={primaryCta.href}
              className="btn-primary mt-2 w-full"
              onClick={closeMenu}
            >
              {primaryCta.label}
            </Link>
          </nav>
        </div>
      ) : null}
    </header>
  );
}

function MenuIcon({ open }: { open: boolean }) {
  return (
    <svg width="18" height="18" viewBox="0 0 18 18" fill="none" aria-hidden="true">
      {open ? (
        <path
          d="M4 4l10 10M14 4L4 14"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinecap="round"
        />
      ) : (
        <path
          d="M3 5h12M3 9h12M3 13h12"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinecap="round"
        />
      )}
    </svg>
  );
}
