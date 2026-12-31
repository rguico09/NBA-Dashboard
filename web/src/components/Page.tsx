import type { UseQueryResult } from '@tanstack/react-query'
import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { ago } from '../lib/dates'
import { useLeague } from '../lib/league'
import { isMissing, useAllTeams, type Team } from '../lib/query'

/** The browser tab's name for a page. */
export const TabTitle = ({ children }: { children: string }) => <title>{`${children} · ${useLeague().name} Dashboard`}</title>

export function Title({ children, hidden = false }: { children: string; hidden?: boolean }) {
  return <><TabTitle>{children}</TabTitle><h1 className={hidden ? 'visually-hidden' : 'page-title'}>{children}</h1></>
}

/** "20 min ago", kept current while the page stays open. */
export function Ago({ iso }: { iso: string }) {
  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 30_000)
    return () => clearInterval(timer)
  }, [])
  return <time dateTime={iso}>{ago(iso, now)}</time>
}

export function Section({ title, note, action, children }: { title: string; note?: ReactNode; action?: ReactNode; children: ReactNode }) {
  return (
    <section>
      <div className="section-head">
        <div><h2>{title}</h2>{note && <p className="muted">{note}</p>}</div>
        {action}
      </div>
      {children}
    </section>
  )
}

interface LoadProps<T extends unknown[]> {
  queries: { [K in keyof T]: UseQueryResult<T[K]> }
  missing?: string
  /** Placeholder shapes that match the finished page, so nothing moves when it loads. */
  skeleton?: ReactNode
  children: (...data: T) => ReactNode
}

/** Shows its content once every query has data, and a loading or error message until then. */
export function Load<T extends unknown[]>({ queries, missing = 'Not found', skeleton, children }: LoadProps<T>) {
  const list = queries as UseQueryResult[]
  if (list.every((q) => q.data !== undefined)) return children(...(list.map((q) => q.data) as T))
  const failed = list.filter((q) => q.data === undefined && (q.isError || q.fetchStatus === 'paused'))
  if (failed.some((q) => isMissing(q.error))) {
    return <div className="empty-page"><h2>{missing}</h2><p className="muted">Check the address, or pick a page from the menu.</p></div>
  }
  if (failed.length) {
    return (
      <div className="empty-page">
        <h2>Could not load this</h2>
        <p className="muted">Check your connection, then try again.</p>
        <button className="button" onClick={() => failed.forEach((q) => q.refetch())}>Try again</button>
      </div>
    )
  }
  if (skeleton) return <div role="status" aria-label="Loading">{skeleton}</div>
  return (
    <div className="loading" role="status" aria-label="Loading">
      {[140, 90, 90, 90].map((height, i) => <div key={i} className="skeleton" style={{ height }} />)}
    </div>
  )
}

export type TeamMap = ReadonlyMap<number, Team>

/** Every team by id, opponents from outside the league included. Empty until the teams load. */
export function useTeamMap(): TeamMap {
  const { data } = useAllTeams()
  return useMemo(() => new Map(data?.map((t) => [t.team_id, t])), [data])
}

interface SegmentsProps<T extends string> {
  label: string
  options: readonly { value: T; label: string }[]
  value: T
  onChange: (value: T) => void
}

/** A row of buttons where one is chosen. It scrolls sideways if it does not fit. */
export function Segments<T extends string>({ label, options, value, onChange }: SegmentsProps<T>) {
  return (
    <div className="segments" role="group" aria-label={label}>
      {options.map((option) => (
        <button key={option.value} aria-pressed={option.value === value} onClick={() => onChange(option.value)}>{option.label}</button>
      ))}
    </div>
  )
}

export function TeamSelect({ teams, value, onChange }: { teams: Team[]; value: string; onChange: (id: string) => void }) {
  return (
    <label className="field">
      <span className="visually-hidden">Team</span>
      <select value={value} onChange={(event) => onChange(event.target.value)}>
        <option value="">All teams</option>
        {teams.map((team) => <option key={team.team_id} value={team.team_id}>{team.full_name}</option>)}
      </select>
    </label>
  )
}

/** A menu choice for each college conference, by name. */
export function ConferenceOptions({ teams }: { teams: Team[] }) {
  const conferences = [...new Map(teams.map((t) => [t.conference, t.conference_name]))].sort(([, a], [, b]) => a.localeCompare(b))
  return conferences.map(([short, name]) => <option key={short} value={short}>{name}</option>)
}
