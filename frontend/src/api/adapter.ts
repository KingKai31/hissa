/* The only module that knows the backend. Screens receive the shapes in their own model.ts.
   Live: getOverview (GET /cases/{id}).
   Static (no endpoint yet, see docs/UI_WIRING_NEEDS.md): case list, documents, defects, checks, sign-in. */
import type { Defect } from '@/screens/defects/model'
import type { CaseDocument } from '@/screens/documents/model'
import type { Overview, Suspend } from '@/screens/overview/model'
import type { CaseSummary } from '@/app/case-list'
import { CASE, DEFECTS, DOCUMENTS, OVERVIEW } from '@/app/seed'
import { request } from './client'

type WireParcel = { survey_no: string; village: string; hissa_no: string }
type WireCase = {
  id: string; state: string; version: number; parcel: WireParcel
  open_suspends?: { kind: string; reason?: string; rests_on?: string | null; blocks?: string[] }[]
}

const NOT_RECORDED = 'not recorded'

export function toOverview(c: WireCase): Overview {
  const suspends: Suspend[] = (c.open_suspends ?? []).map((s) => ({
    kind: s.kind, reason: s.reason ?? s.kind, rests_on: s.rests_on ?? null, blocks: s.blocks ?? [],
  }))
  return {
    deceasedName: null,
    dateOfDeath: NOT_RECORDED, // the case response does not carry it
    state: { state: c.state, stop: null, transitions: [] }, // transitions are not exposed
    parcel: { survey: c.parcel.survey_no, village: c.parcel.village, hissa: c.parcel.hissa_no },
    checks: { ran: [], not_run: [], reasons: {} }, // checks are not exposed
    block: null,
    suspends,
  }
}

export const getOverview = (id: string, signal?: AbortSignal): Promise<Overview> =>
  request<WireCase>(`/cases/${encodeURIComponent(id)}`, {}, signal).then(toOverview)

/** STATIC: no list endpoint. */
export const getCaseList = async (): Promise<CaseSummary[]> => [
  { id: CASE.id, name: CASE.name, dateOfDeath: CASE.dateOfDeath, lastActivity: CASE.lastActivity, state: OVERVIEW.state.state },
]
/** STATIC: no document list endpoint. */
export const getDocuments = async (): Promise<CaseDocument[]> => DOCUMENTS
/** STATIC: no defects endpoint. */
export const getDefects = async (): Promise<Defect[]> => DEFECTS
