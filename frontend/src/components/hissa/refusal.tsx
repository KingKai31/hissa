/* A named refusal and a suspend. The reason and the provision are the product, so both always show. */
import { IconBadge } from './icon-badge'
import type { Suspend } from '@/screens/overview/model'

export type RefusalInfo = { code: string; reason: string; rests_on: string | null; resolving_document: string | null }

// English only for now: the strings files are out of scope for this pass.
const NO_PROVISION = 'The server did not name a provision for this refusal.'

export function RefusalNotice({ refusal }: { refusal: RefusalInfo }) {
  return (
    <section data-state="refusal" data-refusal={refusal.code} role="status" className="rounded-card border border-warning bg-warning-subtle p-5 shadow-card sm:p-6">
      <h2 className="card-title flex items-center gap-3">
        <IconBadge name="lock" tone="warning" />
        Hissa will not go further here
      </h2>
      <p className="code-badge bg-surface text-warning">{refusal.code}</p>
      <p className="mt-2">{refusal.reason}</p>
      <p className="mt-2">
        <span className="font-semibold">Provision: </span>
        <span data-provision>{refusal.rests_on ?? NO_PROVISION}</span>
      </p>
      {refusal.resolving_document && (
        <p className="mt-2">
          <span className="font-semibold">What settles it: </span>
          {refusal.resolving_document}
        </p>
      )}
    </section>
  )
}

export function Suspended({ suspends }: { suspends: Suspend[] }) {
  return (
    <section data-state="suspended" className="rounded-card border border-warning bg-warning-subtle p-5 shadow-card sm:p-6">
      <h2 className="card-title flex items-center gap-3">
        <IconBadge name="lock" tone="warning" />
        This case is paused
      </h2>
      <ul className="mt-2 flex flex-col gap-3">
        {suspends.map((s) => (
          <li key={s.kind} data-suspend={s.kind}>
            <p className="code-badge bg-surface text-warning">{s.kind}</p>
            <p className="mt-1">{s.reason}</p>
            <p className="mt-1">
              <span className="font-semibold">Provision: </span>
              {s.rests_on ?? NO_PROVISION}
            </p>
            {s.blocks.length > 0 && (
              <p className="mt-1 text-sm text-text-secondary">Blocks: {s.blocks.join(', ')}. It lifts when the condition is met.</p>
            )}
          </li>
        ))}
      </ul>
    </section>
  )
}
