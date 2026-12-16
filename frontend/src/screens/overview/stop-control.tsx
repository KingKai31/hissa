import { Spotlight } from '@/components/ui/spotlight'
import { useState } from 'react'
import { StatusBadge } from '@/components/hissa/status-badge'
import { Button } from '@/components/ui/button'
import { useI18n } from '@/i18n'
import { cn } from '@/lib/cn'
import { REFERRAL, reversibility, STOPS, type Stop } from './model'

/** Whether the case can come back, in words, before and after committing. */
export function ReversibilityNote({ stop }: { stop: string }) {
  const { t } = useI18n()
  const kind = reversibility(stop)
  return (
    <p data-reversibility={kind} className={cn('text-sm font-semibold', kind === 'terminal' ? 'text-danger' : 'text-text-primary')}>
      {kind === 'terminal' && `This cannot be undone. ${t('terminal')}`}
      {kind === 'reversible' && `Reversible. ${t('reopenLater')}`}
      {kind === 'conditional' && `Reversible only on a condition. ${t('reopenByReplacing')}`}
    </p>
  )
}

/** Meaning and resolver are unverified procedural guidance; the callers say so. */
export function StopMeaning({ stop }: { stop: string }) {
  const { t, code } = useI18n()
  // Guidance exists only for the stops that have words; the others show their reason alone.
  if (code(`stopMeans.${stop}`) === `stopMeans.${stop}`) return null
  return (
    <dl className="mt-1 text-sm text-text-secondary">
      <dt className="font-medium">{t('means')}</dt>
      <dd>{code(`stopMeans.${stop}`)}</dd>
      <dt className="mt-1 font-medium">{t('resolver')}</dt>
      <dd>{code(`stopWho.${stop}`)}</dd>
    </dl>
  )
}

export function StopSummary({ stop }: { stop: Stop }) {
  const { t } = useI18n()
  return (
    <section data-stop-summary className="rounded-card border-2 border-warning bg-warning-subtle p-5 shadow-card sm:p-6">
      <h2 className="card-title">{stop.stop_state === REFERRAL ? 'This case has ended' : t('stopped')}</h2>
      <div className="mt-2">
        <StatusBadge value={stop.stop_state} tone="warning" />
      </div>
      {stop.reason && (
        <p className="mt-2">
          {t('reasonGiven')}: <q>{stop.reason}</q>
        </p>
      )}
      <StopMeaning stop={stop.stop_state} />
      <div className="mt-3">
        <ReversibilityNote stop={stop.stop_state} />
      </div>
      <p className="mt-2 text-xs text-text-secondary">{t('unverified')}</p>
    </section>
  )
}

/* Nothing here is a <form> and nothing is preselected, so neither Enter in a field nor tabbing
   through can record a stop. It takes: open, choose, type, tick (if final), then activate. */
export function StopControl({ available, onRecord }: {
  available: string[]
  onRecord: (stop: string, reason: string) => void
}) {
  const { t, code } = useI18n()
  const [open, setOpen] = useState(false)
  const [stop, setStop] = useState('')
  const [reason, setReason] = useState('')
  const [sure, setSure] = useState(false)
  const referral = stop === REFERRAL
  const needsTick = stop !== '' && reversibility(stop) === 'terminal'
  const ready = stop !== '' && reason.trim().length >= 3 && (!needsTick || sure)
  const close = () => {
    setOpen(false)
    setStop('')
    setReason('')
    setSure(false)
  }

  return (
    <section aria-labelledby="stop-heading" data-stop-control className="card border-2 border-danger"><Spotlight />
      <h2 id="stop-heading" className="card-title">{t('stopHeading')}</h2>
      <p className="mt-1 text-sm text-text-secondary">{t('stopIntro')}</p>
      {!open ? (
        <Button className="mt-3 border-danger" onClick={() => setOpen(true)}>
          {t('stopOpen')}
        </Button>
      ) : (
        <div className="mt-4" onKeyDown={(e) => e.key === 'Escape' && close()}>
          <fieldset>
            <legend className="font-medium">{t('whichStop')}</legend>
            <p className="text-xs text-text-secondary">{t('unverified')}</p>
            {STOPS.map((s) => (
              <div key={s} className={cn('mt-2 rounded-card border p-3', s === stop ? 'border-danger' : 'border-border')}>
                <label className="flex min-h-touch gap-3">
                  <input
                    type="radio"
                    name="stop-state"
                    value={s}
                    className="mt-1 h-4 w-4 shrink-0"
                    checked={s === stop}
                    disabled={!available.includes(s)}
                    onChange={() => {
                      setStop(s)
                      setSure(false) // a tick never carries over to another stop
                    }}
                  />
                  <span className="min-w-0">
                    <span className="block font-medium">{code(s)}</span>
                    <span className="code-badge">{s}</span>
                  </span>
                </label>
                <StopMeaning stop={s} />
                <p className="mt-1 text-xs font-semibold">
                  {{ reversible: 'Reversible', conditional: 'Reversible on a condition', terminal: 'Final' }[reversibility(s)]}
                  {!available.includes(s) && ' · not available from this stage'}
                </p>
              </div>
            ))}
          </fieldset>

          <div data-commit className="mt-4 border-t-2 border-danger pt-4">
            {stop === '' ? (
              <p className="text-sm text-text-secondary">Choose a stop above.</p>
            ) : (
              <>
                <p className="mb-1 font-semibold">{code(stop)}</p>
                {referral && <p className="mb-2 text-sm">{t('referralOnly')}</p>}
                <ReversibilityNote stop={stop} />
              </>
            )}
            <label className="field-label mt-4">
              {t('why')}
              <textarea
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                rows={3}
                maxLength={1000}
                autoComplete="off"
                autoCorrect="off"
                spellCheck={false}
                data-lpignore="true"
                data-1p-ignore="true"
                className="field"
              />
            </label>
            {needsTick && (
              <label className="mt-3 flex min-h-touch gap-3 text-sm">
                <input type="checkbox" className="mt-1 h-4 w-4 shrink-0" checked={sure} onChange={(e) => setSure(e.target.checked)} />
                {t(referral ? 'referralConfirm' : 'understand')}
              </label>
            )}
            <div className="mt-3 flex flex-wrap gap-3">
              <Button
                data-record
                className="border-2 border-danger text-danger"
                disabled={!ready}
                // A key held down from the previous control must not click this one.
                onKeyDown={(e) => e.repeat && e.preventDefault()}
                onClick={() => {
                  onRecord(stop, reason.trim())
                  close()
                }}
              >
                {referral ? t('referralRecord') : t('record')}
              </Button>
              <Button variant="ghost" onClick={close}>
                {t('cancel')}
              </Button>
            </div>
          </div>
        </div>
      )}
    </section>
  )
}
