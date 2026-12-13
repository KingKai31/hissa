import { IconBadge } from '@/components/hissa/icon-badge'
import type { BlockCode } from './model'

// English only for now: hissa-prod has no strings for these codes.
export const BLOCKS: Record<BlockCode, { title: string; blocking: string; unblock: string }> = {
  BLOCKED_NO_PRIMARY: {
    title: 'No person who died is named for this case',
    blocking: 'The case cannot tell which death certificate to rely on.',
    unblock: 'On the Family screen, declare the person who died.',
  },
  BLOCKED_NO_RESULT: {
    title: 'The death certificate has not been checked',
    blocking: 'There is no death certificate with a finished signature check.',
    unblock: 'On the Documents screen, upload the certificate if it is missing, then verify its signature.',
  },
  BLOCKED_UNVERIFIED: {
    title: 'The death certificate signature could not be verified',
    blocking: 'A signature is there, but it could not be confirmed as genuine. This does not mean it is invalid.',
    unblock: 'On the Documents screen, upload a copy whose signature can be verified, then verify it.',
  },
  BLOCKED_NO_SIGNATURE: {
    title: 'The death certificate has no digital signature',
    blocking: 'This copy carries nothing that can be checked.',
    unblock: 'Get a digitally signed certificate from the registrar, upload it and verify it.',
  },
  BLOCKED_DISPOSITION_PENDING: {
    title: 'A replacement certificate is waiting for a person to confirm it',
    blocking: 'A valid copy has arrived, but the defect raised for the invalid one is still open.',
    unblock: 'On the Defects screen, confirm how that defect was settled.',
  },
}

export function BlockedNotice({ code }: { code: BlockCode }) {
  const block = BLOCKS[code]
  return (
    <section data-block={code} className="rounded-card border border-warning bg-warning-subtle p-5 shadow-card sm:p-6">
      <h2 className="card-title flex items-center gap-3">
        <span className="flex text-warning">
          <IconBadge name="lock" tone="warning" className="bg-surface" />
        </span>
        {block.title}
      </h2>
      <p className="code-badge bg-surface text-warning">{code}</p>
      <p className="mt-2">{block.blocking}</p>
      <p className="mt-2">
        <span className="font-semibold">To move on: </span>
        {block.unblock}
      </p>
    </section>
  )
}
