import { Link } from 'react-router'
import { Load, Segments, Title } from '../components/Page'
import { Table, type Column } from '../components/Table'
import { Logo } from '../components/teams'
import { useParamState } from '../lib/params'
import { useTeams, type Team } from '../lib/query'
import { dashed } from '../lib/text'

const VIEWS = [{ value: 'East', label: 'East' }, { value: 'West', label: 'West' }, { value: 'League', label: 'League' }] as const
type View = (typeof VIEWS)[number]['value']

function columns(league: boolean, places: Map<number, number>): Column<Team>[] {
  const plain = (label: string, key: keyof Team, help: string): Column<Team> => ({ key, label, help, cell: (t) => dashed(String(t[key] ?? '–')) })
  return [
    {
      key: 'team', label: 'Team', left: true,
      cell: (t) => (
        <Link className="cell-team" to={`/teams/${t.team_id}`}>
          <span className="rank">{places.get(t.team_id)}</span><Logo team={t} />
          <span className="name"><span className="full">{t.full_name}</span><span className="short">{t.name}</span></span>
        </Link>
      ),
    },
    plain('W', 'wins', 'Wins'), plain('L', 'losses', 'Losses'),
    { key: 'pct', label: 'PCT', help: 'Winning percentage', cell: (t) => t.pct.toFixed(3).replace(/^0/, '') },
    // Games behind is measured within a conference, so the league view shows the conference instead.
    league ? plain('Conf', 'conference', 'Conference') : plain('GB', 'games_behind', 'Games behind first place'),
    plain('L10', 'last_ten', 'Record in the last 10 games'), plain('Streak', 'streak', 'Current winning (W) or losing (L) streak'),
    plain('Home', 'home', 'Record at home'), plain('Road', 'road', 'Record on the road'),
    plain('v Conf', 'conf_record', 'Record against own conference'),
  ]
}

export function Standings() {
  const [params, change] = useParamState()
  const view = VIEWS.find((v) => v.value === params.get('view'))?.value ?? 'East'
  const league = view === 'League'
  return (
    <div className="stack-md">
      <Title>Standings</Title>
      <Segments<View> label="Conference" options={VIEWS} value={view} onChange={(v) => change({ view: v === 'East' ? null : v }, true)} />
      <Load queries={[useTeams()]}>
        {(teams) => {
          const rows = league
            ? [...teams].sort((a, b) => b.pct - a.pct || b.wins - a.wins)
            : teams.filter((t) => t.conference === view).sort((a, b) => a.seed - b.seed)
          const places = new Map(rows.map((t, i) => [t.team_id, league ? i + 1 : t.seed]))
          return (
            <Table label={`${view} standings`} columns={columns(league, places)} rows={rows} rowKey={(t) => t.team_id}
              rowClass={(t) => (league ? undefined : t.seed <= 6 ? 'playoff' : t.seed <= 10 ? 'playin' : undefined)} />
          )
        }}
      </Load>
      {!league && (
        <p className="key"><span><i className="playoff" />Seeds 1–6: playoffs</span><span><i className="playin" />Seeds 7–10: play-in</span></p>
      )}
      <Link className="text-link" to="/bracket">See the playoff bracket</Link>
    </div>
  )
}
