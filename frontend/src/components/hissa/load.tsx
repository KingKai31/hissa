import { useSyncExternalStore, type ReactNode } from 'react'
import { Button } from '@/components/ui/button'
import { useI18n, type Key } from '@/i18n'
import { Icon } from './icons'
import { RefusalNotice, type RefusalInfo } from './refusal'

const subscribe = (notify: () => void) => {
  window.addEventListener('online', notify)
  window.addEventListener('offline', notify)
  return () => {
    window.removeEventListener('online', notify)
    window.removeEventListener('offline', notify)
  }
}
export const useOnline = () => useSyncExternalStore(subscribe, () => navigator.onLine, () => true)

/** The subset of TanStack Query's result that Load needs, so a UseQueryResult fits as is. */
export type LoadQuery<T> = {
  data: T | undefined
  isError: boolean
  error: unknown
  fetchStatus: 'fetching' | 'paused' | 'idle'
  refetch: () => unknown
}

const box = 'rounded-card border p-5 shadow-card'

function Problem({ error }: { error: unknown }) {
  const { t, code } = useI18n()
  const { reason, field, refusal, correlationId } = (error ?? {}) as { reason?: string; field?: string; refusal?: RefusalInfo | null; correlationId?: string | null }
  // A refusal is an answer, not a fault: it shows its reason and the provision it rests on.
  if (refusal) return <RefusalNotice refusal={refusal} />
  const key = `err.${reason}`
  return (
    <p role="alert" className="flex gap-2">
      <span className="flex text-danger">
        <Icon name="alert" />
      </span>
      <span>
        {code(key) === key ? t('err.INTERNAL') : code(key)}
        {field && <small className="block">{field}</small>}
        {correlationId && <small className="block">{t('reference', { id: correlationId })}</small>}
      </span>
    </p>
  )
}

/** Loading, error, offline and empty in one place, so no screen can forget one. */
export function Load<T>({ query, empty, isEmpty, children }: {
  query: LoadQuery<T>
  empty?: Key
  isEmpty?: (data: T) => boolean
  children: (data: T) => ReactNode
}) {
  const { t } = useI18n()
  const online = useOnline()
  const retry = (
    <Button className="mt-3" onClick={() => void query.refetch()}>
      {t('retry')}
    </Button>
  )
  const failed = (
    <div data-state="error" className={`${box} border-border-strong bg-danger-subtle text-text-primary`}>
      <Problem error={query.error} />
      {retry}
    </div>
  )

  if (query.data === undefined) {
    if (!online || query.fetchStatus === 'paused')
      return (
        <div data-state="offline" className={`${box} border-warning bg-warning-subtle`}>
          <p role="alert">{t('offline')}</p>
          {retry}
        </div>
      )
    if (query.isError) return failed
    return (
      <p role="status" data-state="loading" className="p-4 text-text-secondary">
        {t('loading')}
      </p>
    )
  }
  return (
    <>
      {query.isError && failed}
      {empty && isEmpty?.(query.data) ? (
        <p data-state="empty" className={`${box} border-border bg-surface-muted text-text-secondary`}>
          {t(empty)}
        </p>
      ) : (
        children(query.data)
      )}
    </>
  )
}
