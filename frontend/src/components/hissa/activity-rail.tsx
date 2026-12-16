import { useI18n } from '@/i18n'
import { useActivity } from '@/lib/activity'

/** A 1px rule; while work runs, a label, a count and one pass of light per step. */
export function ActivityRail() {
  const { active, started, done } = useActivity()
  const { t } = useI18n()
  const label = active.at(-1)
  return (
    <div data-activity-rail={label ? 'active' : 'idle'} role="status" className="relative">
      <div className="relative h-px overflow-hidden bg-border">
        {label && (
          <>
            <span className="absolute inset-y-0 left-0 w-full origin-left bg-accent transition-transform duration-200" style={{ transform: `scaleX(${(done + 0.25) / started})` }} />
            <span key={started} data-travel className="absolute inset-y-0 left-0 w-1/4 animate-travel bg-gradient-to-r from-transparent via-surface to-transparent" />
          </>
        )}
      </div>
      {/* Overlaid, so nothing below moves when work starts or ends. */}
      <p className={`pointer-events-none absolute right-4 top-1 z-10 rounded-badge bg-surface px-2 text-xs text-text-secondary transition-opacity duration-200 ${label ? 'opacity-100' : 'opacity-0'}`}>
        {label && <span key={label} className="animate-fade">{t(label)} · {active.length}</span>}
      </p>
    </div>
  )
}
