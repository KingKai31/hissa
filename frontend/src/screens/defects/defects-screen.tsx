import { IconBadge } from '@/components/hissa/icon-badge'
import { useId, useState } from 'react'
import { Load, type LoadQuery } from '@/components/hissa/load'
import { useI18n } from '@/i18n'
import { cn } from '@/lib/cn'
import { DispositionControl } from './disposition'
import { EvidenceList } from './evidence'
import type { Defect, Reason } from './model'

type Record_ = (defectId: string, reason: Reason, note: string | null) => void

export function DefectRow({ defect, onRecord }: { defect: Defect; onRecord: Record_ }) {
  const { code } = useI18n()
  const panel = useId()
  const [pinned, setPinned] = useState(false)
  const [hovered, setHovered] = useState(false)
  const [focused, setFocused] = useState(false)
  const open = pinned || hovered || focused
  // A code with no translation must still not become the heading.
  const title = code(defect.defect_code)
  const detail = code(`defectDetail.${defect.defect_code}`)
  return (
    <li
      data-defect={defect.id}
      data-open={open}
      // A touch "hover" would fight the tap that follows it.
      onPointerEnter={(e) => e.pointerType === 'mouse' && setHovered(true)}
      onPointerLeave={() => setHovered(false)}
      onFocus={(e) => e.target.matches(':focus-visible') && setFocused(true)}
      onBlur={(e) => !e.currentTarget.contains(e.relatedTarget) && setFocused(false)}
      onKeyDown={(e) => {
        if (e.key !== 'Escape') return
        setPinned(false)
        setHovered(false)
        setFocused(false)
      }}
      className={cn(
        'rounded-card border bg-surface shadow-card transition-[transform,box-shadow] duration-200 motion-reduce:transition-none',
        open ? 'scale-[1.01] border-border shadow-lg' : 'border-border',
      )}
    >
      <h2>
        <button type="button" aria-expanded={open} aria-controls={panel} onClick={() => setPinned(!pinned)} className="block w-full rounded-card p-6 text-left font-sans sm:p-8">
          <span className="card-title flex items-center gap-3">
            <IconBadge name="alert" tone="warning" className="h-10 w-10" />
            {title === defect.defect_code ? 'A problem found in the papers' : title}
          </span>
          <span className="code-badge">{defect.defect_code}</span>
          <span className="mt-2 block text-base font-normal">
            {detail === `defectDetail.${defect.defect_code}` ? defect.description : detail}
          </span>
          <span className="mt-2 block text-sm font-medium text-accent-text">
            {defect.dispositions.length > 0 ? `Settled: ${code(defect.dispositions[0].reason_code)}` : 'Open'}
            {' · '}
            {defect.evidence.length} {defect.evidence.length === 1 ? 'piece' : 'pieces'} of evidence
          </span>
        </button>
      </h2>
      {/* Grid rows animate to the content's own height. Hidden content is also out of the tab order. */}
      <div
        id={panel}
        className={cn('grid transition-all duration-200 motion-reduce:transition-none', open ? 'visible grid-rows-[1fr]' : 'invisible grid-rows-[0fr]')}
      >
        <div className="overflow-hidden">
          <div className="flex flex-col gap-4 px-6 pb-6 sm:px-8 sm:pb-8">
            <EvidenceList defect={defect.defect_code} rows={defect.evidence} />
            {defect.dispositions.map((d) => (
              <p key={d.id} className="rounded-card border border-border bg-surface-muted p-3 text-sm">
                <span className="font-semibold">{code(d.reason_code)}</span> · {d.actor_id}
                <small className="block break-all text-text-secondary">{d.reason_code}</small>
                {d.note && <span className="block">{d.note}</span>}
              </p>
            ))}
            {defect.dispositions.length === 0 && (
              <DispositionControl onOpen={() => setPinned(true)} onRecord={(reason, note) => onRecord(defect.id, reason, note)} />
            )}
          </div>
        </div>
      </div>
    </li>
  )
}

export function DefectsScreen({ query, onRecord }: { query: LoadQuery<Defect[]>; onRecord: Record_ }) {
  const { t } = useI18n()
  return (
    <main className="mx-auto max-w-6xl px-4 py-10">
      <div className="max-w-3xl">
      <h1 className="page-title mb-10">{t('defects')}</h1>
      <Load query={query} empty="noDefects" isEmpty={(d) => d.length === 0}>
        {(defects) => (
          <ul className="flex flex-col gap-4">
            {defects.map((d) => <DefectRow key={d.id} defect={d} onRecord={onRecord} />)}
          </ul>
        )}
      </Load>
      </div>
    </main>
  )
}
