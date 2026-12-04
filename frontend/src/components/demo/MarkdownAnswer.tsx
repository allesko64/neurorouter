'use client'

import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { cn } from '@/lib/utils'

type MarkdownAnswerProps = {
  content: string
  className?: string
}

/**
 * Renders model answers that often arrive as Markdown
 * (headings, lists, bold, code, tables) instead of raw **markers**.
 */
export function MarkdownAnswer({ content, className }: MarkdownAnswerProps) {
  const text = (content || '').trim()
  if (!text) {
    return (
      <p className={cn('text-sm text-slate-400', className)}>(empty answer)</p>
    )
  }

  return (
    <div
      className={cn(
        'neuro-md mt-3 max-w-none min-w-0 text-sm leading-relaxed break-words',
        className,
      )}
      data-slot="markdown-answer"
      style={{ color: '#ecfdf5' }}
    >
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          h1: ({ children }) => (
            <h3 className="mt-4 mb-2 font-[family-name:var(--font-space-grotesk)] text-lg font-semibold tracking-tight text-white first:mt-0">
              {children}
            </h3>
          ),
          h2: ({ children }) => (
            <h3 className="mt-4 mb-2 font-[family-name:var(--font-space-grotesk)] text-base font-semibold tracking-tight text-white first:mt-0">
              {children}
            </h3>
          ),
          h3: ({ children }) => (
            <h4 className="mt-3 mb-1.5 text-[0.95rem] font-semibold text-emerald-100 first:mt-0">
              {children}
            </h4>
          ),
          p: ({ children }) => (
            <p className="mb-3 last:mb-0 text-emerald-50/95">{children}</p>
          ),
          ul: ({ children }) => (
            <ul className="mb-3 list-disc space-y-1.5 ps-5 text-emerald-50/95 last:mb-0">
              {children}
            </ul>
          ),
          ol: ({ children }) => (
            <ol className="mb-3 list-decimal space-y-1.5 ps-5 text-emerald-50/95 last:mb-0">
              {children}
            </ol>
          ),
          li: ({ children }) => <li className="leading-relaxed">{children}</li>,
          strong: ({ children }) => (
            <strong className="font-semibold text-white">{children}</strong>
          ),
          em: ({ children }) => (
            <em className="italic text-emerald-100/90">{children}</em>
          ),
          a: ({ href, children }) => (
            <a
              href={href}
              target="_blank"
              rel="noopener noreferrer"
              className="font-medium text-sky-300 underline-offset-2 hover:underline"
            >
              {children}
            </a>
          ),
          blockquote: ({ children }) => (
            <blockquote className="mb-3 border-l-2 border-emerald-400/40 bg-white/[0.04] py-1 ps-3 pe-2 text-emerald-100/85 last:mb-0">
              {children}
            </blockquote>
          ),
          hr: () => <hr className="my-4 border-white/10" />,
          code: ({ className: codeClass, children }) => {
            const isBlock = typeof codeClass === 'string' && codeClass.includes('language-')
            if (isBlock) {
              return (
                <code className={cn('font-mono text-[12px] text-sky-100', codeClass)}>
                  {children}
                </code>
              )
            }
            return (
              <code className="rounded bg-black/35 px-1.5 py-0.5 font-mono text-[12px] text-sky-200">
                {children}
              </code>
            )
          },
          pre: ({ children }) => (
            <pre className="mb-3 max-w-full overflow-x-auto rounded-xl border border-white/10 bg-[#020617]/70 p-3 font-mono text-[12px] leading-5 text-sky-100 last:mb-0">
              {children}
            </pre>
          ),
          table: ({ children }) => (
            <div className="mb-3 max-w-full overflow-x-auto last:mb-0">
              <table className="w-full min-w-[16rem] border-collapse text-left text-xs">
                {children}
              </table>
            </div>
          ),
          thead: ({ children }) => (
            <thead className="border-b border-white/15 text-emerald-100">{children}</thead>
          ),
          th: ({ children }) => (
            <th className="px-2 py-1.5 font-semibold">{children}</th>
          ),
          td: ({ children }) => (
            <td className="border-t border-white/10 px-2 py-1.5 text-emerald-50/90">
              {children}
            </td>
          ),
        }}
      >
        {text}
      </ReactMarkdown>
    </div>
  )
}
