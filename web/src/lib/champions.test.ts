import { describe, expect, it } from 'vitest'
import { byDecade, franchises, lastTitle, matchesTeam, ordinal, sortFranchises } from './champions'
import type { HistorySeason } from './query'

const side = (name: string, team_id: number | null, badge: string | null = null) => ({ name, team_id, badge, seed: '1', coach: '' })
const season = (year: number, champion: ReturnType<typeof side>, runner_up: ReturnType<typeof side>, losses = 1) =>
  ({ season: year, champion, runner_up, wins: 4, losses }) as HistorySeason

const bulls = side('Chicago Bulls', 4)
const thunder = side('Oklahoma City Thunder', 25)
const sonics = side('Seattle SuperSonics', 25, 'SEA')
const wizards = side('Washington Bullets', 27, 'WSB')
const folded = side('Baltimore Bullets', null, 'BAL')
const list = franchises([
  season(2025, thunder, side('Indiana Pacers', 11), 3), season(1996, bulls, sonics, 2), season(1997, bulls, side('Utah Jazz', 26)),
  season(1979, sonics, wizards), season(1971, side('Milwaukee Bucks', 15), side('Baltimore Bullets', 27, 'BAL')), season(1948, folded, side('Philadelphia Warriors', 9, 'PHW')),
])
const named = (name: string) => list.find((f) => f.name === name)!

describe('franchises', () => {
  it('follows a team through a change of name, oldest Finals first', () => {
    const { titles, finals } = named('Oklahoma City Thunder')
    expect(titles).toBe(2)
    expect(finals.map((t) => [t.season, t.won, t.name, t.score])).toEqual([
      [1979, true, 'Seattle SuperSonics', '4–1'], [1996, false, 'Seattle SuperSonics', '2–4'], [2025, true, 'Oklahoma City Thunder', '4–3']])
  })
  it('keeps a folded team apart from a later one with the same name', () => {
    expect(named('Baltimore Bullets')).toMatchObject({ badge: 'BAL', finals: [{ season: 1948, badge: null }] }) // folded, not renamed
    expect(named('Washington Bullets').finals.map((t) => t.season)).toEqual([1971, 1979])
  })
  it('sorts each way, with ties going to more titles', () => {
    const first = (sort: Parameters<typeof sortFranchises>[1]) => sortFranchises(list, sort)[0]!.name
    expect(first('titles')).toBe('Oklahoma City Thunder') // level with the Bulls on titles, ahead on Finals
    expect(first('finals')).toBe('Oklahoma City Thunder')
    expect(first('rate')).toBe('Chicago Bulls')
    expect(first('recent')).toBe('Oklahoma City Thunder')
    expect(lastTitle(named('Washington Bullets'))).toBe(0)
  })
})

describe('champions by year', () => {
  it('groups by the decade a season ended in and joins titles won in a row', () => {
    const jazz = side('Utah Jazz', 26)
    const groups = byDecade([season(2000, bulls, jazz), season(1999, bulls, jazz), season(1997, bulls, jazz), season(1996, thunder, jazz), season(1995, sonics, jazz)])
    expect(groups.map((g) => [g.decade, g.rows.length])).toEqual([[2000, 1], [1990, 4]])
    expect(groups.flatMap((g) => g.rows).map((r) => [r.joinsAbove, r.joinsBelow])).toEqual([
      [false, true], [true, false], [false, false], [false, true], [true, false]]) // a missing year breaks the run, a new name does not
  })
  it('finds teams by the start of any word', () => {
    expect(matchesTeam('la', ['Los Angeles Lakers'])).toBe(true)
    expect(matchesTeam('la', ['Cleveland Cavaliers'])).toBe(false)
    expect(matchesTeam('thun', ['Seattle SuperSonics', 'Oklahoma City Thunder'])).toBe(true)
    expect(matchesTeam(' ', ['Utah Jazz'])).toBe(true)
  })
  it('counts titles in words', () => {
    expect([1, 2, 3, 4, 11, 12, 13, 21].map(ordinal)).toEqual(['1st', '2nd', '3rd', '4th', '11th', '12th', '13th', '21st'])
  })
})
