import { Star } from 'lucide-react'
import type { CSSProperties, ReactNode } from 'react'
import { Link } from 'react-router'
import { toggleFavourite, useFavourites } from '../lib/favourites'
import type { Team } from '../lib/query'

export const record = (team: Team) => `${team.wins}-${team.losses}`

/** Makes the team's color available to CSS as --team. */
export const teamColor = (team?: Team) => ({ '--team': team?.color ?? '#a3a9ae' }) as CSSProperties

export function Logo({ team, size = 24 }: { team?: Team; size?: number }) {
  if (!team) return null
  // One small file per team, big enough for every size used here. crossOrigin lets it be saved for offline use.
  const path = team.logo.replace(/^https:\/\/a\.espncdn\.com(\/i\/.+)$/, 'https://a.espncdn.com/combiner/i?img=$1&w=160&h=160')
  return <img className="logo" src={path} crossOrigin="anonymous" width={size} height={size} alt="" />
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
