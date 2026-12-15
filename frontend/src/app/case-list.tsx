import { Spotlight } from '@/components/ui/spotlight'
import { Load, type LoadQuery } from '@/components/hissa/load'
import { StatusBadge } from '@/components/hissa/status-badge'
import { useI18n } from '@/i18n'

/** state is null for a case the lifecycle has never been asked about: shown as "not started", not as a fault. */
export type CaseSummary = { id: string; jurisdiction: string | null; state: string | null; openSuspends: number | null; anythingOpen: boolean | null }

export function CaseList({ query }: { query: LoadQuery<CaseSummary[]> }) {
  const { t } = useI18n()
  return (
    <main className="mx-auto max-w-6xl px-4 py-10">
      <div className="max-w-3xl">
      <h1 className="page-title mb-10">{t('cases')}</h1>
      <Load query={query} empty="noCases" isEmpty={(d) => d.length === 0}>
        {(cases) => (
          <ul className="flex flex-col gap-3">
            {cases.map((c) => (
              <li key={c.id}>
                <a href={`/cases/${c.id}`} className="card flex flex-wrap items-center justify-between gap-4 hover:border-accent"><Spotlight />
                  <span>
                    <span className="card-title block">Case {c.id.slice(0, 8)}</span>
                    <span className="block text-sm text-text-secondary">
                      {c.jurisdiction ?? 'Jurisdiction not set'} · {c.openSuspends ? `${c.openSuspends} open pause${c.openSuspends === 1 ? '' : 's'}` : c.anythingOpen ? 'Something is open' : 'Nothing open'}
                    </span>
                    <span className="code-badge mt-2">{c.id}</span>
                  </span>
                  {c.state ? <StatusBadge value={c.state} tone="accent" /> : <StatusBadge value="not started" tone="pending" />}
                </a>
              </li>
            ))}
          </ul>
        )}
      </Load>
      </div>
    </main>
  )
}
