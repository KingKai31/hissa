import { renderToStaticMarkup } from 'react-dom/server'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { Load } from '@/components/hissa/load'
import { Suspended } from '@/components/hissa/refusal'
import { I18nProvider } from '@/i18n'
import { toOverview } from './adapter'
import { ApiError, credential, parseRefusal, request } from './client'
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

  it('parses a named refusal with its provision', () => {
    expect(parseRefusal({ detail: { code: 'PRE_HSA_EVENT', reason: 'Death before 1956', rests_on: 'HSA s.4' } })).toEqual({
      code: 'PRE_HSA_EVENT', reason: 'Death before 1956', rests_on: 'HSA s.4', resolving_document: null,
    })
    expect(parseRefusal({ detail: 'case not found' })).toBeNull()
  })
  it('a 422 with a code throws a refusal; a 404 does not', async () => {
    vi.stubEnv('VITE_API_BASE_URL', 'https://api.test')
    reply(422, { detail: { code: 'CASE_SUSPENDED', message: 'paused', rests_on: 'rule 7' } })
    await expect(request('/x')).rejects.toMatchObject({ reason: 'CASE_SUSPENDED', refusal: { rests_on: 'rule 7' } })
    reply(404, { detail: 'case not found' })
    await expect(request('/x')).rejects.toMatchObject({ reason: 'NOT_FOUND', refusal: null })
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
  it('maps the case response and never invents a death date or checks', () => {
    const o = toOverview({ id: 'i', state: 'INTAKE', version: 1, parcel: { survey_no: '118/2', village: 'Halli', hissa_no: '3' } })
    expect(o.parcel).toEqual({ survey: '118/2', village: 'Halli', hissa: '3' })
    expect(o.state.state).toBe('INTAKE')
    expect(o.checks.ran).toEqual([])
    expect(o.suspends).toEqual([])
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
  it('a refusal without a provision says so rather than hiding it', () => {
    const out = html(<Load query={failing(new ApiError('X', 422, { code: 'X', reason: 'r', rests_on: null, resolving_document: null }))}>{() => null}</Load>)
    expect(out).toContain('did not name a provision')
  })
  it('a plain failure is an error, not a refusal', () => {
    const out = html(<Load query={failing(new ApiError('UNREACHABLE', null))}>{() => null}</Load>)
    expect(out).toContain('data-state="error"')
    expect(out).not.toContain('data-refusal')
  })
  it('a suspend shows its kind, reason, provision and what it blocks', () => {
    const out = html(<Suspended suspends={[{ kind: 'DEATH_DISPUTED', reason: 'A claim says the person is alive', rests_on: 'Notice rule', blocks: ['PACKET'] }]} />)
    expect(out).toContain('data-suspend="DEATH_DISPUTED"')
    expect(out).toContain('Notice rule')
    expect(out).toContain('PACKET')
  })
})
