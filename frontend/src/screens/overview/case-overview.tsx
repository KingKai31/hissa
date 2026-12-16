import { CaseHead, VerdictLine } from '@/app/case-head'
import { Load, type LoadQuery } from '@/components/hissa/load'
import { RefusalNotice, Suspended } from '@/components/hissa/refusal'
import { BlockedNotice } from './blocked-notice'
import { ChecksPanel } from './checks-panel'
import { isStop, reversibility, type Overview, type Parcel } from './model'
import { ParcelPanel } from './parcel-panel'
import { StopControl, StopSummary } from './stop-control'
import { WorkflowStepper } from './workflow-stepper'

export type OverviewActions = {
  onMove: (to: string) => void
  onStop: (stop: string, reason: string) => void
  onRunChecks: () => void
  onDeclareParcel: (parcel: Parcel) => void
}

export function CaseOverview({ caseId, query, ...actions }: { caseId: string; query: LoadQuery<Overview> } & OverviewActions) {
  return (
    <main className="shell py-4">
      <Load query={query}>
        {(data) => {
          const { state } = data
          const stopped = isStop(state.state)
          // A final stop takes no more work: nothing to run or declare.
          const final = stopped && reversibility(state.state) === 'terminal'
          return (
            <>
              <CaseHead caseId={caseId} page="overview" data={data} title={data.deceasedName ?? 'Case'}
                purpose="What Hissa concluded about this inheritance case, why, and what would change it." />
              <div className="flex flex-col gap-6 pb-10 pt-6">
                <VerdictLine data={data} />
                {state.stop && <StopSummary stop={state.stop} />}
                {data.refusals?.map((r) => <RefusalNotice key={r.code} refusal={r} />)}
                {data.suspends && data.suspends.length > 0 && <Suspended suspends={data.suspends} blocked={data.blockedActions} />}
                {data.block && <BlockedNotice code={data.block} />}
                <WorkflowStepper state={state} onMove={actions.onMove} />
                {!data.parcel && !final && <ParcelPanel parcel={null} onDeclare={actions.onDeclareParcel} />}
                <ChecksPanel checks={data.checks} hasParcel={data.parcel !== null} onRun={final ? undefined : actions.onRunChecks} />
                {!stopped && (
                  <details className="border-t border-border pt-4">
                    <summary className="w-fit text-sm font-medium text-text-secondary">End this case (withdraw or refer)</summary>
                    <div className="mt-3 max-w-2xl">
                      <StopControl available={state.transitions.map((x) => x.to_state).filter(isStop)} onRecord={actions.onStop} />
                    </div>
                  </details>
                )}
              </div>
            </>
          )
        }}
      </Load>
    </main>
  )
}
