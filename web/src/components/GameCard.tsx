import { ChevronRight } from 'lucide-react'
import { Link, useSearchParams } from 'react-router'
import { shortDay, tipoffTimes, weekday } from '../lib/dates'
import { withParams } from '../lib/params'
import type { Game, Team } from '../lib/query'
import type { TeamMap } from './Page'
import { Logo, record } from './teams'

interface Props {
  game: Game
  teams: TeamMap
  showDate?: boolean
  showChance?: boolean
}

function Side({ game, team, side, showChance }: { game: Game; team: Team; side: 'home' | 'away'; showChance?: boolean }) {
  const score = game[`${side}_score`]
  const other = game[side === 'home' ? 'away_score' : 'home_score']
  const won = game.final && score !== null && other !== null && score > other
  const chance = showChance && game.home_chance !== null ? (side === 'home' ? game.home_chance : 100 - game.home_chance) : null
  const row = (
    <>
      <Logo team={team} size={28} />
      <span className="name">{team.name}</span>
      {won && <span className="win-badge" title="Winner">W</span>}
      {game.state === 'pre'
        ? <span className={`end muted${chance !== null ? ' has-chance' : ''}`}>{record(team)}</span>
        : <span className="end score">{score ?? '–'}</span>}
      {chance !== null && <span className={`chance${chance > 50 ? ' favoured' : ''}`} title="Estimated chance to win">{chance}%</span>}
    </>
  )
  const className = `side${game.final ? (won ? ' won' : ' lost') : ''}`
  // A finished game's whole card is one link, and links cannot be nested.
  return game.final ? <div className={className}>{row}</div> : <Link className={className} to={`/teams/${team.team_id}`}>{row}</Link>
}

/** One game: both teams on the left, and when it is or how it ended on the right. */
export function GameCard({ game, teams, showDate, showChance }: Props) {
  const [params] = useSearchParams()
  const away = teams.get(game.away_id)
  const home = teams.get(game.home_id)
  if (!away || !home) return null
  const pre = game.state === 'pre'
  const times = pre ? tipoffTimes(game.tipoff_et) : null
  const card = (
    <>
      {game.note?.includes('Cup') && <p className="tag">{game.note}</p>}
      <div className="game-body">
        <div className="sides">
          <Side {...{ game, showChance }} team={away} side="away" />
          <Side {...{ game, showChance }} team={home} side="home" />
        </div>
        <div className={`status${game.state === 'in' ? ' live' : ''}`}>
          {showDate && <span>{weekday(game.game_date)}, {shortDay(game.game_date)}</span>}
          <b>{times ? times.et : game.detail}</b>
          {times && <span className="uk">({times.uk})</span>}
          {pre && game.tv && <span className="tv">{game.tv}</span>}
          {game.final && <span className="more">Box score<ChevronRight size={14} aria-hidden /></span>}
        </div>
      </div>
    </>
  )
  // The details open over the current page, which keeps its own filters.
  return game.final
    ? <Link className="card game" to={withParams(params, { game: game.game_id })} state={{ opened: true }} preventScrollReset>{card}</Link>
    : <article className="card game">{card}</article>
}

export function GameGrid({ games, ...rest }: { games: Game[] } & Omit<Props, 'game'>) {
  return <div className="games">{games.map((game) => <GameCard key={game.game_id} game={game} {...rest} />)}</div>
}
