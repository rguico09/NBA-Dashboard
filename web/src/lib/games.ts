import { tipoffMoment } from './dates'
import type { Game, Team } from './query'

const byTeam = new WeakMap<object, Map<number, unknown[]>>()

/** A team's games. The first call sorts them all by team, so asking for hundreds of teams stays quick. */
export function gamesOf<T extends Sides>(games: T[], teamId: number): T[] {
  let index = byTeam.get(games) as Map<number, T[]> | undefined
  if (!index) {
    index = new Map()
    for (const game of games) {
      for (const id of [game.home_id, game.away_id]) index.set(id, [...(index.get(id) ?? []), game])
    }
    byTeam.set(games, index)
  }
  return index.get(teamId) ?? []
}

type Sides = Pick<Game, 'home_id' | 'away_id'>
type Dated = Sides & Pick<Game, 'state' | 'final' | 'game_date'>

/** "vs BOS" or "at BOS". Colleges often meet on a neutral court, where neither is "at" the other. */
export const versus = (opponent: Pick<Team, 'league' | 'abbreviation'> | undefined, home: boolean, neutral: boolean) =>
  `${home || (neutral && opponent?.league === 'ncaa') ? 'vs' : 'at'} ${opponent?.abbreviation ?? ''}`

/** The same for one side of a scheduled game. */
export function opponentOf(game: Pick<Game, 'home_id' | 'away_id' | 'neutral'>, teamId: number, teams: ReadonlyMap<number, Team>) {
  const home = game.home_id === teamId
  return versus(teams.get(home ? game.away_id : game.home_id), home, game.neutral)
}

/** A team's latest finished game and its current or next one. `games` must be in tip-off order. */
export function lastAndNext<T extends Dated>(games: T[], teamId: number, today: string): { last?: T; next?: T } {
  const mine = gamesOf(games, teamId)
  return {
    last: mine.findLast((g) => g.final),
    next: mine.find((g) => (g.state === 'pre' || g.state === 'in') && g.game_date >= today),
  }
}

/** The same games with any involving a favourite moved to the front, otherwise in their original order. */
export function favouritesFirst<T extends Sides>(games: T[], teamIds: ReadonlySet<number>): T[] {
  const mine = (g: T) => teamIds.has(g.home_id) || teamIds.has(g.away_id)
  return [...games.filter(mine), ...games.filter((g) => !mine(g))]
}

/** The games to show when there is not room for all: favourites, then ranked teams, then the rest. They stay in their original order. */
export function pickGames<T extends Sides>(games: T[], favourites: ReadonlySet<number>, teams: ReadonlyMap<number, Pick<Team, 'rank'>>, limit: number): T[] {
  if (games.length <= limit) return games
  const best = (g: T) => Math.min(teams.get(g.home_id)?.rank ?? 99, teams.get(g.away_id)?.rank ?? 99)
  const picked = new Set(favouritesFirst([...games].sort((a, b) => best(a) - best(b)), favourites).slice(0, limit))
  return games.filter((g) => picked.has(g))
}

/** Today's games, or the next day that has any. */
export function nextSlate<T extends Dated>(games: T[], today: string): { day: string; games: T[] } {
  const on = (day: string) => games.filter((g) => g.game_date === day)
  if (on(today).length) return { day: today, games: on(today) }
  const next = games.find((g) => g.state === 'pre' && g.game_date > today)
  // Leave out anything on that day that has already been called off.
  return next ? { day: next.game_date, games: on(next.game_date).filter((g) => g.state === 'pre') } : { day: today, games: [] }
}

/** Every result from the most recent day with a finished game. */
export function latestResults<T extends Dated>(games: T[]): { day: string; games: T[] } | null {
  const finals = games.filter((g) => g.final)
  const day = finals.reduce((latest, g) => (g.game_date > latest ? g.game_date : latest), '')
  return day ? { day, games: finals.filter((g) => g.game_date === day) } : null
}

/** Whether a game is being played, or should have started by now. */
export const isAnyLive = (games: Pick<Game, 'state' | 'tipoff_et'>[], now = new Date()) => games.some((g) => g.state === 'in'
  || (g.state === 'pre' && Math.abs(now.getTime() - tipoffMoment(g.tipoff_et).getTime() - 3 * HOUR) < 3 * HOUR))

const HOUR = 60 * 60 * 1000
const DAY = 24 * HOUR

/** The favourites' game to lead with: one being played now, or else the soonest. `games` must be in tip-off order. */
export function featuredGame<T extends Dated & Pick<Game, 'tipoff_et'> & { time_tbd?: boolean }>(games: T[], teamIds: ReadonlySet<number>, now = new Date()): T | undefined {
  const mine = games.filter((g) => teamIds.has(g.home_id) || teamIds.has(g.away_id))
  // Until new data arrives a game that has started still looks upcoming, so allow it time to finish.
  const earliest = now.getTime() - 3 * 60 * 60 * 1000
  return mine.find((g) => g.state === 'in') ?? mine.find((g) => g.state === 'pre' && tipoffMoment(g.tipoff_et).getTime() + (g.time_tbd ? DAY : 0) > earliest)
}

/** The game between the two best teams, by AP rank or else share of games won, that is still to finish. The earlier one wins a tie.
 *  With `close`, one-sided games count for less: the best colleges mostly play much weaker ones. */
export function gameToWatch<T extends Dated & { home_chance?: number | null }>(games: T[], teams: ReadonlyMap<number, Pick<Team, 'wins' | 'losses'> & { rank?: number | null }>, close = false): T | undefined {
  const share = (id: number) => {
    const team = teams.get(id)
    if (team?.rank) return 2 + (26 - team.rank) / 25
    return team ? team.wins / Math.max(1, team.wins + team.losses) : 0
  }
  const lopsided = (g: T) => (close ? 1.5 * Math.abs((g.home_chance ?? 100) / 50 - 1) : 0)
  const quality = (g: T) => share(g.home_id) + share(g.away_id) - lopsided(g)
  return games.filter((g) => g.state === 'pre' || g.state === 'in').reduce<T | undefined>((best, g) => (best && quality(best) >= quality(g) ? best : g), undefined)
}

/** Whether a team won each of its last ten games, oldest first. */
export function lastTen<T extends Dated & Pick<Game, 'home_score' | 'away_score' | 'note'>>(games: T[], teamId: number): boolean[] {
  // The Cup final does not count in the standings.
  return gamesOf(games, teamId).filter((g) => g.final && g.note !== 'NBA Cup Championship').slice(-10)
    .map((g) => ((g.home_score ?? 0) > (g.away_score ?? 0)) === (g.home_id === teamId))
}

/** "7-3" -> [7, 3] */
const split = (record: string) => record.split('-').map(Number) as [number, number]

/** The share of games won in a record such as "7-3", or null before any are played. */
export function winShare(record: string): number | null {
  const [won, lost] = split(record)
  return won + lost ? won / (won + lost) : null
}

/** A streak as a number to sort by: "W4" is 4 and "L2" is -2. */
export const streakLength = (streak: string | null) => (streak ? Number(streak.slice(1)) * (streak.startsWith('W') ? 1 : -1) : null)

/** Teams whose home and road records leave out a game that their overall record counts, and the neutral-site games behind it. */
export function neutralSite<T extends Dated & Pick<Game, 'note'>>(
  teams: Pick<Team, 'team_id' | 'wins' | 'losses' | 'home' | 'road'>[], games: T[],
): { teamIds: Set<number>; games: T[] } {
  const counted = (t: (typeof teams)[number]) => [...split(t.home), ...split(t.road)].reduce((sum, n) => sum + n, 0)
  const teamIds = new Set(teams.filter((t) => counted(t) < t.wins + t.losses).map((t) => t.team_id))
  // The league names games abroad after their city, as in "NBA Paris Game".
  return { teamIds, games: games.filter((g) => g.final && /^NBA .+ Game$/.test(g.note ?? '') && (teamIds.has(g.home_id) || teamIds.has(g.away_id))) }
}
