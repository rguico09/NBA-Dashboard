import type { HistorySeason } from './query'
import { plain } from './text'

/** One trip to the Finals from one side. */
export interface FinalsTrip {
  season: number
  won: boolean
  /** A title that was taken away later. It is shown but not counted. */
  vacated: boolean
  /** The team's name that year, and its code if the team has a different name now. */
  name: string
  badge: string | null
  opponent: string
  /** Games won and lost, this team's first: "4–1", or "1–4" when it lost. For a single game, its score. */
  score: string
}

export interface Franchise {
  /** Missing for teams that folded. */
  team_id: number | null
  /** Its latest name in the Finals. */
  name: string
  /** The code of a team that folded, which has no logo. */
  badge: string | null
  titles: number
  /** Oldest first. */
  finals: FinalsTrip[]
}

/** The result with the champion's number first: games won in a series, or points when one game decides it. */
export function decider(s: HistorySeason): [number, number] {
  const [game] = s.wins + s.losses === 1 ? s.games : []
  return game ? [game.champion_score, game.runner_up_score] : [s.wins, s.losses]
}

/** Every franchise that has reached the Finals. One that moved or changed names is counted once, by its id. */
export function franchises(seasons: HistorySeason[]): Franchise[] {
  const found = new Map<number | string, Franchise>()
  for (const s of [...seasons].sort((a, b) => a.season - b.season)) {
    for (const won of [true, false]) {
      const [team, opponent] = won ? [s.champion, s.runner_up] : [s.runner_up, s.champion]
      const key = team.team_id ?? team.name
      const franchise = found.get(key) ?? { team_id: team.team_id, name: team.name, badge: team.team_id ? null : team.badge, titles: 0, finals: [] }
      found.set(key, franchise)
      franchise.name = team.name
      const vacated = won && !!s.vacated
      const [mine, theirs] = decider(s)
      franchise.titles += Number(won && !vacated)
      franchise.finals.push({
        season: s.season, won, vacated, name: team.name, badge: team.team_id ? team.badge : null, opponent: opponent.name,
        score: won ? `${mine}–${theirs}` : `${theirs}–${mine}`,
      })
    }
  }
  return [...found.values()]
}

export const winRate = (f: Franchise) => f.titles / f.finals.length
export const lastTitle = (f: Franchise) => f.finals.findLast((trip) => trip.won && !trip.vacated)?.season ?? 0

export const SORTS = [
  { value: 'titles', label: 'Titles' }, { value: 'finals', label: 'Finals appearances' },
  { value: 'rate', label: 'Finals win rate' }, { value: 'recent', label: 'Most recent title' },
] as const
export type Sort = (typeof SORTS)[number]['value']

const BY: Record<Sort, (f: Franchise) => number> = { titles: (f) => f.titles, finals: (f) => f.finals.length, rate: winRate, recent: lastTitle }

/** Best first. Equal teams are ordered by titles, then Finals, then name. */
export function sortFranchises(list: Franchise[], sort: Sort): Franchise[] {
  const by = BY[sort]
  return [...list].sort((a, b) => by(b) - by(a) || b.titles - a.titles || b.finals.length - a.finals.length || a.name.localeCompare(b.name))
}

/** 1 -> "1st", 12 -> "12th", 22 -> "22nd". */
export function ordinal(n: number) {
  const ending = n % 100 >= 11 && n % 100 <= 13 ? 'th' : ({ 1: 'st', 2: 'nd', 3: 'rd' }[n % 10] ?? 'th')
  return `${n}${ending}`
}

/** Whether some word of any of the names starts with what was typed. */
export function matchesTeam(typed: string, names: (string | undefined)[]) {
  const query = plain(typed).trim()
  return !query || names.some((name) => name && ` ${plain(name)}`.includes(` ${query}`))
}

const sameTeam = (a: HistorySeason, b?: HistorySeason) => !!b && (a.champion.team_id ?? a.champion.name) === (b.champion.team_id ?? b.champion.name)

export interface ChampionRow {
  season: HistorySeason
  /** Won by the same team as the year after, or before, when that row is right above or below. */
  joinsAbove: boolean
  joinsBelow: boolean
}

/** Seasons, newest first, grouped by the decade they ended in. */
export function byDecade(seasons: HistorySeason[]): { decade: number; rows: ChampionRow[] }[] {
  const decade = (s?: HistorySeason) => s && Math.floor(s.season / 10) * 10
  const groups: { decade: number; rows: ChampionRow[] }[] = []
  seasons.forEach((season, i) => {
    const [above, below] = [seasons[i - 1], seasons[i + 1]]
    if (decade(above) !== decade(season)) groups.push({ decade: decade(season)!, rows: [] })
    groups.at(-1)!.rows.push({
      season,
      joinsAbove: above?.season === season.season + 1 && sameTeam(season, above),
      joinsBelow: below?.season === season.season - 1 && sameTeam(season, below),
    })
  })
  return groups
}
