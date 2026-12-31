import { Star } from 'lucide-react'
import { useState, type CSSProperties, type ReactNode } from 'react'
import { Link } from './Link'
import { glowColor, TEAM_COLORS } from '../lib/colors'
import { toggleFavourite, useFavourites } from '../lib/favourites'
import type { Team } from '../lib/query'
import { dashed, plain } from '../lib/text'

export const record = (team: Team) => (team.division_one ? `${team.wins}–${team.losses}` : 'Not in Division I')

export const accent = (team?: Team) => (team?.league === 'nba' ? TEAM_COLORS[team.team_id] : undefined) ?? team?.color ?? '#a3a9ae'

/** Makes the team's color available to CSS as --team, and as --glow-color for behind its logo. */
export const teamColor = (team?: Team) => ({ '--team': accent(team), '--glow-color': glowColor(accent(team)) }) as CSSProperties

// Both are for the NBA, by team id. College logos already come in a version for dark backgrounds.
// These marks are mostly black or navy and have no light version, so they get a thin light outline.
const DARK_LOGOS = new Set([3, 24]) // Pelicans, Spurs

// Wide marks fill less of their square than round ones, so they are drawn a little larger.
const LOGO_SCALE: Record<number, number> = { 3: 1.3, 13: 1.18, 19: 1.1, 25: 1.2, 26: 1.15 } // Pelicans, Lakers, Magic, Thunder, Jazz

/** Letters on the team's color, where there is no logo to show. */
const Badge = ({ team, size, scale, children }: { team?: Team; size: number; scale: number; children: string }) => (
  <span className="crest logo" style={{ ...teamColor(team), width: size, height: size, fontSize: size * scale }} aria-hidden>{children}</span>
)

export function Logo({ team, size = 24 }: { team?: Team; size?: number }) {
  if (!team) return null
  if (!team.logo) return <Badge team={team} size={size} scale={0.36}>{team.abbreviation.slice(0, 4)}</Badge>
  // One small file per team, big enough for every size used here. crossOrigin lets it be saved for offline use.
  const path = team.logo.replace(/^https:\/\/a\.espncdn\.com(\/i\/.+)$/, 'https://a.espncdn.com/combiner/i?img=$1&w=160&h=160')
  const nba = team.league === 'nba'
  return <img className={`logo${nba && DARK_LOGOS.has(team.team_id) ? ' outlined' : ''}`} loading={nba ? undefined : 'lazy'} src={path} crossOrigin="anonymous" width={size} height={size} style={{ scale: nba ? LOGO_SCALE[team.team_id] : undefined }} alt="" />
}

/** A college's place in the AP Top 25, before its name. */
export const Rank = ({ team }: { team?: Team }) => (team?.rank ? <><span className="ap-rank" title="AP Top 25">{team.rank}</span> </> : null)

/** A team's logo, or for a name it no longer uses, that name's code on its color. */
export function Crest({ team, badge, size = 24 }: { team?: Team; badge?: string | null; size?: number }) {
  return badge ? <Badge team={team} size={size} scale={0.42}>{badge}</Badge> : <Logo team={team} size={size} />
}

/** Leads to the team's page, if it has one. */
export const TeamBox = ({ team, ...props }: { team: Team; className: string; children: ReactNode }) =>
  (team.division_one ? <Link to={`/teams/${team.team_id}`} {...props} /> : <div {...props} />)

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
  const id = `star-${team.team_id}`
  const toggle = () => {
    toggleFavourite(team)
    // The team may move to another part of the page, which makes a new button. Keep the keyboard on it.
    requestAnimationFrame(() => document.activeElement === document.body && document.getElementById(id)?.focus({ preventScroll: true }))
  }
  return (
    <button id={id} className="icon-button star" aria-pressed={saved} aria-label={`${team.full_name} favourite`}
      title={saved ? 'Remove from favourites' : 'Add to favourites'} onClick={toggle}>
      <Star size={22} aria-hidden />
    </button>
  )
}

const PICKER_SHOWN = 40

/** Every team as a button, for choosing favourites. */
export function FavouritePicker({ teams }: { teams: Team[] }) {
  const favourites = useFavourites()
  const [text, setText] = useState('')
  const many = teams.length > PICKER_SHOWN
  const words = plain(text).trim()
  // Too many to list: the chosen and ranked ones to begin with, then whatever is searched for.
  const shown = !many ? teams : words ? teams.filter((t) => plain(`${t.full_name} ${t.abbreviation}`).includes(words)).slice(0, PICKER_SHOWN)
    : [...teams.filter((t) => favourites.has(t.team_id)), ...teams.filter((t) => t.rank && !favourites.has(t.team_id)).sort((a, b) => a.rank! - b.rank!)]
  return (
    <>
    {many && <input className="search" type="search" placeholder="Find a team" aria-label="Find a team" value={text} onChange={(event) => setText(event.target.value)} />}
    {!shown.length && <p className="muted">No team matches “{text.trim()}”.</p>}
    <ul className="picker">
      {shown.map((team) => (
        <li key={team.team_id}>
          <button aria-pressed={favourites.has(team.team_id)} style={teamColor(team)}
            onClick={() => toggleFavourite(team)}>
            <Logo team={team} size={28} />
            <span className="name">{team.name}</span>
            <Star size={18} aria-hidden />
          </button>
        </li>
      ))}
    </ul>
    </>
  )
}
