/* Shapes mirror hissa-prod's API (Case, CaseState, checks run, parcel). Read through src/api/adapter.ts. */

export const WORKFLOW = [
  'DRAFT', 'INTAKE_IN_PROGRESS', 'RECORDS_PARSED', 'HEIR_GRAPH_DRAFTED', 'DEFECTS_IDENTIFIED',
  'PACKET_ASSEMBLED', 'FAMILY_REVIEWED', 'SUBMITTED_BY_FAMILY', 'NOTICE_PERIOD_RUNNING',
  'MUTATION_RECORD_ATTACHED', 'POST_MUTATION_RECONCILED', 'CLOSED_WITH_RECORD_UPDATE_ATTACHED',
] as const
export const MISMATCH = 'POST_MUTATION_MISMATCH'
export const REFERRAL = 'REFERRAL_INFORMATION_PROVIDED'

export const STOPS = [
  'STOPPED_DISPUTE_DECLARED', 'STOPPED_MINOR_INTEREST', 'STOPPED_WILL_ASSERTED',
  'STOPPED_PRIOR_TRANSFER_SUSPECTED', 'STOPPED_TENURE_RESTRICTION', 'STOPPED_NON_HINDU_SUCCESSION',
  'STOPPED_PRE_1956_DEATH', 'STOPPED_BOUNDARY_DISPUTE', 'STOPPED_RECORD_UNRELIABLE',
  'STOPPED_IDENTITY_UNRESOLVED', 'STOPPED_CONSENT_INCOMPLETE', 'STOPPED_OUT_OF_SCOPE_JURISDICTION',
  'STOPPED_AGRI_CREDIT_RESTRICTION', 'STOPPED_FAMILY_WITHDREW', REFERRAL,
] as const

export type Reversibility = 'reversible' | 'conditional' | 'terminal'
export const reversibility = (stop: string): Reversibility =>
  stop === 'STOPPED_FAMILY_WITHDREW' || stop === 'STOPPED_CONSENT_INCOMPLETE'
    ? 'reversible'
    : stop === 'STOPPED_RECORD_UNRELIABLE'
      ? 'conditional'
      : 'terminal'

export const isStop = (state: string) => (STOPS as readonly string[]).includes(state)

export type Transition = { to_state: string; guard_met: boolean }
export type Stop = { stop_state: string; stopped_at: string; reason: string | null }
export type CaseState = { state: string; stop: Stop | null; transitions: Transition[] }
export type ChecksRun = { ran: string[]; not_run: string[]; reasons: Record<string, string> }
export type Parcel = { survey: string; village: string; hissa: string | null }

export type BlockCode =
  | 'BLOCKED_UNVERIFIED' | 'BLOCKED_NO_SIGNATURE' | 'BLOCKED_NO_PRIMARY'
  | 'BLOCKED_NO_RESULT' | 'BLOCKED_DISPOSITION_PENDING'

/** An open suspend: a named pause that blocks some actions until its condition is met. */
export type Suspend = { kind: string; reason: string; rests_on: string | null; blocks: string[] }

export type Overview = {
  deceasedName: string | null
  dateOfDeath: string
  state: CaseState
  checks: ChecksRun
  parcel: Parcel | null
  block: BlockCode | null
  suspends?: Suspend[]
}
