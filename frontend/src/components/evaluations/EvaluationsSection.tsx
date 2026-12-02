import { EvaluationsChartsLoader } from "@/components/evaluations/EvaluationsChartsLoader";
import { SectionContainer } from "@/components/layout/SectionContainer";
import {
  evaluationFootnote,
  evaluationStats,
} from "@/data/evaluations";

export function EvaluationsSection() {
  return (
    <SectionContainer id="evaluations" className="bg-background-soft">
      <p className="eyebrow">Evaluations</p>
      <h2 className="mt-3 text-2xl sm:text-3xl md:text-4xl">
        The numbers speak for themselves.
      </h2>
      <p className="mt-4 text-text-muted">
        Locked-test results across fixed baselines and NeuroRoute — same models,
        different routing.
      </p>

      <EvaluationsChartsLoader />

      <div className="mt-8 grid gap-4 sm:grid-cols-2">
        <div className="rounded-[var(--radius-lg)] border border-border bg-white px-5 py-4">
          <p className="text-xs font-semibold uppercase tracking-[0.06em] text-text-muted">
            Live check
          </p>
          <p className="mt-2 text-2xl font-semibold tracking-tight text-text tabular-nums">
            {evaluationStats.liveCheck}
          </p>
          <p className="mt-1 text-sm text-text-muted">
            100 queries · {evaluationStats.liveCheckNote}
          </p>
        </div>
        <div className="rounded-[var(--radius-lg)] border border-border bg-white px-5 py-4">
          <p className="text-xs font-semibold uppercase tracking-[0.06em] text-text-muted">
            Router overhead
          </p>
          <p className="mt-2 text-2xl font-semibold tracking-tight text-text tabular-nums">
            {evaluationStats.routerOverheadP50}{" "}
            <span className="text-base font-medium text-text-muted">(p50)</span>
          </p>
          <p className="mt-1 text-sm text-text-muted">
            {evaluationStats.routerOverheadP99} p99
          </p>
        </div>
      </div>

      <p className="mt-8 max-w-4xl text-xs leading-relaxed text-slate-400">
        {evaluationFootnote}
      </p>
    </SectionContainer>
  );
}
