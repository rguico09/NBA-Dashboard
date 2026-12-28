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

/** "2026-12-28T19:30" (already Eastern) -> "7:30 PM" */
export function tipoff(value: string): string {
  const [hour = 0, minute = 0] = value.slice(11).split(':').map(Number)
  return `${hour % 12 || 12}:${String(minute).padStart(2, '0')} ${hour < 12 ? 'AM' : 'PM'}`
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
