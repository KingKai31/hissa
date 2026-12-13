import { useState } from 'react'
import { I18nProvider } from '@/i18n'
import { CaseOverview } from '@/screens/overview/case-overview'
import { isStop, STOPS, type BlockCode, type Overview, type Transition } from '@/screens/overview/model'

// Synthetic fixtures. `?view=overview&scenario=active|<state code>|<block code>&parcel=1`
const params = new URLSearchParams(location.search)
const scenario = params.get('scenario') ?? 'active'
const block = scenario.startsWith('BLOCKED_') ? (scenario as BlockCode) : null
const state = block ? 'RECORDS_PARSED' : scenario === 'active' ? 'DEFECTS_IDENTIFIED' : scenario
const open = (to_state: string, guard_met = true): Transition => ({ to_state, guard_met })
const stops = STOPS.map((s) => open(s))

function transitions(): Transition[] {
  if (state === 'STOPPED_FAMILY_WITHDREW' || state === 'STOPPED_CONSENT_INCOMPLETE') return [open('INTAKE_IN_PROGRESS')]
  if (state === 'STOPPED_RECORD_UNRELIABLE') return [open('RECORDS_PARSED', false)]
  if (isStop(state)) return []
  if (state === 'POST_MUTATION_MISMATCH') return stops
  if (state === 'RECORDS_PARSED') return [open('HEIR_GRAPH_DRAFTED', false), ...stops]
  return [open('PACKET_ASSEMBLED'), ...stops]
}

const data: Overview = {
  deceasedName: 'Ramaiah (synthetic)',
  dateOfDeath: '2024-03-11',
  state: {
    state,
    stop: isStop(state) ? { stop_state: state, stopped_at: '2026-12-01T10:00:00+05:30', reason: 'Synthetic reason for this preview.' } : null,
    transitions: transitions(),
  },
  checks: {
    ran: ['A', 'B', 'C', 'E'],
    not_run: ['D', 'F', 'G', 'H'],
    reasons: { F: 'no document has a machine reading of any name', G: 'a document changed since the check ran' },
  },
  parcel: params.get('parcel') ? { survey: '181/2', village: 'Halli', hissa: null } : null,
  block,
}

export function OverviewPreview() {
  const [log, setLog] = useState('')
  return (
    <I18nProvider lang="en">
      <CaseOverview
        caseId="preview"
        query={{ data, isError: false, error: null, fetchStatus: 'idle', refetch: () => {} }}
        onMove={(to) => setLog(`move ${to}`)}
        onStop={(stop, reason) => setLog(`stop ${stop} ${reason}`)}
        onRunChecks={() => setLog('checks')}
        onDeclareParcel={(p) => setLog(`parcel ${p.survey}`)}
      />
      <output data-log className="block p-4 text-sm text-text-secondary">{log}</output>
    </I18nProvider>
  )
}
