/* Shapes follow hissa-prod's Defect / DefectEvidence / Disposition. */

export const REASONS = [
  'RESOLVED_DOCUMENT_SUPPLIED', 'RESOLVED_CORRECTED_AT_SOURCE', 'ACCEPTED_RISK_BY_FAMILY',
  'NOT_APPLICABLE_WRONG_DETECTION', 'REFERRED_TO_ADVOCATE', 'REFERRED_TO_REVENUE_OFFICE', 'WITHDRAWN_BY_FAMILY',
] as const
export type Reason = (typeof REASONS)[number]

export type Evidence = {
  id: string
  document_type: string | null
  document_year: number | null
  observation: 'LISTED' | 'NOT_LISTED' | 'PRINTS' | 'RECORD'
  subject: string | null
  field: string | null
  value: string | null
}

export type Defect = {
  id: string
  defect_code: string
  description: string
  dispositions: { id: string; reason_code: Reason; note: string | null; actor_id: string }[]
  evidence: Evidence[]
}
