import { useMemo, useState } from 'react'
import type { PlayerDetail } from '../lib/query'

export interface Bar { key: number; value: number; label: string }

/** One bar per game with the average as a dashed line. Tap, hover or use the arrow keys to read a bar. */
export function PointsChart({ bars, average }: { bars: Bar[]; average: number }) {
  const [picked, setPicked] = useState(bars.length - 1)
  const index = Math.min(picked, bars.length - 1)
  const highest = Math.max(10, ...bars.map((b) => b.value))
  const step = [2, 5, 10, 20, 25].find((s) => highest / s <= 5) ?? 50
  const top = Math.ceil(highest / step) * step
  const ticks = Array.from({ length: top / step + 1 }, (_, i) => i * step)

  const pick = (event: React.PointerEvent<HTMLDivElement>) => {
    const box = event.currentTarget.getBoundingClientRect()
    setPicked(Math.max(0, Math.min(bars.length - 1, Math.floor(((event.clientX - box.left) / box.width) * bars.length))))
  }
  const onKey = (event: React.KeyboardEvent) => {
    const to = { ArrowLeft: index - 1, ArrowRight: index + 1, Home: 0, End: bars.length - 1 }[event.key]
    if (to === undefined) return
    event.preventDefault()
    setPicked(Math.max(0, Math.min(bars.length - 1, to)))
  }

  return (
    <figure className="chart">
      <p className="chart-reading" aria-hidden><b>{bars[index]?.value} points</b> <span className="muted">{bars[index]?.label}</span></p>
      <div className="chart-area">
        {ticks.map((t) => <span key={t} className="tick" style={{ bottom: `${(100 * t) / top}%` }}><i>{t}</i></span>)}
        <div className="bars" role="slider" tabIndex={0} aria-label="Points by game" aria-valuemin={1} aria-valuemax={bars.length}
          aria-valuenow={index + 1} aria-valuetext={`${bars[index]?.value} points, ${bars[index]?.label}`}
          onPointerDown={pick} onPointerMove={pick} onKeyDown={onKey}>
          {bars.map((bar, i) => (
            <span key={bar.key} className={i === index ? 'picked' : undefined}><i style={{ height: `${(100 * bar.value) / top}%` }} /></span>
          ))}
        </div>
        <span className="average" style={{ bottom: `${(100 * average) / top}%` }} />
      </div>
      <figcaption className="note">Oldest game on the left. The dashed line is the season average, {average.toFixed(1)} points.</figcaption>
    </figure>
  )
}

const HOOP_X = 25 // shot positions run 0-50 feet across the court, and y is the distance out from the hoop
const DEPTH = 32 // feet out from the hoop that the chart shows

// The court in feet with the hoop at (0, 0), seen facing the hoop: baseline, sidelines, lane,
// free throw circle, restricted area, three-point line, backboard and rim.
const COURT = `M-25 -5.25H25 M-25 -5.25V32 M25 -5.25V32 M-8 -5.25V13.75H8V-5.25 M-6 13.75A6 6 0 0 0 6 13.75
M-4 -1.25V0A4 4 0 0 0 4 0V-1.25 M-22 -5.25V8.95A23.75 23.75 0 0 0 22 8.95V-5.25
M-3 -1.25H3 M-.75 0A.75 .75 0 1 0 .75 0A.75 .75 0 1 0 -.75 0`

// The college court has a narrower lane and a closer three-point line: 22 ft 1¾ in, and 21 ft 7⅞ in at the sides.
const COLLEGE_COURT = `M-25 -5.25H25 M-25 -5.25V32 M25 -5.25V32 M-6 -5.25V13.75H6V-5.25 M-6 13.75A6 6 0 0 0 6 13.75
M-4 -1.25V0A4 4 0 0 0 4 0V-1.25 M-21.66 -5.25V4.63A22.15 22.15 0 0 0 21.66 4.63V-5.25
M-3 -1.25H3 M-.75 0A.75 .75 0 1 0 .75 0A.75 .75 0 1 0 -.75 0`

/** A small shift between -0.45 and 0.45 that is always the same for the same shot. */
const nudge = (n: number) => ((Math.sin(n * 12.9898) * 43758.5453) % 1) * 0.45

export function ShotChart({ shots, name, college }: { college: boolean; shots: PlayerDetail['shots']; name: string }) {
  const { makes, misses, far } = useMemo(() => {
    let makes = '', misses = '', far = 0
    shots.forEach((shot, i) => {
      if (shot.y > DEPTH - 0.5) return void far++
      // Positions are whole feet, so shots from one spot are spread out slightly to stay visible.
      const x = Math.max(-24.6, Math.min(24.6, shot.x - HOOP_X + nudge(i + 1)))
      const y = Math.max(-4.8, shot.y + nudge(i + 1001))
      if (shot.made) makes += `M${x.toFixed(1)} ${y.toFixed(1)}h.01`
      else misses += `M${(x - 0.3).toFixed(1)} ${(y - 0.3).toFixed(1)}l.6 .6m0 -.6l-.6 .6`
    })
    return { makes, misses, far }
  }, [shots])
  const made = shots.filter((s) => s.made).length
  return (
    <figure className="chart">
      <svg className="court" viewBox={`-25.2 -5.45 50.4 ${DEPTH + 5.45}`} role="img"
        aria-label={`Shot chart for ${name}: ${made} makes from ${shots.length} shots`}>
        <path className="lines" d={college ? COLLEGE_COURT : COURT} /><path className="miss" d={misses} /><path className="make" d={makes} />
      </svg>
      <p className="key shot-key">
        <span><svg viewBox="-.7 -.7 1.4 1.4" aria-hidden><path className="make" d="M0 0h.01" /></svg>Made</span>
        <span><svg viewBox="-.7 -.7 1.4 1.4" aria-hidden><path className="miss" d="M-.4 -.4l.8 .8m0 -.8l-.8 .8" /></svg>Missed</span>
      </p>
      <figcaption className="note">
        Seen facing the hoop. Positions are accurate to about a foot.
        {far > 0 && ` ${far} longer ${far === 1 ? 'shot is' : 'shots are'} not drawn.`}
      </figcaption>
    </figure>
  )
}
