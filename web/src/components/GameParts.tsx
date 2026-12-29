import { useState } from 'react'
import { shortDay, tipoffMoment, tipoffTimes, weekday } from '../lib/dates'
import type { Game } from '../lib/query'

/** When a game starts on the visitor's own clock, with Eastern time as a tooltip. */
export function Tipoff({ game, withDate }: { game: Pick<Game, 'tipoff_et' | 'game_date' | 'time_tbd'>; withDate?: boolean }) {
  if (game.time_tbd) return <span>{weekday(game.game_date)}{withDate !== false && ` ${shortDay(game.game_date)}`}, time TBD</span>
  const { local, et } = tipoffTimes(game.tipoff_et, { withDate })
  return <time dateTime={tipoffMoment(game.tipoff_et).toISOString()} title={et}>{local.replace(/ (?=[AP]M$)/, '\u00a0')}</time>
}

/** A score that animates when it changes, but not when it first appears. */
export function Score({ value }: { value: number | null }) {
  const [shown, setShown] = useState({ value, changes: 0 })
  if (shown.value !== value) setShown({ value, changes: shown.changes + 1 })
  // A new key replaces the element, which restarts the animation.
  return <span key={shown.changes} className={`end score${shown.changes ? ' changed' : ''}`}>{value ?? '–'}</span>
}
