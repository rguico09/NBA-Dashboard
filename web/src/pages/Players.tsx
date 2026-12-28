import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { Load, Section, Title, useTeamMap, type TeamMap } from '../components/Page'
import { PlayerPicker } from '../components/PlayerPicker'
import { Table, type Column } from '../components/Table'
import { Logo } from '../components/teams'
import { useParamState } from '../lib/params'
import { useLeaders, usePlayers, type PlayerAverages } from '../lib/query'
import { MEANINGS, one, STATS } from '../lib/text'

function columns(stat: string, teams: TeamMap, ranks: Map<number, number>): Column<PlayerAverages>[] {
  const number = (key: string): Column<PlayerAverages> => (
    { key, label: key, help: MEANINGS[key], sort: (p) => p.stats[key] ?? null, cell: (p) => one(p.stats[key]) })
  return [
    {
      key: 'player', label: 'Player', left: true, sort: (p) => p.player_name,
      cell: (p) => (
        <Link className="cell-team" to={`/players/${p.player_id}`}>
          <span className="rank">{ranks.get(p.player_id)}</span><Logo team={teams.get(p.team_id)} /><span className="name">{p.player_name}</span>
        </Link>
      ),
    },
    number(stat), // the ranked stat follows the name so phones show it without scrolling
    { key: 'team', label: 'Team', sort: (p) => teams.get(p.team_id)?.abbreviation ?? '', cell: (p) => teams.get(p.team_id)?.abbreviation },
    { key: 'GP', label: 'GP', help: MEANINGS.GP, sort: (p) => p.gp, cell: (p) => p.gp },
    ...STATS.filter((s) => s !== stat).map(number),
  ]
}

function MinimumGames({ value, highest, onChange }: { value: number; highest: number; onChange: (value: number) => void }) {
  const [shown, setShown] = useState(value)
  useEffect(() => setShown(value), [value])
  // Wait for the slider to settle, so dragging it does not ask the server at every step.
  useEffect(() => {
    if (shown === value) return
    const timer = setTimeout(() => onChange(shown), 300)
    return () => clearTimeout(timer)
  }, [shown, value, onChange])
  return (
    <label className="field">
      <span>Minimum games: {shown}</span>
      <input type="range" min={1} max={highest} value={shown} onChange={(event) => setShown(Number(event.target.value))} />
    </label>
  )
}

export function Players() {
  const [params, change] = useParamState()
  const navigate = useNavigate()
  const teams = useTeamMap()
  const stat = STATS.find((s) => s === params.get('stat')) ?? 'PPG'
  const asked = Number(params.get('min'))
  const minimum = Number.isInteger(asked) && asked > 0 ? asked : undefined
  const [setMinimum] = useState(() => (value: number) => change({ min: value }, true))
  return (
    <div className="stack-lg">
      <Title>Players</Title>
      <div className="stack">
        <Load queries={[usePlayers()]}>
          {(players) => <PlayerPicker label="Find a player" players={players} teams={teams} onPick={(p) => navigate(`/players/${p.player_id}`)} />}
        </Load>
        <Link className="text-link" to="/compare">Compare two players</Link>
      </div>
      <Section title="League leaders">
        <Load queries={[useLeaders(stat, minimum)]}>
          {(data) => (
            <div className="stack">
              <div className="filters">
                <label className="field">
                  <span>Rank by</span>
                  <select value={stat} onChange={(event) => change({ stat: event.target.value }, true)}>
                    {STATS.map((s) => <option key={s} value={s}>{MEANINGS[s]} ({s})</option>)}
                  </select>
                </label>
                <MinimumGames value={minimum ?? data.min_games} highest={data.max_games} onChange={setMinimum} />
              </div>
              <Table key={data.stat} label="League leaders" limit={50} rows={data.players} rowKey={(p) => p.player_id}
                columns={columns(data.stat, teams, new Map(data.players.map((p, i) => [p.player_id, i + 1])))} />
              <p className="note">
                {data.players.length} players qualify.
                {data.min_makes !== null && ` ${data.stat} also requires ${data.min_makes.toFixed(1)} makes per game, the NBA's qualifying pace.`}
              </p>
            </div>
          )}
        </Load>
      </Section>
    </div>
  )
}
