import { describe, expect, it } from 'vitest'
import { ago, countdown, dayLabel, easternToday, isStale, shortDay, tipoffTimes } from './dates'
import { favouritesFirst, featuredGame, lastAndNext, lastTen, latestResults, nextSlate } from './games'

const game = (game_id: number, game_date: string, state: string, final: boolean, home_id: number, away_id: number) =>
  ({ game_id, game_date, state, final, home_id, away_id })

// The same games as SLATE in tests/test_logic.py.
const SLATE = [
  game(1, '2026-12-22', 'post', true, 10, 20), game(2, '2026-12-23', 'post', true, 30, 40),
  game(3, '2026-12-23', 'post', true, 50, 10), game(4, '2026-12-23', 'pre', false, 10, 30),
  game(5, '2026-12-25', 'post', false, 10, 40), game(6, '2026-12-26', 'pre', false, 20, 10),
  game(7, '2026-12-27', 'pre', false, 10, 50),
]
const ids = (games: { game_id: number }[]) => games.map((g) => g.game_id)

describe('games', () => {
  it('puts favourites first and keeps the rest in order', () => {
    expect(ids(favouritesFirst(SLATE.slice(0, 4), new Set([50, 40])))).toEqual([2, 3, 1, 4])
    expect(ids(favouritesFirst(SLATE, new Set()))).toEqual(ids(SLATE))
  })

  it('skips stale and postponed games when finding the last and next', () => {
    const { last, next } = lastAndNext(SLATE, 10, '2026-12-24')
    expect([last?.game_id, next?.game_id]).toEqual([3, 6])
    expect(lastAndNext(SLATE, 99, '2026-12-24')).toEqual({ last: undefined, next: undefined })
  })

  it("shows today's games, or the next day with any", () => {
    expect(ids(nextSlate(SLATE, '2026-12-26').games)).toEqual([6])
    expect(nextSlate(SLATE, '2026-12-24')).toMatchObject({ day: '2026-12-26' })
    expect(nextSlate(SLATE, '2027-01-01').games).toEqual([])
  })

  it('finds the most recent day with a finished game', () => {
    expect(latestResults(SLATE)?.day).toBe('2026-12-23')
    expect(ids(latestResults(SLATE)!.games)).toEqual([2, 3])
    expect(latestResults([])).toBeNull()
  })

  it("leads with a favourite's live game, or else its next one", () => {
    const at = (id: number, time: string, state: string) => ({ ...game(id, time.slice(0, 10), state, false, 10, 20), tipoff_et: time })
    const games = [at(1, '2026-12-27T19:00', 'pre'), at(2, '2026-12-28T19:00', 'pre'), at(3, '2026-12-28T20:00', 'pre')]
    const now = new Date('2026-12-28T20:00:00Z')
    expect(featuredGame(games, new Set([20]), now)?.game_id).toBe(2) // 1 should have finished long ago
    expect(featuredGame([...games, at(4, '2026-12-28T20:30', 'in')], new Set([20]), now)?.game_id).toBe(4)
    expect(featuredGame(games, new Set([99]), now)).toBeUndefined()
  })

  it('lists the last ten results, oldest first, without the Cup final', () => {
    const played = (home: number, away: number, note: string | null = null) =>
      ({ ...game(1, '2026-12-01', 'post', true, 10, 20), home_score: home, away_score: away, note })
    const games = [played(90, 80), played(80, 90), played(90, 80), played(99, 80, 'NBA Cup Championship')]
    expect(lastTen(games, 10)).toEqual([true, false, true])
    expect(lastTen(games, 20)).toEqual([false, true, false])
    expect(lastTen(Array(12).fill(played(90, 80)), 10)).toHaveLength(10)
  })
})

describe('dates', () => {
  it('uses the Eastern date, not the local or UTC one', () => {
    expect(easternToday(new Date('2026-12-28T04:59:00Z'))).toBe('2026-12-27')
    expect(easternToday(new Date('2026-12-28T05:00:00Z'))).toBe('2026-12-28')
  })

  const london = (value: string, now = value) => tipoffTimes(value, { now: new Date(`${now}:00Z`), timeZone: 'Europe/London' })

  it('formats days and tip-off times', () => {
    expect([dayLabel('2026-12-28'), shortDay('2026-12-28')]).toEqual(['Monday, December 28', 'Dec 28'])
    expect(london('2026-12-29T20:00')).toEqual({ local: 'Wed 1:00 AM', et: 'Tue 8:00 PM ET' })
    expect(london('2026-12-28T12:00').local).toBe('Mon 5:00 PM')
  })

  it('adds the date when the weekday could mean another week', () => {
    expect(london('2027-01-05T20:00', '2026-12-28T12:00')).toEqual({ local: 'Wed, Jan 6, 1:00 AM', et: 'Tue, Jan 5, 8:00 PM ET' })
  })

  it('converts times when only one of the two places has changed its clocks', () => {
    expect(['2027-03-13T19:30', '2027-03-14T19:30', '2027-03-28T19:30', '2026-10-25T19:30'].map((t) => london(t).local)).toEqual([
      'Sun 12:30 AM', 'Sun 11:30 PM', 'Mon 12:30 AM', 'Sun 11:30 PM'])
  })

  it('counts down', () => {
    const to = new Date('2026-12-28T12:00:00Z')
    expect(['2026-12-27T08:00:00Z', '2026-12-28T06:58:00Z', '2026-12-28T11:47:26Z', '2026-12-28T12:00:00Z']
      .map((t) => countdown(to, new Date(t)))).toEqual(['1d 4h', '5h 02m', '12:34', null])
  })

  it('calls data stale only after a missed update', () => {
    const now = new Date('2026-12-28T12:00:00Z')
    expect(['2026-12-28T06:00:00Z', '2026-12-28T03:00:00Z'].map((t) => isStale(t, now))).toEqual([false, true])
  })

  it('describes ages', () => {
    const now = new Date('2026-12-28T12:00:00Z')
    expect(['2026-12-28T11:59:30Z', '2026-12-28T11:35:00Z', '2026-12-28T11:00:00Z', '2026-12-26T11:00:00Z']
      .map((t) => ago(t, now))).toEqual(['just now', '25 min ago', '1 hour ago', '2 days ago'])
  })
})
