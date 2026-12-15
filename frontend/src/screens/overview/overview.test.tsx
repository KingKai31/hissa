import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { I18nProvider } from '@/i18n'
import { BlockedNotice, BLOCKS } from './blocked-notice'
import { CaseOverview } from './case-overview'
import { ChecksPanel } from './checks-panel'
import { reversibility, STOPS, type BlockCode } from './model'
import { StopControl } from './stop-control'
import { WorkflowStepper } from './workflow-stepper'

const html = (node: React.ReactNode) => renderToStaticMarkup(<I18nProvider lang="en">{node}</I18nProvider>)
const noop = () => {}

it('3 lifecycle exits, all terminal', () => {
  const count = (k: string) => STOPS.filter((s) => reversibility(s) === k).length
  expect([STOPS.length, count('reversible'), count('conditional'), count('terminal')]).toEqual([3, 0, 0, 3])
})

it('the stop control starts closed, with no way to record', () => {
  const out = html(<StopControl available={[...STOPS]} onRecord={noop} />)
  expect(out).not.toContain('data-record')
  expect(out).not.toContain('<form')
})

describe('stepper', () => {
  const render = (state: string, to: string[] = []) =>
    html(<WorkflowStepper state={{ state, stop: null, transitions: to.map((t) => ({ to_state: t, guard_met: true })) }} onMove={noop} />)
  const count = (out: string, p: string) => out.split(`data-position="${p}"`).length - 1

  it('marks done and current', () => {
    const out = render('notice')
    expect([count(out, 'done'), count(out, 'current')]).toEqual([2, 1])
  })
  it('claims no completed stage for a case that ended', () => {
    expect(count(render('referred'), 'done')).toBe(0)
  })
  it('never offers a stop as a step', () => {
    expect(render('notice', ['withdrawn', 'referred'])).not.toContain('Move to')
  })
  it('a blocked step shows the refusal behind it, with provision and document line', () => {
    const state = { state: 'heir_graph', stop: null, transitions: [{ to_state: 'notice', guard_met: false, refusal: { code: 'CASE_SUSPENDED', reason: 'Paused.', rests_on: 'Rule 7', resolving_document: null } }] }
    const out = html(<WorkflowStepper state={state} onMove={noop} />)
    expect(out).toContain('Rule 7')
    expect(out).toContain('No document names this.')
  })
})

it('check D is shown locked until the parcel is declared', () => {
  const checks = { ran: ['D'], not_run: [], reasons: {} }
  const locked = html(<ChecksPanel checks={checks} hasParcel={false} onRun={noop} />)
  expect(locked).toContain('Locked until')
  expect(locked.match(/data-check="/g)).toHaveLength(8)
  expect(html(<ChecksPanel checks={checks} hasParcel onRun={noop} />)).not.toContain('Locked until')
})

it('each block explains itself differently', () => {
  const codes = Object.keys(BLOCKS) as BlockCode[]
  expect(codes).toHaveLength(5)
  for (const field of ['title', 'blocking', 'unblock'] as const) expect(new Set(codes.map((c) => BLOCKS[c][field])).size).toBe(5)
  expect(html(<BlockedNotice code="BLOCKED_UNVERIFIED" />)).toContain('does not mean it is invalid')
})

it.each([
  ['referred', false],
  ['withdrawn', false],
  ['notice', true],
])('%s offers checks and parcel entry: %s', (state, offered) => {
  const data = {
    deceasedName: 'X',
    dateOfDeath: '2024-01-01',
    state: { state, stop: null, transitions: [] },
    checks: { ran: [], not_run: ['G'], reasons: { G: 'a document changed since the check ran' } },
    parcel: null,
    block: null,
  }
  const out = html(
    <CaseOverview caseId="c" query={{ data, isError: false, error: null, fetchStatus: 'idle', refetch: noop }}
      onMove={noop} onStop={noop} onRunChecks={noop} onDeclareParcel={noop} />,
  )
  for (const text of ['Run checks again</button>', 'id="parcel"', 'Run check D']) expect(out.includes(text), text).toBe(offered)
  expect(out).toContain('data-check-state="lapsed"')
})

it('the checks section is absent until a check has a result', () => {
  expect(html(<ChecksPanel checks={{ ran: [], not_run: [], reasons: {} }} hasParcel onRun={() => {}} />)).not.toContain('checks-heading')
})
