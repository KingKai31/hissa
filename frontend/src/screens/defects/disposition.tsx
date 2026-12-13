import { useId, useState } from 'react'
import { Button } from '@/components/ui/button'
import { useI18n } from '@/i18n'
import { cn } from '@/lib/cn'
import { REASONS, type Reason } from './model'

export const REASON_MEANS: Record<Reason, string> = {
  RESOLVED_DOCUMENT_SUPPLIED: 'A new document that answers this has been uploaded.',
  RESOLVED_CORRECTED_AT_SOURCE: 'The issuing office has corrected its record.',
  ACCEPTED_RISK_BY_FAMILY: 'The family knows about this and chooses to go on. The problem stays.',
  NOT_APPLICABLE_WRONG_DETECTION: 'The check was wrong: there is no such problem.',
  REFERRED_TO_ADVOCATE: 'The family is to take this to an advocate. None has been contacted by this system.',
  REFERRED_TO_REVENUE_OFFICE: 'The family is to take this to the revenue office. Nothing is filed by this system.',
  WITHDRAWN_BY_FAMILY: 'The family no longer wishes to pursue this.',
}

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
        <legend className="font-semibold">How was this settled?</legend>
        {REASONS.map((value) => (
          <label key={value} className={cn('mt-2 flex min-h-touch gap-3 rounded-card border p-3', value === reason ? 'border-accent bg-accent-subtle' : 'border-border')}>
            <input type="radio" name={name} className="mt-1 h-4 w-4 shrink-0" checked={value === reason} onChange={() => setReason(value)} />
            <span className="min-w-0">
              <span className="block font-medium">{code(value)}</span>
              <span className="block break-all text-xs text-text-secondary">{value}</span>
              <span className="block text-sm text-text-secondary">{REASON_MEANS[value]}</span>
            </span>
          </label>
        ))}
      </fieldset>
      <label className="mt-3 block text-sm font-medium">
        {t('note')}
        <textarea value={note} onChange={(e) => setNote(e.target.value)} rows={2} maxLength={2000} autoComplete="off" spellCheck={false}
          data-lpignore="true" data-1p-ignore="true"
          className="mt-1 block w-full rounded-control border border-border-strong bg-surface p-2 text-base font-normal" />
      </label>
      <p className="mt-3 text-sm">This is written to the case history under your name and cannot be edited.</p>
      <div className="mt-3 flex flex-wrap gap-3">
        <Button data-record variant="primary" disabled={!reason} onClick={() => { onRecord(reason!, note.trim() || null); close() }}>
          {t('dispose')}
        </Button>
        <Button variant="ghost" onClick={close}>{t('cancel')}</Button>
      </div>
    </div>
  )
}
