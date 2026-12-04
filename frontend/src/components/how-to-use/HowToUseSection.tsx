'use client'

import { useState } from 'react'
import { Check, Copy, ExternalLink } from 'lucide-react'
import { CodeBlock } from '@/components/ui/code-block'
import { SectionContainer } from '@/components/layout/SectionContainer'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

const INSTALL_CMD = 'pip install "neuroroute[server]"'
const PYPI_URL = 'https://pypi.org/project/neuroroute/'

const QUICKSTART_CODE = `pip install "neuroroute[server]"
neuroroute init
# edit neuroroute.yaml — set api_key_env names
export GROQ_API_KEY=...
export OPENAI_API_KEY=...
neuroroute serve --config neuroroute.yaml --port 8080`

const SDK_CODE = `from openai import OpenAI

client = OpenAI(
    base_url="http://127.0.0.1:8080/v1",
    api_key="unused",
)
resp = client.chat.completions.create(
    model="neuroroute-budget-0.3",
    messages=[{"role": "user", "content": "What is the capital of France?"}],
)
print(resp.choices[0].message.content)`

function CopyInstallButton() {
  const [copied, setCopied] = useState(false)

  async function copyInstall() {
    await navigator.clipboard.writeText(INSTALL_CMD)
    setCopied(true)
    window.setTimeout(() => setCopied(false), 1600)
  }

  return (
    <div className="flex min-w-0 flex-col gap-2 sm:flex-row sm:items-center">
      <code className="block min-w-0 flex-1 overflow-x-auto rounded-[var(--radius-md)] border border-border bg-white px-3 py-2 font-mono text-[12px] break-all text-text sm:text-[13px] sm:break-normal sm:whitespace-nowrap">
        {INSTALL_CMD}
      </code>
      <Button
        type="button"
        variant="outline"
        size="sm"
        onClick={copyInstall}
        className="w-full shrink-0 gap-1.5 sm:w-auto"
        aria-label="Copy install command"
      >
        <span className="relative size-3.5">
          <Copy
            className={cn(
              'absolute inset-0 size-3.5 transition-[opacity,transform] duration-150',
              copied && 'scale-75 opacity-0',
            )}
          />
          <Check
            className={cn(
              'absolute inset-0 size-3.5 transition-[opacity,transform] duration-150',
              !copied && 'scale-75 opacity-0',
            )}
          />
        </span>
        {copied ? 'Copied' : 'Copy'}
      </Button>
    </div>
  )
}

export function HowToUseSection() {
  return (
    <SectionContainer id="how-to-use" className="bg-background">
      <div className="grid min-w-0 items-start gap-8 sm:gap-10 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,0.85fr)] lg:gap-14">
        <div className="order-2 min-w-0 space-y-4 lg:order-1">
          <div
            className="how-to-terminal max-w-full min-w-0 overflow-hidden rounded-[18px] p-1.5 shadow-[var(--shadow-md)]"
            style={{
              background:
                'linear-gradient(165deg, #0f172a 0%, #111827 55%, #0b1220 100%)',
            }}
          >
            <div className="mb-1.5 flex items-center gap-1.5 px-2.5 pt-1.5">
              <span className="size-2.5 rounded-full bg-[#ff5f57]" aria-hidden />
              <span className="size-2.5 rounded-full bg-[#febc2e]" aria-hidden />
              <span className="size-2.5 rounded-full bg-[#28c840]" aria-hidden />
              <span className="ml-2 text-[11px] tracking-wide text-slate-400">
                terminal
              </span>
            </div>
            <CodeBlock
              className="w-full max-w-full border-0 bg-transparent shadow-none"
              code={QUICKSTART_CODE}
              filename="shell"
              language="shell"
              highlightLines={[1]}
              showLineNumbers={false}
            />
          </div>

          <CodeBlock
            className="w-full max-w-full"
            code={SDK_CODE}
            filename="route_with_openai.py"
            language="python"
            highlightLines={[3, 4]}
          />
        </div>

        <div className="order-1 min-w-0 lg:order-2 lg:pt-2">
          <p className="eyebrow">How to use</p>
          <h2 className="mt-3 text-2xl break-words sm:text-3xl md:text-4xl">
            Install the package. Route with your keys.
          </h2>
          <p className="mt-4 max-w-prose text-text-muted">
            NeuroRoute ships as the PyPI package{' '}
            <span className="font-medium text-text">neuroroute</span>.
            Install it, drop in your provider API keys, and serve an OpenAI-compatible
            endpoint — or call the Python API directly.
          </p>

          <aside className="mt-5 rounded-[var(--radius-md)] border border-primary/20 bg-primary/[0.06] px-4 py-3 text-sm text-text-muted">
            <p className="font-semibold text-text">Built & published for this entry</p>
            <p className="mt-1.5">
              The PyPI project{' '}
              <a
                href={PYPI_URL}
                target="_blank"
                rel="noopener noreferrer"
                className="font-medium text-primary underline-offset-2 hover:underline"
              >
                neuroroute
              </a>{' '}
              is <span className="font-medium text-text">this</span> NEURO codebase
              (SNH&apos;26 · AI Track · Challenge AI-02 · solo) — not an unrelated
              third-party package. Same router you see in the demo, installable with{' '}
              <code className="break-all text-text">pip install &quot;neuroroute[server]&quot;</code>.
            </p>
          </aside>

          <div className="mt-8 min-w-0 space-y-3">
            <p className="text-xs font-semibold tracking-[0.08em] text-text-muted uppercase">
              Install
            </p>
            <CopyInstallButton />
          </div>

          <ol className="mt-8 space-y-4 text-sm text-text-muted">
            <li className="flex gap-3">
              <span className="flex size-6 shrink-0 items-center justify-center rounded-full bg-primary/10 text-xs font-semibold text-primary">
                1
              </span>
              <span className="min-w-0 break-words">
                Run <code className="break-all text-text">neuroroute init</code> to scaffold{' '}
                <code className="break-all text-text">neuroroute.yaml</code>, then point{' '}
                <code className="break-all text-text">api_key_env</code> at your secret names.
              </span>
            </li>
            <li className="flex gap-3">
              <span className="flex size-6 shrink-0 items-center justify-center rounded-full bg-primary/10 text-xs font-semibold text-primary">
                2
              </span>
              <span className="min-w-0 break-words">
                Start the server with{' '}
                <code className="break-all text-text">neuroroute serve</code> and keep using the
                OpenAI SDK — only change the base URL.
              </span>
            </li>
            <li className="flex gap-3">
              <span className="flex size-6 shrink-0 items-center justify-center rounded-full bg-primary/10 text-xs font-semibold text-primary">
                3
              </span>
              <span className="min-w-0 break-words">
                Or import <code className="break-all text-text">NeuroRoute</code> and call{' '}
                <code className="break-all text-text">.run()</code> in-process with a budget.
              </span>
            </li>
          </ol>

          <div className="mt-8 rounded-[var(--radius-md)] border border-border bg-background-soft px-4 py-4">
            <p className="text-xs font-semibold tracking-[0.08em] text-text-muted uppercase">
              Learning bandit
            </p>
            <p className="mt-2 text-sm text-text-muted">
              When the decision table is <span className="font-medium text-text">unsure</span>{' '}
              (rule <code className="text-text">uncertain</code>), an optional bandit may
              choose between the base route and one step up — reward ≈ quality − cost.
              Risk-flagged prompts stay on Route 3; the bandit cannot under-route them.
              Enable with <code className="text-text">bandit.enabled: true</code> in{' '}
              <code className="break-all text-text">neuroroute.yaml</code>.
            </p>
          </div>

          <div className="mt-8 flex flex-col gap-3 sm:flex-row sm:flex-wrap">
            <a
              href={PYPI_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-[var(--radius-md)] border border-border bg-white px-4 text-sm font-semibold text-text transition-[transform,box-shadow] duration-[var(--motion-fast)] hover:-translate-y-px hover:shadow-[var(--shadow-md)] sm:w-auto"
            >
              View my package on PyPI
              <ExternalLink className="size-4 text-text-muted" aria-hidden />
            </a>
            <a
              href="https://github.com/allesko64/neurorouter"
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-[var(--radius-md)] border border-border bg-white px-4 text-sm font-semibold text-text transition-[transform,box-shadow] duration-[var(--motion-fast)] hover:-translate-y-px hover:shadow-[var(--shadow-md)] sm:w-auto"
            >
              Source on GitHub
              <ExternalLink className="size-4 text-text-muted" aria-hidden />
            </a>
          </div>
        </div>
      </div>
    </SectionContainer>
  )
}
