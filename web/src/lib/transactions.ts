import type { Move, Team, Transaction } from './query'

export type Kind = 'trades' | 'signings' | 'two-way' | 'waived'

const TWO_WAY = 'Two-Way Contract'

/** Whether a transaction belongs under a filter. Two-way signings count as signings too. */
export function isKind({ kind, moves }: Transaction, wanted: Kind): boolean {
  if (wanted === 'trades') return kind === 'trade'
  if (wanted === 'waived') return kind === 'waived'
  if (wanted === 'two-way') return moves.some((m) => m.called_up || m.contract === TWO_WAY)
  return kind === 'signed' || kind === 're-signed' || kind === 'claimed'
}

export const involves = ({ moves }: Transaction, teamId: number) => moves.some((m) => m.team_id === teamId || m.from_team_id === teamId)

/** What happened to a player outside a trade: "Signed a two-way contract with the Jazz". */
export function summary(kind: Transaction['kind'], move: Pick<Move, 'contract' | 'called_up'>, team: string): string {
  const contract = move.contract?.toLowerCase()
  if (kind === 'waived') return `Waived by the ${team}`
  if (kind === 'claimed') return `Claimed off waivers by the ${team}`
  if (move.called_up) return `Moved up from a two-way to a standard contract with the ${team}`
  if (kind === 'converted') return `Moved to ${contract === 'two-way contract' ? 'a two-way' : 'a standard'} contract by the ${team}`
  if (contract?.endsWith('extension')) return `Signed a ${contract} with the ${team}`
  const verb = kind === 're-signed' ? 'Re-signed' : 'Signed'
  return `${verb} with the ${team}${contract && contract !== 'contract' ? ` on a ${contract}` : ''}`
}

/** What each team in a trade received, players before picks and cash. */
export function sides({ moves }: Transaction): { teamId: number; received: Move[] }[] {
  const teams = [...new Set(moves.flatMap((m) => [m.team_id, m.from_team_id ?? m.team_id]))]
  return teams.map((teamId) => ({
    teamId, received: moves.filter((m) => m.team_id === teamId).sort((a, b) => Number(!a.position) - Number(!b.position)),
  }))
}

/** Transactions by day, in the order given. A day's trades come first, then each team's moves together. */
export function byDay(list: Transaction[], teams: ReadonlyMap<number, Team>) {
  const days = new Map<string, { day: string; trades: Transaction[]; others: Transaction[] }>()
  for (const item of list) {
    const found = days.get(item.date) ?? { day: item.date, trades: [], others: [] }
    days.set(item.date, found)
    ;(item.kind === 'trade' ? found.trades : found.others).push(item)
  }
  const name = (t: Transaction) => teams.get(t.moves[0]!.team_id)?.full_name ?? ''
  for (const { others } of days.values()) others.sort((a, b) => name(a).localeCompare(name(b)))
  return [...days.values()]
}
