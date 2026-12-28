import { Link } from 'react-router'
import { Load, Segments, Title } from '../components/Page'
import { Logo, record, StarButton, teamColor } from '../components/teams'
import { useParamState } from '../lib/params'
import { useTeams } from '../lib/query'

const CONFERENCES = [{ value: '', label: 'All' }, { value: 'East', label: 'East' }, { value: 'West', label: 'West' }]

export function Teams() {
  const [params, change] = useParamState()
  const group = params.get('group') ?? ''
  return (
    <div className="stack-md">
      <Title>Teams</Title>
      <Load queries={[useTeams()]}>
        {(teams) => {
          const conference = teams.find((t) => t.conference === group || t.division === group)?.conference ?? ''
          const divisions = [...new Set(teams.filter((t) => t.conference === conference).map((t) => t.division))].sort()
          const shown = conference ? teams.filter((t) => t.conference === group || t.division === group) : teams
          return (
            <>
              <div className="filters">
                <Segments label="Conference" options={CONFERENCES} value={conference} onChange={(value) => change({ group: value }, true)} />
                {conference && (
                  <Segments label="Division" value={group} onChange={(value) => change({ group: value }, true)}
                    options={[{ value: conference, label: 'All divisions' }, ...divisions.map((d) => ({ value: d, label: d }))]} />
                )}
              </div>
              <ul className="team-grid">
                {shown.map((team) => (
                  <li key={team.team_id} className="starred">
                    <Link className="card team" style={teamColor(team)} to={`/teams/${team.team_id}`}>
                      <Logo team={team} size={44} />
                      <span><b className="name">{team.full_name}</b><span className="muted">{record(team)} · No. {team.seed} {team.conference}</span></span>
                    </Link>
                    <StarButton team={team} />
                  </li>
                ))}
              </ul>
            </>
          )
        }}
      </Load>
    </div>
  )
}
