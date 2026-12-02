import { DemoWorkbench } from "@/components/demo/DemoWorkbench";
import { PageShell } from "@/components/layout/PageShell";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Demo · NEURO",
  description:
    "Interactive NeuroRoute demo — request box, live route graph, answer and why-this-route panels.",
};

export default function DemoPage() {
  return (
    <PageShell>
      <main className="demo-shell lab-bg">
        <div className="container-page px-[var(--container-pad-x)] pt-[calc(var(--nav-height)+1.25rem)] pb-[var(--section-pad-y)] sm:pt-[calc(var(--nav-height)+1.75rem)]">
          <DemoWorkbench />
        </div>
      </main>
    </PageShell>
  );
}
