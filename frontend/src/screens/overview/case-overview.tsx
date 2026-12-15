import { Load, type LoadQuery } from '@/components/hissa/load'
import { Suspended } from '@/components/hissa/refusal'
import { useI18n } from '@/i18n'
import { BlockedNotice } from './blocked-notice'
import { ChecksPanel } from './checks-panel'
import { isStop, MISMATCH, reversibility, type Overview, type Parcel } from './model'
import { ParcelPanel } from './parcel-panel'
import { StopControl, StopSummary } from './stop-control'
import { WorkflowStepper } from './workflow-stepper'

export type OverviewActions = {
  onMove: (to: string) => void
  onStop: (stop: string, reason: string) => void
  onRunChecks: () => void
  onDeclareParcel: (parcel: Parcel) => void
}

const SCREENS = [
  ['documents', 'Documents'], ['graph', 'Family'], ['identity', 'Identity reviews'], ['consent', 'Consent'],
  ['computation', 'Computation'], ['defects', 'Defects'], ['packet', 'Packs'], ['reconciliation', 'Reconciliation'], ['ledger', 'Ledger'],
]

export function CaseOverview({ caseId, query, ...actions }: { caseId: string; query: LoadQuery<Overview> } & OverviewActions) {
  const { t } = useI18n()
  return (
    <main className="mx-auto max-w-6xl px-4 py-10">
      <Load query={query}>
        {(data) => {
          const { state } = data
          const stopped = isStop(state.state)
          // A final stop takes no more work: nothing to run or declare.
          const final = stopped && reversibility(state.state) === 'terminal'
          return (
            <>
              <h1 className="page-title mb-4">{data.deceasedName ?? t('overview')}</h1>
              <p className="text-text-secondary">Date of death: {data.dateOfDeath}</p>
              <nav aria-label="Case screens" className="mb-8 mt-3 flex flex-wrap gap-x-5">
                {SCREENS.map(([path, name]) => (
                  <a key={path} href={`/cases/${caseId}/${path}`} className="nav-link">
                    {name}
                  </a>
                ))}
              </nav>
              <div className="grid items-start gap-8 lg:grid-cols-3">
                <div className="flex min-w-0 flex-col gap-6 lg:col-span-2">
                  {state.stop && <StopSummary stop={state.stop} />}
                  {state.state === MISMATCH && (
                    <section data-mismatch className="rounded-card border-2 border-warning bg-warning-subtle p-5 shadow-card sm:p-6">
                      <h2 className="card-title">The updated record does not match the mutation order</h2>
                      <p className="mt-1">
                        This is a branch of the case, not a failure.{' '}
                        <a className="link" href={`/cases/${caseId}/reconciliation`}>See the differences</a>
                      </p>
                    </section>
                  )}
                  {data.suspends && data.suspends.length > 0 && <Suspended suspends={data.suspends} />}
                  {data.block && <BlockedNotice code={data.block} />}
                  <WorkflowStepper state={state} onMove={actions.onMove} />
                  {(data.parcel || !final) && <ParcelPanel parcel={data.parcel} onDeclare={actions.onDeclareParcel} />}
                  <ChecksPanel checks={data.checks} hasParcel={data.parcel !== null} onRun={final ? undefined : actions.onRunChecks} />
                </div>
                {/* Its own column (last on a phone), away from the step buttons. */}
                {!stopped && (
                  <aside className="border-t border-border pt-6 lg:border-l lg:border-t-0 lg:pl-6 lg:pt-0">
                    <StopControl available={state.transitions.map((x) => x.to_state).filter(isStop)} onRecord={actions.onStop} />
                  </aside>
                )}
              </div>
            </>
          )
        }}
      </Load>
    </main>
  )
}
