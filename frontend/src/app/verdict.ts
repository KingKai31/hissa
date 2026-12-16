/* One plain sentence for what the system concluded about a case. Reads only what the server sent;
   it decides nothing of its own. */
import { plain } from '@/components/hissa/wording'
import { actionWords, NO_DOCUMENT, type RefusalInfo } from '@/components/hissa/refusal'
import { isStop, type Overview } from '@/screens/overview/model'

export type Verdict = { kind: 'ended' | 'refused' | 'paused' | 'open'; short: string; headline: string; change: string }

const OUTSIDE_ACT = /^(SCHEDULED_TRIBE_EXCLUDED|SIXTH_SCHEDULE_BARRED|PERSONAL_LAW_NOT_SUPPORTED|ART_371)/
const UNSETTLED = /(UNVERIFIED|UNSETTLED|CONFLICT)/

export function verdict({ state, refusals = [], suspends = [] }: Pick<Overview, 'state' | 'refusals' | 'suspends'>): Verdict {
  if (isStop(state.state))
    return {
      kind: 'ended',
      short: 'Ended',
      headline: `This case has ended: it was ${state.state === 'referred' ? 'referred elsewhere' : state.state}.`,
      change: 'Nothing. An ended case cannot be opened or moved again.',
    }
  const first: RefusalInfo | undefined = refusals.find((r) => OUTSIDE_ACT.test(r.code)) ?? refusals[0]
  if (first) {
    const outside = OUTSIDE_ACT.test(first.code)
    const unsettled = UNSETTLED.test(first.code)
    return {
      kind: 'refused',
      short: outside ? 'Outside the Act' : unsettled ? 'Law not settled' : 'Cannot go further',
      headline: outside
        ? 'This case cannot go further: the people involved are outside the Act this system covers.'
        : unsettled
          ? 'This case cannot go further yet: the law that would govern it is not settled.'
          : 'This case cannot go further.',
      change: plain(first.resolving_document ?? NO_DOCUMENT),
    }
  }
  if (suspends.length > 0) {
    const blocks = [...new Set(suspends.flatMap((s) => s.blocks))]
    return {
      kind: 'paused',
      short: blocks.includes('advance') ? 'Paused' : 'Partly paused',
      headline: blocks.includes('advance') ? 'This case is paused. It can resume.' : `Part of this case is paused: ${actionWords(blocks)} cannot happen yet.`,
      change: `The pause lifts when this is met. ${plain(suspends.map((s) => s.reason).join(' '))}`,
    }
  }
  const next = state.transitions.find((x) => !isStop(x.to_state))
  const why = next?.refusal?.detail ?? next?.refusal?.reason
  return {
    kind: 'open',
    short: 'Open',
    headline: 'This case is open: nothing in it is refused or paused.',
    change: !next || next.guard_met || !why
      ? 'A new fact that raised a refusal or a pause.'
      : `A new fact could raise a refusal or a pause. Its next stage is still waiting: ${plain(why.replace(/\.$/, ''))}.`,
  }
}
