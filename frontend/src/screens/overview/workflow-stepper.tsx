import { Button } from '@/components/ui/button'
import { useI18n } from '@/i18n'
import { RefusalNotice } from '@/components/hissa/refusal'
import { plain } from '@/components/hissa/wording'
import { cn } from '@/lib/cn'
import { isStop, WORKFLOW, type CaseState } from './model'

type Position = 'done' | 'current' | 'pending'

export function WorkflowStepper({ state, onMove }: { state: CaseState; onMove: (to: string) => void }) {
  const { code } = useI18n()
  const stopped = isStop(state.state)
  // A stopped case does not report where it stood, so no stage is claimed as done.
  const at = WORKFLOW.indexOf(state.state as never)
  const position = (i: number): Position => (stopped ? 'pending' : i < at ? 'done' : i === at ? 'current' : 'pending')
  // Stops have their own panel.
  const moves = state.transitions.filter((x) => !isStop(x.to_state))

  return (
    <section aria-labelledby="stages" className="card">
      <h2 id="stages" className="card-title">Where the case stands</h2>
      {stopped && <p className="mb-3 text-sm text-text-secondary">The case has ended. The stage it had reached is not reported.</p>}
      <ol className="grid gap-x-2 gap-y-2 sm:grid-cols-7">
        {WORKFLOW.map((value, i) => {
          const p = position(i)
          return (
            <li key={value} data-position={p} aria-current={p === 'current' ? 'step' : undefined}
              className={cn('border-l-2 pl-3 text-sm sm:border-l-0 sm:border-t-2 sm:pl-0 sm:pt-2',
                p === 'current' ? 'border-accent font-semibold' : p === 'done' ? 'border-text-primary' : 'border-border text-text-tertiary')}>
              {code(value)}
              {p !== 'pending' && <span className="ml-2 text-xs font-normal text-text-secondary sm:ml-0 sm:block">{p === 'done' ? 'Done' : 'Now'}</span>}
            </li>
          )
        })}
      </ol>
      {moves.map((x) => (
        <div key={x.to_state} className="mt-5 border-t border-border pt-4">
          {x.guard_met ? (
            <Button variant="primary" onClick={() => onMove(x.to_state)}>Move to: {code(x.to_state)}</Button>
          ) : (
            <>
              <p className="text-sm">
                <span className="font-semibold">Next stage, {code(x.to_state)}: not open yet.</span>{' '}
                <span className="inline-block text-text-secondary first-letter:uppercase">{plain((x.refusal?.code === 'INVALID_TRANSITION' ? x.refusal.detail : null) ?? x.refusal?.reason ?? 'The conditions for this step are not met yet.')}</span>
              </p>
              {x.refusal && (
                <details className="mt-1">
                  <summary className="link w-fit text-sm">Provision and what would settle it</summary>
                  <div className="mt-2"><RefusalNotice refusal={x.refusal} /></div>
                </details>
              )}
            </>
          )}
        </div>
      ))}
    </section>
  )
}
