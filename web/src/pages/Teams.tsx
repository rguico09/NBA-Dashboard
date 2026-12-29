import { useState } from 'react'
import { Link } from '../components/Link'
import { Tipoff } from '../components/GameParts'
import { Load, Segments, Title, useTeamMap, type TeamMap } from '../components/Page'
import { Logo, Rank, record, StarButton, teamColor } from '../components/teams'
import { useToday } from '../lib/dates'
import { useFavourites } from '../lib/favourites'
import { lastAndNext } from '../lib/games'
import { useLeague } from '../lib/league'
import { useParamState } from '../lib/params'
import { useSchedule, useTeams, type Game, type Team } from '../lib/query'
import { plain } from '../lib/text'

const CONFERENCES = [{ value: '', label: 'All' }, { value: 'East', label: 'East' }, { value: 'West', label: 'West' }]

function NextGame({ game, team, teams }: { game: Game; team: Team; teams: TeamMap }) {
  const ncaa = useLeague().key === 'ncaa'
  const home = game.home_id === team.team_id
  const opponent = `${home || (ncaa && game.neutral) ? 'vs' : 'at'} ${teams.get(home ? game.away_id : game.home_id)?.abbreviation ?? ''}`
  const live = game.state === 'in'
  return (
    <span className="team-next">
      <span className={live ? 'live' : undefined}>{live ? 'Live' : 'Next'} {opponent}</span>
      <span className="muted">{live ? game.detail : <Tipoff game={game} />}</span>
    </span>
  )
}

export function Teams() {
  const ncaa = useLeague().key === 'ncaa'
  const [params, change] = useParamState()
  const [search, setSearch] = useState('')
  const favourites = useFavourites()
  const today = useToday()
  const byId = useTeamMap()
  // The page does not wait for the games, which only add each team's next one.
  const { data: games = [] } = useSchedule()
  const group = params.get('group') ?? ''

  const cards = (teams: Team[], size: number) => (
    <ul className="team-grid">
      {teams.map((team) => {
        const { next } = lastAndNext(games, team.team_id, today)
        return (
          <li key={team.team_id} className="starred">
            <Link className="card team" style={teamColor(team)} to={`/teams/${team.team_id}`}>
              <Logo team={team} size={size} />
              <span className="team-who">
                <b className="name"><Rank team={team} /><span className="full">{team.full_name}</span><span className="short">{team.name}</span></b>
                <span className="record">{record(team)}</span> <span className="muted">· No. {team.seed}<span className="side-name"> {team.conference}</span></span>
              </span>
              {next && <NextGame game={next} team={team} teams={byId} />}
            </Link>
            <StarButton team={team} />
          </li>
        )
      })}
    </ul>
  )

  return (
    <div className="stack-md">
      <Title>Teams</Title>
      <Load queries={[useTeams()]}
        skeleton={<div className="team-grid">{Array.from({ length: 15 }, (_, i) => <div key={i} className="skeleton team-shape" />)}</div>}>
        {(teams) => {
          // Links saved when divisions had their own filter still open the right conference.
          const conference = !group ? '' : teams.find((t) => t.conference === group || t.division === group)?.conference ?? ''
          const words = plain(search).trim()
          const shown = teams.filter((t) => (!conference || t.conference === conference) && plain(`${t.full_name} ${t.abbreviation}`).includes(words))
          const pinned = shown.filter((t) => favourites.has(t.team_id))
          const rest = shown.filter((t) => !favourites.has(t.team_id))
          // East before West, then by name.
          const part = (t: Team) => (ncaa ? t.conference_name : t.division)
          const divisions = [...new Map(rest.map((t) => [part(t), ncaa ? '' : t.conference]))].sort(([a, x], [b, y]) => x.localeCompare(y) || a.localeCompare(b))
          return (
            <>
              <div className="filters">
                {ncaa ? (
                  <label className="field">
                    <span className="visually-hidden">Conference</span>
                    <select value={conference} onChange={(event) => change({ group: event.target.value }, true)}>
                      <option value="">All conferences</option>
                      {[...new Map(teams.map((t) => [t.conference, t.conference_name]))].sort(([, a], [, b]) => a.localeCompare(b))
                        .map(([short, name]) => <option key={short} value={short}>{name}</option>)}
                    </select>
                  </label>
                ) : <Segments label="Conference" options={CONFERENCES} value={conference} onChange={(value) => change({ group: value }, true)} />}
                <input className="team-search" type="search" placeholder="Find a team" aria-label="Find a team" value={search} onChange={(event) => setSearch(event.target.value)} />
              </div>
              {pinned.length > 0 && <section className="pinned"><h2>Favourites</h2>{cards(pinned, 56)}</section>}
              {divisions.length > 0 && (
                <div className={`divisions${ncaa ? ' many' : ''}`}>
                  {divisions.map(([division, side]) => (
                    <section key={division}>
                      <h2>{division}{!conference && <span className="muted">{side}</span>}</h2>
                      {cards(rest.filter((t) => part(t) === division), 44)}
                    </section>
                  ))}
                </div>
              )}
              {!shown.length && (
                <div>
                  <p className="muted">No team{conference && ` in ${ncaa ? conference : `the ${conference}`}`} matches “{search.trim()}”.</p>
                  <button className="text-link" onClick={() => { setSearch(''); change({ group: null }, true) }}>Show all teams</button>
                </div>
              )}
            </>
          )
        }}
      </Load>
    </div>
  )
}
