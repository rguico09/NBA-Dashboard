import { useState, type CSSProperties, type FocusEvent, type PointerEvent, type ReactNode } from 'react'
import type { TeamMap } from './Page'
import { accent } from './teams'

/** What every part of a bracket needs. */
export interface BracketProps {
  teams: TeamMap
  /** The team whose route is lit up. */
  traced: number | null
}

/** One matchup and the line that leads out of it. `on` means the traced team passes through. */
export function Cell({ on, out = true, className = '', title, children }: { on: boolean; out?: boolean; className?: string; title?: string; children: ReactNode }) {
  return (
    <div className={`cell${on ? ' on' : ''}${out ? ' out' : ''}`}>
      <div className={`match ${className}`}>{title && <h4>{title}</h4>}{children}</div>
    </div>
  )
}

export function Round({ name, children }: { name?: string; children: ReactNode }) {
  return <div className="round">{name !== undefined && <h3>{name}</h3>}<div className="round-games">{children}</div></div>
}

/** Lights up a team's route while the mouse or keyboard is on it. `area` goes on the element around the bracket. */
export function useTrace(teams: TeamMap, className = '') {
  const [traced, setTraced] = useState<number | null>(null)
  const trace = (event: PointerEvent | FocusEvent) => {
    // A finger's first touch should open the team, not light up its route.
    if ('pointerType' in event && event.pointerType !== 'mouse') return
    const id = (event.target as Element).closest<HTMLElement>('[data-team]')?.dataset.team
    setTraced(id ? Number(id) : null)
  }
  const clear = () => setTraced(null)
  const area = {
    className: `bracket-page${className}${traced ? ' tracing' : ''}`, style: { '--team': accent(teams.get(traced ?? 0)) } as CSSProperties,
    onPointerOver: trace, onPointerLeave: clear, onFocus: trace, onBlur: clear,
  }
  return { traced, area }
}
