import { IconBadge } from '@/components/hissa/icon-badge'
import { Icon } from '@/components/hissa/icons'
import { useI18n } from '@/i18n'
import { cn } from '@/lib/cn'
import type { SignatureResult } from './model'

/* Four outcomes, four looks: colour, border and icon all differ, and each says what it means.
   Dashed is left alone because it means "proposed" everywhere else. */
export const SIGNATURE_STYLE = {
  SIGNATURE_VALID: { box: 'border-2 border-success bg-surface', tone: 'text-success', chip: 'success', badge: 'bg-success-subtle text-success', icon: 'check',
    means: 'sig.valid' },
  SIGNATURE_INVALID: { box: 'border-l-8 border-y-2 border-r-2 border-danger bg-danger-subtle', tone: 'text-danger', chip: 'danger', badge: 'bg-surface text-danger', icon: 'cross',
    means: 'sig.invalid' },
  SIGNATURE_UNVERIFIED: { box: 'border-4 border-double border-info bg-surface', tone: 'text-info', chip: 'info', badge: 'text-info', icon: 'proposed',
    means: 'sig.unchecked' },
  NO_SIGNATURE_PRESENT: { box: 'border border-border-strong bg-surface-muted', tone: 'text-text-secondary', chip: 'neutral', badge: '', icon: 'dash',
    means: 'sig.none' },
} as const

export function SignatureCard({ result }: { result: SignatureResult }) {
  const { t, code } = useI18n()
  const style = SIGNATURE_STYLE[result]
  return (
    <div data-signature={result} className={cn('rounded-card p-4', style.box)}>
      <p className={cn('flex items-center gap-2 font-semibold', style.tone)}>
        <IconBadge name={style.icon} tone={style.chip} />
        {code(result)}
      </p>
      <p className={cn('code-badge mt-1', style.badge)}>{result}</p>
      <p className="mt-1 text-sm">{t(style.means)}</p>
    </div>
  )
}

/** The stored file differs from what was uploaded. Ink-dark, so it reads as neither error nor warning. */
export function TamperNotice({ recordedHash }: { recordedHash: string }) {
  const { t } = useI18n()
  return (
    <div data-tamper role="alert" className="overflow-hidden rounded-card border-2 border-text-primary bg-surface">
      <p className="flex gap-2 bg-text-primary px-4 py-2 font-semibold text-bg">
        <Icon name="seal" />
        {t('tamper.title')}
      </p>
      <div className="px-4 py-3 text-sm">
        <p>{t('tamper.body')}</p>
        <p className="mt-2 text-text-secondary">
          {t('tamper.hash')} <code className="break-all">{recordedHash}</code>
        </p>
        <p className="mt-2 font-semibold">{t('tamper.again')}</p>
      </div>
    </div>
  )
}
