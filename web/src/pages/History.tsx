import { ChevronLeft, ChevronRight } from 'lucide-react'
import { Link } from 'react-router'
import { Load, Section, Segments, Title, useTeamMap, type TeamMap } from '../components/Page'
import { Table, type Column } from '../components/Table'
import { Logo, PlayerName, teamColor } from '../components/teams'
import { useParamState } from '../lib/params'
import { useHistory, useTeams, type Award, type History as HistoryData, type HistorySeason } from '../lib/query'

const VIEWS = [{ value: 'season', label: 'By season' }, { value: 'champions', label: 'Champions' }, { value: 'titles', label: 'Titles by team' }] as const
type View = (typeof VIEWS)[number]['value']

function AwardCards({ awards, teams }: { awards: Award[]; teams: TeamMap }) {
  if (!awards.length) return <p className="muted">None of these awards existed yet.</p>
  return (
    <div className="games">
      {awards.map((award) => (
        <div className="card award" key={award.key}>
          <h3 className="muted">{award.title}{award.winners.length > 1 && ' (shared)'}</h3>
          {award.winners.map((w) => (
            <div key={w.name} className="award-winner">
              <Logo team={teams.get(w.team_id ?? 0)} size={32} />
              <div><PlayerName id={w.player_id}>{w.name}</PlayerName><p className="muted">{w.team}</p>{w.detail && <p className="muted">{w.detail}</p>}</div>
            </div>
          ))}
        </div>
      ))}
    </div>
  )
}

function SeasonView({ data, season, teams, onSeason }: { data: HistoryData; season: HistorySeason; teams: TeamMap; onSeason: (season: number) => void }) {
  const years = data.seasons.map((s) => s.season) // newest first
  const index = years.indexOf(season.season)
  const { champion, runner_up: runnerUp } = season
  const step = (to: number | undefined, label: string, icon: React.ReactNode) => (
    <button className="icon-button" aria-label={label} disabled={to === undefined} onClick={() => to !== undefined && onSeason(to)}>{icon}</button>
  )
  return (
    <>
      <div className="season-nav">
        {step(years[index + 1], 'Previous season', <ChevronLeft aria-hidden />)}
        <select aria-label="Season" value={season.season} onChange={(event) => onSeason(Number(event.target.value))}>
          {data.seasons.map((s) => <option key={s.season} value={s.season}>{s.label}</option>)}
        </select>
        {step(years[index - 1], 'Next season', <ChevronRight aria-hidden />)}
      </div>
      <div className="card glow hero champion" style={teamColor(teams.get(champion.team_id ?? 0))}>
        <Logo team={teams.get(champion.team_id ?? 0)} size={76} />
        <div>
          <p className="tag">{season.label} champions</p>
          <h2>{champion.name}</h2>
          <p>{season.title_number === 1 ? 'First title in franchise history' : `Franchise title No. ${season.title_number}`}</p>
          <p className="muted">No. {champion.seed} seed · Coach {champion.coach}</p>
        </div>
        <div className="final">
          <b>{season.wins}–{season.losses}</b>
          <p>over the {runnerUp.name}</p>
          <p className="muted">No. {runnerUp.seed} seed · Coach {runnerUp.coach}</p>
        </div>
      </div>
      {season.note && <p className="muted">{season.note}</p>}
      <Section title="Awards"><AwardCards awards={season.awards} teams={teams} /></Section>
      <Section title="Statistical leaders">
        <AwardCards awards={season.leaders} teams={teams} />
        {season.season < 1970 && <p className="note">Before 1969-70, leaders were decided by season totals, not per-game averages.</p>}
      </Section>
    </>
  )
}

function Champions({ data, teams }: { data: HistoryData; teams: TeamMap }) {
  const person = (key: string, label: string): Column<HistorySeason> => ({
    key, label, left: true,
    cell: (s) => s.awards.find((a) => a.key === key)?.winners.map((w) => <PlayerName key={w.name} id={w.player_id}>{w.name}</PlayerName>) ?? '–',
  })
  const columns: Column<HistorySeason>[] = [
    { key: 'season', label: 'Season', left: true, cell: (s) => <Link className="name" to={`?season=${s.season}`}>{s.label}</Link> },
    { key: 'champion', label: 'Champion', left: true, cell: (s) => <span className="cell-team"><Logo team={teams.get(s.champion.team_id ?? 0)} /><span className="name">{s.champion.name}</span></span> },
    { key: 'result', label: 'Finals', cell: (s) => `${s.wins}–${s.losses}` },
    { key: 'runner', label: 'Runner-up', left: true, cell: (s) => s.runner_up.name },
    person('Finals MVP', 'Finals MVP'), person('MVP', 'MVP'),
  ]
  return <Section title="All champions" note="Select a season to see its awards and leaders."><Table label="All champions" columns={columns} rows={data.seasons} rowKey={(s) => s.season} /></Section>
}

function Titles({ data, teams }: { data: HistoryData; teams: TeamMap }) {
  const columns: Column<HistoryData['titles'][number]>[] = [
    {
      key: 'team', label: 'Team', left: true,
      cell: (t) => {
        const team = teams.get(t.team_id ?? 0)
        return team
          ? <Link className="cell-team" to={`/teams/${team.team_id}`}><Logo team={team} /><span className="name"><span className="full">{t.name}</span><span className="short">{team.name}</span></span></Link>
          : <span className="name">{t.name}</span>
      },
    },
    { key: 'titles', label: 'Titles', cell: (t) => t.titles },
    { key: 'finals', label: 'Finals', help: 'Finals appearances', cell: (t) => t.appearances },
    { key: 'years', label: 'Years won', left: true, cell: (t) => <span className="years">{t.years_won.map((y) => <Link key={y} to={`?season=${y}`}>{y}</Link>)}</span> },
  ]
  return (
    <Section title="Titles by team">
      <Table label="Titles by team" columns={columns} rows={data.titles} rowKey={(t) => t.name} />
      <p className="note">
        Titles won before a team moved or changed names count toward today’s team. Still waiting for a first title: {data.waiting.map((id) => teams.get(id)?.full_name).join(', ')}.
      </p>
    </Section>
  )
}

export function History() {
  const [params, change] = useParamState()
  const teams = useTeamMap()
  const view = VIEWS.find((v) => v.value === params.get('view'))?.value ?? 'season'
  return (
    <div className="stack-md">
      <Title>History</Title>
      <Segments<View> label="View" options={VIEWS} value={view} onChange={(v) => change({ view: v === 'season' ? null : v })} />
      <Load queries={[useHistory(), useTeams()]}>
        {(data, _teams) => {
          const season = data.seasons.find((s) => String(s.season) === params.get('season')) ?? data.seasons[0]
          if (view === 'champions') return <Champions {...{ data, teams }} />
          if (view === 'titles') return <Titles {...{ data, teams }} />
          return season && <SeasonView {...{ data, season, teams }} onSeason={(s) => change({ season: s }, true)} />
        }}
      </Load>
      <p className="note">Source: Wikipedia’s lists of NBA champions, award winners and season leaders. Logos are each franchise’s current one; team and player names are from the time.</p>
    </div>
  )
}
