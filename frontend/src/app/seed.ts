/* One synthetic case. The same facts run through every screen: the family declared survey number
   118/2, the land record prints 181/2, and that is the open defect. */
import type { Defect } from '@/screens/defects/model'
import type { CaseDocument, Proposal } from '@/screens/documents/model'
import { STOPS, type Overview } from '@/screens/overview/model'

/** Demonstration sign-in only: there is no server behind this frontend. */
export const DEMO = { username: 'demo', password: 'demo-operator' }

export const CASE = { id: 'c7e1a2d4', name: 'Ramaiah (synthetic)', dateOfDeath: '2024-03-11', lastActivity: '2026-12-13' }

export const OVERVIEW: Overview = {
  deceasedName: CASE.name,
  dateOfDeath: CASE.dateOfDeath,
  state: {
    state: 'DEFECTS_IDENTIFIED',
    stop: null,
    transitions: ['PACKET_ASSEMBLED', ...STOPS].map((to_state) => ({ to_state, guard_met: true })),
  },
  parcel: { survey: '118/2', village: 'Halli', hissa: null },
  checks: {
    ran: ['A', 'B', 'C', 'D', 'E', 'G'],
    not_run: ['F', 'H'],
    reasons: { F: 'No ration card has been uploaded.', H: 'No family list has been uploaded.' },
  },
  block: null,
}

export const PROPOSALS: Proposal[] = [
  { event_id: 'p1', field: 'survey_number', value: '181/2', source_span: { page: 1, text: 'Sy. No. 181/2' } },
  { event_id: 'p2', field: 'village', value: 'Halli', source_span: { page: 1, text: 'Village: Halli' } },
  { event_id: 'p3', field: 'extent', value: '2-14', source_span: { page: 2, text: 'Extent 2-14' } },
]

export const DOCUMENTS: CaseDocument[] = [
  {
    id: 'rtc', document_type: 'KA_RTC', filename: 'land-record.pdf', tampered: false, verification_result: 'SIGNATURE_VALID',
    content_sha256: '3fa2c91b7d04e6a18c55b0f2d9e47a6013bb8c2e5f9a1d4470e2c6b8a5d1f093',
    extraction: { status: 'COMPLETED', proposals: PROPOSALS },
  },
  {
    id: 'death', document_type: 'DEATH_CERT', filename: 'death-certificate.pdf', tampered: false, verification_result: 'SIGNATURE_VALID',
    content_sha256: 'b41d07e9a2c6518f3d9e0a7c45f1b82e6d30c9a14f7e25b8c6a09d13e7f4b52a',
    extraction: { status: 'NOT_RUN', proposals: [] },
  },
]

export const DEFECTS: Defect[] = [
  {
    id: 'parcel', defect_code: 'WRONG_PARCEL', description: 'The survey number on the land record is not the one the family declared.',
    dispositions: [],
    evidence: [{ id: 'e1', document_type: 'KA_RTC', document_year: 2024, observation: 'PRINTS', field: 'survey number', value: '181/2', subject: '118/2' }],
  },
]
