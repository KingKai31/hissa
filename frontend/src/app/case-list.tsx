import { getOverview } from '@/api/adapter'
import { useLoad } from '@/api/use-load'
import { Load, type LoadQuery } from '@/components/hissa/load'
import { actionWords } from '@/components/hissa/refusal'
import { useI18n } from '@/i18n'
import { verdict } from './verdict'

/** state is null for a case the lifecycle has never been asked about: shown as "not started", not as a fault. */
export type CaseSummary = { id: string; jurisdiction: string | null; state: string | null; openSuspends: number | null; anythingOpen: boolean | null }

/** The list endpoint names no one and gives no conclusion, so each started case is read once more. */
function CaseRow({ c }: { c: CaseSummary }) {
  const { t, code } = useI18n()
  const { data, isError } = useLoad((signal) => (c.state ? getOverview(c.id, signal) : Promise.resolve(null)), [c.id])
  const v = data ? verdict(data) : null
  const parcel = data?.parcel
  // Until the case has been read there is no name or label to show, so say so instead of a bare number.
  if (c.state && data === undefined && !isError)
    return (
      <li>
        <a href={`/cases/${c.id}`} data-state="loading" className="block px-5 py-4">
          <span className="block h-5 w-48 rounded bg-surface-muted motion-safe:animate-pulse" />
          <span className="mt-2 block text-sm text-text-secondary">{t('loading')}</span>
        </a>
      </li>
    )
  return (
    <li>
      <a href={`/cases/${c.id}`} className="grid gap-x-6 gap-y-2 px-5 py-4 transition-colors duration-150 hover:bg-accent-subtle sm:grid-cols-[1fr_1.5fr_10rem] sm:items-center">
        <span>
          <span className="block text-lg font-semibold">{data?.deceasedName ?? t('case.title', { id: c.id.slice(0, 8) })}</span>
          <span className="block text-sm text-text-secondary">
            {parcel ? `${t('head.survey', { survey: parcel.survey, village: parcel.village })} · ` : ''}{c.jurisdiction ?? t('case.noJurisdiction')}
          </span>
        </span>
        <span className="text-sm">
          <span className="block font-semibold">{v ? t(v.short) : c.state ? '' : t('list.notStarted')}</span>
          <span className="block text-text-secondary">{v && t(v.headline, v.blocks && { list: actionWords(v.blocks, t), stage: code(data!.state.state) })}</span>
        </span>
        <span className="text-sm text-text-tertiary">{c.state ? t('list.stage', { stage: code(c.state) }) : ''}</span>
      </a>
    </li>
  )
}

export function CaseList({ query }: { query: LoadQuery<CaseSummary[]> }) {
  const { t } = useI18n()
  return (
    <main className="shell py-10">
      <h1 className="page-title">{t('cases')}</h1>
      <p className="purpose">{t('list.intro')}</p>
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
