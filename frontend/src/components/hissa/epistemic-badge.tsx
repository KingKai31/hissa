import { useI18n, type Key } from '@/i18n'

export const EPISTEMIC = ['unknown', 'supported', 'contradicted', 'contested', 'rests-on-contradicted'] as const
export type Epistemic = (typeof EPISTEMIC)[number]

/* Glyph shape, border style and weight each differ, so colour is never the only cue. */
const LOOK: Record<Epistemic, { box: string; glyph: React.ReactNode }> = {
  unknown: { box: 'border border-dashed border-border-strong font-normal text-text-secondary', glyph: <circle cx="8" cy="8" r="5.5" fill="none" /> },
  supported: { box: 'border border-success font-medium text-success', glyph: <circle cx="8" cy="8" r="6" fill="currentColor" /> },
  contradicted: { box: 'border-2 border-danger font-bold text-danger', glyph: <path d="M2.5 2.5h11v11h-11zM2.5 13.5l11-11" fill="none" /> },
  contested: {
    box: 'border-4 border-double border-warning font-semibold text-warning',
    glyph: <><path d="M8 1.5 14.5 8 8 14.5 1.5 8z" fill="none" /><path d="M8 1.5 1.5 8 8 14.5z" fill="currentColor" /></>,
  },
  'rests-on-contradicted': { box: 'border border-l-4 border-dotted border-danger font-medium text-text-primary', glyph: <path d="M8 2.5 13.5 11h-11zM2 14h12" fill="none" /> },
}

export function EpistemicBadge({ state }: { state: Epistemic }) {
  const { t } = useI18n()
  return (
    <span data-epistemic={state} className={`inline-flex items-center gap-2 rounded-badge bg-surface px-2 py-1 text-sm ${LOOK[state].box}`}>
      <svg aria-hidden="true" viewBox="0 0 16 16" stroke="currentColor" strokeWidth="1.5" className="h-4 w-4 shrink-0">{LOOK[state].glyph}</svg>
      {t(`state.${state}` as Key)}
    </span>
  )
}
