import { IconBadge } from '@/components/hissa/icon-badge'
import { Spotlight } from '@/components/ui/spotlight'
import { motion, useReducedMotion } from 'motion/react'
import { StatusBadge } from '@/components/hissa/status-badge'
import { Button } from '@/components/ui/button'
import { useI18n } from '@/i18n'
import { isStop, MISMATCH, REFERRAL, WORKFLOW, type CaseState } from './model'

type Position = 'done' | 'current' | 'pending'

function Tile({ value, position, note, tone, step }: { value: string; position: Position; note: string; tone?: 'warning'; step?: number }) {
  const still = useReducedMotion()
  const current = position === 'current'
  return (
    <motion.li
      data-position={position}
      aria-current={current ? 'step' : undefined}
      // The current tile drops into its slot on the board.
      initial={current && !still ? { scale: 1.08, y: -8 } : false}
      animate={{ scale: 1, y: 0 }}
      transition={{ type: 'spring', stiffness: 500, damping: 24 }}
    >
      <StatusBadge
        value={value}
        tone={current ? (tone ?? 'accent') : position}
        className={`flex w-full items-start gap-2 p-3 ${current ? 'border-2 font-semibold shadow-card' : ''}`}
        lead={step && (
          <span data-step-number className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-[50%] border ${current ? 'border-accent bg-accent text-accent-contrast' : 'border-border-strong bg-surface text-text-secondary'}`}>
            {step}
          </span>
        )}
      />
      <span className={`mt-1 flex items-center gap-1 text-xs ${current ? 'font-semibold text-text-primary' : 'text-text-tertiary'}`}>
        {position === 'done' && <IconBadge name="check" tone="success" />}
        {note}
      </span>
    </motion.li>
  )
}

export function WorkflowStepper({ state, onMove }: { state: CaseState; onMove: (to: string) => void }) {
  const { code } = useI18n()
  const stopped = isStop(state.state)
  const mismatch = state.state === MISMATCH
  // A stopped case does not report where it stood, so no stage is claimed as done.
  const at = mismatch ? WORKFLOW.indexOf('POST_MUTATION_RECONCILED') : WORKFLOW.indexOf(state.state as never)
  const position = (i: number): Position =>
    stopped ? 'pending' : i < at ? 'done' : i === at && !mismatch ? 'current' : 'pending'
  const NOTE = { done: 'Completed', current: 'Current', pending: 'Not reached' }
  // Stops have their own panel; only a comparison may record the last two.
  const moves = state.transitions.filter(
    (x) => !isStop(x.to_state) && x.to_state !== MISMATCH && x.to_state !== 'POST_MUTATION_RECONCILED',
  )

  return (
    <section aria-labelledby="stages" className="card"><Spotlight />
      <h2 id="stages" className="card-title">Stages</h2>
      {stopped && <p className="mt-1 text-sm text-text-secondary">The case has ended or stopped. The stage it had reached is not reported.</p>}
      <ol className="mt-4 grid gap-3 sm:grid-cols-3">
        {WORKFLOW.map((value, i) => (
          <Tile key={value} value={value} step={i + 1} position={position(i)} note={stopped ? 'Stage' : NOTE[position(i)]} />
        ))}
      </ol>
      <h3 className="mt-4 border-t border-border pt-4 text-sm font-semibold">Branches</h3>
      <ul className="mt-3 grid gap-3 sm:grid-cols-3">
        <Tile
          value={MISMATCH}
          tone="warning"
          position={mismatch ? 'current' : 'pending'}
          note={mismatch ? 'Current · branched after stage 10' : 'Branch after stage 10'}
        />
        {stopped ? (
          <Tile value={state.state} tone="warning" position="current" note={state.state === REFERRAL ? 'Current · case ended' : 'Current · stopped'} />
        ) : (
          <li className="rounded-badge border border-border p-2 text-sm text-text-tertiary">
            A stop can be recorded from any active stage.
          </li>
        )}
      </ul>
      {moves.length > 0 && (
        <div className="mt-4 flex flex-col items-start gap-2 border-t border-border pt-4">
          {moves.map((x) => (
            <div key={x.to_state}>
              <Button variant="primary" disabled={!x.guard_met} onClick={() => onMove(x.to_state)}>
                Move to: {code(x.to_state)}
              </Button>
              {!x.guard_met && (
                <p className="mt-1 text-sm text-text-secondary">
                  {x.to_state === 'HEIR_GRAPH_DRAFTED'
                    ? 'Needs a death certificate with a verified signature.'
                    : 'The conditions for this step are not met yet.'}
                </p>
              )}
            </div>
          ))}
        </div>
      )}
    </section>
  )
}
