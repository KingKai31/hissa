import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { I18nProvider } from '@/i18n'
import { BlockedNotice, BLOCKS } from './blocked-notice'
import { ChecksPanel } from './checks-panel'
import { reversibility, STOPS, type BlockCode } from './model'
import { StopControl } from './stop-control'
import { WorkflowStepper } from './workflow-stepper'

const html = (node: React.ReactNode) => renderToStaticMarkup(<I18nProvider lang="en">{node}</I18nProvider>)
const noop = () => {}

it('15 stops: 2 reversible, 1 conditional, 12 terminal', () => {
  const count = (k: string) => STOPS.filter((s) => reversibility(s) === k).length
  expect([STOPS.length, count('reversible'), count('conditional'), count('terminal')]).toEqual([15, 2, 1, 12])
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
    const out = render('RECORDS_PARSED')
    expect([count(out, 'done'), count(out, 'current')]).toEqual([2, 1])
  })
  it('puts a mismatch on its branch after stage 10', () => {
    const out = render('POST_MUTATION_MISMATCH')
    expect([count(out, 'done'), count(out, 'current')]).toEqual([10, 1])
  })
  it('claims no completed stage for a stopped case', () => {
    expect(count(render('STOPPED_WILL_ASSERTED'), 'done')).toBe(0)
  })
  it('never offers a stop or a comparison-only state as a step', () => {
    expect(render('MUTATION_RECORD_ATTACHED', ['STOPPED_WILL_ASSERTED', 'POST_MUTATION_RECONCILED'])).not.toContain('Move to')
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
