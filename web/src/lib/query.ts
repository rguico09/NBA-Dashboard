import { keepPreviousData, QueryClient, useQuery } from '@tanstack/react-query'
import { createAsyncStoragePersister } from '@tanstack/query-async-storage-persister'
import { del, get, set } from 'idb-keyval'
import type { components } from './api-types'
import { isAnyLive } from './games'
import { useLeague } from './league'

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
export type Tournament = Schemas['Tournament']
export type TournamentGame = Schemas['TournamentGame']
export type TeamOdds = Schemas['TeamOdds']
export type Injury = Schemas['Injury']
export type Transaction = Schemas['Transaction']
export type Move = Schemas['Move']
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
  buster: '7', // change when the API's shape changes, so old saved data is dropped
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

/** The path within the league on show, which also keeps the leagues' saved data apart. */
const useLeaguePath = (path: string) => (useLeague().key === 'ncaa' ? `ncaa/${path}` : path)

function useApi<T>(path: string, enabled = true) {
  const full = useLeaguePath(path)
  return useQuery({ queryKey: [full], queryFn: () => load<T>(full), enabled })
}

const inLeague = (teams: Team[]) => teams.filter((t) => t.division_one)

export const useMeta = () => useApi<Meta>('meta')
/** Every team that can appear in a game. Colleges also play some from outside Division I. */
export const useAllTeams = () => useApi<Team[]>('teams')
/** The league's own teams. */
export function useTeams() {
  const path = useLeaguePath('teams')
  return useQuery({ queryKey: [path], queryFn: () => load<Team[]>(path), select: inLeague })
}

const MINUTE = 60_000
/** Scores are checked every minute while a game is on, and otherwise now and then, in case one has started. */
export function useSchedule() {
  const path = useLeaguePath('schedule')
  return useQuery({
    queryKey: [path], queryFn: () => load<Game[]>(path), staleTime: MINUTE / 3,
    refetchInterval: ({ state }) => (isAnyLive(state.data ?? []) ? MINUTE : 5 * MINUTE),
  })
}
export const useTeam = (id: string) => useApi<TeamDetail>(`teams/${id}`)
export const useGame = (id: string) => useApi<GameDetail>(`games/${id}`)
export const usePlayers = () => useApi<PlayerAverages[]>('players')
export const usePlayer = (id: string) => useApi<PlayerDetail>(`players/${id}`)
export const useBracket = () => useApi<ConferenceBracket[]>('bracket')
export const useTournament = () => useApi<Tournament>('bracket')
/** Never asked for in a league that publishes none. */
export const useInjuries = () => useApi<Injury[]>('injuries', useLeague().injuries)
/** Never asked for in a league that has none. */
export const useTransactions = () => useApi<Transaction[]>('transactions', useLeague().transactions)
export const useHistory = () => useApi<History>('history')
export const useRecords = () => useApi<RecordView[]>('records')

/** Ranked players. The previous list stays on screen while a new one loads. */
export function useLeaders(stat: string, minGames?: number) {
  const path = useLeaguePath(`leaders?stat=${encodeURIComponent(stat)}${minGames ? `&min_games=${minGames}` : ''}`)
  return useQuery({ queryKey: [path], queryFn: () => load<Leaders>(path), placeholderData: keepPreviousData })
}
