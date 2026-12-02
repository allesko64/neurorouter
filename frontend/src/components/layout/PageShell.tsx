"use client";

import type { ReactNode } from "react";
import { usePathname } from "next/navigation";
import { Footer } from "@/components/layout/Footer";
import { Navbar } from "@/components/layout/Navbar";

type PageShellProps = {
  children: ReactNode;
};

export function PageShell({ children }: PageShellProps) {
  const pathname = usePathname();
  // Landing + demo need the hero gradient under the translucent dark nav.
  const flushTop = pathname === "/" || pathname === "/demo";

  return (
    <>
      <Navbar />
      <div className={flushTop ? undefined : "pt-[var(--nav-height)]"}>
        {children}
      </div>
      <Footer />
    </>
  );
}
