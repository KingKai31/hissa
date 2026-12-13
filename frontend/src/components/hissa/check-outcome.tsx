import { IconBadge } from '@/components/hissa/icon-badge'
import { Button } from '@/components/ui/button'
import { useI18n } from '@/i18n'
import { cn } from '@/lib/cn'
import { Icon } from './icons'

export type CheckId = 'A' | 'B' | 'C' | 'D' | 'E' | 'F' | 'G' | 'H'

type Props = { check: CheckId } & (
  | { state: 'examined' }
  | { state: 'cannot-run'; reason: string }
  | { state: 'lapsed'; onRerun?: () => void }
)

/* Three outcomes, none of them a failure: no `danger` anywhere here. "Examined" says the check ran,
   not that it passed, so it gets no success colour either. */
const STYLE = {
  examined: { box: 'border-border bg-surface', tone: 'text-info', icon: 'check', chip: 'accent' },
  'cannot-run': { box: 'border-border bg-surface-muted', tone: 'text-text-secondary', icon: 'dash', chip: 'info' },
  lapsed: { box: 'border-warning bg-warning-subtle', tone: 'text-warning', icon: 'refresh', chip: 'warning' },
} as const

export function CheckOutcome(props: Props) {
  const { t, code } = useI18n()
  const style = STYLE[props.state]
  // The lapsed heading is the phrase lapsedHelp itself quotes, so no new translation is introduced.
  const [, lapsedTitle] = /"(.+?)"/.exec(t('lapsedHelp'))!
  const title = { examined: t('checksRan'), 'cannot-run': t('NOT_RUN'), lapsed: lapsedTitle }[props.state]

  return (
    <div data-check-state={props.state} className={cn('rounded-card border p-6 shadow-card', style.box)}>
      <p className="mb-2 text-lg font-semibold text-text-primary">{code(`check.${props.check}`)}</p>
      <p className="code-badge">{props.check}</p>
      <p className={cn('mt-4 flex items-center gap-2 text-sm font-semibold', style.tone)}>
        <IconBadge name={style.icon} tone={style.chip} className={props.state === 'cannot-run' ? 'bg-surface' : undefined} />
        {title}
      </p>
      {props.state === 'cannot-run' && <p className="mt-1 text-sm text-text-secondary">{props.reason}</p>}
      {props.state === 'lapsed' && (
        <>
          <p className="mt-1 text-sm text-text-secondary">{t('lapsedHelp')}</p>
          {props.onRerun && (
            <Button className="mt-3" onClick={props.onRerun}>
              <Icon name="refresh" />
              {t('runChecks')}
            </Button>
          )}
        </>
      )}
    </div>
  )
}
