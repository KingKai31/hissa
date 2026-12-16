import { Load, type LoadQuery } from '@/components/hissa/load'
import { RefusalNotice, Suspended } from '@/components/hissa/refusal'
import { Spotlight } from '@/components/ui/spotlight'
import type { Pack } from '@/api/adapter'

/** The default pack, which carries no figure, with the reasons a paused case gives beside it. */
export function PackScreen({ caseId, query }: { caseId: string; query: LoadQuery<Pack> }) {
  return (
    <main className="mx-auto max-w-6xl px-4 py-10">
      <h1 className="page-title mb-4">Pack</h1>
      <p className="mb-8"><a href={`/cases/${caseId}`} className="nav-link">Back to the case</a></p>
      <Load query={query}>
        {({ pack, held, suspends, blockedActions }) => (
          <div className="flex max-w-3xl flex-col gap-6">
            {held && <RefusalNotice refusal={held} />}
            {suspends.length > 0 && <Suspended suspends={suspends} blocked={blockedActions} />}
            {(pack.stale || pack.superseded_by) && (
              <section data-pack-standing className="card"><Spotlight />
                <h2 className="card-title">This pack may be out of date</h2>
                <ul className="mt-2 list-disc pl-5">{pack.standing_notes.map((n) => <li key={n}>{n}</li>)}</ul>
              </section>
            )}
            <section className="card"><Spotlight />
              <h2 className="card-title">What the file shows</h2>
              <ul className="mt-2 flex flex-col gap-2">{pack.evidence_card.map((line) => <li key={line}>{line}</li>)}</ul>
            </section>
            {pack.mutation_banner && (
              <section data-mutation-banner className="rounded-card border border-warning bg-warning-subtle p-5 shadow-card sm:p-6">
                <h2 className="card-title">{pack.mutation_banner.title}</h2>
                <p className="mt-2">{pack.mutation_banner.body}</p>
                <ul className="mt-2 flex flex-col gap-1">
                  {pack.mutation_banner.quotes.map((q) => <li key={q.source}>{q.source}: <q>{q.text}</q></li>)}
                </ul>
              </section>
            )}
            {pack.negative_searches.length > 0 && (
              <section className="card"><Spotlight />
                <h2 className="card-title">Searches that found nothing</h2>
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
