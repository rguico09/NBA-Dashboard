import { useEffect, useState } from 'react'

const EASTERN = 'America/New_York'

/** Today's date in the league's time zone, as YYYY-MM-DD. */
export function easternToday(now = new Date()): string {
  return new Intl.DateTimeFormat('en-CA', { timeZone: EASTERN, year: 'numeric', month: '2-digit', day: '2-digit' }).format(now)
}

/** Today's date, kept current while the app stays open overnight. */
export function useToday(): string {
  const [today, setToday] = useState(() => easternToday())
  useEffect(() => {
    const update = () => setToday(easternToday())
    const timer = setInterval(update, 60_000)
    document.addEventListener('visibilitychange', update)
    return () => {
      clearInterval(timer)
      document.removeEventListener('visibilitychange', update)
    }
  }, [])
  return today
}

// Dates are written the British way, like the app's spelling: "Monday 28 December". Some browsers add a comma, so the parts are joined here.
// Days have no time zone of their own, so they are read and written as UTC.
const format = (day: string, options: Intl.DateTimeFormatOptions) =>
  new Intl.DateTimeFormat('en-GB', { timeZone: 'UTC', ...options }).format(new Date(`${day}T00:00:00Z`))

/** "2026-12-28" -> "Monday 28 December" */
export const dayLabel = (day: string) => `${format(day, { weekday: 'long' })} ${format(day, { month: 'long', day: 'numeric' })}`

/** "2026-12-28" -> "Monday 28 December 2026" */
export const fullDay = (day: string) => `${dayLabel(day)} ${day.slice(0, 4)}`

/** "1962-03-02" -> "2 March 1962" */
export const longDate = (day: string) => format(day, { month: 'long', day: 'numeric', year: 'numeric' })

/** "1962-03-02" -> "2 Mar 1962" */
export const shortDate = (day: string) => format(day, { month: 'short', day: 'numeric', year: 'numeric' })

/** "2026-12-28" -> "Mon" */
export const weekday = (day: string) => format(day, { weekday: 'short' })

/** "2026-12-28" -> "28 Dec" */
export const shortDay = (day: string) => format(day, { month: 'short', day: 'numeric' })

/** "2026-12-28T19:30" (already Eastern) -> that exact moment. */
export function tipoffMoment(value: string): Date {
  // Eastern is 4 hours behind UTC in summer and 5 in winter.
  const summer = new Date(`${value}:00-04:00`)
  const hour = new Intl.DateTimeFormat('en-US', { timeZone: EASTERN, hour: '2-digit', hourCycle: 'h23' }).format(summer)
  return hour === value.slice(11, 13) ? summer : new Date(`${value}:00-05:00`)
}

const DAY_MS = 24 * 60 * 60 * 1000

/** A tip-off on the visitor's own clock, "Tue 12:30 AM", and in Eastern time, "Mon 7:30 PM ET".
 *  Unless `withDate` says, the date is included when the weekday alone could mean another week. */
export function tipoffTimes(value: string, { withDate, now = new Date(), timeZone }: { withDate?: boolean; now?: Date; timeZone?: string } = {}) {
  const moment = tipoffMoment(value)
  const dated = withDate ?? Math.abs(moment.getTime() - now.getTime()) > 6 * DAY_MS
  const show = (zone: string | undefined) => {
    const part = (language: string, options: Intl.DateTimeFormatOptions) =>
      // Some browsers put a narrow no-break space before AM and PM.
      new Intl.DateTimeFormat(language, { timeZone: zone, ...options }).format(moment).replace(/\s/g, ' ')
    const day = part('en-GB', { weekday: 'short' }) + (dated ? ` ${part('en-GB', { month: 'short', day: 'numeric' })},` : '')
    return `${day} ${part('en-US', { hour: 'numeric', minute: '2-digit' })}`
  }
  return { local: show(timeZone), et: `${show(EASTERN)} ET` }
}

/** Every day from the first to the last, both included. */
export function allDays(first: string, last: string): string[] {
  const days = []
  for (let time = Date.parse(first); time <= Date.parse(last); time += DAY_MS) days.push(new Date(time).toISOString().slice(0, 10))
  return days
}

/** "2026-12-28" -> "Dec" */
export const monthOf = (day: string) => format(day, { month: 'short' })

/** "2027-03-02" -> "March" */
export const monthName = (day: string) => format(day, { month: 'long' })

/** The day some days later. */
export const shiftDays = (day: string, days: number) => new Date(Date.parse(day) + days * DAY_MS).toISOString().slice(0, 10)

/** The Sunday before the tournament's first game, when its field is announced. */
export const selectionSunday = (starts: string) => shiftDays(starts, -(new Date(`${starts}T00:00:00Z`).getUTCDay() || 7))

/** The visitor's date and hour at a tip-off. */
function localStart(value: string, timeZone?: string) {
  const moment = tipoffMoment(value)
  return {
    day: new Intl.DateTimeFormat('en-CA', { timeZone, year: 'numeric', month: '2-digit', day: '2-digit' }).format(moment),
    hour: Number(new Intl.DateTimeFormat('en-US', { timeZone, hour: '2-digit', hourCycle: 'h23' }).format(moment)),
  }
}

/** Whether any of a US day's games start in the small hours of the visitor's next day, as they do in Europe. */
export const isNight = (day: string, tipoffs: string[], timeZone?: string) =>
  tipoffs.map((t) => localStart(t, timeZone)).some((start) => start.day > day && start.hour < 7)

/** "Times shown in UK time", saying so when the games fall on the visitor's next morning or later, as in Asia. */
export function timesNote(tipoffs: string[], timeZone?: string): string {
  const first = tipoffMoment(tipoffs[0]!)
  const parts = new Intl.DateTimeFormat('en-US', { timeZone, timeZoneName: 'longGeneric' })
  const zone = parts.resolvedOptions().timeZone === 'Europe/London' ? 'UK time'
    : (parts.formatToParts(first).find((p) => p.type === 'timeZoneName')?.value ?? 'local').replace(/( Standard)? Time$/, '') + ' time'
  const nextDay = tipoffs.some((t) => {
    const start = localStart(t, timeZone)
    return start.day > t.slice(0, 10) && start.hour >= 7
  })
  return `Times shown in ${zone}${nextDay ? ', a day ahead of the US' : ''}`
}

/** Time left until a moment: "1d 4h", "5h 02m", then "12:34" in the last hour. Null once it has passed. */
export function countdown(to: Date, now = new Date()): string | null {
  const seconds = Math.floor((to.getTime() - now.getTime()) / 1000)
  if (seconds <= 0) return null
  const two = (n: number) => String(n).padStart(2, '0')
  const minutes = Math.floor(seconds / 60)
  const hours = Math.floor(minutes / 60)
  if (hours >= 24) return `${Math.floor(hours / 24)}d ${hours % 24}h`
  if (hours) return `${hours}h ${two(minutes % 60)}m`
  return `${minutes}:${two(seconds % 60)}`
}

// The longest planned gap between data updates is about 6 hours, so anything older means one was missed.
export const isStale = (iso: string, now = new Date()) => now.getTime() - new Date(iso).getTime() > 8 * 60 * 60 * 1000

/** How long ago something happened: "just now", "25 min ago", "3 hours ago", "2 days ago". */
export function ago(iso: string, now = new Date()): string {
  const minutes = Math.floor((now.getTime() - new Date(iso).getTime()) / 60_000)
  if (minutes < 1) return 'just now'
  if (minutes < 60) return `${minutes} min ago`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return hours === 1 ? '1 hour ago' : `${hours} hours ago`
  const days = Math.floor(hours / 24)
  return days === 1 ? '1 day ago' : `${days} days ago`
}
