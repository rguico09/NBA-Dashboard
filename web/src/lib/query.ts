import { keepPreviousData, QueryClient, useQuery } from '@tanstack/react-query'
import { createAsyncStoragePersister } from '@tanstack/query-async-storage-persister'
import { del, get, set } from 'idb-keyval'
import type { components } from './api-types'

type Schemas = components['schemas']
export type Meta = Schemas['Meta']
export type Team = Schemas['Team']
export type Game = Schemas['Game']
export type Leaders = Schemas['Leaders']
export type TeamDetail = Schemas['TeamDetail']
export type RosterPlayer = Schemas['RosterPlayer']
export type GameDetail = Schemas['GameDetail']
export type BoxTeam = Schemas['BoxTeam']
export type PlayerAverages = Schemas['PlayerAverages']
export type PlayerDetail = Schemas['PlayerDetail']
export type LogGame = Schemas['LogGame']
export type Slot = Schemas['Slot']
export type ConferenceBracket = Schemas['ConferenceBracket']
export type TeamOdds = Schemas['TeamOdds']
export type Injury = Schemas['Injury']
export type History = Schemas['History']
export type HistorySeason = Schemas['HistorySeason']
export type Award = Schemas['Award']
export type Winner = Schemas['Winner']
export type RecordView = Schemas['RecordView']
export type Ranking = Schemas['Ranking']
export type RecordRow = Schemas['RecordRow']
export type ThisSeason = Schemas['ThisSeason']

const WEEK = 7 * 24 * 60 * 60 * 1000

export const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 60_000, gcTime: WEEK, retry: (count, error) => !isMissing(error) && count < 2 } },
})

// Everything loaded is saved on the device, so the app opens straight away and works offline.
export const persistOptions = {
  persister: createAsyncStoragePersister({
    storage: { getItem: (key) => get<string>(key).then((v) => v ?? null), setItem: set, removeItem: del },
    key: 'saved-data',
  }),
  maxAge: WEEK,
  buster: '5', // change when the API's shape changes, so old saved data is dropped
}

class ApiError extends Error {
  constructor(readonly status: number) {
    super(`Request failed (${status})`)
  }
}

/** Whether the server said this does not exist, rather than failing to answer. */
export const isMissing = (error: unknown) => error instanceof ApiError && (error.status === 404 || error.status === 422)

async function load<T>(path: string): Promise<T> {
  const response = await fetch(`/api/${path}`)
  if (!response.ok) throw new ApiError(response.status)
  return response.json()
}

const useApi = <T>(path: string) => useQuery({ queryKey: [path], queryFn: () => load<T>(path) })

export const useMeta = () => useApi<Meta>('meta')
export const useTeams = () => useApi<Team[]>('teams')
export const useSchedule = () => useApi<Game[]>('schedule')
export const useTeam = (id: string) => useApi<TeamDetail>(`teams/${id}`)
export const useGame = (id: string) => useApi<GameDetail>(`games/${id}`)
export const usePlayers = () => useApi<PlayerAverages[]>('players')
export const usePlayer = (id: string) => useApi<PlayerDetail>(`players/${id}`)
export const useBracket = () => useApi<ConferenceBracket[]>('bracket')
export const useInjuries = () => useApi<Injury[]>('injuries')
export const useHistory = () => useApi<History>('history')
export const useRecords = () => useApi<RecordView[]>('records')

/** Ranked players. The previous list stays on screen while a new one loads. */
export function useLeaders(stat: string, minGames?: number) {
  const path = `leaders?stat=${encodeURIComponent(stat)}${minGames ? `&min_games=${minGames}` : ''}`
  return useQuery({ queryKey: [path], queryFn: () => load<Leaders>(path), placeholderData: keepPreviousData })
}
