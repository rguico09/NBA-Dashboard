export const wikipedia = (page: string) => `https://en.wikipedia.org/wiki/${page}`

/** The pages pipeline/build_history.py reads. */
export const SOURCES = [
  ['champions', 'List_of_NBA_champions'], ['MVPs', 'NBA_Most_Valuable_Player'], ['Finals MVPs', 'NBA_Finals_Most_Valuable_Player'],
  ['defensive players', 'NBA_Defensive_Player_of_the_Year'], ['rookies', 'NBA_Rookie_of_the_Year'], ['sixth men', 'NBA_Sixth_Man_of_the_Year'],
  ['most improved players', 'NBA_Most_Improved_Player'], ['clutch players', 'NBA_Clutch_Player_of_the_Year'], ['coaches', 'NBA_Coach_of_the_Year'],
  ['scoring', 'List_of_NBA_annual_scoring_leaders'], ['rebounding', 'List_of_NBA_annual_rebounding_leaders'], ['assists leaders', 'List_of_NBA_annual_assists_leaders'],
] as const

/** A season's own pages, by the year it ended in. The league was the BAA until 1949. */
export function seasonPages(season: number) {
  const league = season < 1950 ? 'BAA' : 'NBA'
  const end = season % 100 ? String(season % 100).padStart(2, '0') : season
  return { season: `${season - 1}–${end}_${league}_season`, playoffs: `${season}_${league}_playoffs`, finals: `${season}_${league}_Finals` }
}
