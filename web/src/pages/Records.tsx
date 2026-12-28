import { Link } from 'react-router'
import { Load, Segments, Title, useTeamMap, type TeamMap } from '../components/Page'
import { Logo, PlayerName } from '../components/teams'
import { useParamState } from '../lib/params'
import { useRecords, type Ranking } from '../lib/query'

const SIZES = [{ value: '5', label: 'Top 5' }, { value: '10', label: 'Top 10' }] as const
type Size = (typeof SIZES)[number]['value']

function RankingCard({ ranking, size, teams }: { ranking: Ranking; size: Size; teams: TeamMap }) {
  const rows = ranking.rows.slice(0, Number(size))
  const tied = ranking.tied_after[size] ?? 0
  return (
    <section className="card ranking">
      <h2>{ranking.title}</h2>
      <ol>
        {rows.map((row, i) => (
          <li key={i} className={row.rank === 1 ? 'first' : undefined}>
            <span className="rank">{row.rank}</span>
            <Logo team={teams.get(row.team_id ?? 0)} size={28} />
            <div>
              {row.links_to_team ? <Link className="name" to={`/teams/${row.team_id}`}>{row.name}</Link> : <PlayerName id={row.player_id}>{row.name}</PlayerName>}
              <p className="muted">{row.note}</p>
            </div>
            <b>{row.value}</b>
          </li>
        ))}
      </ol>
      {tied > 0 && <p className="note">{tied} more tied at No. {rows.at(-1)?.rank}</p>}
    </section>
  )
}

export function Records() {
  const [params, change] = useParamState()
  const teams = useTeamMap()
  const size: Size = params.get('size') === '10' ? '10' : '5'
  return (
    <div className="stack-md">
      <Title>Records</Title>
      <Load queries={[useRecords()]}>
        {(views) => {
          const view = views.find((v) => v.key === params.get('view')) ?? views[0]
          if (!view) return null
          return (
            <>
              <div className="filters">
                <Segments label="Category" options={views.map((v) => ({ value: v.key, label: v.label }))} value={view.key} onChange={(v) => change({ view: v })} />
                <Segments<Size> label="Show" options={SIZES} value={size} onChange={(v) => change({ size: v === '5' ? null : v }, true)} />
              </div>
              <div className="rankings">{view.rankings.map((r) => <RankingCard key={r.title} ranking={r} {...{ size, teams }} />)}</div>
              <p className="note">{view.note}</p>
            </>
          )
        }}
      </Load>
    </div>
  )
}
