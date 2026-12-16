import { useCallback, useEffect, useState } from 'react'
import type { LoadQuery } from '@/components/hissa/load'
import { beginStep } from '@/lib/activity'

/** Runs a read and exposes it in the shape Load expects. Aborts on unmount or when the read changes. */
export function useLoad<T>(read: (signal: AbortSignal) => Promise<T>, deps: unknown[]): LoadQuery<T> {
  const [state, setState] = useState<{ data?: T; error: unknown; fetching: boolean }>({ error: null, fetching: true })
  const [tick, setTick] = useState(0)
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const run = useCallback(read, deps)
  useEffect(() => {
    const ctl = new AbortController()
    setState((s) => ({ ...s, fetching: true }))
    const end = beginStep('activity.reading')
    run(ctl.signal).then(
      (data) => {
        end()
        setState({ data, error: null, fetching: false })
      },
      (error: unknown) => {
        end()
        if (!ctl.signal.aborted) setState((s) => ({ ...s, error, fetching: false }))
      },
    )
    return () => {
      end()
      ctl.abort()
    }
  }, [run, tick])
  return {
    data: state.data,
    isError: state.error !== null,
    error: state.error,
    fetchStatus: state.fetching ? 'fetching' : 'idle',
    refetch: () => setTick((n) => n + 1),
  }
}
