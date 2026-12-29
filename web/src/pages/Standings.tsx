import { Star } from 'lucide-react'
import { Link } from '../components/Link'
import { Load, Segments, Title } from '../components/Page'
import { Table, type Column } from '../components/Table'
import { Logo, Rank, ResultBars, Streak } from '../components/teams'
import { shortDay } from '../lib/dates'
import { useFavourites } from '../lib/favourites'
import { lastTen, neutralSite, streakLength, winShare } from '../lib/games'
import { useLeague } from '../lib/league'
import { useParamState } from '../lib/params'
import { useSchedule, useTeams, type Game, type Team } from '../lib/query'
import { dashed, gamesBehind, signed } from '../lib/text'

const VIEWS = [{ value: 'East', label: 'East' }, { value: 'West', label: 'West' }, { value: 'League', label: 'League' }] as const
type View = (typeof VIEWS)[number]['value']

const TOP = 'Top 25'
const ALL = 'All'

const path = (team: Team) => `/teams/${team.team_id}`

function zone({ seed }: Team) {
  if (seed <= 6) return { name: 'playoffs', label: 'Playoffs' }
  return seed <= 10 ? { name: 'playin', label: 'Play-in' } : { name: 'outside' }
}

interface Details {
  ncaa: boolean
  /** Off when the table is itself the ranking. */
  showRank: boolean
  league: boolean
  places: Map<number, number>
  favourites: ReadonlySet<number>
  games: Game[]
  /** Teams with a game that counts as neither home nor road. */
  neutral: ReadonlySet<number>
}

function columns({ ncaa, showRank, league, places, favourites, games, neutral }: Details): Column<Team>[] {
  const split = (label: string, key: 'home' | 'road' | 'conf_record', help: string): Column<Team> => ({
    key, label, help, className: 'dim', sort: (t) => winShare(t[key]),
    cell: (t) => <>{dashed(t[key])}{key === 'road' && neutral.has(t.team_id) && <span className="mark">*</span>}</>,
  })
  const conference = split(ncaa ? 'Conf. W–L' : 'Conf', 'conf_record', 'Record against own conference')
  const all: Column<Team>[] = [
    { key: 'rank', label: '#', help: 'Rank', className: 'rank-cell', lowFirst: true, sort: (t) => places.get(t.team_id)!, cell: (t) => places.get(t.team_id) },
    {
      key: 'team', label: 'Team', left: true, className: 'team-cell', sort: (t) => t.full_name,
      cell: (t) => (
        <Link className="cell-team" to={path(t)}>
          <Logo team={t} />
          <span className="name">{showRank && <Rank team={t} />}<span className="full">{t.full_name}</span><span className="short">{t.name}</span></span>
          {favourites.has(t.team_id) && <Star size={13} role="img" aria-label="Favourite" />}
        </Link>
      ),
    },
    { key: 'wins', label: 'W', help: 'Wins', className: 'main', sort: (t) => t.wins, cell: (t) => t.wins },
    { key: 'losses', label: 'L', help: 'Losses', className: 'main', lowFirst: true, sort: (t) => t.losses, cell: (t) => t.losses },
    { key: 'pct', label: 'PCT', help: 'Winning percentage', className: 'main', sort: (t) => t.pct, cell: (t) => t.pct.toFixed(3).replace(/^0/, '') },
    // Games behind is measured within a conference, so the league view shows the conference instead.
    league
      ? { key: 'conference', label: ncaa ? 'Conf.' : 'East/West', help: 'Conference', sort: (t) => t.conference, cell: (t) => t.conference }
      : { key: 'behind', label: 'GB', help: 'Games behind first place', lowFirst: true, sort: (t) => Number(t.games_behind) || 0, cell: (t) => gamesBehind(t.games_behind) },
    { key: 'diff', label: 'Diff', help: 'Average points scored minus points allowed', sort: (t) => t.point_diff, cell: (t) => signed(t.point_diff) },
    {
      key: 'last_ten', label: 'L10', help: 'Last 10 games, most recent on the right', sort: (t) => winShare(t.last_ten),
      cell: (t) => <span className="form"><ResultBars results={lastTen(games, t.team_id)} /><span>{dashed(t.last_ten)}</span></span>,
    },
    { key: 'streak', label: 'Streak', help: 'Current winning (W) or losing (L) streak', sort: (t) => streakLength(t.streak), cell: (t) => <Streak team={t} /> },
    split('Home', 'home', 'Record at home'), split('Road', 'road', 'Record on the road'),
    conference,
  ]
  // A college conference is ordered by the games within it, so that record comes first.
  return ncaa && !league ? [...all.slice(0, 2), conference, ...all.slice(2, -1)] : all
}

/** Why some home and road records add up to less than the overall record. */
function NeutralNote({ games, teams }: { games: Game[]; teams: Team[] }) {
  const name = (id: number) => teams.find((t) => t.team_id === id)?.name
  const list = games.map((g) => `${name(g.away_id)} ${g.away_score}–${g.home_score} ${name(g.home_id)} in ${g.city} on ${shortDay(g.game_date)}`)
  return (
    <p className="footnote">* Neutral-site games count in the overall record, but not under Home or Road{list.length ? `: ${list.join('; ')}` : ''}.</p>
  )
}

/** Which college teams to show. */
function CollegeViews({ teams, value, onChange }: { teams: Team[]; value: string; onChange: (value: string) => void }) {
  const conferences = [...new Map(teams.map((t) => [t.conference, t.conference_name]))].sort(([, a], [, b]) => a.localeCompare(b))
  return (
    <label className="field standings-pick">
      <span className="visually-hidden">Teams shown</span>
      <select value={value} onChange={(event) => onChange(event.target.value)}>
        <option value={TOP}>AP Top 25</option>
        <option value={ALL}>All of Division I</option>
        <optgroup label="Conferences">{conferences.map(([short, name]) => <option key={short} value={short}>{name}</option>)}</optgroup>
      </select>
    </label>
  )
}

export function Standings() {
  const ncaa = useLeague().key === 'ncaa'
  const { data: colleges } = useTeams()
  const [params, change] = useParamState()
  const favourites = useFavourites()
  // The table does not wait for the games, which only add the last-10 bars and the footnote's details.
  const { data: games = [] } = useSchedule()
  const asked = params.get('view')
  const view = ncaa ? (asked === ALL || colleges?.some((t) => t.conference === asked) ? asked! : TOP) : VIEWS.find((v) => v.value === asked)?.value ?? 'East'
  const league = ncaa ? view === TOP || view === ALL : view === 'League'
  return (
    <div className="stack-md">
      <Title>Standings</Title>
      {ncaa
        ? colleges && <CollegeViews teams={colleges} value={view} onChange={(v) => change({ view: v === TOP ? null : v }, true)} />
        : <Segments<View> label="Conference" options={VIEWS} value={view as View} onChange={(v) => change({ view: v === 'East' ? null : v }, true)} />}
      <Load queries={[useTeams()]} skeleton={<div className="skeleton standings-shape" />}>
        {(teams) => {
          const rows = view === TOP ? teams.filter((t) => t.rank).sort((a, b) => a.rank! - b.rank!) : league
            ? [...teams].sort((a, b) => b.pct - a.pct || b.wins - a.wins)
            : teams.filter((t) => t.conference === view).sort((a, b) => a.seed - b.seed)
          const places = new Map(rows.map((t, i) => [t.team_id, view === TOP ? t.rank! : league ? i + 1 : t.seed]))
          const neutral = neutralSite(rows, games)
          return (
            <>
              <Table className="standings" label={`${view} standings`} rows={rows} rowKey={(t) => t.team_id} rowLink={path}
                columns={columns({ ncaa, showRank: view !== TOP, league, places, favourites, games, neutral: neutral.teamIds })}
                key={view} limit={ncaa ? 50 : undefined} sortedBy="rank" group={league || ncaa ? undefined : zone} />
              {neutral.teamIds.size > 0 && <NeutralNote games={neutral.games} teams={teams} />}
            </>
          )
        }}
      </Load>
      <Link className="text-link" to="/bracket">See the {ncaa ? 'tournament' : 'playoff'} bracket</Link>
    </div>
  )
}
