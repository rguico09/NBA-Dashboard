import { ChevronRight } from 'lucide-react'
import type { CSSProperties } from 'react'
import { Link, useSearchParams } from 'react-router'
import { barColors } from '../lib/colors'
import { withParams } from '../lib/params'
import type { Game, Team } from '../lib/query'
import { channel } from '../lib/text'
import { Score, Tipoff } from './GameCard'
import type { TeamMap } from './Page'
import { accent, Logo, record } from './teams'

function RowTeam({ game, team, side }: { game: Game; team: Team; side: 'home' | 'away' }) {
  const score = game[`${side}_score`]
  const other = game[side === 'home' ? 'away_score' : 'home_score']
  const won = game.final && score !== null && other !== null && score > other
  const content = (
    <>
      <Logo team={team} size={32} />
      <span className="who"><span className="name">{team.name}</span><span className="record muted">{record(team)}</span></span>
      {game.state !== 'pre' && <Score value={score} />}
    </>
  )
  const className = `row-team ${side}${game.final ? (won ? ' won' : ' lost') : ''}`
  // A finished game's whole row is one link, and links cannot be nested.
  return game.final ? <span className={className}>{content}</span> : <Link className={className} to={`/teams/${team.team_id}`}>{content}</Link>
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
function GameRow({ game, teams }: { game: Game; teams: TeamMap }) {
  const [params] = useSearchParams()
  const away = teams.get(game.away_id)
  const home = teams.get(game.home_id)
  if (!away || !home) return null
  const pre = game.state === 'pre'
  const row = (
    <>
      <div className="row-when">
        <b className={game.state === 'in' ? 'row-live' : undefined}>{pre ? <Tipoff game={game} withDate={false} /> : game.detail}</b>
        {!game.final && game.tv && <span className="muted tv" title={game.tv}>{channel(game.tv)}</span>}
        {game.note?.includes('Cup') && <span className="muted tv" title={game.note}>{game.note}</span>}
      </div>
      <div className="row-teams">
        <RowTeam game={game} team={away} side="away" />
        <span className="row-at muted">{pre ? 'at' : '–'}</span>
        <RowTeam game={game} team={home} side="home" />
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
    : <article className="card row">{row}</article>
}

export function GameRows({ games, teams }: { games: Game[]; teams: TeamMap }) {
  return <div className="rows">{games.map((game) => <GameRow key={game.game_id} game={game} teams={teams} />)}</div>
}
