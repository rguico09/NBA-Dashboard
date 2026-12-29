import { useState, type ReactNode } from 'react'
import { useLocation, useNavigate } from 'react-router'
import { Link } from './Link'
import { fullDay } from '../lib/dates'
import { useParamState } from '../lib/params'
import { useGame, type BoxTeam, type GameDetail, type Team } from '../lib/query'
import { Load, Segments, useTeamMap } from './Page'
import { Sheet } from './Sheet'
import { Table, type Column } from './Table'
import { Logo, PlayerName, Rank } from './teams'

type Numbers = Omit<BoxTeam['totals'], 'percentages'>
type Line = BoxTeam['players'][number]

const SHOOTING = { 'FG%': ['fgm', 'fga'], '3P%': ['fg3m', 'fg3a'], 'FT%': ['ftm', 'fta'] } as const
const COUNTS = [
  ['Rebounds', 'rebounds', true], ['Assists', 'assists', true], ['Steals', 'steals', true],
  ['Blocks', 'blocks', true], ['Turnovers', 'turnovers', false], // the last value: whether more is better
] as const

/** The number columns shared by box scores and game logs. Shots go right after minutes and points. */
export const BOX_COLUMNS: { label: string; help: string; show: (line: Numbers) => string }[] = [
  { label: 'MIN', help: 'Minutes', show: (l) => l.minutes.toFixed(0) },
  { label: 'PTS', help: 'Points', show: (l) => String(l.points) },
  { label: 'FG', help: 'Field goals made-attempted', show: (l) => `${l.fgm}-${l.fga}` },
  { label: '3P', help: 'Three-pointers made-attempted', show: (l) => `${l.fg3m}-${l.fg3a}` },
  { label: 'FT', help: 'Free throws made-attempted', show: (l) => `${l.ftm}-${l.fta}` },
  { label: 'REB', help: 'Rebounds', show: (l) => String(l.rebounds) },
  { label: 'AST', help: 'Assists', show: (l) => String(l.assists) },
  { label: 'STL', help: 'Steals', show: (l) => String(l.steals) },
  { label: 'BLK', help: 'Blocks', show: (l) => String(l.blocks) },
  { label: 'TO', help: 'Turnovers', show: (l) => String(l.turnovers) },
]

/** Leads to the team's page, if it has one. */
const TeamCard = ({ team, ...props }: { team: Team; className: string; children: ReactNode }) =>
  (team.division_one ? <Link to={`/teams/${team.team_id}`} {...props} /> : <div {...props} />)

function Scoreboard({ game, away, home }: { game: GameDetail['game']; away: Team; home: Team }) {
  const place = [game.venue, game.city].filter(Boolean).join(', ')
  const sides = [[away, game.away_score, game.home_score], [home, game.home_score, game.away_score]] as const
  return (
    <>
      <p className="muted">{[game.detail, fullDay(game.game_date), place, game.note].filter(Boolean).join(' · ')}</p>
      <div className="scoreboard">
        {sides.map(([team, score, other]) => {
          const won = (score ?? 0) > (other ?? 0)
          return (
            <TeamCard key={team.team_id} className={`card ${won ? 'won' : 'lost'}`} team={team}>
              <Logo team={team} size={44} />
              <span><span className="name"><Rank team={team} />{team.name}</span>{won && <span className="win-badge" title="Winner">W</span>}</span>
              <b className="score">{score}</b>
            </TeamCard>
          )
        })}
      </div>
    </>
  )
}

function Comparison({ box, teams }: { box: BoxTeam[]; teams: Team[] }) {
  const [a, b] = box.map((side) => side.totals) as [BoxTeam['totals'], BoxTeam['totals']]
  const better = (x: number | null | undefined, y: number | null | undefined, higher = true) =>
    x != null && y != null && x !== y && x > y === higher
  const row = (label: string, x: number | null | undefined, y: number | null | undefined, show: (t: BoxTeam['totals']) => ReactNode, higher = true) => (
    <tr key={label}>
      <td className={better(x, y, higher) ? 'better' : undefined}>{show(a)}</td>
      <th scope="row">{label}</th>
      <td className={better(y, x, higher) ? 'better' : undefined}>{show(b)}</td>
    </tr>
  )
  return (
    <table className="versus">
      <thead><tr><th scope="col"><Logo team={teams[0]} />{teams[0]?.abbreviation}</th><td /><th scope="col"><Logo team={teams[1]} />{teams[1]?.abbreviation}</th></tr></thead>
      <tbody>
        {Object.entries(SHOOTING).map(([label, [made, attempted]]) => row(label, a.percentages[label], b.percentages[label], (t) => (
          <>{t.percentages[label] == null ? '–' : `${t.percentages[label]!.toFixed(1)}%`} <small className="muted">{t[made]}-{t[attempted]}</small></>
        )))}
        {COUNTS.map(([label, key, higher]) => row(label, a[key], b[key], (t) => t[key], higher))}
      </tbody>
    </table>
  )
}

const playerColumns = (team: Team): Column<Line>[] => [
  { key: 'player', label: 'Player', left: true, cell: (p) => <PlayerName id={team.division_one ? p.player_id : null}>{p.player_name}</PlayerName> },
  ...BOX_COLUMNS.map((c) => ({ key: c.label, label: c.label, help: c.help, cell: c.show })),
]

function Details({ detail, away, home }: { detail: GameDetail; away: Team; home: Team }) {
  const [side, setSide] = useState<'0' | '1'>('0')
  const { game, box } = detail
  const shown = box?.[Number(side)]
  return (
    <>
      <Scoreboard {...{ game, away, home }} />
      {!box || !shown ? (
        <p className="muted">The box score for this game is not available yet. It usually arrives with the next data update.</p>
      ) : (
        <>
          <h3 className="sub">Team stats</h3>
          <Comparison box={box} teams={[away, home]} />
          <h3 className="sub">Box score</h3>
          <Segments label="Team" value={side} onChange={setSide}
            options={[{ value: '0', label: away.name }, { value: '1', label: home.name }]} />
          <Table label="Box score" columns={playerColumns(side === '0' ? away : home)} rows={shown.players} rowKey={(p) => p.player_id}
            footer={<tr className="total"><td className="left">Total</td>{BOX_COLUMNS.map((c) => <td key={c.label}>{c.show(shown.totals)}</td>)}</tr>} />
          {shown.did_not_play.length > 0 && <p className="note">Did not play: {shown.did_not_play.join(', ')}</p>}
          <p className="note">Totals add up the players' numbers, so rebounds and turnovers credited to the whole team are not included.</p>
        </>
      )}
    </>
  )
}

function GameContent({ id }: { id: string }) {
  const teams = useTeamMap()
  return (
    <Load queries={[useGame(id)]} missing="This game has no box score">
      {(detail) => {
        const away = teams.get(detail.game.away_id)
        const home = teams.get(detail.game.home_id)
        return away && home && <Details key={id} {...{ detail, away, home }} />
      }}
    </Load>
  )
}

/** A finished game's details, open whenever the URL has ?game=. */
export function GameSheet() {
  const [params, change] = useParamState()
  const { state } = useLocation()
  const navigate = useNavigate()
  const id = params.get('game')
  // Closing goes back when the game was opened here, so the back button does not reopen it.
  const close = () => (state?.opened ? navigate(-1) : change({ game: null }, true))
  return <Sheet title="Game details" wide open={id !== null} onClose={close}>{id !== null && <GameContent id={id} />}</Sheet>
}
