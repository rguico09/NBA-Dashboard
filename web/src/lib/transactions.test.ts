import { describe, expect, it } from 'vitest'
import type { Move, Team, Transaction } from './query'
import { byDay, involves, isKind, sides, summary } from './transactions'

const move = (team_id: number, changes: Partial<Move> = {}): Move =>
  ({ team_id, from_team_id: null, player_id: null, name: 'Someone', position: 'guard', contract: null, called_up: false, ...changes })
const item = (kind: Transaction['kind'], moves: Move[], date = '2026-12-01'): Transaction => ({ transaction_id: `${kind}${date}${moves[0]!.team_id}`, date, kind, moves })

const trade = item('trade', [move(1, { from_team_id: 2, name: 'draft consideration', position: null }), move(1, { from_team_id: 2 }), move(3, { from_team_id: 1 })])

describe('transactions', () => {
  it('describes each kind of move', () => {
    const say = (kind: Transaction['kind'], contract: string | null = null, called_up = false) => summary(kind, { contract, called_up }, 'Jazz')
    expect(say('waived')).toBe('Waived by the Jazz')
    expect(say('claimed')).toBe('Claimed off waivers by the Jazz')
    expect(say('signed', 'Contract')).toBe('Signed with the Jazz')
    expect(say('signed', 'Two-Way Contract')).toBe('Signed with the Jazz on a two-way contract')
    expect(say('re-signed', 'Veteran Extension')).toBe('Signed a veteran extension with the Jazz')
    expect(say('converted', 'Two-Way Contract')).toBe('Moved to a two-way contract by the Jazz')
    expect(say('converted', 'NBA Contract')).toBe('Moved to a standard contract by the Jazz')
    expect(say('re-signed', 'Rest-of-Season Contract', true)).toBe('Moved up from a two-way to a standard contract with the Jazz')
  })

  it('lists every team in a trade, with players before picks', () => {
    expect(sides(trade).map((s) => [s.teamId, s.received.map((m) => m.name)])).toEqual([[1, ['Someone', 'draft consideration']], [2, []], [3, ['Someone']]])
    expect([1, 2, 3, 4].map((id) => involves(trade, id))).toEqual([true, true, true, false])
  })

  it('puts two-way signings and call-ups together', () => {
    const twoWay = item('signed', [move(1, { contract: 'Two-Way Contract' })])
    const calledUp = item('re-signed', [move(1, { contract: 'Rest-of-Season Contract', called_up: true })])
    const cut = item('waived', [move(1)])
    expect([twoWay, calledUp, cut, trade].map((t) => isKind(t, 'two-way'))).toEqual([true, true, false, false])
    expect([twoWay, calledUp, cut, trade].map((t) => isKind(t, 'signings'))).toEqual([true, true, false, false])
  })

  it('groups by day with trades apart and teams in order', () => {
    const teams = new Map([[1, { full_name: 'Utah Jazz' }], [2, { full_name: 'Atlanta Hawks' }]] as [number, Team][])
    const days = byDay([item('waived', [move(1)]), trade, item('waived', [move(2)]), item('waived', [move(1)], '2026-11-30')], teams)
    expect(days.map((d) => [d.day, d.trades.length, d.others.map((t) => t.moves[0]!.team_id)])).toEqual([['2026-12-01', 1, [2, 1]], ['2026-11-30', 0, [1]]])
  })
})
