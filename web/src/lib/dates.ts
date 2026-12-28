import { useEffect, useState } from 'react'

const EASTERN = 'America/New_York'
const UK = 'Europe/London'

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

// Days have no time zone of their own, so they are read and written as UTC.
const format = (day: string, options: Intl.DateTimeFormatOptions) =>
  new Intl.DateTimeFormat('en-US', { timeZone: 'UTC', ...options }).format(new Date(`${day}T00:00:00Z`))

/** "2026-12-28" -> "Monday, December 28" */
export const dayLabel = (day: string) => format(day, { weekday: 'long', month: 'long', day: 'numeric' })

/** "2026-12-28" -> "Monday, December 28, 2026" */
export const fullDay = (day: string) => format(day, { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' })

/** "2026-12-28" -> "Mon" */
export const weekday = (day: string) => format(day, { weekday: 'short' })

/** "2026-12-28" -> "Dec 28" */
export const shortDay = (day: string) => format(day, { month: 'short', day: 'numeric' })

const clock = (time: Date, timeZone: string) =>
  // Some browsers put a narrow no-break space before AM and PM.
  new Intl.DateTimeFormat('en-US', { timeZone, hour: 'numeric', minute: '2-digit' }).format(time).replace(/\s/g, ' ')

/** "2026-12-28T19:30" (already Eastern) -> { et: "7:30 PM ET", uk: "12:30 AM UK" } */
export function tipoffTimes(value: string): { et: string; uk: string } {
  // Eastern is 4 hours behind UTC in summer and 5 in winter. The UK changes its clocks on other dates,
  // so the exact moment is found first and then shown in each zone.
  const summer = new Date(`${value}:00-04:00`)
  const hour = new Intl.DateTimeFormat('en-US', { timeZone: EASTERN, hour: '2-digit', hourCycle: 'h23' }).format(summer)
  const time = hour === value.slice(11, 13) ? summer : new Date(`${value}:00-05:00`)
  return { et: `${clock(time, EASTERN)} ET`, uk: `${clock(time, UK)} UK` }
}

/** "2026-12-28T19:30" (already Eastern) -> "7:30 PM ET (12:30 AM UK)" */
export function tipoff(value: string): string {
  const { et, uk } = tipoffTimes(value)
  return `${et} (${uk})`
}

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
