import { useState } from 'react'
import { useSearchParams } from 'react-router'
import { Link } from '../components/Link'
import { Load, Segments, Title, useTeamMap, type TeamMap } from '../components/Page'
import { Crest, PlayerName, teamColor } from '../components/teams'
import { longDate, shiftDays, shortDate, shortDay, useToday } from '../lib/dates'
import { useParamState, withParams } from '../lib/params'
import { useRecords, type Ranking, type RecordRow, type ThisSeason } from '../lib/query'
import { rowsShown } from '../lib/records'

/** "PHW v NYK · 2 Mar 1962". The full names show on hover, or in its place after a tap. */
function Matchup({ game }: { game: NonNullable<RecordRow['game']> }) {
  const [full, setFull] = useState(false)
  const long = `${game.team} v ${game.opponent}, ${longDate(game.date)}`
  return (
    <button className="matchup-note muted" title={long} aria-expanded={full} onClick={() => setFull(!full)}>
      {full ? long : `${game.team_code} v ${game.opponent_code} · ${shortDate(game.date)}`}
    </button>
  )
}

function Holder({ row, teams, size, today }: { row: RecordRow; teams: TeamMap; size: number; today: string }) {
  const recent = row.game && row.game.date > shiftDays(today, -365)
  return (
    <>
      <Crest team={teams.get(row.team_id ?? 0)} badge={row.badge} size={size} />
      <div className="who">
        <p>
          {row.links_to_team ? <Link className="name" to={`/teams/${row.team_id}`}>{row.name}</Link> : <PlayerName id={row.player_id}>{row.name}</PlayerName>}
          {recent && <span className="new-tag" title="Set in the last 12 months">{row.game?.date.slice(0, 4)}</span>}
        </p>
        {row.game ? <Matchup game={row.game} /> : <p className="muted holder-note" title={row.full_note ?? row.note}>{row.note}</p>}
      </div>
    </>
  )
}

/** The closest anyone has come this season, or who holds the title now. */
function SeasonLine({ season }: { season: ThisSeason }) {
  const [params] = useSearchParams()
  return (
    <p className="season-line">
      <span className="muted">{season.label}</span>
      {season.value && (season.game_id
        ? <Link className="season-value" to={withParams(params, { game: season.game_id })} state={{ opened: true }} preventScrollReset title="See the box score"><b>{season.value}</b></Link>
        : <b>{season.value}</b>)}
      <span className="season-name">
        {season.player_id
          ? <PlayerName id={season.player_id}>{season.name}</PlayerName>
          : season.team_id && season.value ? <Link className="name" to={`/teams/${season.team_id}`}>{season.name}</Link> : <span className="name">{season.name}</span>}
        {season.others > 0 && <span className="muted"> +{season.others}<span className="visually-hidden"> more with the same</span></span>}
      </span>
      {season.date && <span className="muted season-date">{shortDay(season.date)}</span>}
    </p>
  )
}

function RankingCard({ ranking, onePerPlayer, teams, today }: { ranking: Ranking; onePerPlayer: boolean; teams: TeamMap; today: string }) {
  const all = (onePerPlayer && ranking.players) || ranking.rows
  const [limit, setLimit] = useState(5)
  const [ties, setTies] = useState(false)
  const { shown, tied } = rowsShown(all, limit, ties)
  const holders = shown.filter((row) => row.rank === 1)
  const others = shown.slice(holders.length)
  const more = all.length > shown.length && shown.length < 10
  const open = (rows: number, withTies: boolean) => { setLimit(rows); setTies(withTies) }
  return (
    <section className={`card glow ranking${shown.length > 5 ? ' expanded' : ''}`} style={teamColor(teams.get(holders[0]?.team_id ?? 0))}>
      <h2>{ranking.title}{ranking.since && <span className="since muted">Since {ranking.since}</span>}</h2>
      <div className="record-top">
        <b>{holders[0]?.value}</b>
        <ul>{holders.map((row, i) => <li key={i}><Holder row={row} teams={teams} size={holders.length > 1 ? 34 : 48} today={today} /></li>)}</ul>
      </div>
      {ranking.this_season && <SeasonLine season={ranking.this_season} />}
      <ol>
        {others.map((row, i) => (
          <li key={i}>
            <span className="rank muted">{row.rank}</span>
            <Holder row={row} teams={teams} size={26} today={today} />
            <b>{row.value}</b>
          </li>
        ))}
      </ol>
      <footer>
        {tied > 0 && <button className="text-link" onClick={() => open(limit, true)}>{tied} more tied at No. {shown.at(-1)?.rank}</button>}
        {!tied && onePerPlayer && ranking.floor && <span className="muted">Only {all.length} players have had {ranking.floor} or more</span>}
        {(more || shown.length > 5) && (
          <button className="text-link last" aria-label={`${more ? 'Show more' : 'Show fewer'}: ${ranking.title}`} onClick={() => (more ? open(10, false) : open(5, false))}>
            {more ? (all.length < 10 ? `Show all ${all.length}` : 'Show 10') : 'Show 5'}
          </button>
        )}
      </footer>
    </section>
  )
}

export function Records() {
  const [params, change] = useParamState()
  const teams = useTeamMap()
  const today = useToday()
  // Kept here as well as in the URL, which updates a moment later and would make the tick flicker.
  const [onePerPlayer, setOnePerPlayer] = useState(params.get('players') === 'once')
  const toggle = (on: boolean) => {
    setOnePerPlayer(on)
    change({ players: on ? 'once' : null }, true)
  }
  return (
    <div className="stack-md">
      <Title>Records</Title>
      <Load queries={[useRecords()]}>
        {(views) => {
          const view = views.find((v) => v.key === params.get('view')) ?? views[0]
          if (!view) return null
          return (
            <>
              <div className="filters records-filters">
                <Segments label="Category" options={views.map((v) => ({ value: v.key, label: v.label }))} value={view.key} onChange={(v) => change({ view: v })} />
                {view.rankings.some((r) => r.players) && (
                  <label className="check"><input type="checkbox" checked={onePerPlayer} onChange={(event) => toggle(event.target.checked)} />One per player</label>
                )}
              </div>
              <div className="rankings">{view.rankings.map((r) => <RankingCard key={`${r.title} ${onePerPlayer}`} ranking={r} {...{ onePerPlayer, teams, today }} />)}</div>
              <p className="note">{view.note}</p>
            </>
          )
        }}
      </Load>
    </div>
  )
}
