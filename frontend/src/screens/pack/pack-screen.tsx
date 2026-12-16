import { CaseHead, VerdictLine } from '@/app/case-head'
import { EvidenceCard } from '@/components/hissa/evidence-card'
import { MutationBanner } from '@/components/hissa/mutation-banner'
import { Load, type LoadQuery } from '@/components/hissa/load'
import { RefusalNotice, Suspended } from '@/components/hissa/refusal'
import { useI18n } from '@/i18n'
import type { Pack } from '@/api/adapter'
import type { Overview } from '@/screens/overview/model'

/** The default pack, which carries no figure. `overview` adds who and what land it is about, and the
    refusals recorded against a death, so the page stands alone. */
export function PackScreen({ caseId, query, overview }: { caseId: string; query: LoadQuery<Pack>; overview?: Overview }) {
  const { t } = useI18n()
  return (
    <main className="shell py-4">
      <CaseHead caseId={caseId} page="pack" data={overview} title={t('pack.heading')}
        purpose={t('head.packPurpose')} />
      <div className="pb-10 pt-6">
        <Load query={query}>
          {({ pack, held, suspends, blockedActions }) => {
            const refusals = overview?.refusals?.length ? overview.refusals : held ? [held] : []
            return (
              <article className="flex max-w-3xl flex-col gap-6">
                {overview && <VerdictLine data={{ ...overview, suspends, refusals }} />}
                {blockedActions.includes('build_pack') && (
                  <p className="border-l-2 border-border-strong pl-3 text-sm">{t('pack.held')}</p>
                )}
                {refusals.map((r) => <RefusalNotice key={r.code} refusal={r} />)}
                {suspends.length > 0 && <Suspended suspends={suspends} blocked={blockedActions} />}
                {(pack.stale || pack.superseded_by) && (
                  <section data-pack-standing className="card">
                    <h2 className="card-title">{t('pack.stale')}</h2>
                    <ul lang="en" className="list-disc pl-5">{pack.standing_notes.map((n) => <li key={n}>{n}</li>)}</ul>
                  </section>
                )}
                <section>
                  <h2 className="card-title">{t('pack.shows')}</h2>
                  <EvidenceCard lines={pack.evidence_card} />
                </section>
                {pack.mutation_banner && <MutationBanner banner={pack.mutation_banner} />}
                {pack.negative_searches.length > 0 && (
                  <section className="card">
                    <h2 className="card-title">{t('pack.nothing')}</h2>
                    <ul lang="en" className="flex flex-col gap-1">{pack.negative_searches.map((n) => <li key={n}>{n}</li>)}</ul>
                  </section>
                )}
                <footer className="border-t border-border pt-4 text-sm text-text-secondary">
                  <p lang="en">{pack.note}</p>
                  <p lang="en">{pack.record_check}</p>
                  <p className="mt-2 break-words">{t('pack.meta', { id: pack.case_id, date: pack.issued_at.slice(0, 10) })}</p>
                </footer>
              </article>
            )
          }}
        </Load>
      </div>
    </main>
  )
}
