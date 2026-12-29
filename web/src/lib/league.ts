import { createContext, useContext } from 'react'
import { useLocation } from 'react-router'

/** What differs between the two halves of the app. Pages read it with useLeague(). */
export interface League {
  key: 'nba' | 'ncaa'
  name: string
  /** What every address in this league starts with. */
  base: '' | '/ncaa'
  bracket: string
  /** Whether anyone publishes who is out. */
  injuries: boolean
  /** Whether there is a log of trades and signings. */
  transactions: boolean
  /** How long a game is without overtime, for rates such as "per 36 minutes". A starter's usual share in the NBA. */
  minutes: 36 | 40
  /** How many of a day's games Home shows. College days can have 180. */
  gamesOnHome: number
  /** Goes before a team's name in a sentence: "the Boston Celtics", but "Duke". */
  the: 'the ' | ''
  finals: {
    /** "3 Finals", "3 title games" */
    many: string
    /** "Lost in the Finals", "Lost in the title game" */
    the: string
    /** The column with its result. */
    result: string
    /** Awards that lead a season, and their columns in the list of champions. */
    awards: { key: string; label: string }[]
    /** "First title in franchise history" */
    club: string
    folded: string
  }
}

export const NBA: League = {
  key: 'nba', name: 'NBA', base: '', bracket: 'Playoff bracket', injuries: true, transactions: true, minutes: 36, gamesOnHome: Infinity, the: 'the ',
  finals: {
    many: 'Finals', the: 'the Finals', result: 'Finals', club: 'franchise', folded: 'Folded',
    awards: [{ key: 'Finals MVP', label: 'Finals MVP' }, { key: 'MVP', label: 'MVP' }],
  },
}

export const NCAA: League = {
  key: 'ncaa', name: 'NCAA', base: '/ncaa', bracket: 'Tournament bracket', injuries: false, transactions: false, minutes: 40, gamesOnHome: 8, the: '',
  finals: {
    many: 'title games', the: 'the title game', result: 'Score', club: 'school', folded: 'Not in Division I today',
    awards: [{ key: 'MOP', label: 'Outstanding Player' }, { key: 'Player', label: 'AP Player' }],
  },
}

const LeagueContext = createContext(NBA)
export const LeagueProvider = LeagueContext.Provider
export const useLeague = () => useContext(LeagueContext)

/** A page's address inside a league. Anything that is not a full path, such as "?game=1", stays as it is. */
export const leaguePath = (league: League, to: string) => (to.startsWith('/') ? `${league.base}${to}`.replace(/(.)\/$/, '$1') : to)

/** The same address without the league: "/ncaa/teams/150" -> "/teams/150". */
export const pagePath = (league: League, pathname: string) => pathname.slice(league.base.length) || '/'

export const usePagePath = () => pagePath(useLeague(), useLocation().pathname)

/** Where the switch leads: the same section of the other league. Players, teams and filters belong to one league, so they are left out. */
export const sameSection = (to: League, page: string) => leaguePath(to, `/${page.split('/')[1] ?? ''}`)
