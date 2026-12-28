import { Link } from 'react-router'
import { Load, Title, useTeamMap } from '../components/Page'
import { PlayerPicker } from '../components/PlayerPicker'
import { useParamState } from '../lib/params'
import { useLeaders, usePlayers, type PlayerAverages } from '../lib/query'
import { MEANINGS, one, STATS } from '../lib/text'

function Row({ stat, a, b }: { stat: string; a: number | null; b: number | null }) {
  const lowerWins = stat === 'TOPG'
  const known = a !== null && b !== null && stat !== 'GP' && a !== b
  const best = known ? ((a > b) !== lowerWins ? 'a' : 'b') : null
  const top = Math.max(a ?? 0, b ?? 0) || 1
  const show = (value: number | null) => (stat === 'GP' ? value : one(value))
  const bar = (value: number | null, side: 'a' | 'b') => (
    <td className={`bar ${side}${best === side ? ' best' : ''}`} aria-hidden><i style={{ width: `${(100 * (value ?? 0)) / top}%` }} /></td>
  )
  return (
    <tr>
      <td className={best === 'a' ? 'value best' : 'value'}>{show(a)}</td>{bar(a, 'a')}
      <th scope="row"><abbr title={MEANINGS[stat]}>{stat}</abbr></th>
      {bar(b, 'b')}<td className={best === 'b' ? 'value best' : 'value'}>{show(b)}</td>
    </tr>
  )
}

export function Compare() {
  const [params, change] = useParamState()
  const teams = useTeamMap()
  return (
    <div className="stack-md">
      <Title>Compare players</Title>
      <Load queries={[usePlayers(), useLeaders('PPG')]}>
        {(players, leaders) => {
          const asked = (key: string) => players.find((p) => String(p.player_id) === params.get(key))
          // The top scorers fill any empty place, without repeating a player.
          const other = (taken?: PlayerAverages) => [...leaders.players, ...players].find((p) => p.player_id !== taken?.player_id)
          const a = asked('a') ?? other(asked('b')), b = asked('b') ?? other(a)
          if (!a || !b) return <p className="muted">No players have appeared this season yet.</p>
          const value = (p: PlayerAverages, stat: string) => (stat === 'GP' ? p.gp : p.stats[stat] ?? null)
          return (
            <div className="compare">
              <div className="pickers">
                <PlayerPicker label="First player" current={a} {...{ players, teams }} onPick={(p) => change({ a: p.player_id, b: b.player_id }, true)} />
                <PlayerPicker label="Second player" current={b} {...{ players, teams }} onPick={(p) => change({ a: a.player_id, b: p.player_id }, true)} />
              </div>
              <table className="compare-table">
                <thead className="visually-hidden"><tr><th>{a.player_name}</th><td /><th>Stat</th><td /><th>{b.player_name}</th></tr></thead>
                <tbody>{['GP', ...STATS].map((stat) => <Row key={stat} stat={stat} a={value(a, stat)} b={value(b, stat)} />)}</tbody>
              </table>
              <p className="note">The brighter value is the better one. Fewer turnovers is better.</p>
              <div className="compare-links">
                <Link className="text-link" to={`/players/${a.player_id}`}>{a.player_name}</Link>
                <Link className="text-link" to={`/players/${b.player_id}`}>{b.player_name}</Link>
              </div>
            </div>
          )
        }}
      </Load>
    </div>
  )
}
