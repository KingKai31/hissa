/* The only module that knows the backend. Screens receive the shapes in their own model.ts.
   Live: case list (GET /cases), overview (GET /cases/{id}/lifecycle + GET /cases/{id}), pack
   (GET /cases/{id}/lifecycle/pack), advance, withdraw, refer.
   Static (no endpoint yet, see docs/UI_WIRING_NEEDS.md): documents, defects, checks, sign-in. */
import type { RefusalInfo } from '@/components/hissa/refusal'
import type { Defect } from '@/screens/defects/model'
import type { CaseDocument } from '@/screens/documents/model'
import type { Overview, Suspend, Transition } from '@/screens/overview/model'
import { isStop, RECORDABLE_STOPS } from '@/screens/overview/model'
import type { CaseSummary } from '@/app/case-list'
import { DEFECTS, DOCUMENTS } from '@/app/seed'
import { ApiError, post, request, toRefusal } from './client'

const NOT_RECORDED = 'not recorded'
const LIST_LIMIT = 100
const enc = encodeURIComponent

type WireSuspend = { code: string; reason: string; blocks?: string[] }
type WireLifecycle = {
  phase: string
  terminal: boolean
  terminal_reason?: string | null
  held: unknown
  open_suspends: WireSuspend[]
  next_step: { to: string; permitted: boolean; refusal: unknown } | null
  blocked_actions: string[]
  deaths?: { name?: string | null; alleged?: { earliest: string; latest: string } | null; refusals?: unknown[] }[]
  history?: { on: string }[]
}
type WireCase = { parcel: { survey_no: string; village: string; hissa_no: string } }
type WireRow = { id: string; jurisdiction: string | null; lifecycle_state: string | null; started: boolean; anything_open: boolean | null; open_suspend_count: number | null }
type WirePack = {
  pack: {
    case_id: string; issued_at: string; evidence_card: string[]
    mutation_banner: { title: string; body: string; quotes: { source: string; text: string }[] } | null
    negative_searches: string[]; record_check: string; stale: boolean; superseded_by: string | null
    standing_notes: string[]; note: string
  }
  lifecycle: { phase: string; terminal: boolean; held: unknown; open_suspends: WireSuspend[]; blocked_actions: string[] }
}

export type Pack = {
  pack: WirePack['pack']
  held: RefusalInfo | null
  suspends: Suspend[]
  blockedActions: string[]
  phase: string
}

const suspends = (list: WireSuspend[]): Suspend[] => list.map((s) => ({ code: s.code, reason: s.reason, blocks: s.blocks ?? [] }))

export function toCaseSummary(r: WireRow): CaseSummary {
  return {
    id: r.id,
    jurisdiction: r.jurisdiction,
    state: r.started ? r.lifecycle_state : null, // null: the lifecycle was never asked about this case
    openSuspends: r.open_suspend_count,
    anythingOpen: r.anything_open,
  }
}

export const getCaseList = (signal?: AbortSignal): Promise<CaseSummary[]> =>
  request<WireRow[]>(`/cases?limit=${LIST_LIMIT}`, {}, signal).then((rows) => rows.map(toCaseSummary))

export function toOverview(l: WireLifecycle, c: WireCase | null): Overview {
  const held = toRefusal(l.held)
  const refusals = [held, ...(l.deaths ?? []).flatMap((d) => (d.refusals ?? []).map(toRefusal))].filter((r): r is RefusalInfo => r !== null)
  const transitions: Transition[] = []
  if (l.next_step) transitions.push({ to_state: l.next_step.to, guard_met: l.next_step.permitted, refusal: toRefusal(l.next_step.refusal) })
  if (!l.terminal) transitions.push(...RECORDABLE_STOPS.map((to_state) => ({ to_state, guard_met: true })))
  const last = l.history?.[l.history.length - 1]?.on ?? ''
  return {
    deceasedName: l.deaths?.[0]?.name ?? null,
    dateOfDeath: deathDate(l.deaths?.[0]?.alleged),
    state: {
      state: l.phase,
      stop: isStop(l.phase) ? { stop_state: l.phase, reason: l.terminal_reason ?? null, stopped_at: last } : null,
      transitions,
    },
    parcel: c ? { survey: c.parcel.survey_no, village: c.parcel.village, hissa: c.parcel.hissa_no } : null,
    checks: { ran: [], not_run: [], reasons: {} }, // checks are not exposed
    block: null,
    suspends: suspends(l.open_suspends),
    blockedActions: l.blocked_actions,
    refusals: dedupe(refusals),
  }
}

/** A day, or the range when only a range is known. */
const deathDate = (a?: { earliest: string; latest: string } | null) =>
  !a ? NOT_RECORDED : a.earliest === a.latest ? a.earliest : `${a.earliest} to ${a.latest}`

const dedupe = (list: RefusalInfo[]) => list.filter((r, i) => list.findIndex((x) => x.code === r.code && x.detail === r.detail) === i)

export async function getOverview(id: string, signal?: AbortSignal): Promise<Overview> {
  const [l, c] = await Promise.all([
    request<WireLifecycle>(`/cases/${enc(id)}/lifecycle`, {}, signal),
    // The parcel comes from the case record; a missing one must not hide the lifecycle.
    request<WireCase>(`/cases/${enc(id)}`, {}, signal).catch((e: unknown) => {
      // Only "not there" means no parcel: a throttled or failed read must not offer to record one.
      if (signal?.aborted || !(e instanceof ApiError && e.status === 404)) throw e
      return null
    }),
  ])
  return toOverview(l, c)
}

export const getPack = (id: string, signal?: AbortSignal): Promise<Pack> =>
  request<WirePack>(`/cases/${enc(id)}/lifecycle/pack`, {}, signal).then((w) => ({
    pack: w.pack,
    held: toRefusal(w.lifecycle.held),
    suspends: suspends(w.lifecycle.open_suspends),
    blockedActions: w.lifecycle.blocked_actions,
    phase: w.lifecycle.phase,
  }))

/** Move to the next phase. A refusal throws an ApiError carrying it. */
export const advance = (id: string): Promise<unknown> => post(`/cases/${enc(id)}/lifecycle/advance`)
/** Record a terminal exit a person may choose: withdrawn (reason) or referred (target). */
export const recordStop = (id: string, stop: string, text: string): Promise<unknown> =>
  stop === 'withdrawn' ? post(`/cases/${enc(id)}/lifecycle/withdraw`, { reason: text }) : post(`/cases/${enc(id)}/lifecycle/refer`, { target: text })

/** STATIC: no document list endpoint. */
export const getDocuments = async (): Promise<CaseDocument[]> => DOCUMENTS
/** STATIC: no defects endpoint. */
export const getDefects = async (): Promise<Defect[]> => DEFECTS
