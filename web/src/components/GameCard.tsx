import { ChevronRight } from 'lucide-react'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { shortDay, tipoffMoment, tipoffTimes, weekday } from '../lib/dates'
import { withParams } from '../lib/params'
import type { Game, Team } from '../lib/query'
import { channel } from '../lib/text'
import type { TeamMap } from './Page'
import { Logo, record } from './teams'

interface Props {
  game: Game
  teams: TeamMap
  showDate?: boolean
  showChance?: boolean
}

/** When a game starts on the visitor's own clock, with Eastern time as a tooltip. */
export function Tipoff({ game, withDate }: { game: Game; withDate?: boolean }) {
  const { local, et } = tipoffTimes(game.tipoff_et, { withDate })
  return <time dateTime={tipoffMoment(game.tipoff_et).toISOString()} title={et}>{local.replace(/ (?=[AP]M$)/, '\u00a0')}</time>
}

/** A score that animates when it changes, but not when it first appears. */
export function Score({ value }: { value: number | null }) {
  const [shown, setShown] = useState({ value, changes: 0 })
  if (shown.value !== value) setShown({ value, changes: shown.changes + 1 })
  // A new key replaces the element, which restarts the animation.
  return <span key={shown.changes} className={`end score${shown.changes ? ' changed' : ''}`}>{value ?? '–'}</span>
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
        : <Score value={score} />}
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
  const card = (
    <>
      {game.note?.includes('Cup') && <p className="tag">{game.note}</p>}
      <div className="game-body">
        <div className="sides">
          <Side {...{ game, showChance }} team={away} side="away" />
          <Side {...{ game, showChance }} team={home} side="home" />
        </div>
        <div className={`status${game.state === 'in' ? ' live' : ''}`}>
          {showDate && !pre && <span>{weekday(game.game_date)}, {shortDay(game.game_date)}</span>}
          <b>{pre ? <Tipoff game={game} withDate={showDate} /> : game.detail}</b>
          {pre && game.tv && <span className="tv" title={game.tv}>{channel(game.tv)}</span>}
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
