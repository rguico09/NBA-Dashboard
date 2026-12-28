/** One accent per team, by team id. Picked by hand to read well on the dark background and to keep apart teams
 *  whose official colors nearly match, such as the Mavericks and the Thunder. */
export const TEAM_COLORS: Record<number, string> = {
  1: '#e8364a', // Hawks
  2: '#12a35c', // Celtics
  3: '#c5a15a', // Pelicans
  4: '#d9203c', // Bulls
  5: '#b3305a', // Cavaliers
  6: '#2b6be4', // Mavericks
  7: '#5aa9e6', // Nuggets
  8: '#4a5fd8', // Pistons
  9: '#ffab1f', // Warriors: a true yellow turns olive when faint
  10: '#f0283c', // Rockets
  11: '#ffb52e', // Pacers
  12: '#4a90e2', // Clippers
  13: '#8a4fd0', // Lakers
  14: '#f0443a', // Heat
  15: '#2f8f55', // Bucks
  16: '#6cc04a', // Timberwolves
  17: '#c9ced3', // Nets
  18: '#f58426', // Knicks
  19: '#1f86ff', // Magic
  20: '#4169e1', // 76ers
  21: '#ff5c2b', // Suns
  22: '#e4383f', // Trail Blazers
  23: '#9a55c9', // Kings
  24: '#c4ced4', // Spurs
  25: '#ff4a3a', // Thunder
  26: '#7fb2ee', // Jazz
  27: '#e5344c', // Wizards
  28: '#d81f52', // Raptors
  29: '#7fa3d9', // Grizzlies
  30: '#12b5c4', // Hornets
}

const channels = (hex: string) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16))

/** A team's color for the glow behind its logo. Silver would turn to fog at the strength that suits other colors. */
export const glowColor = (hex: string) => (Math.min(...channels(hex)) > 150 ? `color-mix(in oklab, ${hex} 45%, var(--card))` : hex)

/** The two colors for a bar shared by two teams. When they are too alike to tell apart, the home side turns pale. */
export function barColors(away: string, home: string): [string, string] {
  const [a, b] = [channels(away), channels(home)]
  const distance = Math.hypot(...a.map((value, i) => value - b[i]!))
  return distance < 90 ? [away, `color-mix(in oklch, ${home} 35%, white)`] : [away, home]
}
