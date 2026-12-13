import { IconBadge } from '@/components/hissa/icon-badge'
import { Icon } from '@/components/hissa/icons'
import { useI18n } from '@/i18n'
import { cn } from '@/lib/cn'
import type { SignatureResult } from './model'

/* Four outcomes, four looks: colour, border and icon all differ, and each says what it means.
   Dashed is left alone because it means "proposed" everywhere else. */
export const SIGNATURE_STYLE = {
  SIGNATURE_VALID: { box: 'border-2 border-success bg-surface', tone: 'text-success', chip: 'success', badge: 'bg-success-subtle text-success', icon: 'check',
    means: 'The signature checks out.' },
  SIGNATURE_INVALID: { box: 'border-l-8 border-y-2 border-r-2 border-danger bg-danger-subtle', tone: 'text-danger', chip: 'danger', badge: 'bg-surface text-danger', icon: 'cross',
    means: 'The signature check failed. Do not rely on this copy.' },
  SIGNATURE_UNVERIFIED: { box: 'border-4 border-double border-info bg-surface', tone: 'text-info', chip: 'info', badge: 'text-info', icon: 'proposed',
    means: 'A signature is there but could not be checked. That is not the same as invalid.' },
  NO_SIGNATURE_PRESENT: { box: 'border border-border-strong bg-surface-muted', tone: 'text-text-secondary', chip: 'neutral', badge: '', icon: 'dash',
    means: 'This file carries no digital signature.' },
} as const

export function SignatureCard({ result }: { result: SignatureResult }) {
  const { code } = useI18n()
  const style = SIGNATURE_STYLE[result]
  return (
    <div data-signature={result} className={cn('rounded-card p-4', style.box)}>
      <p className={cn('flex items-center gap-2 font-semibold', style.tone)}>
        <IconBadge name={style.icon} tone={style.chip} />
        {code(result)}
      </p>
      <p className={cn('code-badge mt-1', style.badge)}>{result}</p>
      <p className="mt-1 text-sm">{style.means}</p>
    </div>
  )
}

/** The stored file differs from what was uploaded. Ink-dark, so it reads as neither error nor warning. */
export function TamperNotice({ recordedHash }: { recordedHash: string }) {
  return (
    <div data-tamper role="alert" className="overflow-hidden rounded-card border-2 border-text-primary bg-surface">
      <p className="flex gap-2 bg-text-primary px-4 py-2 font-semibold text-bg">
        <Icon name="seal" />
        This stored file has changed since it was uploaded
      </p>
      <div className="px-4 py-3 text-sm">
        <p>Its fingerprint no longer matches the one recorded. It is held back: nothing is checked or read from it.</p>
        <p className="mt-2 text-text-secondary">
          Recorded fingerprint: <code className="break-all">{recordedHash}</code>
        </p>
        <p className="mt-2 font-semibold">Upload the document again, and tell whoever looks after this system.</p>
      </div>
    </div>
  )
}
