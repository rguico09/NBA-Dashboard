import type { CSSProperties } from 'react'
import { Link } from './Link'
import { franchises, lastTitle, sortFranchises, winRate, type FinalsTrip, type Franchise, type Sort } from '../lib/champions'
import { useMedia } from '../lib/media'
import { useLeague, type League } from '../lib/league'
import type { History } from '../lib/query'
import type { TeamMap } from './Page'
import { Crest, Logo, teamColor } from './teams'

interface Span { first: number; latest: number }

const place = (year: number, { first, latest }: Span) => `${((year - first) / (latest - first)) * 100}%`

function decades({ first, latest }: Span) {
  const years = []
  for (let year = Math.ceil(first / 10) * 10; year <= latest; year += 10) years.push(year)
  return years
}

const result = (trip: FinalsTrip, the: string) => `${trip.won ? 'Beat' : 'Lost to'} ${the}${trip.opponent} ${trip.score}${trip.vacated ? ', title later vacated' : ''}`
const mark = (trip: FinalsTrip) => `dot${trip.won ? '' : ' lost'}${trip.badge ? ' former' : ''}`

/** The years as dots on an axis shared by every team. Each opens its season, unless the dots are too small to press. */
function Timeline({ finals, span, links }: { finals: FinalsTrip[]; span: Span; links: boolean }) {
  const { the } = useLeague()
  return (
    <div className="timeline">
      {decades(span).map((year) => <i key={year} style={{ left: place(year, span) }} />)}
      {links
        ? (
          <ol>
            {finals.map((trip) => (
              <li key={trip.season} style={{ '--x': place(trip.season, span) } as CSSProperties}>
                <Link to={`?season=${trip.season}`}>
                  <span className={mark(trip)} />
                  <span className="dot-tip">
                    <b>{trip.season}</b> <span>{result(trip, the)}</span>
                    {trip.badge && <span className="muted"> as the {trip.name}</span>}
                  </span>
                </Link>
              </li>
            ))}
          </ol>
        )
        : <div aria-hidden>{finals.map((trip) => <span key={trip.season} className="spot" style={{ '--x': place(trip.season, span) } as CSSProperties}><span className={mark(trip)} /></span>)}</div>}
    </div>
  )
}

/** The same years as links large enough for a finger, newest first. */
function Years({ label, finals }: { label: string; finals: FinalsTrip[] }) {
  const { the } = useLeague()
  if (!finals.length) return null
  return (
    <div className="year-list">
      <span className="muted">{label}</span>
      <ul>
        {finals.toReversed().map((trip) => (
          <li key={trip.season}>
            <Link to={`?season=${trip.season}`}>
              {trip.season}{trip.badge && <small className="muted" aria-hidden> {trip.badge}</small>}
              <span className="visually-hidden">: {result(trip, the)}{trip.badge && ` as the ${trip.name}`}</span>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  )
}

/** What the Finals record is about, or the number the list is sorted by. */
function caption(franchise: Franchise, sort: Sort, { finals }: League) {
  if (sort === 'finals') return `${franchise.finals.length} ${franchise.finals.length === 1 ? finals.many.replace(/games$/, 'game') : finals.many}`
  if (sort === 'rate') return `${Math.round(winRate(franchise) * 100)}% won`
  if (sort === 'recent' && franchise.titles) return `Last ${lastTitle(franchise)}`
  return `in ${finals.many}`
}

function Row({ franchise, teams, span, sort, dotLinks }: { franchise: Franchise; teams: TeamMap; span: Span; sort: Sort; dotLinks: boolean }) {
  const { titles, finals } = franchise
  const team = teams.get(franchise.team_id ?? 0)
  const league = useLeague()
  const lost = finals.filter((trip) => !trip.won).length
  return (
    <li className="title-row" style={teamColor(team)}>
      <div className="title-team">
        <Crest team={team} badge={franchise.badge} size={34} />
        <div className="who">
          {team ? <Link className="name" to={`/teams/${team.team_id}`}>{team.full_name}</Link> : <span className="name">{franchise.name}</span>}
          {!team && <p className="muted">{league.finals.folded}</p>}
        </div>
      </div>
      <p className="title-count">
        {titles > 0 && <b>{titles}<span className="visually-hidden"> {titles === 1 ? 'title' : 'titles'}, </span></b>}
        <span><strong>{titles}–{lost}</strong> <span className="muted">{caption(franchise, sort, league)}</span></span>
      </p>
      <Timeline finals={finals} span={span} links={dotLinks} />
      {!dotLinks && <div className="year-lists"><Years label="Won" finals={finals.filter((t) => t.won)} /><Years label="Lost" finals={finals.filter((t) => !t.won)} /></div>}
    </li>
  )
}

export function TitlesByTeam({ data, teams, sort }: { data: History; teams: TeamMap; sort: Sort }) {
  // On narrow and touch screens the dots are too small to press, so a list of years does that job.
  const dotLinks = !useMedia('(max-width: 999px), (hover: none)')
  const league = useLeague()
  const ncaa = league.key === 'ncaa'
  const years = data.seasons.map((s) => s.season)
  const span = { first: Math.min(...years), latest: Math.max(...years) }
  const all = franchises(data.seasons)
  const reached = new Set(all.map((f) => f.team_id))
  const never = [...teams.values()].filter((t) => !reached.has(t.team_id))
  const row = (f: Franchise) => <Row key={f.team_id ?? f.name} franchise={f} {...{ teams, span, sort, dotLinks }} />
  return (
    <div className="titles">
      <p className="dot-key muted">
        <span><span className="dot" /> Won</span>
        <span><span className="dot lost" /> Lost in {league.finals.the}</span>
        {!ncaa && <span><span className="dot former" /><span className="dot former lost" /> Under a former name</span>}
      </p>
      <div className="title-axis muted" aria-hidden>
        <div className="timeline">{decades(span).map((year) => <span key={year} style={{ left: place(year, span) }}>{year}</span>)}</div>
      </div>
      <ul>{sortFranchises(all.filter((f) => f.titles), sort).map(row)}</ul>
      <section className="untitled">
        <h2>No title</h2>
        <ul>{sortFranchises(all.filter((f) => !f.titles), 'finals').map(row)}</ul>
        {!ncaa && <div className="never">
          <span className="muted">Never reached the Finals</span>
          <ul>{never.map((t) => <li key={t.team_id}><Link className="cell-team" to={`/teams/${t.team_id}`}><Logo team={t} /><span className="name">{t.name}</span></Link></li>)}</ul>
        </div>}
      </section>
      <p className="note">{ncaa ? 'Titles the NCAA later vacated are shown but not counted.' : 'Titles won before a team moved or changed names count toward today’s team.'}</p>
    </div>
  )
}
