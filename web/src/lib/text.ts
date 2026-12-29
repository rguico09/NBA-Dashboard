/** A stat to one decimal, or a dash when there is none. */
export const one = (value: number | null | undefined) => (value == null ? '–' : value.toFixed(1))

/** A difference to one decimal with its sign: "+4.2", "−4.2" or "0.0". */
export function signed(value: number) {
  const size = Math.abs(value).toFixed(1)
  return size === '0.0' ? size : `${value > 0 ? '+' : '−'}${size}`
}

/** Games behind first place, always to one decimal. The leader has a dash. */
export const gamesBehind = (value: string) => (Number(value) ? Number(value).toFixed(1) : '–')

/** Records arrive as "7-3" and are shown with an en dash, like scores. */
export const dashed = (value: string) => value.replace(/(\d)-(?=\d)/g, '$1–')

/** A broadcaster short enough for a game card. */
export const channel = (tv: string) => tv.replace(/^NBA League Pass$/, 'League Pass')

/** A game's note in short: "NCAA Men's Basketball Championship - East Region - 1st Round" -> "East Region · 1st Round". */
export const shortNote = (note: string) => note.replace(/^(NCAA )?Men's Basketball Championship - /, '').replace(/ - /g, ' · ')

/** Lower case with accents and punctuation removed, so "jokic" finds "Jokić". */
export const plain = (value: string) => value.normalize('NFKD').replace(/[^\p{L}\p{N} ]/gu, '').toLowerCase()

/** A smaller copy of an ESPN picture, or null when there is none. */
export function headshot(url: string | null | undefined, width: number): string | null {
  const path = url?.match(/espncdn\.com(\/i\/.+)$/)?.[1]
  return path ? `https://a.espncdn.com/combiner/i?img=${path}&w=${width}&h=${Math.round(width * 0.727)}` : null
}

export const STATS = ['MPG', 'PPG', 'RPG', 'APG', 'SPG', 'BPG', 'TOPG', 'FG%', '3P%', 'FT%']

export const MEANINGS: Record<string, string> = {
  GP: 'Games played', MPG: 'Minutes per game', PPG: 'Points per game', RPG: 'Rebounds per game', APG: 'Assists per game',
  SPG: 'Steals per game', BPG: 'Blocks per game', TOPG: 'Turnovers per game', 'FG%': 'Field goal percentage',
  '3P%': 'Three-point percentage', 'FT%': 'Free throw percentage',
}
