import { beforeEach, describe, expect, it, vi } from 'vitest'
import { decider, franchises } from './champions'
import { selectionSunday } from './dates'
import { gamesOf, gameToWatch, pickGames } from './games'
import { leaguePath, NBA, NCAA, pagePath, sameSection } from './league'
import { perMinutes } from './players'
import type { HistorySeason, PlayerAverages } from './query'
import { shortNote } from './text'
import { collegePages } from './wikipedia'

describe('addresses', () => {
  it('stay the same for the NBA and get a prefix for colleges', () => {
    expect(['/', '/teams/2', '/schedule?day=2027-02-13', '?game=5'].map((to) => leaguePath(NBA, to))).toEqual(['/', '/teams/2', '/schedule?day=2027-02-13', '?game=5'])
    expect(['/', '/teams/2', '?game=5'].map((to) => leaguePath(NCAA, to))).toEqual(['/ncaa', '/ncaa/teams/2', '?game=5'])
    expect([pagePath(NCAA, '/ncaa'), pagePath(NCAA, '/ncaa/teams/2'), pagePath(NBA, '/teams/2')]).toEqual(['/', '/teams/2', '/teams/2'])
  })
  it('switch to the same section without the player or team', () => {
    expect([sameSection(NCAA, '/'), sameSection(NCAA, '/players/3'), sameSection(NBA, '/teams/150'), sameSection(NBA, '/')]).toEqual(['/ncaa', '/ncaa/players', '/teams', '/'])
  })
})

describe('favourites', () => {
  const saved = new Map<string, string>()
  beforeEach(() => {
    saved.clear()
    vi.resetModules()
    vi.stubGlobal('window', { addEventListener: () => {} })
    vi.stubGlobal('localStorage', { getItem: (key: string) => saved.get(key) ?? null, setItem: (key: string, value: string) => saved.set(key, value) })
  })
  it('are kept apart, because both leagues have a team 2', async () => {
    saved.set('favourite-teams', '[2]')
    const { toggleFavourite } = await import('./favourites')
    toggleFavourite({ league: 'ncaa', team_id: 2 })
    toggleFavourite({ league: 'ncaa', team_id: 150 })
    toggleFavourite({ league: 'ncaa', team_id: 2 })
    expect(Object.fromEntries(saved)).toEqual({ 'favourite-teams': '[2]', 'favourite-teams-ncaa': '[150]' })
  })
})

describe('a busy day', () => {
  const day = [1, 2, 3, 4].map((n) => ({ id: n, home_id: n * 10, away_id: n * 10 + 1, state: 'pre' as const, final: false, game_date: '2027-02-13', home_chance: n === 4 ? 99 : 60 }))
  const teams = new Map([[20, { rank: 9, wins: 9, losses: 3 }], [41, { rank: 1, wins: 12, losses: 0 }]])
  it('shows favourites, then the best ranked, in tip-off order', () => {
    expect(pickGames(day, new Set([31]), teams, 2).map((g) => g.id)).toEqual([3, 4])
    expect(pickGames(day, new Set(), teams, 3).map((g) => g.id)).toEqual([1, 2, 4])
    expect(pickGames(day, new Set(), teams, 10)).toBe(day)
  })
  it('leads with a close game over a mismatch, when asked to', () => {
    expect(gameToWatch(day, teams)?.id).toBe(4)
    expect(gameToWatch(day, teams, true)?.id).toBe(2)
  })
  it('finds a team’s games on either side', () => {
    expect([gamesOf(day, 41), gamesOf(day, 20), gamesOf(day, 5)].map((list) => list.map((g) => g.id))).toEqual([[4], [2], []])
  })
})

describe('college details', () => {
  it('rates players over a whole 40-minute game', () => {
    const player = { gp: 5, stats: { PPG: 20, MPG: 32 } } as unknown as PlayerAverages
    expect([perMinutes(player, 'PPG', 40), perMinutes(player, 'PPG', 36)]).toEqual([25, 22.5])
  })
  it('finds Selection Sunday, the Sunday before the first game', () => {
    expect(['2027-03-16', '2026-03-17', '2027-03-21'].map(selectionSunday)).toEqual(['2027-03-14', '2026-03-15', '2027-03-14'])
  })
  it('shortens tournament notes', () => {
    expect(shortNote("NCAA Men's Basketball Championship - East Region - 1st Round")).toBe('East Region · 1st Round')
  })
  it('names the season pages as Wikipedia does', () => {
    expect(collegePages(1948).season).toBe('1947–48_NCAA_men%27s_basketball_season')
    expect(collegePages(2000).season).toBe('1999–2000_NCAA_Division_I_men%27s_basketball_season')
  })
  it('shows a vacated title without counting it, and a single game by its score', () => {
    const side = (name: string, team_id: number) => ({ name, team_id, badge: null, seed: '', coach: '' })
    const season = { season: 2013, champion: side('Louisville', 97), runner_up: side('Michigan', 130), wins: 1, losses: 0, vacated: true, games: [{ champion_score: 82, runner_up_score: 76 }] } as unknown as HistorySeason
    expect(decider(season)).toEqual([82, 76])
    expect(franchises([season]).map((f) => [f.name, f.titles, f.finals[0]!.score])).toEqual([['Louisville', 0, '82–76'], ['Michigan', 0, '76–82']])
  })
})
