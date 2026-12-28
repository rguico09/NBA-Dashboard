import { QueryClient, useQuery } from '@tanstack/react-query'
import { createAsyncStoragePersister } from '@tanstack/query-async-storage-persister'
import { del, get, set } from 'idb-keyval'
import type { components } from './api-types'

type Schemas = components['schemas']
export type Meta = Schemas['Meta']
export type Team = Schemas['Team']
export type Game = Schemas['Game']
export type Leaders = Schemas['Leaders']

const WEEK = 7 * 24 * 60 * 60 * 1000

export const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 60_000, gcTime: WEEK, retry: 2 } },
})

// Everything loaded is saved on the device, so the app opens straight away and works offline.
export const persistOptions = {
  persister: createAsyncStoragePersister({
    storage: { getItem: (key) => get<string>(key).then((v) => v ?? null), setItem: set, removeItem: del },
    key: 'saved-data',
  }),
  maxAge: WEEK,
  buster: '1', // change when the API's shape changes, so old saved data is dropped
}

async function load<T>(path: string): Promise<T> {
  const response = await fetch(`/api/${path}`)
  if (!response.ok) throw new Error(`Request failed (${response.status})`)
  return response.json()
}

const useApi = <T>(path: string) => useQuery({ queryKey: [path], queryFn: () => load<T>(path) })

export const useMeta = () => useApi<Meta>('meta')
export const useTeams = () => useApi<Team[]>('teams')
export const useSchedule = () => useApi<Game[]>('schedule')
export const useLeaders = (stat: string) => useApi<Leaders>(`leaders?stat=${encodeURIComponent(stat)}`)
