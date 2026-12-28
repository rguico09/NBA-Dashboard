import { ChevronDown } from 'lucide-react'
import { useMemo, useState } from 'react'
import { findPlayers } from '../lib/players'
import type { PlayerAverages } from '../lib/query'
import { one } from '../lib/text'
import type { TeamMap } from './Page'
import { Sheet } from './Sheet'
import { Logo } from './teams'

const SHOWN = 30

interface Props {
  players: PlayerAverages[]
  teams: TeamMap
  current: PlayerAverages
  onPick: (player: PlayerAverages) => void
}

/** A "Change" button that opens a searchable list of players, highest scorers first. */
export function PlayerPicker({ players, teams, current, onPick }: Props) {
  const [open, setOpen] = useState(false)
  const [text, setText] = useState('')
  const matches = useMemo(() => findPlayers(players, teams, text).slice(0, SHOWN), [players, teams, text])
  const close = () => {
    setOpen(false)
    setText('')
  }
  return (
    <>
      <button className="change-player" aria-haspopup="dialog" aria-label={`Change ${current.player_name}`} onClick={() => setOpen(true)}>
        Change<ChevronDown size={18} aria-hidden />
      </button>
      <Sheet title={`Replace ${current.player_name}`} open={open} onClose={close}>
        <input className="search" type="search" autoFocus placeholder="Player or team" aria-label="Player or team"
          value={text} onChange={(event) => setText(event.target.value)} />
        <ul className="list-rows">
          {matches.map((p) => (
            <li key={p.player_id}>
              <button onClick={() => { close(); onPick(p) }}>
                <Logo team={teams.get(p.team_id)} /><span className="name">{p.player_name}</span><span className="end muted">{one(p.stats.PPG)} PPG</span>
              </button>
            </li>
          ))}
        </ul>
        {!matches.length && <p className="muted">No players match. Only players who have appeared this season are listed.</p>}
      </Sheet>
    </>
  )
}
