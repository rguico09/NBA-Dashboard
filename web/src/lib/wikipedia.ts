import type { League } from './league'

export const wikipedia = (page: string) => `https://en.wikipedia.org/wiki/${page}`

const COLLEGE = 'List_of_NCAA_Division_I_men%27s_basketball_'

/** The pages pipeline/build_history.py and build_ncaa_history.py read. */
export const SOURCES: Record<League['key'], readonly (readonly [label: string, page: string])[]> = {
  nba: [
  ['champions', 'List_of_NBA_champions'], ['MVPs', 'NBA_Most_Valuable_Player'], ['Finals MVPs', 'NBA_Finals_Most_Valuable_Player'],
  ['defensive players', 'NBA_Defensive_Player_of_the_Year'], ['rookies', 'NBA_Rookie_of_the_Year'], ['sixth men', 'NBA_Sixth_Man_of_the_Year'],
  ['most improved players', 'NBA_Most_Improved_Player'], ['clutch players', 'NBA_Clutch_Player_of_the_Year'], ['coaches', 'NBA_Coach_of_the_Year'],
  ['scoring', 'List_of_NBA_annual_scoring_leaders'], ['rebounding', 'List_of_NBA_annual_rebounding_leaders'], ['assists leaders', 'List_of_NBA_annual_assists_leaders'],
  ],
  ncaa: [
  ['champions', `${COLLEGE}champions`], ['Most Outstanding Players', 'NCAA_basketball_tournament_Most_Outstanding_Player'],
  ['AP players of the year', 'Associated_Press_College_Basketball_Player_of_the_Year'], ['defensive players', 'NABC_Defensive_Player_of_the_Year'],
  ['coaches', 'Associated_Press_College_Basketball_Coach_of_the_Year'], ['scoring', `${COLLEGE}season_scoring_leaders`],
  ['rebounding', `${COLLEGE}season_rebounding_leaders`], ['assists leaders', `${COLLEGE}season_assists_leaders`],
  ],
}

/** A season's own pages, by the year it ended in. The league was the BAA until 1949. */
export function seasonPages(season: number) {
  const league = season < 1950 ? 'BAA' : 'NBA'
  const end = season % 100 ? String(season % 100).padStart(2, '0') : season
  return { season: `${season - 1}–${end}_${league}_season`, playoffs: `${season}_${league}_playoffs`, finals: `${season}_${league}_Finals` }
}

/** The same for colleges, whose divisions began to be told apart in 1948-49. */
export function collegePages(season: number) {
  const end = season % 100 ? String(season % 100).padStart(2, '0') : season
  const division = 'NCAA_Division_I_men%27s_basketball'
  return { season: `${season - 1}–${end}_${season < 1949 ? 'NCAA_men%27s_basketball' : division}_season`, playoffs: `${season}_${division}_tournament`, finals: `${season}_${division}_championship_game` }
}
