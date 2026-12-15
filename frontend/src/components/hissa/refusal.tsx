/* A named refusal and a suspend. The reason and the provision are the product, so both always show. */
import type { Suspend } from '@/screens/overview/model'

export type RefusalInfo = {
  code: string
  reason: string
  rests_on: string | null
  /** null means no document settles this refusal: the system has nothing to point to, which is an answer. */
  resolving_document: string | null
  detail?: string | null
  correlation_id?: string | null
}

// English only for now: the strings files are out of scope for this pass.
export const NO_DOCUMENT = 'No document names this.'
const NO_PROVISION = 'No provision is recorded for this refusal.'

/* A finding, not a fault: neutral card, thin accent rule. The four parts share one size. */
export function RefusalNotice({ refusal }: { refusal: RefusalInfo }) {
  return (
    <section data-state="refusal" data-refusal={refusal.code} role="status" className="rounded-card border border-l-2 border-border border-l-accent bg-surface p-4 shadow-card sm:p-6">
      <h2 className="text-sm font-semibold text-text-secondary">Hissa will not go further here</h2>
      <p className="mt-3 text-base">{refusal.reason}</p>
      {refusal.detail && <p className="mt-1 text-sm text-text-secondary">{refusal.detail}</p>}
      <dl className="mt-4 divide-y divide-border border-t border-border">
        <div className="py-3">
          <dt className="text-xs text-text-secondary">Provision</dt>
          <dd data-provision lang="en" className="font-statute text-base">{refusal.rests_on ?? NO_PROVISION}</dd>
        </div>
        <div className="py-3">
          <dt className="text-xs text-text-secondary">What settles it</dt>
          <dd data-resolving-document className="text-base">{refusal.resolving_document ?? NO_DOCUMENT}</dd>
        </div>
        <div className="pt-3">
          <dt className="text-xs text-text-secondary">Code</dt>
          <dd><code className="select-all break-all font-mono text-sm">{refusal.code}</code></dd>
        </div>
      </dl>
    </section>
  )
}

/* Lighter than a refusal: dashed, unfilled, provisional. */
export function Suspended({ suspends, blocked }: { suspends: Suspend[]; blocked?: string[] }) {
  return (
    <section data-state="suspended" className="rounded-card border border-dashed border-border-strong p-4 sm:p-6">
      <h2 className="text-sm font-semibold text-text-secondary">This case is paused for now</h2>
      <ul className="mt-2 divide-y divide-border">
        {suspends.map((s) => (
          <li key={s.code} data-suspend={s.code} className="py-3">
            <p>{s.reason}</p>
            {s.blocks.length > 0 && <p className="mt-1 text-sm text-text-secondary">Blocks: {s.blocks.join(', ')}.</p>}
            <p className="mt-1 text-sm text-text-secondary">Resumes when its condition is met.</p>
            <code className="code-badge mt-2">{s.code}</code>
          </li>
        ))}
      </ul>
      {blocked && blocked.length > 0 && <p data-blocked className="mt-2 text-sm font-semibold">Blocked until then: {blocked.join(', ')}</p>}
    </section>
  )
}
