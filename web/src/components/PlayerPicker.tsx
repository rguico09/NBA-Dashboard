import { Search } from 'lucide-react'
import { useMemo, useState } from 'react'
import type { PlayerAverages } from '../lib/query'
import { one, plain } from '../lib/text'
import type { TeamMap } from './Page'
import { Sheet } from './Sheet'
import { Logo } from './teams'

const SHOWN = 30

interface Props {
  label: string
  players: PlayerAverages[]
  teams: TeamMap
  current?: PlayerAverages
  onPick: (player: PlayerAverages) => void
}

/** A button that opens a searchable list of players, highest scorers first. */
export function PlayerPicker({ label, players, teams, current, onPick }: Props) {
  const [open, setOpen] = useState(false)
  const [text, setText] = useState('')
  const matches = useMemo(() => {
    const words = plain(text).split(' ').filter(Boolean)
    return players.filter((p) => {
      const target = plain(`${p.player_name} ${teams.get(p.team_id)?.full_name ?? ''}`)
      return words.every((word) => target.includes(word))
    }).slice(0, SHOWN)
  }, [players, teams, text])
  const close = () => {
    setOpen(false)
    setText('')
  }
  return (
    <>
      <button className="card pick-button" aria-haspopup="dialog" aria-label={current ? `${label}: ${current.player_name}` : label} onClick={() => setOpen(true)}>
        {current ? <Logo team={teams.get(current.team_id)} size={28} /> : <Search size={20} aria-hidden />}
        <span className={current ? 'name' : 'muted'}>{current?.player_name ?? label}</span>
      </button>
      <Sheet title={label} open={open} onClose={close}>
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
