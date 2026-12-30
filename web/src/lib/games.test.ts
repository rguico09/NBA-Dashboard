import { describe, expect, it } from 'vitest'
import { percent, podOf, project } from './bracket'
import { barColors } from './colors'
import { ago, allDays, countdown, dayLabel, easternToday, isNight, shortDay, timesNote, tipoffTimes } from './dates'
import { favouritesFirst, featuredGame, gameToWatch, isAnyLive, lastAndNext, lastTen, latestResults, neutralSite, nextSlate, streakLength, winShare } from './games'
import { injuryName, isSoon, outFor, statusName, timing } from './injuries'
import { findPlayers, leagueBest, perMinutes } from './players'
import type { PlayerAverages, Team } from './query'
import { gamesBehind, signed } from './text'
import { rowsShown } from './records'
import { seasonPages } from './wikipedia'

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

  it('picks the unfinished game between the two best teams', () => {
    const teams = new Map([[10, { wins: 20, losses: 10 }], [20, { wins: 5, losses: 25 }], [30, { wins: 25, losses: 5 }], [40, { wins: 28, losses: 2 }], [50, { wins: 25, losses: 5 }]])
    expect(gameToWatch(SLATE, teams)?.game_id).toBe(4) // 2 is better but over, and 7 is as good but later
    expect(gameToWatch([], teams)).toBeUndefined()
  })

  it('counts the ties a short ranking leaves out, and can add them', () => {
    const rows = [1, 2, 3, 4, 5, 5, 5, 8].map((rank) => ({ rank }))
    expect(rowsShown(rows, 5)).toEqual({ shown: rows.slice(0, 5), tied: 2 })
    expect(rowsShown(rows, 5, true)).toEqual({ shown: rows.slice(0, 7), tied: 0 })
    expect(rowsShown(rows, 10)).toEqual({ shown: rows, tied: 0 })
    // Nobody who shares the record is hidden.
    expect(rowsShown([1, 1, 1, 1, 1, 1, 7].map((rank) => ({ rank })), 5).shown).toHaveLength(6)
  })

  it('names the Wikipedia pages of a season', () => {
    expect(seasonPages(2000)).toEqual({ season: '1999–2000_NBA_season', playoffs: '2000_NBA_playoffs', finals: '2000_NBA_Finals' })
    expect(seasonPages(1947).season).toBe('1946–47_BAA_season')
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
    expect([dayLabel('2026-12-28'), shortDay('2026-12-28')]).toEqual(['Monday 28 December', '28 Dec'])
    expect(london('2026-12-29T20:00')).toEqual({ local: 'Wed 1:00 AM', et: 'Tue 8:00 PM ET' })
    expect(london('2026-12-28T12:00').local).toBe('Mon 5:00 PM')
  })

  it('adds the date when the weekday could mean another week', () => {
    expect(london('2027-01-05T20:00', '2026-12-28T12:00')).toEqual({ local: 'Wed 6 Jan, 1:00 AM', et: 'Tue 5 Jan, 8:00 PM ET' })
    expect(tipoffTimes('2027-01-05T20:00', { withDate: false, now: new Date('2026-12-28T12:00:00Z'), timeZone: 'Europe/London' }).local).toBe('Wed 1:00 AM')
  })

  it('converts times when only one of the two places has changed its clocks', () => {
    expect(['2027-03-13T19:30', '2027-03-14T19:30', '2027-03-28T19:30', '2026-10-25T19:30'].map((t) => london(t).local)).toEqual([
      'Sun 12:30 AM', 'Sun 11:30 PM', 'Mon 12:30 AM', 'Sun 11:30 PM'])
  })

  it('lists every day, across a month and a clock change', () => {
    expect(allDays('2026-12-30', '2027-01-02')).toEqual(['2026-12-30', '2026-12-31', '2027-01-01', '2027-01-02'])
    expect(allDays('2027-03-13', '2027-03-15')).toHaveLength(3)
  })

  it('explains games that fall on the next day', () => {
    const day = '2026-12-28'
    const [early, late] = ['2026-12-28T12:00', '2026-12-28T21:00']
    expect([isNight(day, [early], 'Europe/London'), isNight(day, [early, late], 'Europe/London')]).toEqual([false, true])
    expect([isNight(day, [late], 'America/New_York'), isNight(day, [late], 'Asia/Tokyo')]).toEqual([false, false])
    expect(timesNote([late], 'Europe/London')).toBe('Times shown in UK time')
    expect(timesNote([late], 'America/New_York')).toBe('Times shown in Eastern time')
    expect(timesNote([late], 'Asia/Tokyo')).toBe('Times shown in Japan time, a day ahead of the US')
  })

  it('counts down', () => {
    const to = new Date('2026-12-28T12:00:00Z')
    expect(['2026-12-27T08:00:00Z', '2026-12-28T06:58:00Z', '2026-12-28T11:47:26Z', '2026-12-28T12:00:00Z']
      .map((t) => countdown(to, new Date(t)))).toEqual(['1d 4h', '5h 02m', '12:34', null])
  })

  it('describes ages', () => {
    const now = new Date('2026-12-28T12:00:00Z')
    expect(['2026-12-28T11:59:30Z', '2026-12-28T11:35:00Z', '2026-12-28T11:00:00Z', '2026-12-26T11:00:00Z']
      .map((t) => ago(t, now))).toEqual(['just now', '25 min ago', '1 hour ago', '2 days ago'])
  })
})

describe('colors', () => {
  it('only changes a color when two teams look alike', () => {
    expect(barColors('#2b6be4', '#ff4a3a')).toEqual(['#2b6be4', '#ff4a3a'])
    expect(barColors('#d9203c', '#e8364a')[1]).toContain('white')
  })
})

describe('standings', () => {
  it('shows games behind and point differential to one decimal', () => {
    expect(['-', '5', '2.5', '0'].map(gamesBehind)).toEqual(['–', '5.0', '2.5', '–'])
    expect([10.3, -4.26, -0.04, 0].map(signed)).toEqual(['+10.3', '−4.3', '0.0', '0.0'])
  })

  it('turns records and streaks into numbers to sort by', () => {
    expect(['3-1', '0-2', '0-0'].map(winShare)).toEqual([0.75, 0, null])
    expect(['W11', 'L3', null].map(streakLength)).toEqual([11, -3, null])
  })

  it('finds the games that are missing from home and road records', () => {
    const team = (team_id: number, home: string, road: string) => ({ team_id, wins: 2, losses: 1, home, road })
    const abroad = { ...game(1, '2026-11-07', 'post', true, 10, 20), note: 'NBA Mexico City Game' }
    const other = { ...game(2, '2026-11-08', 'post', true, 10, 30), note: 'NBA Cup - Group Play' }
    const found = neutralSite([team(10, '1-1', '0-0'), team(20, '1-0', '1-0'), team(30, '1-1', '1-0')], [abroad, other])
    expect([...found.teamIds]).toEqual([10, 20])
    expect(ids(found.games)).toEqual([1])
    expect(neutralSite([team(30, '1-1', '1-0')], [abroad]).games).toEqual([])
  })
})

describe('bracket', () => {
  const team = (seed: number, play_in: number | null, eighth: number, first_round: number, semifinals = 0, conference_finals = 0) =>
    ({ team_id: seed * 10, seed, play_in, eighth, first_round, semifinals, conference_finals, finals: 0 })

  it('projects the likelier play-in and series winners, each from the round before', () => {
    const odds = [
      team(1, null, 0, 0.8, 0.5, 0.2), team(2, null, 0, 0.4), team(3, null, 0, 0.7, 0.45, 0.3), team(4, null, 0, 0.45), team(5, null, 0, 0.55, 0.2), team(6, null, 0, 0.3),
      team(7, 0.4, 0.2, 0.1), team(8, 0.6, 0.1, 0.5, 0.25), team(9, 0.7, 0.5, 0.1), team(10, 0.3, 0.2, 0.05),
    ]
    const plan = project({ odds })
    const ids = (places: { odds: { team_id: number } }[]) => places.map((p) => p.odds.team_id)
    expect(plan.lastPlayIn.map((t) => t.seed)).toEqual([7, 9])
    // The 8 seed wins the 7 place and the 9 seed takes the last one.
    expect(plan.first.map(ids)).toEqual([[10, 90], [40, 50], [30, 60], [20, 80]])
    expect(plan.semifinals.map(ids)).toEqual([[10, 50], [30, 80]])
    expect(ids(plan.final)).toEqual([10, 30])
    expect(plan.champion.odds.team_id).toBe(30)
  })

  it('finds where a seed enters the bracket', () => {
    expect([1, 5, 6, 7, 8, 10].map(podOf)).toEqual([0, 1, 2, 3, 0, 0])
  })

  it('never shows a chance as impossible or certain', () => {
    expect([0, 0.004, 0.324, 0.996].map(percent)).toEqual(['<1%', '<1%', '32%', '>99%'])
  })
})

describe('finding players', () => {
  const player = (player_id: number, player_name: string, team_id: number) => ({ player_id, player_name, team_id, gp: 1, stats: {} }) as PlayerAverages
  const players = [player(1, 'Luka Doncic', 13), player(2, 'Nikola Jokić', 7), player(3, 'Austin Reaves', 13)]
  const teams = new Map([[13, { full_name: 'Los Angeles Lakers', abbreviation: 'LAL' }], [7, { full_name: 'Denver Nuggets', abbreviation: 'DEN' }]]) as Map<number, Team>
  const found = (text: string) => findPlayers(players, teams, text).map((p) => p.player_id)

  it('ignores accents on either side', () => {
    expect(found('Dončić')).toEqual([1])
    expect(found('jokic')).toEqual([2])
  })
  it('matches teams, and every word in any order', () => {
    expect(found('LAL')).toEqual([1, 3])
    expect(found('lakers luka')).toEqual([1])
    expect(found('  ')).toEqual([1, 2, 3])
  })
})

describe('comparing players', () => {
  const player = (gp: number, MPG: number, PPG: number) => ({ gp, stats: { MPG, PPG, 'FG%': 50 } }) as unknown as PlayerAverages

  it('works out 36 minutes, leaving percentages alone', () => {
    expect(perMinutes(player(20, 24, 20), 'PPG', 36)).toBe(30)
    expect(perMinutes(player(20, 24, 20), 'FG%', 36)).toBe(50)
    expect(perMinutes(player(20, 0, 0), 'PPG', 36)).toBeNull()
  })
  it('scales to players with enough games, and enough minutes when it is per 36', () => {
    const players = [player(2, 40, 50), player(20, 36, 30), player(20, 9, 10)]
    expect(leagueBest(players, 'PPG', 10, null)).toBe(30)
    expect(leagueBest(players, 'PPG', 10, 36)).toBe(30)
  })
})

describe('availability', () => {
  it('turns the feed into plain words', () => {
    expect(['Left Calf Strain', 'Left Knee', 'Back', 'Personal', 'Illness', 'Right Achilles Surgery', 'Left Pectoral Ruptured', ''].map(injuryName)).toEqual([
      'Left calf strain', 'Left knee injury', 'Back injury', 'Personal reasons', 'Illness', 'Right Achilles surgery', 'Ruptured left pectoral', 'No reason given'])
    expect(statusName('Day-To-Day')).toBe('Day-to-day')
  })
  it('tells a review date from an estimate and a season-ending injury', () => {
    const on = (return_date: string | null, upcoming = ['2026-12-29', '2026-12-31'], status = 'Out') => timing({ return_date, status }, '2026-12-28', 2027, upcoming).text
    expect(on('2026-12-29')).toBe('Reassessed tomorrow')
    expect(on('2026-12-28')).toBe('Reassessed today')
    expect(on('2026-12-31')).toBe('Reassessed in 3 days') // ruled out of the next game, so the one after
    expect(on('2026-12-31', undefined, 'Day-To-Day')).toBe('3 days')
    expect(on('2027-01-02')).toBe('5 days')
    expect(on('2027-01-05')).toBe('8 days')
    expect(on('2027-01-18')).toBe('3 weeks')
    expect(on('2027-03-02')).toBe('March')
    expect(on('2027-10-01')).toBe('Out for season')
    expect(on('2026-12-20')).toBe('Awaiting update')
    expect(on(null)).toBe('No date given')
  })
  it('counts who misses a game', () => {
    const list = [['Out', '2026-12-30'], ['Out', '2027-03-02'], ['Out', null], ['Day-To-Day', '2027-03-02']]
      .map(([status, return_date]) => ({ team_id: 1, status: status!, return_date: return_date! }))
    expect(outFor(list, 1, '2026-12-30')).toHaveLength(3)
    expect(outFor(list, 1, '2027-01-02')).toHaveLength(2)
    expect(isSoon('2027-01-04', '2026-12-28') && !isSoon('2027-01-05', '2026-12-28')).toBe(true)
  })
})

describe('isAnyLive', () => {
  const now = new Date('2026-12-30T01:00:00Z') // 8 PM Eastern on the 29th
  const at = (state: string, tipoff_et: string) => [{ state, tipoff_et }] as Parameters<typeof isAnyLive>[0]
  it('is true during a game, and for one that should have started', () => {
    expect(isAnyLive(at('in', '2026-12-29T19:00'), now)).toBe(true)
    expect(isAnyLive(at('pre', '2026-12-29T19:30'), now)).toBe(true)
  })
  it('is false before and after games, and for one that was never played', () => {
    expect(isAnyLive(at('pre', '2026-12-29T22:00'), now)).toBe(false)
    expect(isAnyLive(at('post', '2026-12-29T19:00'), now)).toBe(false)
    expect(isAnyLive(at('pre', '2026-12-27T19:00'), now)).toBe(false)
  })
})
