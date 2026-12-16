import { renderToStaticMarkup } from 'react-dom/server'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { Load } from '@/components/hissa/load'
import { Suspended } from '@/components/hissa/refusal'
import { I18nProvider } from '@/i18n'
import { verdict } from '@/app/verdict'
import { getOverview, toCaseSummary, toOverview } from './adapter'
import { ApiError, credential, parseRefusal, request, toRefusal } from './client'
import { apiBase, ConfigError } from './config'

const html = (node: React.ReactNode) => renderToStaticMarkup(<I18nProvider lang="en">{node}</I18nProvider>)
const failing = (error: unknown) => ({ data: undefined, isError: true, error, fetchStatus: 'idle' as const, refetch: () => {} })

describe('config', () => {
  it('fails loudly when the base URL is missing or not http(s)', () => {
    expect(() => apiBase({})).toThrow(ConfigError)
    expect(() => apiBase({ VITE_API_BASE_URL: 'nope' })).toThrow(ConfigError)
    expect(() => apiBase({ VITE_API_BASE_URL: 'ftp://x.test' })).toThrow(ConfigError)
  })
  it('strips trailing slashes', () => {
    expect(apiBase({ VITE_API_BASE_URL: 'https://api.test/' })).toBe('https://api.test')
  })
})

describe('client', () => {
  beforeEach(() => {
    const m = new Map<string, string>()
    vi.stubGlobal('sessionStorage', { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => void m.set(k, v), removeItem: (k: string) => void m.delete(k) })
  })
  afterEach(() => {
    credential.clear()
    vi.unstubAllGlobals()
    vi.unstubAllEnvs()
  })
  const reply = (status: number, body: unknown) =>
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(body), { status })))

  it('reads the lifecycle envelope: a refusal carries rests_on, a plain fault does not', () => {
    const env = { error: { code: 'PRE_HSA_EVENT', reason: 'Death before 1956', rests_on: 'HSA s.4', resolving_document: null, correlation_id: 'c1' } }
    expect(parseRefusal(env)).toMatchObject({ code: 'PRE_HSA_EVENT', rests_on: 'HSA s.4', resolving_document: null, correlation_id: 'c1' })
    expect(parseRefusal({ error: { code: 'internal_error', reason: 'x', correlation_id: 'c2' } })).toBeNull()
  })
  it('reads the legacy envelope too', () => {
    expect(parseRefusal({ detail: { code: 'CASE_SUSPENDED', message: 'paused' } })).toMatchObject({ code: 'CASE_SUSPENDED', reason: 'paused', rests_on: null })
    expect(parseRefusal({ detail: 'case not found' })).toBeNull()
  })
  it('a null or empty resolving_document stays null, never a blank', () => {
    expect(toRefusal({ code: 'GATE_X', reason: 'r', rests_on: 'p', resolving_document: '' })?.resolving_document).toBeNull()
  })
  it('a 409 in either envelope throws a refusal; a 404 and a 500 do not', async () => {
    vi.stubEnv('VITE_API_BASE_URL', 'https://api.test')
    reply(409, { error: { code: 'CASE_SUSPENDED', reason: 'paused', rests_on: 'rule 7', resolving_document: null, correlation_id: 'c3' } })
    await expect(request('/x')).rejects.toMatchObject({ reason: 'CASE_SUSPENDED', correlationId: 'c3', refusal: { rests_on: 'rule 7' } })
    reply(422, { detail: { code: 'graph_issues', message: 'bad' } })
    await expect(request('/x')).rejects.toMatchObject({ reason: 'graph_issues', refusal: { reason: 'bad' } })
    reply(404, { detail: 'case not found' })
    await expect(request('/x')).rejects.toMatchObject({ reason: 'NOT_FOUND', refusal: null })
    reply(500, { error: { code: 'internal_error', reason: 'Something went wrong', correlation_id: 'c4' } })
    await expect(request('/x')).rejects.toMatchObject({ reason: 'INTERNAL', refusal: null, correlationId: 'c4' })
  })
  it('sends the operator key header and maps a dead network to UNREACHABLE', async () => {
    vi.stubEnv('VITE_API_BASE_URL', 'https://api.test')
    credential.set('k')
    reply(200, { ok: 1 })
    await request('/x')
    expect((fetch as unknown as ReturnType<typeof vi.fn>).mock.calls[0][1].headers['X-API-Key']).toBe('k')
    vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('down') }))
    await expect(request('/x')).rejects.toBeInstanceOf(ApiError)
    await expect(request('/x')).rejects.toMatchObject({ reason: 'UNREACHABLE' })
  })
})

describe('adapter', () => {
  const life = {
    phase: 'heir_graph', terminal: false, held: null, open_suspends: [{ code: 'awaiting_notice_service', reason: 'Notice not served.', blocks: ['advance'] }],
    next_step: { to: 'notice', permitted: false, refusal: { code: 'CASE_SUSPENDED', reason: 'r', rests_on: 'p', resolving_document: null } },
    blocked_actions: ['advance'], deaths: [{ refusals: [{ code: 'NO_ROUTE', reason: 'none', rests_on: 'q', resolving_document: 'Death certificate' }] }], history: [],
  }
  it('maps the lifecycle: stepper position, guarded next step, the two stops a person may record, suspends, refusals', () => {
    const o = toOverview(life, { parcel: { survey_no: '118/2', village: 'Halli', hissa_no: '3' } })
    expect(o.state.state).toBe('heir_graph')
    expect(o.state.transitions.map((t) => [t.to_state, t.guard_met])).toEqual([['notice', false], ['withdrawn', true], ['referred', true]])
    expect(o.state.transitions[0].refusal?.rests_on).toBe('p')
    expect(o.suspends?.[0].code).toBe('awaiting_notice_service')
    expect(o.blockedActions).toEqual(['advance'])
    expect(o.refusals?.map((r) => r.code)).toEqual(['NO_ROUTE'])
    expect(o.parcel).toEqual({ survey: '118/2', village: 'Halli', hissa: '3' })
  })
  it('carries the name and date of death, as a range when only a range is known', () => {
    const at = (earliest: string, latest: string) => toOverview({ ...life, deaths: [{ name: 'N', alleged: { earliest, latest } }] }, null)
    expect(at('2012-03-12', '2012-03-12')).toMatchObject({ deceasedName: 'N', dateOfDeath: '2012-03-12' })
    expect(at('2012-01-01', '2012-02-01').dateOfDeath).toBe('2012-01-01 to 2012-02-01')
    expect(toOverview(life, null).deceasedName).toBeNull()
  })
  it('a terminal stop becomes a stop; completion is not a stop; no moves from a terminal state', () => {
    const t = toOverview({ ...life, phase: 'withdrawn', terminal: true, terminal_reason: 'family chose', next_step: null, open_suspends: [] }, null)
    expect(t.state.stop).toMatchObject({ stop_state: 'withdrawn', reason: 'family chose' })
    expect(t.state.transitions).toEqual([])
    expect(toOverview({ ...life, phase: 'completed', terminal: true, next_step: null }, null).state.stop).toBeNull()
  })
  it('a case the lifecycle never started is "not started", not an error', () => {
    expect(toCaseSummary({ id: 'a', jurisdiction: null, lifecycle_state: null, started: false, anything_open: false, open_suspend_count: 0 }).state).toBeNull()
    expect(toCaseSummary({ id: 'a', jurisdiction: 'KA', lifecycle_state: 'notice', started: true, anything_open: true, open_suspend_count: 2 })).toMatchObject({ state: 'notice', openSuspends: 2 })
  })
})

describe('states', () => {
  it('loading', () => {
    expect(html(<Load query={{ data: undefined, isError: false, error: null, fetchStatus: 'fetching', refetch() {} }}>{() => null}</Load>)).toContain('data-state="loading"')
  })
  it('a refusal shows its reason and its provision', () => {
    const out = html(<Load query={failing(new ApiError('PRE_HSA_EVENT', 422, { code: 'PRE_HSA_EVENT', reason: 'Death before 1956', rests_on: 'HSA s.4', resolving_document: 'Death certificate' }))}>{() => null}</Load>)
    expect(out).toContain('data-refusal="PRE_HSA_EVENT"')
    expect(out).toContain('Death before 1956')
    expect(out).toContain('HSA s.4')
    expect(out).toContain('Death certificate')
  })
  it('a null resolving_document reads "No document names this.", never blank', () => {
    const out = html(<Load query={failing(new ApiError('GATE_X', 422, { code: 'GATE_X', reason: 'r', rests_on: 'Rule 5', resolving_document: null }))}>{() => null}</Load>)
    expect(out).toContain('No document names this.')
    expect(out).not.toContain('did not name')
  })
  it('a plain failure is an error, not a refusal', () => {
    const out = html(<Load query={failing(new ApiError('UNREACHABLE', null))}>{() => null}</Load>)
    expect(out).toContain('data-state="error"')
    expect(out).not.toContain('data-refusal')
  })
  it('a suspend shows its kind, reason, provision and what it blocks', () => {
    const out = html(<Suspended suspends={[{ code: 'alive_claim_open', reason: 'A claim says the person is alive', blocks: ['build_pack'] }]} blocked={['build_pack']} />)
    expect(out).toContain('data-suspend="alive_claim_open"')
    expect(out).toContain('data-blocked')
    expect(out).toContain('build_pack')
  })
})

it('a throttled parcel read fails the overview; only a 404 means no parcel', async () => {
  vi.stubEnv('VITE_API_BASE_URL', 'https://api.test')
  vi.stubGlobal('sessionStorage', { getItem: () => null })
  const lifecycle = { phase: 'intake', events: [], transitions: [], open_suspends: [], blocked_actions: [], refusals: [] }
  const serve = (status: number) =>
    vi.stubGlobal('fetch', vi.fn(async (url: string) => (url.endsWith('/lifecycle') ? new Response(JSON.stringify(lifecycle)) : new Response('{}', { status }))))
  serve(429)
  await expect(getOverview('a')).rejects.toMatchObject({ reason: 'RATE_LIMITED' })
  serve(404)
  await expect(getOverview('a')).resolves.toMatchObject({ parcel: null })
  vi.unstubAllGlobals()
  vi.unstubAllEnvs()
})

it('a case closed as refused for being outside the Act says so, and that nothing reopens it', () => {
  const state = { state: 'refused', stop: null, transitions: [] }
  const refusals = [{ code: 'SCHEDULED_TRIBE_EXCLUDED', reason: 'r', rests_on: null, resolving_document: 'd', detail: null, correlation_id: null }]
  expect(verdict({ state, refusals, suspends: [] })).toMatchObject({ short: 'verdict.outside', change: 'verdict.endedChange' })
  expect(verdict({ state, refusals: [], suspends: [] }).short).toBe('verdict.ended')
})
