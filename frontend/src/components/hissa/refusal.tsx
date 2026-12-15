/* A named refusal and a suspend. The reason and the provision are the product, so both always show. */
import { IconBadge } from './icon-badge'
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

export function RefusalNotice({ refusal }: { refusal: RefusalInfo }) {
  return (
    <section data-state="refusal" data-refusal={refusal.code} role="status" className="rounded-card border border-warning bg-warning-subtle p-5 shadow-card sm:p-6">
      <h2 className="card-title flex items-center gap-3">
        <IconBadge name="lock" tone="warning" />
        Hissa will not go further here
      </h2>
      <p className="code-badge bg-surface text-warning">{refusal.code}</p>
      <p className="mt-2">{refusal.reason}</p>
      {refusal.detail && <p className="mt-2 text-sm text-text-secondary">{refusal.detail}</p>}
      <p className="mt-2">
        <span className="font-semibold">Provision: </span>
        <span data-provision>{refusal.rests_on ?? NO_PROVISION}</span>
      </p>
      <p className="mt-2">
        <span className="font-semibold">What settles it: </span>
        <span data-resolving-document>{refusal.resolving_document ?? NO_DOCUMENT}</span>
      </p>
    </section>
  )
}

export function Suspended({ suspends, blocked }: { suspends: Suspend[]; blocked?: string[] }) {
  return (
    <section data-state="suspended" className="rounded-card border border-warning bg-warning-subtle p-5 shadow-card sm:p-6">
      <h2 className="card-title flex items-center gap-3">
        <IconBadge name="lock" tone="warning" />
        This case is paused
      </h2>
      <ul className="mt-2 flex flex-col gap-3">
        {suspends.map((s) => (
          <li key={s.code} data-suspend={s.code}>
            <p className="code-badge bg-surface text-warning">{s.code}</p>
            <p className="mt-1">{s.reason}</p>
            {s.blocks.length > 0 && <p className="mt-1 text-sm text-text-secondary">Blocks: {s.blocks.join(', ')}. It lifts when its condition is met.</p>}
          </li>
        ))}
      </ul>
      {blocked && blocked.length > 0 && <p data-blocked className="mt-3 text-sm font-semibold">Blocked until then: {blocked.join(', ')}</p>}
    </section>
  )
}
