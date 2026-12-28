import type { ConferenceBracket, TeamOdds } from './query'

type Round = 'first_round' | 'semifinals' | 'conference_finals' | 'finals'

/** A place in the bracket: its seed line, who fills it, and in projected mode their chance of winning from there. */
export interface Place { seed: number; odds: TeamOdds }

/** The likelier of two teams to win a round. */
const likelier = ([a, b]: Place[], round: Round) => (b!.odds[round] > a!.odds[round] ? b! : a!)

/** Seeds that meet in the first round, in bracket order. Neighbours meet in the next round. */
const PODS = [[1, 8], [4, 5], [3, 6], [2, 7]]

/** Which first-round matchup a seed leads to. Play-in seeds 9 and 10 can only become the 8 seed. */
export const podOf = (seed: number) => PODS.findIndex((pod) => pod.includes(Math.min(seed, 8)))

/** The likeliest play-in results, then the likelier winner of each series. Every round follows from the one before. */
export function project({ odds }: Pick<ConferenceBracket, 'odds'>) {
  const bySeed = new Map(odds.map((team) => [team.seed, team]))
  const playIn = (a: number, b: number) => {
    const [first, second] = [bySeed.get(a)!, bySeed.get(b)!]
    return second.play_in! > first.play_in! ? [second, first] : [first, second]
  }
  const [seventh, loser] = playIn(7, 8)
  const [survivor] = playIn(9, 10)
  const eighth = loser!.eighth >= survivor!.eighth ? loser! : survivor!
  const place = (seed: number): Place => ({ seed, odds: seed === 7 ? seventh! : seed === 8 ? eighth : bySeed.get(seed)! })

  const first = PODS.map((pod) => pod.map(place))
  const winners = first.map((pair) => likelier(pair, 'first_round'))
  const semifinals = [winners.slice(0, 2), winners.slice(2)]
  const final = semifinals.map((pair) => likelier(pair, 'semifinals'))
  return { lastPlayIn: [loser!, survivor!], first, semifinals, final, champion: likelier(final, 'conference_finals') }
}

/** 0.324 -> "32%". Small and large chances are never shown as impossible or certain. */
export function percent(chance: number) {
  if (chance < 0.01) return '<1%'
  return chance > 0.99 ? '>99%' : `${Math.round(100 * chance)}%`
}
