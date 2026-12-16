/* What the app is doing now. Every entry is a real piece of work that was started and has not ended. */
import { useSyncExternalStore } from 'react'

export type ActivityLabel = 'activity.reading' | 'activity.writing'
type State = { active: ActivityLabel[]; started: number; done: number }

let state: State = { active: [], started: 0, done: 0 }
const listeners = new Set<() => void>()
const emit = (next: State) => {
  state = next
  listeners.forEach((l) => l())
}

/** Returns the function that ends this step; calling it twice does nothing. */
export function beginStep(label: ActivityLabel): () => void {
  const idle = state.active.length === 0
  emit({ active: [...state.active, label], started: idle ? 1 : state.started + 1, done: idle ? 0 : state.done })
  let ended = false
  return () => {
    if (ended) return
    ended = true
    const active = [...state.active]
    active.splice(active.lastIndexOf(label), 1)
    emit({ ...state, active, done: state.done + 1 })
  }
}

const subscribe = (l: () => void) => {
  listeners.add(l)
  return () => void listeners.delete(l)
}
export const useActivity = () => useSyncExternalStore(subscribe, () => state, () => state)
