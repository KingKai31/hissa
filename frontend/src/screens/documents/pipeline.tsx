import { motion, useReducedMotion } from 'motion/react'
import { Icon } from '@/components/hissa/icons'
import { useI18n, type Key, type Vars } from '@/i18n'
import { cn } from '@/lib/cn'
import { canRead, type CaseDocument, type Running } from './model'
import { SIGNATURE_STYLE } from './signature-result'

export type StepState = 'waiting' | 'ready' | 'running' | 'done' | 'attention' | 'held'
export type Step = { key: Running; title: Key; state: StepState; note: Key | null; vars?: Vars }

/** Where each of the three steps stands. A step lights only when the one before it has finished. */
export function steps(doc: CaseDocument, running: Running | null): Step[] {
  const { verification_result: signature, extraction, tampered } = doc
  const read = extraction.status
  const verify: StepState = tampered ? 'held'
    : running === 'verify' ? 'running'
    : signature === null ? 'ready'
    : signature === 'SIGNATURE_VALID' ? 'done' : 'attention'
  const values: StepState = tampered ? 'held'
    : running === 'read' ? 'running'
    : !canRead(signature) ? 'waiting'
    : read === 'NOT_RUN' ? 'ready'
    : read === 'COMPLETED' ? 'done' : 'attention'
  const count = extraction.proposals.length
  return [
    { key: 'upload', title: 'upload', state: tampered ? 'held' : 'done',
      note: tampered ? 'pipe.mismatch' : 'pipe.stored', vars: { hash: doc.content_sha256.slice(0, 8) } },
    { key: 'verify', title: 'verify', state: verify,
      note: ({ waiting: null, ready: 'pipe.notChecked', running: 'pipe.checking', held: 'pipe.held',
        done: 'SIGNATURE_VALID', attention: signature ? SIGNATURE_STYLE[signature].means : null } as const)[verify] },
    { key: 'read', title: 'pipe.readTitle', state: values,
      note: ({ waiting: signature === null ? 'pipe.after' : 'pipe.blocked', ready: 'pipe.notRead', running: 'pipe.reading', held: 'pipe.held',
        done: 'pipe.proposed', attention: 'pipe.nothingRead' } as const)[values], vars: { n: count } },
  ]
}

const NODE: Record<StepState, string> = {
  waiting: 'border-border bg-surface text-text-tertiary',
  ready: 'border-accent bg-surface text-accent-text',
  running: 'border-accent bg-accent-subtle text-accent-text',
  done: 'border-accent bg-accent text-accent-contrast',
  attention: 'border-text-secondary bg-surface-muted text-text-primary',
  held: 'border-text-primary bg-text-primary text-bg',
}

export function Pipeline({ doc, running }: { doc: CaseDocument; running: Running | null }) {
  const still = useReducedMotion()
  const { t } = useI18n()
  const list = steps(doc, running)
  return (
    <ol aria-label={t('pipe.progress')} className="flex flex-col sm:flex-row">
      {list.map((step, i) => {
        const next = list[i + 1]
        const flowing = next?.state === 'running'
        const lit = next !== undefined && (next.state === 'done' || next.state === 'attention')
        const settled = step.state === 'done' || step.state === 'attention'
        return (
          <li key={step.key} data-step={step.key} data-state={step.state} className="flex gap-3 sm:flex-1 sm:flex-col sm:gap-2">
            <div className="flex flex-col items-center sm:flex-row">
              <span className="relative flex h-12 w-12 shrink-0">
                {step.state === 'running' && (
                  <span aria-hidden="true" className="absolute inset-0 animate-ring rounded-pill border-2 border-accent motion-reduce:animate-none" />
                )}
                {/* Re-keyed on state, so the node pops each time it lights up. */}
                <motion.span
                  key={step.state}
                  initial={settled && !still ? { scale: 0.6 } : false}
                  animate={{ scale: 1 }}
                  transition={{ type: 'spring', stiffness: 420, damping: 18 }}
                  className={cn('flex h-12 w-12 items-center justify-center rounded-pill border-2 text-lg font-semibold', NODE[step.state])}
                >
                  {step.state === 'done' ? <Icon name="check" /> : step.state === 'held' ? <Icon name="seal" /> : step.state === 'attention' ? '!' : i + 1}
                </motion.span>
              </span>
              {next && (
                <span
                  aria-hidden="true"
                  data-connector={flowing ? 'flowing' : lit ? 'lit' : 'idle'}
                  className={cn(
                    'min-h-12 w-1 flex-1 sm:mx-2 sm:h-1 sm:min-h-0 sm:w-auto',
                    lit ? 'bg-accent' : 'bg-border',
                    flowing &&
                      'animate-transmit bg-[linear-gradient(135deg,currentColor_25%,transparent_25%,transparent_50%,currentColor_50%,currentColor_75%,transparent_75%)] bg-[length:12px_12px] text-accent-text motion-reduce:animate-none',
                  )}
                />
              )}
            </div>
            <div className="pb-4 sm:pb-0 sm:pr-4">
              <p className={cn('font-semibold', step.state === 'waiting' ? 'text-text-tertiary' : 'text-text-primary')}>{t(step.title)}</p>
              <p className="text-sm text-text-secondary" aria-live="polite">{step.note && t(step.note, step.vars)}</p>
            </div>
          </li>
        )
      })}
    </ol>
  )
}
