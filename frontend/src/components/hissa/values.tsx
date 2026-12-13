import { IconBadge } from '@/components/hissa/icon-badge'
import { useId } from 'react'
import { useI18n } from '@/i18n'

/* Spec 4.1: a proposed value and a confirmed value must never look alike. They differ in border
   style, colour, fill, icon, wording and footer, so colour is never the only cue. */

type Source = { documentName: string; page: number; printedText?: string }

export function ProposedValue({ label, value, source }: { label: string; value: string; source: Source }) {
  const { t } = useI18n()
  const id = useId()
  return (
    <div role="group" aria-labelledby={id} data-value-state="proposed" className="rounded-card border-2 border-dashed border-proposed-border bg-proposed-bg p-5 shadow-card">
      <p className="flex items-center gap-2 text-sm font-semibold text-text-primary">
        <IconBadge name="proposed" tone="warning" />
        {t('unconfirmed')}
      </p>
      <p id={id} className="mt-3 text-sm text-text-secondary">{label}</p>
      <p className="text-xl font-normal text-text-primary">{value}</p>
      <div className="mt-3 border-t border-dashed border-proposed-border pt-2 text-sm text-text-secondary">
        <p>
          <cite className="not-italic">{source.documentName}</cite> · {t('page')} {source.page}
        </p>
        {source.printedText && <q className="block">{source.printedText}</q>}
      </div>
    </div>
  )
}

export function ConfirmedValue({ label, value, operator, confirmedAt }: {
  label: string
  value: string
  operator: string
  /** ISO 8601 */
  confirmedAt: string
}) {
  const { t, lang } = useI18n()
  const id = useId()
  // India's day, whatever the device's zone; Latin digits to match the values being checked.
  const date = new Intl.DateTimeFormat(`${lang}-IN-u-nu-latn`, { dateStyle: 'medium', timeZone: 'Asia/Kolkata' }).format(new Date(confirmedAt))
  return (
    <div role="group" aria-labelledby={id} data-value-state="confirmed" className="overflow-hidden rounded-card border-2 border-solid border-accent bg-surface shadow-card">
      <p className="flex items-center gap-2 bg-accent px-4 py-2 text-sm font-semibold text-accent-contrast">
        <IconBadge name="check" tone="accent" />
        {t('confirmed')}
      </p>
      <div className="bg-accent-subtle px-4 py-3">
        <p id={id} className="text-sm text-text-secondary">{label}</p>
        <p className="text-xl font-semibold text-text-primary">{value}</p>
      </div>
      <p className="border-t border-accent px-4 py-2 text-sm text-text-secondary">
        {operator} · <time dateTime={confirmedAt}>{date}</time>
      </p>
    </div>
  )
}
