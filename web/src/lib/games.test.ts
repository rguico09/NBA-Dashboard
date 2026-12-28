import { describe, expect, it } from 'vitest'
import { ago, dayLabel, easternToday, shortDay, tipoff } from './dates'
import { favouritesFirst, lastAndNext, latestResults, nextSlate } from './games'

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
})

describe('dates', () => {
  it('uses the Eastern date, not the local or UTC one', () => {
    expect(easternToday(new Date('2026-12-28T04:59:00Z'))).toBe('2026-12-27')
    expect(easternToday(new Date('2026-12-28T05:00:00Z'))).toBe('2026-12-28')
  })

  it('formats days and tip-off times', () => {
    expect([dayLabel('2026-12-28'), shortDay('2026-12-28')]).toEqual(['Monday, December 28', 'Dec 28'])
    expect(['2026-12-28T19:30', '2026-12-28T12:00', '2026-12-28T00:05'].map(tipoff)).toEqual([
      '7:30 PM ET (12:30 AM UK)', '12:00 PM ET (5:00 PM UK)', '12:05 AM ET (5:05 AM UK)'])
  })

  it('converts to UK time when only one of the two has changed its clocks', () => {
    expect(['2027-03-13T19:30', '2027-03-14T19:30', '2027-03-28T19:30', '2026-10-25T19:30'].map(tipoff)).toEqual([
      '7:30 PM ET (12:30 AM UK)', '7:30 PM ET (11:30 PM UK)', '7:30 PM ET (12:30 AM UK)', '7:30 PM ET (11:30 PM UK)'])
  })

  it('describes ages', () => {
    const now = new Date('2026-12-28T12:00:00Z')
    expect(['2026-12-28T11:59:30Z', '2026-12-28T11:35:00Z', '2026-12-28T11:00:00Z', '2026-12-26T11:00:00Z']
      .map((t) => ago(t, now))).toEqual(['just now', '25 min ago', '1 hour ago', '2 days ago'])
  })
})
