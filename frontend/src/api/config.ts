/* The API base URL: read once from the build environment, validated, never defaulted. */

export class ConfigError extends Error {
  readonly reason = 'API_NOT_CONFIGURED'
}

let cached: string | null = null

/** The base URL with no trailing slash. Throws ConfigError when VITE_API_BASE_URL is missing or not an http(s) URL. */
export function apiBase(env: { VITE_API_BASE_URL?: string } = import.meta.env): string {
  if (cached !== null && env === import.meta.env) return cached
  const raw = env.VITE_API_BASE_URL?.trim()
  if (!raw) throw new ConfigError('VITE_API_BASE_URL is not set')
  let url: URL
  try {
    url = new URL(raw)
  } catch {
    throw new ConfigError('VITE_API_BASE_URL is not a URL')
  }
  if (url.protocol !== 'https:' && url.protocol !== 'http:') throw new ConfigError('VITE_API_BASE_URL must be http(s)')
  const base = url.toString().replace(/\/+$/, '')
  if (env === import.meta.env) cached = base
  return base
}
