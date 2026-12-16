import { CaseHead, VerdictLine } from '@/app/case-head'
import { EvidenceCard } from '@/components/hissa/evidence-card'
import { MutationBanner } from '@/components/hissa/mutation-banner'
import { Load, type LoadQuery } from '@/components/hissa/load'
import { RefusalNotice, Suspended } from '@/components/hissa/refusal'
import type { Pack } from '@/api/adapter'
import type { Overview } from '@/screens/overview/model'

/** The default pack, which carries no figure. `overview` adds who and what land it is about, and the
    refusals recorded against a death, so the page stands alone. */
export function PackScreen({ caseId, query, overview }: { caseId: string; query: LoadQuery<Pack>; overview?: Overview }) {
  return (
    <main className="shell py-4">
      <CaseHead caseId={caseId} page="pack" data={overview} title="Case pack"
        purpose="For the family and their advocate: what the evidence in this inheritance case does and does not establish, and what stands in the way." />
      <div className="pb-10 pt-6">
        <Load query={query}>
          {({ pack, held, suspends, blockedActions }) => {
            const refusals = overview?.refusals?.length ? overview.refusals : held ? [held] : []
            return (
              <article className="flex max-w-3xl flex-col gap-6">
                {overview && <VerdictLine data={{ ...overview, suspends, refusals }} />}
                {blockedActions.includes('build_pack') && (
                  <p className="border-l-2 border-border-strong pl-3 text-sm">This pack is on hold and not ready to submit. It shows what is on file so far.</p>
                )}
                {refusals.map((r) => <RefusalNotice key={r.code} refusal={r} />)}
                {suspends.length > 0 && <Suspended suspends={suspends} blocked={blockedActions} />}
                {(pack.stale || pack.superseded_by) && (
                  <section data-pack-standing className="card">
                    <h2 className="card-title">This pack may be out of date</h2>
                    <ul className="list-disc pl-5">{pack.standing_notes.map((n) => <li key={n}>{n}</li>)}</ul>
                  </section>
                )}
                <section>
                  <h2 className="card-title">What the file shows, and where it stops</h2>
                  <EvidenceCard lines={pack.evidence_card} />
                </section>
                {pack.mutation_banner && <MutationBanner banner={pack.mutation_banner} />}
                {pack.negative_searches.length > 0 && (
                  <section className="card">
                    <h2 className="card-title">Searches that found nothing</h2>
                    <ul className="flex flex-col gap-1">{pack.negative_searches.map((n) => <li key={n}>{n}</li>)}</ul>
                  </section>
                )}
                <footer className="border-t border-border pt-4 text-sm text-text-secondary">
                  <p>{pack.note}</p>
                  <p>{pack.record_check}</p>
                  <p className="mt-2 break-words">Case {pack.case_id} · issued {pack.issued_at.slice(0, 10)} · synthetic demonstration data</p>
                </footer>
              </article>
            )
          }}
        </Load>
      </div>
    </main>
  )
}
