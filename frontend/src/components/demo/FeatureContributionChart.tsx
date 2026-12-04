'use client'

import { cn } from '@/lib/utils'

export type FeatureContribution = {
  name: string
  contribution: number
  value?: number
}

type FeatureContributionChartProps = {
  features: FeatureContribution[]
  className?: string
  /** Keep chart order identical to the API/log list (already ranked). */
  maxItems?: number
}

const LABEL: Record<string, string> = {
  embedding: 'Embedding',
  length: 'Length',
  length_norm: 'Length',
  has_digits: 'Has digits',
  has_math: 'Has math',
  has_question: 'Has question',
  n_entities_norm: 'Entities',
  is_wh_question: 'WH-question',
  n_sentences_norm: 'Sentences',
  avg_word_len_norm: 'Avg word length',
  domain_math: 'Domain · math',
  domain_code: 'Domain · code',
  domain_medical: 'Domain · medical',
  domain_legal: 'Domain · legal',
  domain_finance: 'Domain · finance',
  domain_science: 'Domain · science',
  qtype_how: 'Type · how',
  qtype_why: 'Type · why',
  qtype_what: 'Type · what',
  qtype_other: 'Type · other',
  difficulty: 'Difficulty',
  risk: 'Risk',
}

function labelFor(name: string): string {
  if (LABEL[name]) return LABEL[name]
  return name
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (c) => c.toUpperCase())
}

function formatContribution(value: number): string {
  const abs = Math.abs(value)
  if (abs >= 1) return value.toFixed(2)
  if (abs >= 0.01) return value.toFixed(3)
  return value.toFixed(4)
}

export function FeatureContributionChart({
  features,
  className,
  maxItems = 5,
}: FeatureContributionChartProps) {
  const rows = features
    .filter((f) => f && typeof f.contribution === 'number' && Number.isFinite(f.contribution))
    .slice()
    .sort((a, b) => Math.abs(b.contribution) - Math.abs(a.contribution))
    .slice(0, maxItems)

  if (!rows.length) {
    return (
      <p className={cn('text-sm text-slate-400', className)}>
        Feature contributions appear here after a routed request.
      </p>
    )
  }

  const maxAbs = Math.max(...rows.map((r) => Math.abs(r.contribution)), 1e-9)

  return (
    <div className={cn('min-w-0 space-y-3', className)} data-slot="feature-contribution-chart">
      <div className="flex items-baseline justify-between gap-2">
        <p className="text-xs font-semibold tracking-[0.08em] text-slate-400 uppercase">
          Feature contributions
        </p>
        <p className="text-[11px] text-slate-500">Same values as the request log</p>
      </div>
      <ul className="space-y-2.5">
        {rows.map((row) => {
          const widthPct = Math.max(4, (Math.abs(row.contribution) / maxAbs) * 100)
          const positive = row.contribution >= 0
          return (
            <li key={row.name} className="min-w-0" data-feature={row.name}>
              <div className="mb-1 flex items-center justify-between gap-2 text-xs">
                <span className="min-w-0 truncate font-medium text-slate-200">
                  {labelFor(row.name)}
                </span>
                <span
                  className="shrink-0 font-mono tabular-nums"
                  style={{ color: positive ? '#6ee7b7' : '#fda4af' }}
                  data-contribution={row.contribution}
                >
                  {positive ? '+' : ''}
                  {formatContribution(row.contribution)}
                </span>
              </div>
              <div className="h-2 overflow-hidden rounded-full bg-white/10">
                <div
                  className="h-full rounded-full transition-[width] duration-300 ease-out"
                  style={{
                    width: `${widthPct}%`,
                    background: positive
                      ? 'linear-gradient(90deg, #34d399, #38bdf8)'
                      : 'linear-gradient(90deg, #fb7185, #f97316)',
                  }}
                  aria-hidden
                />
              </div>
            </li>
          )
        })}
      </ul>
    </div>
  )
}
