/* One fetch wrapper. Turns every failure into an ApiError the Load component can render: a plain
   reason code, or a named refusal carrying its reason, provision and resolving document.
   Two wire shapes are read: {error: {code, reason, correlation_id, ...}} on lifecycle routes and the
   500 handler, and the legacy {detail: {code, message}}. */
import type { RefusalInfo } from '@/components/hissa/refusal'
import { apiBase, ConfigError } from './config'

export type { RefusalInfo }

export class ApiError extends Error {
  constructor(
    readonly reason: string,
    readonly status: number | null,
    readonly refusal: RefusalInfo | null = null,
    readonly correlationId: string | null = null,
  ) {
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
// Server codes that name a plain fault rather than a refusal, mapped to the codes the screens know.
const CODE_REASON: Record<string, string> = { INVALID_REQUEST: 'VALIDATION_FAILED', internal_error: 'INTERNAL', causal_cycle: 'INTERNAL' }

const str = (v: unknown): string | null => (typeof v === 'string' && v !== '' ? v : null)
const obj = (v: unknown): Record<string, unknown> | null => (v !== null && typeof v === 'object' ? (v as Record<string, unknown>) : null)

/** A refusal object as the lifecycle routes send it. Absent or non-string document/provision become null, never "". */
export function toRefusal(raw: unknown): RefusalInfo | null {
  const r = obj(raw)
  const code = str(r?.code)
  if (!r || !code) return null
  return {
    code,
    reason: str(r.reason) ?? str(r.message) ?? code,
    rests_on: str(r.rests_on),
    resolving_document: str(r.resolving_document),
    detail: str(r.detail),
    correlation_id: str(r.correlation_id),
  }
}

/** A refusal is an {error} that carries rests_on (the key, even when null), or any legacy {detail: {code}}. */
export function parseRefusal(body: unknown): RefusalInfo | null {
  const b = obj(body)
  const error = obj(b?.error)
  if (error) return 'rests_on' in error ? toRefusal(error) : null
  return toRefusal(b?.detail)
}

function failure(status: number, body: unknown): ApiError {
  const b = obj(body)
  const error = obj(b?.error)
  const correlationId = str(error?.correlation_id)
  const refusal = status === 409 || status === 422 || error ? parseRefusal(body) : null
  if (refusal) return new ApiError(refusal.code, status, refusal, correlationId)
  const code = str(error?.code)
  return new ApiError(STATUS_REASON[status] ?? (code ? (CODE_REASON[code] ?? 'INTERNAL') : status === 422 ? 'VALIDATION_FAILED' : 'INTERNAL'), status, null, correlationId)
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
  throw failure(res.status, body)
}

export const post = <T,>(path: string, body?: unknown) =>
  request<T>(path, { method: 'POST', ...(body === undefined ? {} : { body: JSON.stringify(body), headers: { 'Content-Type': 'application/json' } }) })
