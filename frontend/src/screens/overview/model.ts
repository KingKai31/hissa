import type { RefusalInfo } from '@/components/hissa/refusal'

/* Shapes mirror hissa-prod's API (Case, CaseState, checks run, parcel). Read through src/api/adapter.ts. */

/* The backend's lifecycle vocabulary, exactly (docs/UI_WIRING_NEEDS.md). The older uppercase
   cases.state names are a separate vocabulary and are not used here. */
export const WORKFLOW = ['intake', 'heir_graph', 'notice', 'packet_ready', 'submitted', 'order_recorded', 'completed'] as const
export const REFERRAL = 'referred'
/** Terminal exits other than completion. Each is final. */
export const STOPS = ['withdrawn', 'refused', 'referred'] as const
/** The two a person may record; 'refused' is the system's own answer. */
export const RECORDABLE_STOPS = ['withdrawn', 'referred'] as const

export type Reversibility = 'reversible' | 'conditional' | 'terminal'
export const reversibility = (_stop: string): Reversibility => 'terminal'

export const isStop = (state: string) => (STOPS as readonly string[]).includes(state)

export type Transition = { to_state: string; guard_met: boolean; refusal?: RefusalInfo | null }
export type Stop = { stop_state: string; stopped_at: string; reason: string | null }
export type CaseState = { state: string; stop: Stop | null; transitions: Transition[] }
export type ChecksRun = { ran: string[]; not_run: string[]; reasons: Record<string, string> }
export type Parcel = { survey: string; village: string; hissa: string | null }

export type BlockCode =
  | 'BLOCKED_UNVERIFIED' | 'BLOCKED_NO_SIGNATURE' | 'BLOCKED_NO_PRIMARY'
  | 'BLOCKED_NO_RESULT' | 'BLOCKED_DISPOSITION_PENDING'

/** An open suspend: a named pause that blocks some actions until its condition is met. */
export type Suspend = { code: string; reason: string; blocks: string[] }

export type Overview = {
  deceasedName: string | null
  dateOfDeath: string
  state: CaseState
  checks: ChecksRun
  parcel: Parcel | null
  block: BlockCode | null
  suspends?: Suspend[]
  blockedActions?: string[]
  /** Refusals the case is carrying: a held period, or a route that could not be chosen. */
  refusals?: RefusalInfo[]
}
