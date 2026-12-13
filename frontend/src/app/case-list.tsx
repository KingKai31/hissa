import { Load, type LoadQuery } from '@/components/hissa/load'
import { StatusBadge } from '@/components/hissa/status-badge'
import { useI18n } from '@/i18n'

export type CaseSummary = { id: string; name: string; dateOfDeath: string; state: string; lastActivity: string }

export function CaseList({ query }: { query: LoadQuery<CaseSummary[]> }) {
  const { t } = useI18n()
  return (
    <main className="mx-auto max-w-3xl p-4">
      <h1 className="mb-4 text-2xl font-semibold">{t('cases')}</h1>
      <Load query={query} empty="noCases" isEmpty={(d) => d.length === 0}>
        {(cases) => (
          <ul className="flex flex-col gap-3">
            {cases.map((c) => (
              <li key={c.id}>
                <a href={`/cases/${c.id}`} className="flex flex-wrap items-center justify-between gap-3 rounded-card border border-border bg-surface p-4 hover:border-accent">
                  <span>
                    <span className="block text-lg font-semibold">{c.name}</span>
                    <span className="block text-sm text-text-secondary">
                      Date of death {c.dateOfDeath} · Last activity {c.lastActivity}
                    </span>
                    <span className="block text-xs text-text-tertiary">{c.id}</span>
                  </span>
                  <StatusBadge value={c.state} tone="accent" />
                </a>
              </li>
            ))}
          </ul>
        )}
      </Load>
    </main>
  )
}
