import { ChevronLeft, ChevronRight } from 'lucide-react'
import { useCallback, useLayoutEffect, type ReactNode } from 'react'
import { Link } from 'react-router'
import { Load, Section, Segments, Title, useTeamMap, type TeamMap } from '../components/Page'
import { Table, type Column } from '../components/Table'
import { Crest, Logo, PlayerName, teamColor } from '../components/teams'
import { useParamState } from '../lib/params'
import { seasonPages, SOURCES, wikipedia } from '../lib/wikipedia'
import { useHistory, useTeams, type Award, type History as HistoryData, type HistorySeason, type Winner } from '../lib/query'

const VIEWS = [{ value: 'season', label: 'By season' }, { value: 'champions', label: 'Champions' }, { value: 'titles', label: 'Titles by team' }] as const
type View = (typeof VIEWS)[number]['value']
const MAJOR = new Set(['MVP', 'Finals MVP'])

function Source({ page, children }: { page: string; children: string }) {
  return <a href={wikipedia(page)} target="_blank" rel="noreferrer">{children}</a>
}

/** A winner's name: their own page while they are playing, and Wikipedia's after that. */
function WinnerName({ winner }: { winner: Winner }) {
  return winner.player_id
    ? <PlayerName id={winner.player_id}>{winner.name}</PlayerName>
    : <a className="name" href={wikipedia(winner.page)} target="_blank" rel="noreferrer" title={`${winner.name} on Wikipedia`}>{winner.name}</a>
}

/** A team by the name it had at the time, linked to the franchise's page if it still exists. */
function TeamLink({ id, children }: { id: number | null; children: string }) {
  return id ? <Link className="name" to={`/teams/${id}`}>{children}</Link> : <span className="name">{children}</span>
}

function Person({ winner, teams, size }: { winner: Winner; teams: TeamMap; size: number }) {
  return (
    <>
      <Crest badge={winner.badge} team={teams.get(winner.team_id ?? 0)} size={size} />
      <div className="who"><WinnerName winner={winner} /><p className="muted"><TeamLink id={winner.team_id}>{winner.team}</TeamLink></p></div>
    </>
  )
}

/** "31.1 PPG" as a large number and a small label. */
function Stat({ detail, label }: { detail: string; label?: string }) {
  const [value, unit] = detail.split(' ')
  return <p className="stat"><b>{value}</b> <span className="muted">{label ?? unit ?? 'Record'}</span></p>
}

function AwardCard({ award, teams, major = false }: { award: Award; teams: TeamMap; major?: boolean }) {
  return (
    <div className={`card award${major ? ' glow major' : ''}`} style={major ? teamColor(teams.get(award.winners[0]?.team_id ?? 0)) : undefined}>
      <h3 className="muted">{award.title}{award.winners.length > 1 && ' (shared)'}</h3>
      {award.winners.map((w) => (
        <div key={w.name} className="award-winner">
          <Person winner={w} teams={teams} size={major ? 72 : 36} />
          <Stat detail={w.detail} label={award.key === 'Finals MVP' ? 'PPG in the Finals' : undefined} />
        </div>
      ))}
    </div>
  )
}

function Awards({ awards, teams }: { awards: Award[]; teams: TeamMap }) {
  if (!awards.length) return <p className="muted">None of these awards existed yet.</p>
  const major = awards.filter((a) => MAJOR.has(a.key))
  const others = awards.filter((a) => !MAJOR.has(a.key))
  return (
    <div className="stack">
      {major.length > 0 && <div className="majors">{major.map((a) => <AwardCard key={a.key} award={a} teams={teams} major />)}</div>}
      {others.length > 0 && <div className="awards">{others.map((a) => <AwardCard key={a.key} award={a} teams={teams} />)}</div>}
    </div>
  )
}

/** The number first, then who it belongs to. Players who tied share one. */
function Leader({ leader, teams }: { leader: Award; teams: TeamMap }) {
  return (
    <div className="card award leading">
      <Stat detail={leader.winners[0]?.detail ?? ''} label={`${leader.title.toLowerCase()} per game`} />
      <div>{leader.winners.map((w) => <div key={w.name} className="award-winner"><Person winner={w} teams={teams} size={36} /></div>)}</div>
    </div>
  )
}

/** Every game of the Finals in order, the champion's score first and its wins in its color. */
function FinalsGames({ season }: { season: HistorySeason }) {
  return (
    <ol className="finals-games" aria-label="Finals games">
      {season.games.map((g) => {
        const won = g.champion_score > g.runner_up_score
        const overtime = g.overtimes ? `${g.overtimes > 1 ? g.overtimes : ''}OT` : null
        const where = g.place && (g.place === 'home' ? 'Home' : 'Away')
        const side = won ? season.champion.name : season.runner_up.name
        const score = won ? `${g.champion_score}–${g.runner_up_score}` : `${g.runner_up_score}–${g.champion_score}`
        return (
          <li key={g.game} className={won ? 'won' : undefined} title={`${g.date}: ${side} won ${score}${overtime ? ` (${overtime})` : ''}`}>
            <span className="muted"><span className="long">Game </span><span className="brief">G</span>{g.game}</span>
            <b>{g.champion_score}–{g.runner_up_score}</b>
            <span className="muted">{[where, overtime].filter(Boolean).join(' · ') || g.date}</span>
          </li>
        )
      })}
    </ol>
  )
}

function SeasonPicker({ data, season, onSeason }: { data: HistoryData; season: HistorySeason; onSeason: (season: number) => void }) {
  const years = data.seasons.map((s) => s.season) // newest first
  const index = years.indexOf(season.season)
  const [older, newer] = [years[index + 1], years[index - 1]]
  // The left and right keys work from anywhere on the page, except where they already do something else.
  // A layout effect, so a key held down never reaches the listener of the season before.
  useLayoutEffect(() => {
    const press = (event: KeyboardEvent) => {
      const to = { ArrowLeft: older, ArrowRight: newer }[event.key]
      const busy = (event.target as HTMLElement).closest?.('input, select, textarea, dialog, .nav-group')
      if (to === undefined || busy || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return
      event.preventDefault()
      onSeason(to)
    }
    window.addEventListener('keydown', press)
    return () => window.removeEventListener('keydown', press)
  }, [older, newer, onSeason])
  const step = (to: number | undefined, label: string, key: string, icon: ReactNode) => (
    <button className="icon-button" aria-label={label} aria-keyshortcuts={key} title={`${label} (${key === 'ArrowLeft' ? '←' : '→'})`} disabled={to === undefined}
      onClick={() => to !== undefined && onSeason(to)}>{icon}</button>
  )
  return (
    <div className="season-nav">
      {step(older, 'Previous season', 'ArrowLeft', <ChevronLeft aria-hidden />)}
      <select aria-label="Season" value={season.season} onChange={(event) => onSeason(Number(event.target.value))}>
        {data.seasons.map((s) => <option key={s.season} value={s.season}>{s.label}</option>)}
      </select>
      {step(newer, 'Next season', 'ArrowRight', <ChevronRight aria-hidden />)}
    </div>
  )
}

function SeasonView({ season, teams }: { season: HistorySeason; teams: TeamMap }) {
  const { champion, runner_up: runnerUp } = season
  const pages = seasonPages(season.season)
  return (
    <>
      <div className="finals-result" style={teamColor(teams.get(champion.team_id ?? 0))}>
        <div className="card glow champion">
          <Crest badge={champion.badge} team={teams.get(champion.team_id ?? 0)} size={104} />
          <div className="who">
            <p className="tag">{season.label} champions</p>
            <h2><TeamLink id={champion.team_id}>{champion.name}</TeamLink></h2>
            <p>{season.title_number === 1 ? 'First title in franchise history' : `Franchise title No. ${season.title_number}`}</p>
            <p className="muted">No. {champion.seed} seed · Coach {champion.coach}</p>
          </div>
          <div className="final">
            <b>{season.wins}–{season.losses}</b>
            <Crest badge={runnerUp.badge} team={teams.get(runnerUp.team_id ?? 0)} size={44} />
            <div className="who">
              <p>over the <TeamLink id={runnerUp.team_id}>{runnerUp.name}</TeamLink></p>
              <p className="muted">No. {runnerUp.seed} seed · Coach {runnerUp.coach}</p>
            </div>
          </div>
        </div>
        <FinalsGames season={season} />
      </div>
      <p className="season-links">
        {season.note && <span className="muted">{season.note}</span>}
        <span>
          <span className="muted">Wikipedia:</span>
          <Source page={pages.season}>Final standings</Source>
          <Source page={pages.playoffs}>Playoff bracket</Source>
          <Source page={pages.finals}>Finals</Source>
        </span>
      </p>
      <Section title="Awards"><Awards awards={season.awards} teams={teams} /></Section>
      <Section title="Statistical leaders">
        <div className="leading-cards">{season.leaders.map((l) => <Leader key={l.key} leader={l} teams={teams} />)}</div>
        {season.season < 1970 && <p className="note">Before 1969-70, leaders were decided by season totals, not per-game averages.</p>}
      </Section>
    </>
  )
}

function Champions({ data, teams }: { data: HistoryData; teams: TeamMap }) {
  const person = (key: string, label: string): Column<HistorySeason> => ({
    key, label, left: true,
    cell: (s) => s.awards.find((a) => a.key === key)?.winners.map((w) => <WinnerName key={w.name} winner={w} />) ?? '–',
  })
  const columns: Column<HistorySeason>[] = [
    { key: 'season', label: 'Season', left: true, cell: (s) => <Link className="name" to={`?season=${s.season}`}>{s.label}</Link> },
    { key: 'champion', label: 'Champion', left: true, cell: (s) => <span className="cell-team"><Crest badge={s.champion.badge} team={teams.get(s.champion.team_id ?? 0)} /><TeamLink id={s.champion.team_id}>{s.champion.name}</TeamLink></span> },
    { key: 'result', label: 'Finals', cell: (s) => `${s.wins}–${s.losses}` },
    { key: 'runner', label: 'Runner-up', left: true, cell: (s) => <TeamLink id={s.runner_up.team_id}>{s.runner_up.name}</TeamLink> },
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
  const history = useHistory()
  const season = history.data?.seasons.find((s) => String(s.season) === params.get('season')) ?? history.data?.seasons[0]
  const onSeason = useCallback((to: number) => change({ season: to }, true), [change])
  return (
    <div className="stack-md">
      <Title>History</Title>
      <div className="history-controls">
        <Segments<View> label="View" options={VIEWS} value={view} onChange={(v) => change({ view: v === 'season' ? null : v })} />
        {view === 'season' && history.data && season && <SeasonPicker data={history.data} {...{ season, onSeason }} />}
      </div>
      <Load queries={[history, useTeams()]}>
        {(data, _teams) => {
          if (view === 'champions') return <Champions {...{ data, teams }} />
          if (view === 'titles') return <Titles {...{ data, teams }} />
          return season && <SeasonView {...{ season, teams }} />
        }}
      </Load>
      <p className="note sources">
        Source: Wikipedia’s lists of {SOURCES.map(([label, page], i) => (
          <span key={page}>{i === SOURCES.length - 1 && 'and '}<Source page={page}>{label}</Source>{i < SOURCES.length - 1 ? ', ' : '. '}</span>
        ))}
        Team and player names are from the time. Names teams no longer use have a badge in place of a logo.
      </p>
    </div>
  )
}
