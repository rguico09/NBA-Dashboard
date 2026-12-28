import { monthName, shiftDays } from './dates'
import type { Injury } from './query'

// The feed often names only a body part, which says where the injury is but not what it is.
const BODY_PARTS = new Set(['abdomen', 'achilles', 'ankle', 'arm', 'back', 'biceps', 'calf', 'chest', 'ear', 'elbow', 'eye', 'face', 'finger', 'foot', 'forearm',
  'glute', 'groin', 'hamstring', 'hand', 'head', 'heel', 'hip', 'jaw', 'knee', 'leg', 'neck', 'nose', 'oblique', 'pectoral', 'pelvis', 'quadriceps', 'rib', 'ribs',
  'shin', 'shoulder', 'thigh', 'thumb', 'toe', 'triceps', 'wrist'])

/** "Left Calf Strain" -> "Left calf strain", "Left Knee" -> "Left knee injury", "Personal" -> "Personal reasons". */
export function injuryName(raw: string | null): string {
  let words = (raw ?? '').trim().toLowerCase().split(/\s+/).filter(Boolean)
  if (!words.length) return 'No reason given'
  if (words.join(' ') === 'personal') return 'Personal reasons'
  if (words.at(-1) === 'ruptured') words = ['ruptured', ...words.slice(0, -1)]
  else if (BODY_PARTS.has(words.at(-1)!)) words.push('injury')
  const text = words.join(' ').replace(/\bachilles\b/g, 'Achilles')
  return text[0]!.toUpperCase() + text.slice(1)
}

/** "Day-To-Day" -> "Day-to-day" */
export const statusName = (status: string | null) => (status ? status[0]!.toUpperCase() + status.slice(1).toLowerCase() : 'Unknown')

const dateOf = (injury: Pick<Injury, 'return_date'>) => (/^\d{4}-\d{2}-\d{2}$/.test(injury.return_date ?? '') ? injury.return_date! : null)

export interface Timing {
  text: string
  /** season: not back this season. review: only the next time it is decided. estimate: a real guess at a return. */
  kind: 'season' | 'review' | 'estimate' | 'unknown'
}

/** When a player may be back. `season` is the year the season ends in and `upcoming` the days of the team's games to come. */
export function timing(injury: Pick<Injury, 'return_date' | 'status'>, today: string, season: number, upcoming: string[]): Timing {
  const date = dateOf(injury)
  if (!date) return { text: 'No date given', kind: 'unknown' }
  // ESPN gives everyone it marks as out for the season a date in July or October, after the Finals.
  if (date >= `${season}-07-01`) return { text: 'Out for season', kind: 'season' }
  const days = Math.round((Date.parse(date) - Date.parse(today)) / 86_400_000)
  if (days < 0) return { text: 'Awaiting update', kind: 'unknown' }
  // ESPN gives anyone who might play soon the team's next game, or the one after when they are ruled out of that.
  // It is when their status is decided again, not when they are expected to return.
  const review = (injury.status === 'Out' && upcoming[1]) || upcoming[0]
  if (days === 0 || (review && date <= review)) {
    return { text: `Reassessed ${days === 0 ? 'today' : days === 1 ? 'tomorrow' : `in ${days} days`}`, kind: 'review' }
  }
  const text = days === 1 ? 'Tomorrow' : days < 14 ? `${days} days` : days < 28 ? `${Math.round(days / 7)} weeks` : monthName(date)
  return { text, kind: 'estimate' }
}

/** Players listed as out through a game on this day. */
export const outFor = <T extends Pick<Injury, 'team_id' | 'status' | 'return_date'>>(injuries: T[], teamId: number, day: string): T[] =>
  injuries.filter((i) => i.team_id === teamId && i.status === 'Out' && (dateOf(i) ?? day) >= day)

/** Reports say little about games further off than this. */
export const isSoon = (day: string, today: string) => day >= today && day <= shiftDays(today, 7)
