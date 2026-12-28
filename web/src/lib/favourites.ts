import { useSyncExternalStore } from 'react'

const KEY = 'favourite-teams'
const listeners = new Set<() => void>()
let current: ReadonlySet<number> = read()

function read(): ReadonlySet<number> {
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(KEY) ?? '[]')
    return new Set(Array.isArray(saved) ? saved.filter((id) => Number.isInteger(id)) : [])
  } catch {
    return new Set()
  }
}

function changed() {
  current = read()
  listeners.forEach((listener) => listener())
}

// Another tab changed the list.
window.addEventListener('storage', (event) => event.key === KEY && changed())

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

export const useFavourites = () => useSyncExternalStore(subscribe, () => current)

export function toggleFavourite(teamId: number) {
  const next = new Set(read())
  if (!next.delete(teamId)) next.add(teamId)
  localStorage.setItem(KEY, JSON.stringify([...next]))
  changed()
}
