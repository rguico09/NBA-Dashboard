import { Link } from 'react-router'
import { Load, TeamSelect, Title } from '../components/Page'
import { Logo, PlayerName } from '../components/teams'
import { shortDay } from '../lib/dates'
import { useParamState } from '../lib/params'
import { useInjuries, useTeams } from '../lib/query'

export function Injuries() {
  const [params, change] = useParamState()
  const chosen = params.get('team') ?? ''
  return (
    <div className="stack-md">
      <Title>Injury report</Title>
      <Load queries={[useTeams(), useInjuries()]}>
        {(teams, injuries) => {
          const shown = teams.filter((t) => !chosen || String(t.team_id) === chosen)
            .map((team) => ({ team, players: injuries.filter((i) => i.team_id === team.team_id) }))
            .filter(({ players }) => players.length)
          return (
            <>
              <div className="filters"><TeamSelect teams={teams} value={chosen} onChange={(id) => change({ team: id }, true)} /></div>
              {!shown.length && <p className="muted">No injuries reported.</p>}
              <div className="masonry">
                {shown.map(({ team, players }) => (
                  <section key={team.team_id} className="card injuries">
                    <h2><Link className="cell-team" to={`/teams/${team.team_id}`}><Logo team={team} size={28} />{team.full_name}</Link></h2>
                    <ul>
                      {players.map((p) => {
                        const back = /^\d{4}-\d{2}-\d{2}$/.test(p.return_date ?? '') ? `Expected back ${shortDay(p.return_date!)}` : ''
                        return (
                          <li key={p.player_name}>
                            <p><PlayerName id={p.player_id}>{p.player_name}</PlayerName><span className={`end ${p.status === 'Out' ? 'loss' : 'maple'}`}>{p.status}</span></p>
                            <p className="muted">{[p.injury, back].filter(Boolean).join(' · ')}</p>
                          </li>
                        )
                      })}
                    </ul>
                  </section>
                ))}
              </div>
            </>
          )
        }}
      </Load>
    </div>
  )
}
