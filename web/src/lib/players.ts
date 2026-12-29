import type { PlayerAverages, Team } from './query'
import { plain } from './text'

/** One of a player's numbers, with games played treated like the other stats. */
export const statOf = (player: PlayerAverages, stat: string) => (stat === 'GP' ? player.gp : player.stats[stat] ?? null)

/** Players whose name or team contains every word typed, in any order. Accents and capitals do not matter. */
export function findPlayers(players: PlayerAverages[], teams: ReadonlyMap<number, Team>, text: string): PlayerAverages[] {
  const words = plain(text).split(' ').filter(Boolean)
  return players.filter((p) => {
    const team = teams.get(p.team_id)
    const target = plain(`${p.player_name} ${team?.full_name ?? ''} ${team?.abbreviation ?? ''}`)
    return words.every((word) => target.includes(word))
  })
}

/** Percentages do not depend on playing time, so they are the same per game and per minute. */
const isShare = (stat: string) => stat.endsWith('%')

/** A stat as it would be over so many minutes: 36 is close to an NBA starter's night, and 40 is a whole college game. */
export function perMinutes(player: PlayerAverages, stat: string, over: number): number | null {
  const value = statOf(player, stat), minutes = player.stats.MPG
  if (value === null || isShare(stat)) return value
  return minutes ? (value / minutes) * over : null
}

// At a full game's pace, a few good bench minutes can look better than any starter, so the scale leaves short stints out.
export const SCALE_MINUTES = 20

/** The league's highest value for a per-game stat, among players with enough games. */
export function leagueBest(players: PlayerAverages[], stat: string, minGames: number, over: number | null): number {
  const counted = players.filter((p) => p.gp >= minGames && (!over || (p.stats.MPG ?? 0) >= SCALE_MINUTES))
  return Math.max(0, ...counted.map((p) => (over ? perMinutes(p, stat, over) : statOf(p, stat)) ?? 0))
}

const POSITIONS: Record<string, string> = {
  G: 'Guard', F: 'Forward', C: 'Center', PG: 'Point guard', SG: 'Shooting guard', SF: 'Small forward', PF: 'Power forward',
}
export const positionName = (short: string) => POSITIONS[short] ?? short
