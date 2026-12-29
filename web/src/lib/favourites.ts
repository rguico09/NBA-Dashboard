import { useSyncExternalStore } from 'react'
import { useLeague, type League } from './league'

// Team ids overlap between the leagues, so each has its own list.
const KEYS: Record<League['key'], string> = { nba: 'favourite-teams', ncaa: 'favourite-teams-ncaa' }
const listeners = new Set<() => void>()
const current = { nba: read('nba'), ncaa: read('ncaa') }

function read(league: League['key']): ReadonlySet<number> {
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(KEYS[league]) ?? '[]')
    return new Set(Array.isArray(saved) ? saved.filter((id) => Number.isInteger(id)) : [])
  } catch {
    return new Set()
  }
}

function changed(league: League['key']) {
  current[league] = read(league)
  listeners.forEach((listener) => listener())
}

// Another tab changed a list.
window.addEventListener('storage', (event) => {
  if (event.key === KEYS.nba) changed('nba')
  if (event.key === KEYS.ncaa) changed('ncaa')
})

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

export function useFavourites() {
  const { key } = useLeague()
  return useSyncExternalStore(subscribe, () => current[key])
}

export function toggleFavourite({ league, team_id: id }: { league: League['key']; team_id: number }) {
  const next = new Set(read(league))
  if (!next.delete(id)) next.add(id)
  localStorage.setItem(KEYS[league], JSON.stringify([...next]))
  changed(league)
}
