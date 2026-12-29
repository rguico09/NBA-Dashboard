import { Minus, Plus, X } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from '../components/Link'
import { Load, Title, useTeamMap, type TeamMap } from '../components/Page'
import { Table, type Column } from '../components/Table'
import { Logo, teamColor } from '../components/teams'
import { useLeague } from '../lib/league'
import { useParamState } from '../lib/params'
import { findPlayers, statOf } from '../lib/players'
import { useLeaders, usePlayers, type Leaders, type PlayerAverages } from '../lib/query'
import { MEANINGS, one, STATS } from '../lib/text'

const RANKED_BY = ['GP', ...STATS]
const GROUP_STARTS = new Set(['PPG', 'FG%']) // box score stats, then shooting

const path = (player: PlayerAverages) => `/players/${player.player_id}`
const show = (player: PlayerAverages, stat: string) => (stat === 'GP' ? player.gp : one(statOf(player, stat)))

interface Details {
  stat: string
  teams: TeamMap
  /** Places among the players who qualify. */
  ranks: ReadonlyMap<number, number>
  best: number
  picked: number[]
  onPick: (id: number) => void
}

function columns({ stat, teams, ranks, best, picked, onPick }: Details): Column<PlayerAverages>[] {
  return [
    {
      key: 'player', label: 'Player', left: true, className: 'player-cell',
      cell: (p) => {
        const team = teams.get(p.team_id)
        const on = picked.includes(p.player_id)
        return (
          <div className="leader">
            <label className="tick-box" title={!on && picked.length === 2 ? 'Two players are already chosen' : 'Choose to compare'}>
              <input type="checkbox" aria-label={`Compare ${p.player_name}`} checked={on} disabled={!on && picked.length === 2}
                onChange={() => onPick(p.player_id)} />
            </label>
            <span className="rank">{ranks.get(p.player_id) ?? '–'}</span>
            <Link className="cell-team" to={path(p)}>
              <Logo team={team} />
              <span className="who"><span className="name">{p.player_name}</span><small className="muted">{team?.abbreviation}</small></span>
            </Link>
          </div>
        )
      },
    },
    ...RANKED_BY.map((key): Column<PlayerAverages> => ({
      key, label: key, help: MEANINGS[key], sort: (p) => statOf(p, key),
      className: `${key === stat ? 'ranked' : 'dim'}${GROUP_STARTS.has(key) ? ' starts-group' : ''}`,
      // How close the player is to the leader, drawn as a faint bar behind the ranked number.
      style: key === stat ? (p) => ({ '--pct': `${ranks.has(p.player_id) && best ? (100 * (statOf(p, key) ?? 0)) / best : 0}%` }) : undefined,
      cell: (p) => show(p, key),
    })),
  ]
}

interface MinimumProps {
  value: number
  highest: number
  onChange: (value: number) => void
}

function MinimumGames({ value, highest, onChange }: MinimumProps) {
  const [typed, setTyped] = useState(String(value))
  useEffect(() => setTyped(String(value)), [value])
  const number = Number(typed)
  const valid = typed !== '' && Number.isInteger(number) && number >= 1 && number <= highest
  // Wait for a pause, so repeated presses do not each ask the server.
  useEffect(() => {
    if (!valid || number === value) return
    const timer = setTimeout(() => onChange(number), 300)
    return () => clearTimeout(timer)
  }, [number, valid, value, onChange])
  const current = valid ? number : value
  const step = (by: number) => setTyped(String(Math.min(highest, Math.max(1, current + by))))
  return (
    <div className="field">
      <label htmlFor="minimum-games">Minimum games <span className="range">(1–{highest})</span></label>
      <div className="stepper">
        <button aria-label="One game fewer" disabled={current <= 1} onClick={() => step(-1)}><Minus size={18} aria-hidden /></button>
        <input id="minimum-games" type="number" inputMode="numeric" min={1} max={highest} value={typed}
          onChange={(event) => setTyped(event.target.value)} onBlur={() => !valid && setTyped(String(value))} />
        <button aria-label="One game more" disabled={current >= highest} onClick={() => step(1)}><Plus size={18} aria-hidden /></button>
      </div>
    </div>
  )
}

function TopThree({ data, teams }: { data: Leaders; teams: TeamMap }) {
  return (
    <ol className="top-three" aria-label={`Top three, ${MEANINGS[data.stat]}`}>
      {data.players.slice(0, 3).map((p) => {
        const team = teams.get(p.team_id)
        return (
          <li key={p.player_id}>
            <Link className="card glow top-player" to={path(p)} style={teamColor(team)}>
              <Logo team={team} size={56} />
              <span className="top-value"><b>{show(p, data.stat)}</b> <span className="muted">{data.stat}</span></span>
              <span className="name">{p.player_name}</span>
            </Link>
          </li>
        )
      })}
    </ol>
  )
}

const compareLink = (picked: number[]) => `/compare${picked.length ? `?${['a', 'b'].slice(0, picked.length).map((key, i) => `${key}=${picked[i]}`).join('&')}` : ''}`

function CompareBar({ picked, teams, onClear }: { picked: PlayerAverages[]; teams: TeamMap; onClear: () => void }) {
  return (
    <div className="compare-bar" role="region" aria-label="Players to compare">
      <div className="compare-names" role="status">
        {picked.map((p) => <span key={p.player_id}><Logo team={teams.get(p.team_id)} /><span className="name">{p.player_name}</span></span>)}
        {picked.length === 1 && <span className="muted">Pick one more</span>}
      </div>
      {picked.length === 2 && <Link className="button" to={compareLink(picked.map((p) => p.player_id))}>Compare</Link>}
      <button className="icon-button" aria-label="Clear the players to compare" onClick={onClear}><X size={20} aria-hidden /></button>
    </div>
  )
}

export function Players() {
  const { name } = useLeague()
  const [params, change] = useParamState()
  const teams = useTeamMap()
  const [search, setSearch] = useState('')
  const table = useRef<HTMLDivElement>(null)
  const stat = RANKED_BY.find((s) => s === params.get('stat')) ?? 'PPG'
  const lowest = params.get('order') === 'low'
  const asked = Number(params.get('min'))
  const minimum = Number.isInteger(asked) && asked > 0 ? asked : undefined
  // Kept here so a tick shows at once, and in the address so it is still there after a trip to the comparison.
  const [picked, setPicked] = useState(() => (params.get('pick') ?? '').split('-').map(Number).filter(Boolean).slice(0, 2))
  const setMinimum = useCallback((value: number) => change({ min: value }, true), [change])
  const leaders = useLeaders(stat, minimum)
  const players = usePlayers()
  const ready = players.data && leaders.data?.stat // the stat in the table, once there is a table

  // On small screens the ranked column can be out of sight, so bring it into view.
  useEffect(() => {
    const box = table.current?.querySelector('.leaders')
    const column = box?.querySelector('th[aria-sort]')
    if (!box || !column || box.scrollWidth <= box.clientWidth) return
    const edge = box.getBoundingClientRect(), place = column.getBoundingClientRect()
    const nameEnds = box.querySelector('th')!.getBoundingClientRect().right
    if (place.right > edge.right) box.scrollLeft += place.right - edge.right
    else if (place.left < nameEnds) box.scrollLeft -= nameEnds - place.left
  }, [ready])

  function choose(next: number[]) {
    setPicked(next)
    change({ pick: next.join('-') }, true)
  }

  return (
    <div className="stack-md">
      <Title>Players</Title>
      <Load queries={[leaders, players]} skeleton={<div className="skeleton leaders-shape" />}>
        {(data, everyone) => {
          const ranks = new Map(data.players.map((p, i) => [p.player_id, i + 1]))
          const searching = search.trim() !== ''
          const qualified = searching ? findPlayers(data.players, teams, search) : data.players
          // A search also finds players too few games or shots keep out of the ranking.
          const others = searching ? findPlayers(everyone.filter((p) => !ranks.has(p.player_id)), teams, search) : []
          const rows = [...(lowest ? [...qualified].reverse() : qualified), ...others]
          const chosen = picked.flatMap((id) => everyone.find((p) => p.player_id === id) ?? [])
          return (
            <>
              <div className="player-tools">
                <input className="player-search" type="search" placeholder="Find a player or team" aria-label="Find a player or team"
                  value={search} onChange={(event) => setSearch(event.target.value)} />
                <label className="field">
                  <span>Rank by</span>
                  <select value={stat} onChange={(event) => change({ stat: event.target.value, order: null }, true)}>
                    {RANKED_BY.map((s) => <option key={s} value={s}>{MEANINGS[s]} ({s})</option>)}
                  </select>
                </label>
                <MinimumGames value={minimum ?? data.min_games} highest={data.max_games} onChange={setMinimum} />
                <Link className="button quiet compare-link" to={compareLink(chosen.map((p) => p.player_id))}>Compare</Link>
              </div>
              <p className="qualify" role="status">
                <b>{data.players.length} {data.players.length === 1 ? 'player qualifies' : 'players qualify'}</b>
                {data.min_makes !== null && ` with at least ${data.min_makes.toFixed(1)} makes per game, the ${name}'s qualifying pace`}
                {searching && `, ${qualified.length} ${qualified.length === 1 ? 'matches' : 'match'} your search`}
                {others.length > 0 && `. A dash marks ${others.length} more who ${others.length === 1 ? 'does' : 'do'} not qualify`}
              </p>
              {!searching && data.players.length > 0 && <TopThree data={data} teams={teams} />}
              <div ref={table} className={`leaders-table${chosen.length ? ' picking' : ''}`}>
                {rows.length > 0
                  ? (
                    <Table className="leaders" label="League leaders" limit={50} rows={rows} rowKey={(p) => p.player_id} rowLink={path}
                      rowClass={(p) => (picked.includes(p.player_id) ? 'picked' : undefined)}
                      columns={columns({ stat: data.stat, teams, ranks, best: statOf(data.players[0] ?? rows[0]!, data.stat) ?? 0, picked,
                        onPick: (id) => choose(picked.includes(id) ? picked.filter((p) => p !== id) : [...picked, id]) })}
                      sorting={{ key: data.stat, descending: !lowest }} tips
                      onSort={({ key, descending }) => change({ stat: key, order: descending ? null : 'low' }, true)} />
                  )
                  : <p className="muted">{searching ? `No player who has appeared this season matches “${search.trim()}”.` : 'No players have played that many games.'}</p>}
                {chosen.length > 0 && <CompareBar picked={chosen} teams={teams} onClear={() => choose([])} />}
              </div>
            </>
          )
        }}
      </Load>
    </div>
  )
}
