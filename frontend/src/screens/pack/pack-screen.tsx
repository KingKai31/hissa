import { EvidenceCard } from '@/components/hissa/evidence-card'
import { MutationBanner } from '@/components/hissa/mutation-banner'
import { Load, type LoadQuery } from '@/components/hissa/load'
import { RefusalNotice, Suspended } from '@/components/hissa/refusal'
import { useI18n } from '@/i18n'
import type { Pack } from '@/api/adapter'

/** The default pack, which carries no figure, with the reasons a paused case gives beside it. */
export function PackScreen({ caseId, query }: { caseId: string; query: LoadQuery<Pack> }) {
  const { t } = useI18n()
  return (
    <main className="mx-auto max-w-6xl px-4 py-10">
      <h1 className="page-title mb-4">{t('pack.title')}</h1>
      <p className="mb-8"><a href={`/cases/${caseId}`} className="nav-link">{t('pack.back')}</a></p>
      <Load query={query}>
        {({ pack, held, suspends, blockedActions }) => (
          <div className="flex max-w-3xl flex-col gap-6">
            {held && <RefusalNotice refusal={held} />}
            {suspends.length > 0 && <Suspended suspends={suspends} blocked={blockedActions} />}
            {(pack.stale || pack.superseded_by) && (
              <section data-pack-standing className="card">
                <h2 className="card-title">{t('pack.stale')}</h2>
                <ul className="mt-2 list-disc pl-5">{pack.standing_notes.map((n) => <li key={n}>{n}</li>)}</ul>
              </section>
            )}
            <EvidenceCard lines={pack.evidence_card} />
            {pack.mutation_banner && <MutationBanner banner={pack.mutation_banner} />}
            {pack.negative_searches.length > 0 && (
              <section className="card">
                <h2 className="card-title">{t('pack.nothing')}</h2>
                <ul className="mt-2 flex flex-col gap-1">{pack.negative_searches.map((n) => <li key={n}>{n}</li>)}</ul>
              </section>
            )}
            <p className="text-sm text-text-secondary">{pack.record_check}</p>
            <p className="text-sm text-text-secondary">{pack.note}</p>
          </div>
        )}
      </Load>
    </main>
  )
}
