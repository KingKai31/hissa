import { useId, useState } from 'react'
import { Button } from '@/components/ui/button'
import { useI18n, type Key } from '@/i18n'
import { cn } from '@/lib/cn'
import { REASONS, type Reason } from './model'

export const REASON_MEANS = Object.fromEntries(REASONS.map((r) => [r, `reasonMeans.${r}`])) as Record<Reason, Key>

/* Opened on purpose, nothing preselected, and recorded only by its own button. */
export function DispositionControl({ onOpen, onRecord }: { onOpen: () => void; onRecord: (reason: Reason, note: string | null) => void }) {
  const { t, code } = useI18n()
  const name = useId()
  const [open, setOpen] = useState(false)
  const [reason, setReason] = useState<Reason | null>(null)
  const [note, setNote] = useState('')
  const close = () => {
    setOpen(false)
    setReason(null)
    setNote('')
  }
  if (!open)
    return (
      <Button className="self-start" onClick={() => { setOpen(true); onOpen() }}>
        {t('dispose')}…
      </Button>
    )
  return (
    <div data-disposition className="border-t-2 border-border-strong pt-4">
      <fieldset>
        <legend className="font-semibold">{t('disposition.how')}</legend>
        {REASONS.map((value) => (
          <label key={value} className={cn('mt-2 flex min-h-touch gap-3 rounded-card border p-3', value === reason ? 'border-accent bg-accent-subtle' : 'border-border')}>
            <input type="radio" name={name} className="mt-1 h-4 w-4 shrink-0" checked={value === reason} onChange={() => setReason(value)} />
            <span className="min-w-0">
              <span className="block font-medium">{code(value)}</span>
              <span className="code-badge">{value}</span>
              <span className="block text-sm text-text-secondary">{t(REASON_MEANS[value])}</span>
            </span>
          </label>
        ))}
      </fieldset>
      <label className="field-label mt-4">
        {t('note')}
        <textarea value={note} onChange={(e) => setNote(e.target.value)} rows={2} maxLength={2000} autoComplete="off" spellCheck={false}
          data-lpignore="true" data-1p-ignore="true"
          className="field" />
      </label>
      <p className="mt-3 text-sm">{t('disposition.permanent')}</p>
      <div className="mt-3 flex flex-wrap gap-3">
        <Button data-record variant="primary" disabled={!reason} onClick={() => { onRecord(reason!, note.trim() || null); close() }}>
          {t('dispose')}
        </Button>
        <Button variant="ghost" onClick={close}>{t('cancel')}</Button>
      </div>
    </div>
  )
}
