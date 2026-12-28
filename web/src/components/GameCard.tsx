import { ChevronRight } from 'lucide-react'
import { Link } from 'react-router'
import { tipoff } from '../lib/dates'
import type { Game, Team } from '../lib/query'
import { Logo, record } from './teams'

export type TeamMap = ReadonlyMap<number, Team>

function Side({ game, team, side }: { game: Game; team: Team; side: 'home' | 'away' }) {
  const score = game[`${side}_score`]
  const other = game[side === 'home' ? 'away_score' : 'home_score']
  const won = game.final && score !== null && other !== null && score > other
  const row = (
    <>
      <Logo team={team} size={28} />
      <span className="name">{team.name}</span>
      {won && <span className="win-badge" title="Winner">W</span>}
      {game.state === 'pre' ? <span className="end muted">{record(team)}</span> : <span className="end score">{score ?? '–'}</span>}
    </>
  )
  const className = `side${game.final ? (won ? ' won' : ' lost') : ''}`
  // A finished game's whole card is one link, and links cannot be nested.
  return game.final ? <div className={className}>{row}</div> : <Link className={className} to={`/teams/${team.team_id}`}>{row}</Link>
}

/** One game: both teams on the left, and when it is or how it ended on the right. */
export function GameCard({ game, teams }: { game: Game; teams: TeamMap }) {
  const away = teams.get(game.away_id)
  const home = teams.get(game.home_id)
  if (!away || !home) return null
  const pre = game.state === 'pre'
  const card = (
    <>
      {game.note?.includes('Cup') && <p className="tag">{game.note}</p>}
      <div className="game-body">
        <div className="sides">
          <Side game={game} team={away} side="away" />
          <Side game={game} team={home} side="home" />
        </div>
        <div className={`status${game.state === 'in' ? ' live' : ''}`}>
          <b>{pre ? tipoff(game.tipoff_et) : game.detail}</b>
          {pre && game.tv && <span className="tv">{game.tv}</span>}
          {game.final && <span className="more">Box score<ChevronRight size={14} aria-hidden /></span>}
        </div>
      </div>
    </>
  )
  return game.final
    ? <Link className="card game" to={`?game=${game.game_id}`} preventScrollReset>{card}</Link>
    : <article className="card game">{card}</article>
}
