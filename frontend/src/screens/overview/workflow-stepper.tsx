import { IconBadge } from '@/components/hissa/icon-badge'
import { StatusBadge } from '@/components/hissa/status-badge'
import { Button } from '@/components/ui/button'
import { useI18n } from '@/i18n'
import { RefusalNotice } from '@/components/hissa/refusal'
import { isStop, WORKFLOW, type CaseState } from './model'

type Position = 'done' | 'current' | 'pending'

function Tile({ value, position, note, tone, step }: { value: string; position: Position; note: string; tone?: 'warning'; step?: number }) {
  const current = position === 'current'
  return (
    <li data-position={position} aria-current={current ? 'step' : undefined}>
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
    </li>
  )
}

export function WorkflowStepper({ state, onMove }: { state: CaseState; onMove: (to: string) => void }) {
  const { t, code } = useI18n()
  const stopped = isStop(state.state)
  // A stopped case does not report where it stood, so no stage is claimed as done.
  const at = WORKFLOW.indexOf(state.state as never)
  const position = (i: number): Position =>
    stopped ? 'pending' : i < at ? 'done' : i === at ? 'current' : 'pending'
  const NOTE = { done: t('stage.completed'), current: t('stage.current'), pending: t('stage.pending') }
  // Stops have their own panel.
  const moves = state.transitions.filter((x) => !isStop(x.to_state))

  return (
    <section aria-labelledby="stages" className="card">
      <h2 id="stages" className="card-title">{t('stage.heading')}</h2>
      {stopped && <p className="mt-1 text-sm text-text-secondary">{t('stage.ended')}</p>}
      <ol className="mt-4 grid gap-3 sm:grid-cols-3">
        {WORKFLOW.map((value, i) => (
          <Tile key={value} value={value} step={i + 1} position={position(i)} note={stopped ? t('stage.label') : NOTE[position(i)]} />
        ))}
      </ol>
      <h3 className="mt-4 border-t border-border pt-4 text-sm font-semibold">{t('stage.branches')}</h3>
      <ul className="mt-3 grid gap-3 sm:grid-cols-3">
        {stopped ? (
          <Tile value={state.state} tone="warning" position="current" note={t('stage.currentEnded')} />
        ) : (
          <li className="rounded-badge border border-border p-2 text-sm text-text-tertiary">
            {t('stage.anyStop')}
          </li>
        )}
      </ul>
      {moves.length > 0 && (
        <div className="mt-4 flex flex-col items-start gap-2 border-t border-border pt-4">
          {moves.map((x) => (
            <div key={x.to_state}>
              <Button variant="primary" disabled={!x.guard_met} onClick={() => onMove(x.to_state)}>
                {t('stage.moveTo', { stage: code(x.to_state) })}
              </Button>
              {!x.guard_met && (x.refusal ? <div className="mt-2"><RefusalNotice refusal={x.refusal} /></div> : (
                <p className="mt-1 text-sm text-text-secondary">{t('stage.unmet')}</p>
              ))}
            </div>
          ))}
        </div>
      )}
    </section>
  )
}
