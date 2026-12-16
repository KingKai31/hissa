import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { credential } from '@/api/client'
import { checkOperatorKey } from './sign-in'

beforeEach(() => {
  const m = new Map<string, string>()
  vi.stubGlobal('sessionStorage', { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => void m.set(k, v), removeItem: (k: string) => void m.delete(k) })
  vi.stubEnv('VITE_API_BASE_URL', 'https://api.test')
})
afterEach(() => {
  vi.unstubAllGlobals()
  vi.unstubAllEnvs()
})
const reply = (status: number, body: unknown) => vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(body), { status })))

it('accepts a key the server accepts and keeps it', async () => {
  reply(200, [])
  expect(await checkOperatorKey('hk_good')).toBeNull()
  expect(credential.get()).toBe('hk_good')
})

it('names a rejected key and drops it', async () => {
  reply(401, { detail: 'invalid api key' })
  expect(await checkOperatorKey('hk_bad')).toMatch(/^Operator key rejected/)
  expect(credential.get()).toBeNull()
})

it('tells a lender key, a dead server and an unsendable key apart', async () => {
  reply(403, { detail: 'lender keys cannot use operator endpoints' })
  expect(await checkOperatorKey('hk_lender')).toBe('This key is not an operator key.')
  vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('down') }))
  expect(await checkOperatorKey('hk_x')).toMatch(/cannot be reached/)
  expect(await checkOperatorKey('hk_é')).toMatch(/^Operator key rejected/)
})
