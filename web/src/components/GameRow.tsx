import { ChevronRight } from 'lucide-react'
import { useState, type CSSProperties } from 'react'
import { useSearchParams } from 'react-router'
import { Link } from './Link'
import { barColors } from '../lib/colors'
import { useToday } from '../lib/dates'
import { withParams } from '../lib/params'
import { isSoon, outFor } from '../lib/injuries'
import { useLeague } from '../lib/league'
import { useInjuries, type Game, type Injury, type Team } from '../lib/query'
import { channel, shortNote } from '../lib/text'
import { Score, Tipoff } from './GameParts'
import type { TeamMap } from './Page'
import { accent, Logo, Rank, record } from './teams'

function RowTeam({ game, team, side, out }: { game: Game; team: Team; side: 'home' | 'away'; out: Injury[] }) {
  const score = game[`${side}_score`]
  const other = game[side === 'home' ? 'away_score' : 'home_score']
  const won = game.final && score !== null && other !== null && score > other
  const content = (
    <>
      <Logo team={team} size={32} />
      <span className="who">
        {game.final || !team.division_one
          ? <span className="name"><Rank team={team} />{team.name}</span>
          : <Link className="name cover" to={`/teams/${team.team_id}`}><Rank team={team} />{team.name}</Link>}
        <span className="record muted">
          {record(team)}
          {out.length > 0 && (
            <> · <Link className="outs" to={`/injuries?team=${team.team_id}`} title={`Out: ${out.map((i) => i.player_name).join(', ')}`}
              aria-label={`${out.length} out for the ${team.name}`}>{out.length} out</Link></>
          )}
        </span>
      </span>
      {game.state !== 'pre' && <Score value={score} />}
    </>
  )
  const className = `row-team ${side}${game.final ? (won ? ' won' : ' lost') : ''}`
  // A finished game's whole row is one link. Otherwise the team's link covers its side, under the link to who is out.
  return <div className={className}>{content}</div>
}

/** Both teams' estimated chances as one bar, split where the away team's share ends. */
function Prediction({ chance, away, home }: { chance: number; away: Team; home: Team }) {
  const awayChance = 100 - chance
  const [awayColor, homeColor] = barColors(accent(away), accent(home))
  return (
    <div className="prediction" role="img" aria-label={`Estimated chance to win: ${away.name} ${awayChance}%, ${home.name} ${chance}%`}>
      <span className={awayChance > chance ? 'ahead' : undefined}>{awayChance}%</span>
      <span className="prob" style={{ '--p': `${awayChance}%`, '--away': awayColor, '--home': homeColor } as CSSProperties} />
      <span className={chance > awayChance ? 'ahead' : undefined}>{chance}%</span>
    </div>
  )
}

/** One game across the full width: when and where to watch, who is playing, then the prediction or the box score. */
function GameRow({ game, teams, injuries, withDate = false }: { game: Game; teams: TeamMap; injuries: Injury[]; withDate?: boolean }) {
  const [params] = useSearchParams()
  const ncaa = useLeague().key === 'ncaa'
  const away = teams.get(game.away_id)
  const home = teams.get(game.home_id)
  if (!away || !home) return null
  const pre = game.state === 'pre'
  const out = (team: Team) => (game.final ? [] : outFor(injuries, team.team_id, game.game_date))
  const row = (
    <>
      <div className="row-when">
        <b className={game.state === 'in' ? 'row-live' : undefined}>{pre ? <Tipoff game={game} withDate={withDate} /> : game.detail}</b>
        {!game.final && game.tv && <span className="muted tv" title={game.tv}>{channel(game.tv)}</span>}
        {game.note && (ncaa || game.note.includes('Cup')) && <span className="muted tv" title={game.note}>{shortNote(game.note)}</span>}
      </div>
      <div className="row-teams">
        <RowTeam game={game} team={away} side="away" out={out(away)} />
        <span className="row-at muted">{!pre ? '–' : ncaa && game.neutral ? 'vs' : 'at'}</span>
        <RowTeam game={game} team={home} side="home" out={out(home)} />
      </div>
      <div className="row-end">
        {pre && game.home_chance !== null && <Prediction chance={game.home_chance} away={away} home={home} />}
        {game.final && <span className="more muted">Box score<ChevronRight size={14} aria-hidden /></span>}
      </div>
    </>
  )
  // The details open over the current page, which keeps its own filters.
  return game.final
    ? <Link className="card row" to={withParams(params, { game: game.game_id })} state={{ opened: true }} preventScrollReset>{row}</Link>
    : <article className={`card row${withDate ? ' dated' : ''}`}>{row}</article>
}

const ROWS_AT_ONCE = 40 // a college Saturday can have 180 games

export function GameRows({ games, teams, withDate }: { games: Game[]; teams: TeamMap; withDate?: boolean }) {
  const today = useToday()
  const [limit, setLimit] = useState(ROWS_AT_ONCE)
  const { data: injuries = [] } = useInjuries() // an extra, so the games do not wait for it
  return (
    <>
    <div className="rows">
      {games.slice(0, limit).map((game) => <GameRow key={game.game_id} game={game} teams={teams} withDate={withDate} injuries={isSoon(game.game_date, today) ? injuries : []} />)}
    </div>
    {games.length > limit && <button className="button quiet show-all" onClick={() => setLimit(limit + ROWS_AT_ONCE)}>Show {Math.min(ROWS_AT_ONCE, games.length - limit)} more of {games.length} games</button>}
    </>
  )
}
