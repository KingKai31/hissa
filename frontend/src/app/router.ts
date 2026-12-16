import { useEffect, useSyncExternalStore } from 'react'

/* The routes of hissa-prod's App.tsx on the History API: four of them do not justify a dependency. */

const listeners = new Set<() => void>()
const subscribe = (notify: () => void) => {
  listeners.add(notify)
  window.addEventListener('popstate', notify)
  return () => {
    listeners.delete(notify)
    window.removeEventListener('popstate', notify)
  }
}

export function navigate(path: string) {
  history.pushState(null, '', path)
  window.scrollTo(0, 0)
  listeners.forEach((notify) => notify())
}

/** The path, with ordinary in-app links handled without a reload. */
export function usePath() {
  useEffect(() => {
    const follow = (e: MouseEvent) => {
      if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return
      const href = (e.target as Element).closest('a')?.getAttribute('href')
      if (!href?.startsWith('/')) return
      e.preventDefault()
      navigate(href)
    }
    document.addEventListener('click', follow)
    return () => document.removeEventListener('click', follow)
  }, [])
  return useSyncExternalStore(subscribe, () => location.pathname)
}

export type Route = { page: 'list' } | { page: 'welcome' } | { page: 'overview' | 'documents' | 'defects' | 'pack' | 'unbuilt'; id: string } | { page: 'notFound' }

export function match(path: string): Route {
  if (path === '/') return { page: 'list' }
  if (path === '/welcome') return { page: 'welcome' }
  const found = /^\/cases\/([^/]+)(?:\/([^/]+))?\/?$/.exec(path)
  if (!found || found[1] === 'new') return { page: 'notFound' }
  const [, id, sub] = found
  if (!sub) return { page: 'overview', id }
  if (sub === 'documents' || sub === 'defects') return { page: sub, id }
  if (sub === 'packet') return { page: 'pack', id }
  const unbuilt = ['graph', 'identity', 'consent', 'computation', 'reconciliation', 'ledger']
  return unbuilt.includes(sub) ? { page: 'unbuilt', id } : { page: 'notFound' }
}
