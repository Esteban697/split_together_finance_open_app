import { useEffect, useState } from 'react'

type ApiState =
  | { status: 'checking' }
  | { status: 'online'; name: string }
  | { status: 'offline' }

const roadmap = [
  { id: 'M0', label: 'Project foundation', state: 'done' },
  { id: 'M1', label: 'Auth, groups and invitations', state: 'done' },
  { id: 'M2', label: 'Expenses and basic splits', state: 'done' },
  { id: 'M3', label: 'Advanced splitting engine', state: 'done' },
  { id: 'M4', label: 'Balances and settlements', state: 'current' },
  { id: 'M3', label: 'Advanced splitting engine', state: 'planned' },
  { id: 'M4', label: 'Balances and settlements', state: 'planned' },
  { id: 'M5', label: 'Mobile-first PWA', state: 'planned' },
  { id: 'M6', label: 'Agent API', state: 'planned' },
  { id: 'M7', label: 'Telegram assistant', state: 'planned' },
  { id: 'M8', label: 'Deployment and operations', state: 'planned' },
] as const

function useApiState(): ApiState {
  const [state, setState] = useState<ApiState>({ status: 'checking' })

  useEffect(() => {
    let cancelled = false

    fetch('/api/v1')
      .then((response) => {
        if (!response.ok) {
          throw new Error(`HTTP ${response.status}`)
        }
        return response.json() as Promise<{ name: string }>
      })
      .then((body) => {
        if (!cancelled) {
          setState({ status: 'online', name: body.name })
        }
      })
      .catch(() => {
        if (!cancelled) {
          setState({ status: 'offline' })
        }
      })

    return () => {
      cancelled = true
    }
  }, [])

  return state
}

function Logo() {
  return (
    <span className="relative flex size-8 items-center justify-center" aria-hidden="true">
      <span className="absolute -translate-x-1.5 size-4 rounded-full bg-mint-400" />
      <span className="absolute translate-x-1.5 size-4 rounded-full border-2 border-sky-400" />
    </span>
  )
}

function ApiBadge({ state }: { state: ApiState }) {
  const appearance = {
    checking: { dot: 'bg-slate-400', label: 'Checking API…' },
    online: { dot: 'bg-mint-400', label: 'API online' },
    offline: { dot: 'bg-rose-400', label: 'API offline' },
  }[state.status]

  return (
    <span className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/5 px-3 py-1 text-xs text-slate-300">
      <span className={`size-2 rounded-full ${appearance.dot}`} aria-hidden="true" />
      {appearance.label}
    </span>
  )
}

function App() {
  const api = useApiState()

  return (
    <div className="min-h-svh bg-night-950 text-slate-200">
      <header className="border-b border-white/10">
        <div className="mx-auto flex max-w-3xl items-center justify-between gap-4 px-4 py-4">
          <span className="flex items-center gap-2 font-semibold tracking-tight text-white">
            <Logo />
            SplitTogether
          </span>
          <a
            className="text-sm text-slate-400 transition hover:text-mint-400"
            href="https://github.com/Esteban697/split_together_finance_open_app"
            target="_blank"
            rel="noreferrer"
          >
            GitHub
          </a>
        </div>
      </header>

      <main className="mx-auto max-w-3xl px-4 py-14">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-mint-400">
          Milestone 4 · balances and settlements
        </p>
        <h1 className="mt-4 text-4xl font-semibold tracking-tight text-white sm:text-5xl">
          Shared expenses. Clear balances.
        </h1>
        <p className="mt-4 max-w-xl leading-relaxed text-slate-400">
          A self-hosted, mobile-first app for trips, households and friend groups. Flexible
          splitting, deterministic balances, and no payment processing.
        </p>

        <div className="mt-8 flex flex-wrap items-center gap-3">
          <ApiBadge state={api} />
          <span className="text-xs text-slate-500">
            No paywalls · Your data stays in your deployment
          </span>
        </div>

        <div className="mt-12 grid gap-4 sm:grid-cols-3">
          <article className="rounded-2xl border border-white/10 bg-white/5 p-5">
            <h2 className="font-medium text-white">Flexible splits</h2>
            <p className="mt-2 text-sm leading-relaxed text-slate-400">
              Equal, exact, percentage, weighted or itemized — with a live preview.
            </p>
          </article>
          <article className="rounded-2xl border border-white/10 bg-white/5 p-5">
            <h2 className="font-medium text-white">Deterministic money</h2>
            <p className="mt-2 text-sm leading-relaxed text-slate-400">
              Integer minor units and an explainable rounding rule. Every split reconciles.
            </p>
          </article>
          <article className="rounded-2xl border border-white/10 bg-white/5 p-5">
            <h2 className="font-medium text-white">Self-hosted</h2>
            <p className="mt-2 text-sm leading-relaxed text-slate-400">
              Containers, Postgres and a documented API you can run yourself.
            </p>
          </article>
        </div>

        <section className="mt-12 rounded-2xl border border-white/10 bg-night-900 p-6">
          <h2 className="text-xs font-semibold uppercase tracking-[0.2em] text-slate-400">
            Roadmap
          </h2>
          <ol className="mt-4 space-y-2.5">
            {roadmap.map((item) => (
              <li key={item.id} className="flex items-center gap-3 text-sm">
                <span
                  className={`inline-flex w-9 justify-center rounded-md px-1.5 py-0.5 font-mono text-xs ${
                    item.state === 'current'
                      ? 'bg-mint-400/15 text-mint-400'
                      : item.state === 'done'
                        ? 'bg-white/5 text-mint-400/70'
                        : 'bg-white/5 text-slate-500'
                  }`}
                >
                  {item.id}
                </span>
                <span
                  className={
                    item.state === 'current'
                      ? 'text-white'
                      : item.state === 'done'
                        ? 'text-slate-300'
                        : 'text-slate-400'
                  }
                >
                  {item.label}
                </span>
              </li>
            ))}
          </ol>
        </section>

        <p className="mt-10 text-xs leading-relaxed text-slate-500">
          This page is the project shell. The API already supports profiles, groups, invites,
          all five split methods, split presets, balances and settlements; the web experience
          and the Telegram assistant arrive in later milestones. Settlement records describe
          transfers made elsewhere; SplitTogether never moves money.
        </p>
      </main>
    </div>
  )
}

export default App
