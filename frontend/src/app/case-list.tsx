import { getOverview } from '@/api/adapter'
import { useLoad } from '@/api/use-load'
import { Load, type LoadQuery } from '@/components/hissa/load'
import { useI18n } from '@/i18n'
import { PURPOSE } from './purpose'
import { verdict } from './verdict'

/** state is null for a case the lifecycle has never been asked about: shown as "not started", not as a fault. */
export type CaseSummary = { id: string; jurisdiction: string | null; state: string | null; openSuspends: number | null; anythingOpen: boolean | null }

/** The list endpoint names no one and gives no conclusion, so each started case is read once more. */
function CaseRow({ c }: { c: CaseSummary }) {
  const { code } = useI18n()
  const { data } = useLoad((signal) => (c.state ? getOverview(c.id, signal) : Promise.resolve(null)), [c.id])
  const v = data ? verdict(data) : null
  const parcel = data?.parcel
  return (
    <li>
      <a href={`/cases/${c.id}`} className="grid gap-x-6 gap-y-2 px-5 py-4 transition-colors duration-150 hover:bg-accent-subtle sm:grid-cols-[1fr_1.5fr_10rem] sm:items-center">
        <span>
          <span className="block text-lg font-semibold">{data?.deceasedName ?? `Case ${c.id.slice(0, 8)}`}</span>
          <span className="block text-sm text-text-secondary">
            {parcel ? `Survey ${parcel.survey}, ${parcel.village} · ` : ''}{c.jurisdiction ?? 'Jurisdiction not set'}
          </span>
        </span>
        <span className="text-sm">
          <span className="block font-semibold">{v?.short ?? (c.state ? '' : 'Not started: nothing to show yet')}</span>
          <span className="block text-text-secondary">{v?.headline}</span>
        </span>
        <span className="text-sm text-text-tertiary">{c.state ? `Stage: ${code(c.state)}` : ''}</span>
      </a>
    </li>
  )
}

export function CaseList({ query }: { query: LoadQuery<CaseSummary[]> }) {
  const { t } = useI18n()
  return (
    <main className="shell py-10">
      <h1 className="page-title">{t('cases')}</h1>
      <p className="purpose">{PURPOSE}</p>
      <div className="mt-8">
        <Load query={query} empty="noCases" isEmpty={(d) => d.length === 0}>
          {(cases) => (
            <ul className="divide-y divide-border overflow-hidden rounded-card border border-border bg-surface shadow-card">
              {cases.map((c) => <CaseRow key={c.id} c={c} />)}
            </ul>
          )}
        </Load>
      </div>
    </main>
  )
}
