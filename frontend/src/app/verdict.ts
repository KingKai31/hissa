/* One plain sentence for what the system concluded about a case. Reads only what the server sent;
   it decides nothing of its own. Our words are catalogue keys; `server` is the server's English. */
import type { RefusalInfo } from '@/components/hissa/refusal'
import type { Key } from '@/i18n'
import { isStop, type Overview } from '@/screens/overview/model'

export type Verdict = {
  kind: 'ended' | 'refused' | 'paused' | 'open'
  short: Key
  headline: Key
  /** Set when the headline has a placeholder to fill. */
  blocks?: string[]
  change?: Key
  server?: string
}

const OUTSIDE_ACT = /^(SCHEDULED_TRIBE_EXCLUDED|SIXTH_SCHEDULE_BARRED|PERSONAL_LAW_NOT_SUPPORTED|ART_371)/
const UNSETTLED = /(UNVERIFIED|UNSETTLED|CONFLICT)/

export function verdict({ state, refusals = [], suspends = [] }: Pick<Overview, 'state' | 'refusals' | 'suspends'>): Verdict {
  // A case the server closed as refused because the Act never applied keeps that label.
  if (state.state === 'refused' && refusals.some((r) => OUTSIDE_ACT.test(r.code))) {
    return { kind: 'refused', short: 'verdict.outside', headline: 'verdict.outsideLine', change: 'verdict.endedChange' }
  }
  if (isStop(state.state)) {
    const referred = state.state === 'referred'
    return {
      kind: 'ended',
      short: 'verdict.ended',
      headline: referred ? 'verdict.endedReferred' : 'verdict.endedOther',
      blocks: referred ? undefined : [],
      change: 'verdict.endedChange',
    }
  }
  const first: RefusalInfo | undefined = refusals.find((r) => OUTSIDE_ACT.test(r.code)) ?? refusals[0]
  if (first) {
    const kind = OUTSIDE_ACT.test(first.code) ? 'outside' : UNSETTLED.test(first.code) ? 'unsettled' : 'stuck'
    return {
      kind: 'refused',
      short: `verdict.${kind}`,
      headline: `verdict.${kind}Line`,
      ...(first.resolving_document ? { server: first.resolving_document } : { change: 'refusal.noDocument' }),
    }
  }
  if (suspends.length > 0) {
    const blocks = [...new Set(suspends.flatMap((s) => s.blocks))]
    const all = blocks.includes('advance')
    return {
      kind: 'paused',
      short: all ? 'verdict.paused' : 'verdict.partly',
      headline: all ? 'verdict.pausedLine' : 'verdict.partlyLine',
      blocks: all ? undefined : blocks,
      change: 'verdict.pauseLifts',
      server: suspends.map((s) => s.reason).join(' '),
    }
  }
  const next = state.transitions.find((x) => !isStop(x.to_state))
  const why = next?.refusal?.detail ?? next?.refusal?.reason
  const waiting = next && !next.guard_met && why
  return {
    kind: 'open',
    short: 'verdict.open',
    headline: 'verdict.openLine',
    change: waiting ? 'verdict.openWaiting' : 'verdict.openChange',
    // In brackets, so any server wording finishes our sentence.
    server: waiting ? `(${why.replace(/\.$/, '')}).` : undefined,
  }
}
