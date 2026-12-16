/* Shapes follow hissa-prod's Document / Extraction / Proposal. Two things the spec needs are not in
   that API yet: a proposal's source span, and a flag for a stored file that no longer matches. */

export type DocumentType =
  | 'DEATH_CERT' | 'FAMILY_TREE' | 'KA_RTC' | 'MH_712' | 'MUTATION_ORDER'
  | 'RATION_CARD' | 'ADOPTION_CERT' | 'COURT_ORDER'
export const DOCUMENT_TYPES: DocumentType[] = [
  'DEATH_CERT', 'FAMILY_TREE', 'KA_RTC', 'MH_712', 'MUTATION_ORDER', 'RATION_CARD', 'ADOPTION_CERT', 'COURT_ORDER',
]

export type SignatureResult =
  | 'SIGNATURE_VALID' | 'SIGNATURE_INVALID' | 'SIGNATURE_UNVERIFIED' | 'NO_SIGNATURE_PRESENT'

export type Proposal = {
  event_id: string
  field: string
  value: string | null
  source_span: { page: number; text: string }
}

export type ExtractionStatus =
  | 'NOT_RUN' | 'COMPLETED' | 'FAILED' | 'TIMED_OUT' | 'SEAM_DARK' | 'SCHEMA_REJECTED' | 'HUMAN_REJECTED'

export type CaseDocument = {
  id: string
  document_type: DocumentType
  filename: string
  content_sha256: string
  verification_result: SignatureResult | null
  extraction: { status: ExtractionStatus; proposals: Proposal[] }
  tampered: boolean
  superseded?: boolean
}

/** A copy that failed its signature check is not read. The other results are. */
export const canRead = (result: SignatureResult | null) => result !== null && result !== 'SIGNATURE_INVALID'

export type Running = 'upload' | 'verify' | 'read'
