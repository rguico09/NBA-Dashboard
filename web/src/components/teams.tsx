import { Star } from 'lucide-react'
import type { CSSProperties, ReactNode } from 'react'
import { Link } from 'react-router'
import { TEAM_COLORS } from '../lib/colors'
import { toggleFavourite, useFavourites } from '../lib/favourites'
import type { Team } from '../lib/query'
import { dashed } from '../lib/text'

export const record = (team: Team) => `${team.wins}–${team.losses}`

export const accent = (team?: Team) => (team && TEAM_COLORS[team.team_id]) ?? team?.color ?? '#a3a9ae'

/** Makes the team's color available to CSS as --team. */
export const teamColor = (team?: Team) => ({ '--team': accent(team) }) as CSSProperties

// These marks are mostly black or navy and have no light version, so they get a thin light outline.
const DARK_LOGOS = new Set([3, 24]) // Pelicans, Spurs

export function Logo({ team, size = 24 }: { team?: Team; size?: number }) {
  if (!team) return null
  // One small file per team, big enough for every size used here. crossOrigin lets it be saved for offline use.
  const path = team.logo.replace(/^https:\/\/a\.espncdn\.com(\/i\/.+)$/, 'https://a.espncdn.com/combiner/i?img=$1&w=160&h=160')
  return <img className={`logo${DARK_LOGOS.has(team.team_id) ? ' outlined' : ''}`} src={path} crossOrigin="anonymous" width={size} height={size} alt="" />
}

/** "W4" or "L2" as a small colored label. */
export function Streak({ team }: { team: Team }) {
  if (!team.streak) return null
  const won = team.streak.startsWith('W')
  return <span className={`streak ${won ? 'win' : 'loss'}`} title={`${won ? 'Winning' : 'Losing'} streak`}>{team.streak}</span>
}

/** Results as bars, oldest first: up for a win, down for a loss. */
export function ResultBars({ results }: { results: boolean[] }) {
  return <span className="last-ten-bars" aria-hidden>{results.map((won, i) => <i key={i} className={won ? 'up' : 'down'} />)}</span>
}

export function LastTen({ team, results }: { team: Team; results: boolean[] }) {
  if (!results.length) return null
  return (
    <span className="last-ten">
      <ResultBars results={results} />
      <span className="muted">Last 10 <b>{dashed(team.last_ten)}</b></span>
    </span>
  )
}

/** A player's name, linked to their page when they are still playing. */
export function PlayerName({ id, children }: { id?: number | null; children: ReactNode }) {
  return id ? <Link className="name" to={`/players/${id}`}>{children}</Link> : <span className="name">{children}</span>
}

export function StarButton({ team }: { team: Team }) {
  const saved = useFavourites().has(team.team_id)
  return (
    <button className="icon-button star" aria-pressed={saved} aria-label={`${team.full_name} favourite`}
      title={saved ? 'Remove from favourites' : 'Add to favourites'} onClick={() => toggleFavourite(team.team_id)}>
      <Star size={22} aria-hidden />
    </button>
  )
}

/** Every team as a button, for choosing favourites. */
export function FavouritePicker({ teams }: { teams: Team[] }) {
  const favourites = useFavourites()
  return (
    <ul className="picker">
      {teams.map((team) => (
        <li key={team.team_id}>
          <button aria-pressed={favourites.has(team.team_id)} style={teamColor(team)}
            onClick={() => toggleFavourite(team.team_id)}>
            <Logo team={team} size={28} />
            <span className="name">{team.name}</span>
            <Star size={18} aria-hidden />
          </button>
        </li>
      ))}
    </ul>
  )
}
