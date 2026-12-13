import { Spotlight } from '@/components/ui/spotlight'
import { Load, type LoadQuery } from '@/components/hissa/load'
import { StatusBadge } from '@/components/hissa/status-badge'
import { useI18n } from '@/i18n'

export type CaseSummary = { id: string; name: string; dateOfDeath: string; state: string; lastActivity: string }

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
                    <span className="card-title block">{c.name}</span>
                    <span className="block text-sm text-text-secondary">
                      Date of death {c.dateOfDeath} · Last activity {c.lastActivity}
                    </span>
                    <span className="code-badge mt-2">{c.id}</span>
                  </span>
                  <StatusBadge value={c.state} tone="accent" />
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
