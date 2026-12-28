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
