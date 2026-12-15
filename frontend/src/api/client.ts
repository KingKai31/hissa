/* One fetch wrapper. Turns every failure into an ApiError the Load component can render: a plain
   reason code, or a named refusal that carries its reason and the provision it rests on. */
import { apiBase, ConfigError } from './config'

export type { RefusalInfo } from '@/components/hissa/refusal'
import type { RefusalInfo } from '@/components/hissa/refusal'

export class ApiError extends Error {
  constructor(readonly reason: string, readonly status: number | null, readonly refusal: RefusalInfo | null = null) {
    super(reason)
  }
}

const KEY = 'hissa-operator-key'
export const credential = {
  get: () => sessionStorage.getItem(KEY),
  set: (key: string) => sessionStorage.setItem(KEY, key),
  clear: () => sessionStorage.removeItem(KEY),
}

const STATUS_REASON: Record<number, string> = {
  401: 'NOT_AUTHENTICATED', 403: 'ROLE_NOT_PERMITTED', 404: 'NOT_FOUND', 405: 'METHOD_NOT_ALLOWED',
  413: 'PAYLOAD_TOO_LARGE', 429: 'RATE_LIMITED',
}

const str = (v: unknown): string | null => (typeof v === 'string' && v !== '' ? v : null)

/** A body of {detail: {code, message, rests_on?, resolving_document?}} is a named refusal. */
export function parseRefusal(body: unknown): RefusalInfo | null {
  const detail = (body as { detail?: unknown } | null)?.detail as Record<string, unknown> | undefined
  const code = str(detail?.code)
  if (!detail || typeof detail !== 'object' || !code) return null
  return { code, reason: str(detail.reason) ?? str(detail.message) ?? code, rests_on: str(detail.rests_on), resolving_document: str(detail.resolving_document) }
}

export async function request<T>(path: string, init: RequestInit = {}, signal?: AbortSignal): Promise<T> {
  const key = credential.get()
  let res: Response
  try {
    res = await fetch(`${apiBase()}${path}`, {
      ...init,
      signal,
      headers: { Accept: 'application/json', ...(key ? { 'X-API-Key': key } : {}), ...init.headers },
    })
  } catch (e) {
    if (e instanceof ConfigError) throw new ApiError(e.reason, null)
    if (signal?.aborted) throw e
    throw new ApiError('UNREACHABLE', null)
  }
  const body: unknown = await res.json().catch(() => null)
  if (res.ok) return body as T
  const refusal = res.status === 409 || res.status === 422 ? parseRefusal(body) : null
  if (refusal) throw new ApiError(refusal.code, res.status, refusal)
  throw new ApiError(STATUS_REASON[res.status] ?? (res.status === 422 ? 'VALIDATION_FAILED' : 'INTERNAL'), res.status)
}
