import { CheckOutcome, type CheckId } from '@/components/hissa/check-outcome'
import { Icon } from '@/components/hissa/icons'
import { Button } from '@/components/ui/button'
import { useI18n } from '@/i18n'
import type { ChecksRun } from './model'

const IDS: CheckId[] = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']

export function ChecksPanel({ checks, hasParcel, onRun }: { checks: ChecksRun; hasParcel: boolean; onRun?: () => void }) {
  const { t, code } = useI18n()

  // Nothing has a result: eight "not run" cards would say nothing.
  if (checks.ran.length === 0 && !Object.values(checks.reasons).some((r) => r.includes('changed since'))) return null

  const outcome = (id: CheckId) => {
    if (id === 'D' && !hasParcel)
      return <CheckOutcome check="D" state="cannot-run" reason="The land this case is about has not been declared." />
    if (checks.ran.includes(id)) return <CheckOutcome check={id} state="examined" />
    const reason = checks.reasons[id]
    // The server words a stale result as "... changed since ...".
    if (reason?.includes('changed since')) return <CheckOutcome check={id} state="lapsed" onRerun={onRun} />
    // Untranslated server wording is shown as sent.
    return <CheckOutcome check={id} state="cannot-run" reason={reason ? code(`notRun.${reason}`).replace(/^notRun\./, '') : 'Not run yet.'} />
  }

  return (
    <section aria-labelledby="checks-heading">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="checks-heading" className="text-lg font-semibold">{t('checks')}</h2>
        {onRun && <Button onClick={onRun}>{t('runChecks')}</Button>}
      </div>
      <ul className="mt-4 grid items-start gap-4 sm:grid-cols-2">
        {IDS.map((id) => (
          <li key={id} data-check={id}>
            {outcome(id)}
            {id === 'D' && !hasParcel && onRun && (
              <div className="mt-2">
                <Button disabled aria-describedby="check-d-why">
                  <Icon name="lock" />
                  Run check D
                </Button>
                <p id="check-d-why" className="mt-1 text-sm text-text-secondary">
                  Locked until the land details are saved. <a className="link" href="#parcel">Declare the parcel</a>
                </p>
              </div>
            )}
          </li>
        ))}
      </ul>
    </section>
  )
}
