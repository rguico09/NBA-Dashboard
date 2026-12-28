import { tipoffMoment } from './dates'
import type { Game } from './query'

type Sides = Pick<Game, 'home_id' | 'away_id'>
type Dated = Sides & Pick<Game, 'state' | 'final' | 'game_date'>

const involves = (game: Sides, teamId: number) => game.home_id === teamId || game.away_id === teamId

/** A team's latest finished game and its current or next one. `games` must be in tip-off order. */
export function lastAndNext<T extends Dated>(games: T[], teamId: number, today: string): { last?: T; next?: T } {
  const mine = games.filter((g) => involves(g, teamId))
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

/** The favourites' game to lead with: one being played now, or else the soonest. `games` must be in tip-off order. */
export function featuredGame<T extends Dated & Pick<Game, 'tipoff_et'>>(games: T[], teamIds: ReadonlySet<number>, now = new Date()): T | undefined {
  const mine = games.filter((g) => teamIds.has(g.home_id) || teamIds.has(g.away_id))
  // Until new data arrives a game that has started still looks upcoming, so allow it time to finish.
  const earliest = now.getTime() - 3 * 60 * 60 * 1000
  return mine.find((g) => g.state === 'in') ?? mine.find((g) => g.state === 'pre' && tipoffMoment(g.tipoff_et).getTime() > earliest)
}

/** Whether a team won each of its last ten games, oldest first. */
export function lastTen<T extends Dated & Pick<Game, 'home_score' | 'away_score' | 'note'>>(games: T[], teamId: number): boolean[] {
  // The Cup final does not count in the standings.
  return games.filter((g) => g.final && involves(g, teamId) && g.note !== 'NBA Cup Championship').slice(-10)
    .map((g) => ((g.home_score ?? 0) > (g.away_score ?? 0)) === (g.home_id === teamId))
}
