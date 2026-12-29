import { Link } from '../components/Link'
import { Tipoff } from '../components/GameParts'
import { Ago, Load, Segments, TeamSelect, Title } from '../components/Page'
import { Logo, PlayerName } from '../components/teams'
import { fullDay, tipoffMoment, useToday } from '../lib/dates'
import { useFavourites } from '../lib/favourites'
import { lastAndNext } from '../lib/games'
import { injuryName, statusName, timing, type Timing } from '../lib/injuries'
import { useLeague } from '../lib/league'
import { useParamState } from '../lib/params'
import { useInjuries, useMeta, usePlayers, useSchedule, useTeams, type Game, type Injury, type Team } from '../lib/query'
import { one } from '../lib/text'

const VIEWS = [{ value: 'favourites', label: 'Favourites' }, { value: 'tonight', label: 'Playing tonight' }, { value: 'all', label: 'All' }] as const
type View = (typeof VIEWS)[number]['value']

const ROTATION = 10 // points a game. Below this, a name is drawn quieter.

interface Listed {
  injury: Injury
  points: number | null
  timing: Timing
}

interface TeamList {
  team: Team
  players: Listed[]
  tonight?: Game
}

function reason({ injury, timing: { kind } }: Listed) {
  if (!injury.return_date || kind === 'unknown') return undefined
  if (kind === 'season') return 'Not expected back this season'
  return `${kind === 'review' ? 'Next chance to play is' : 'Estimated return'} ${fullDay(injury.return_date)}`
}

function Player({ listed }: { listed: Listed }) {
  const { injury, points, timing: { text, kind } } = listed
  const status = statusName(injury.status)
  return (
    <li className={points !== null && points >= ROTATION ? undefined : 'minor'}>
      <div>
        <p className="absent"><PlayerName id={injury.player_id}>{injury.player_name}</PlayerName>
          <span className="points">{points === null ? 'Yet to play' : <><b>{one(points)}</b> PPG</>}</span></p>
        <p className="muted">{injuryName(injury.injury)}</p>
      </div>
      <div className={`back-when ${kind}`}>
        <b title={reason(listed)}>{text}</b>
        {kind !== 'season' && <span className={`pill${injury.status === 'Out' ? ' out' : ''}`}>{status}</span>}
      </div>
    </li>
  )
}

function TeamReport({ report: { team, players, tonight }, names }: { report: TeamList; names: ReadonlyMap<number, string> }) {
  const home = tonight?.home_id === team.team_id
  return (
    <section className="card team-report">
      <div className="report-head">
        <h3><Link className="cell-team" to={`/teams/${team.team_id}`}><Logo team={team} size={28} /><span className="name">{team.full_name}</span></Link></h3>
        {tonight && (
          <span className="muted">{home ? 'vs' : 'at'} {names.get(home ? tonight.away_id : tonight.home_id)}, {tonight.state === 'in' ? 'live now' : <Tipoff game={tonight} withDate={false} />}</span>
        )}
      </div>
      {players.length ? <ul>{players.map((p) => <Player key={p.injury.player_name} listed={p} />)}</ul> : <p className="muted no-one">No one is listed.</p>}
    </section>
  )
}

export const Injuries = () => (useLeague().injuries ? <Report /> : <NoReports />)

/** No feed covers who is injured across Division I. */
function NoReports() {
  return (
    <div className="stack-md">
      <Title>Availability</Title>
      <div className="card explain">
        <h2>College injury reports are not available</h2>
        <p>NBA teams must publish who is out before every game. There is no such rule across college basketball. Some conferences ask for reports, but no single source covers all of Division I, so any list here would be missing most teams.</p>
        <p>This also means win chances do not account for injured players. To see who has been playing, open a team and look at its games and averages.</p>
        <p><Link className="text-link" to="/teams">Find a team</Link></p>
      </div>
    </div>
  )
}

function Report() {
  const [params, change] = useParamState()
  const today = useToday()
  const favourites = useFavourites()
  const chosen = params.get('team') ?? ''
  const view = VIEWS.find((v) => v.value === params.get('show'))?.value ?? 'all'
  return (
    <div className="stack-md">
      <Title>Availability</Title>
      <Load queries={[useTeams(), useInjuries(), usePlayers(), useSchedule(), useMeta()]}>
        {(teams, injuries, averages, games, meta) => {
          const points = new Map(averages.map((p) => [p.player_id, p.stats.PPG ?? null]))
          const names = new Map(teams.map((t) => [t.team_id, t.name]))
          const reports = teams.map((team): TeamList => {
            const { next } = lastAndNext(games, team.team_id, today)
            const upcoming = games.filter((g) => g.game_date >= today && !g.final && (g.home_id === team.team_id || g.away_id === team.team_id)).slice(0, 2).map((g) => g.game_date)
            return {
              team,
              tonight: next?.game_date === today ? next : undefined,
              // The biggest scorers first, then those who have not played.
              players: injuries.filter((i) => i.team_id === team.team_id)
                .map((injury) => ({ injury, points: points.get(injury.player_id ?? 0) ?? null, timing: timing(injury, today, meta.season, upcoming) }))
                .sort((a, b) => (b.points ?? -1) - (a.points ?? -1)),
            }
          })
          const starts = (r: TeamList) => tipoffMoment(r.tonight!.tipoff_et).getTime()
          const mine = reports.filter((r) => favourites.has(r.team.team_id))
          // Opponents sit together, in the order the games start.
          const tonight = reports.filter((r) => r.tonight).sort((a, b) => starts(a) - starts(b) || a.tonight!.game_id - b.tonight!.game_id)
          const team = reports.find((r) => String(r.team.team_id) === chosen)
          const rest = reports.filter((r) => !r.tonight && !mine.includes(r))
          const groups = team ? [{ title: '', list: [team] }]
            : view === 'favourites' ? [{ title: '', list: mine }]
            : view === 'tonight' ? [{ title: '', list: tonight }]
            : [
                { title: 'Favourites', list: mine },
                { title: 'Playing tonight', list: tonight.filter((r) => !mine.includes(r)) },
                { title: 'Other teams', list: rest.filter((r) => r.players.length) },
              ]
          const clear = view === 'all' && !team ? rest.filter((r) => !r.players.length) : []
          return (
            <>
              <p className="muted updated-note">Updated <Ago iso={meta.injuries_updated} /></p>
              <div className="filters">
                <Segments<View | ''> label="Teams shown" options={VIEWS} value={team ? '' : view} onChange={(v) => change({ show: v === 'all' ? null : v, team: null }, true)} />
                <TeamSelect teams={teams} value={team ? chosen : ''} onChange={(id) => change({ team: id, show: null }, true)} />
              </div>
              {groups.filter((g) => g.list.length).map((g) => (
                <section key={g.title} className="report-group">
                  <h2 className={g.title ? undefined : 'visually-hidden'}>{g.title || 'Teams'}</h2>
                  <div className="reports">{g.list.map((r) => <TeamReport key={r.team.team_id} report={r} names={names} />)}</div>
                </section>
              ))}
              {!team && view === 'favourites' && !mine.length && <p className="muted">You have no favourites yet. <Link className="text-link" to="/teams">Choose some teams</Link></p>}
              {!team && view === 'tonight' && !tonight.length && <p className="muted">No teams are still to play today.</p>}
              {clear.length > 0 && <p className="note">No one is listed for the {clear.map((r) => r.team.name).join(', ')}.</p>}
              <p className="note">
                “Reassessed” means the date is only the player’s next chance to play, one of the team’s next two games, when their status is looked at again. Other times are ESPN’s estimates of a return.
              </p>
            </>
          )
        }}
      </Load>
    </div>
  )
}
