import { Star, Trophy } from 'lucide-react'
import { useState, type CSSProperties, type FocusEvent, type PointerEvent, type ReactNode } from 'react'
import { useSearchParams } from 'react-router'
import { Tipoff } from '../components/GameParts'
import { Link } from '../components/Link'
import { Load, Segments, Title, useTeamMap, type TeamMap } from '../components/Page'
import { accent, Logo } from '../components/teams'
import { dayLabel, fullDay, selectionSunday, useToday } from '../lib/dates'
import { useFavourites } from '../lib/favourites'
import { useParamState, withParams } from '../lib/params'
import { useAllTeams, useTournament, type Tournament as TournamentData, type TournamentGame } from '../lib/query'

const ROUNDS = ['First round', 'Second round', 'Sweet 16', 'Elite 8']
const FINAL_FOUR = 'Final Four'

interface Shared {
  teams: TeamMap
  /** The team whose route is lit up. */
  traced: number | null
}

/** One side of a game: who fills it, who still could, or that nobody knows yet. */
function Place({ game, index, teams, traced }: Shared & { game: TournamentGame; index: number }) {
  const favourites = useFavourites()
  const place = game.teams[index]
  const team = place && teams.get(place.team_id)
  if (!place || !team) {
    // Opening round winners go in as the lower seed, so the open place is the second one.
    if (index === 1 && game.candidates.length) {
      const names = game.candidates.map((id) => teams.get(id)?.name).join(' or ')
      return (
        <div className="candidates" title={names} role="img" aria-label={`Winner of the opening round game: ${names}`}>
          <span className="candidate-logos">{game.candidates.map((id) => <span key={id} data-team={id}><Logo team={teams.get(id)} size={20} /></span>)}</span>
          <span>{game.candidates.map((id) => teams.get(id)?.abbreviation).join(' or ')}</span>
        </div>
      )
    }
    return <div className="candidates"><span>To be decided</span></div>
  }
  return (
    <Link className={`bracket-team${game.final && !place.won ? ' behind' : ''}${traced === team.team_id ? ' traced' : ''}`} data-team={team.team_id} to={`/teams/${team.team_id}`}>
      <span className="rank">{place.seed}</span>
      <Logo team={team} size={22} />
      <span className="name">{team.name}</span>
      {favourites.has(team.team_id) && <Star className="fav" size={12} role="img" aria-label="Favourite" />}
      {place.score !== null && <span className={`end${place.won ? ' winner' : ''}`}>{place.score}</span>}
    </Link>
  )
}

function Match({ game, out = true, className = '', title, ...shared }: Shared & { game: TournamentGame; out?: boolean; className?: string; title?: ReactNode }) {
  const [params] = useSearchParams()
  const on = game.teams.some((t) => t?.team_id === shared.traced) || game.candidates.includes(shared.traced ?? 0)
  const known = game.teams.some(Boolean) || game.candidates.length > 0
  const when = game.final && game.game_id
    ? <Link to={withParams(params, { game: game.game_id })} state={{ opened: true }} preventScrollReset title="See the box score">{game.detail}</Link>
    : game.live ? <span className="row-live">{game.detail}</span>
    // A game with a place still open has a day but often no real time yet.
    : game.tipoff_et && game.game_id ? <Tipoff game={{ tipoff_et: game.tipoff_et, game_date: game.tipoff_et.slice(0, 10), time_tbd: game.tipoff_et.endsWith('T00:00') }} withDate /> : null
  return (
    <div className={`cell${on ? ' on' : ''}${out ? ' out' : ''}`}>
      <div className={`match ${known ? '' : 'open'} ${className}`}>
        {title}
        {when && <p className="match-when muted">{when}</p>}
        <Place {...shared} game={game} index={0} /><Place {...shared} game={game} index={1} />
      </div>
    </div>
  )
}

const Round = ({ name, children }: { name: string; children: ReactNode }) => <div className="round"><h3>{name}</h3><div className="round-games">{children}</div></div>

function RegionView({ region, ...shared }: Shared & { region: TournamentData['regions'][number] }) {
  return (
    <>
      <div className="tree rounds">
        {region.rounds.map((games, i) => (
          <Round key={i} name={ROUNDS[i]!}>{games.map((game, n) => <Match key={n} {...shared} game={game} out={i < 3} />)}</Round>
        ))}
      </div>
      {region.opening.length > 0 && (
        <section>
          <h2 className="opening-title">Opening round</h2>
          <p className="muted">The winners take the open places in the first round.</p>
          <div className="opening">{region.opening.map((game) => <Match key={game.game_id} {...shared} game={game} out={false} />)}</div>
        </section>
      )}
    </>
  )
}

function FinalFour({ data, ...shared }: Shared & { data: TournamentData }) {
  const champion = shared.teams.get(data.champion ?? 0)
  return (
    <>
      {champion && (
        <p className="tournament-champion"><Trophy size={22} aria-hidden /><Logo team={champion} size={40} /><span><b>{champion.full_name}</b> won the national championship</span></p>
      )}
      <div className="tree final-four">
        <Round name="Semifinals">{data.final_four.map((game, i) => <Match key={i} {...shared} game={game} />)}</Round>
        <Round name="National championship">{data.final && <Match {...shared} game={data.final} out={false} />}</Round>
      </div>
      {data.final_four.some((game) => game.teams.includes(null)) && <p className="note">Each region sends its winner here.</p>}
    </>
  )
}

function Waiting({ starts }: { starts: string | null }) {
  const today = useToday()
  const announced = starts && selectionSunday(starts)
  return (
    <div className="card explain">
      <h2>The field has not been announced yet</h2>
      {announced && today <= announced
        ? <p>The bracket comes out on Selection Sunday, <b>{fullDay(announced)}</b>. The first games are on {dayLabel(starts)}, and every result will be filled in here.</p>
        : <p>The bracket comes out on Selection Sunday, in mid-March. It will appear here with the first data update after that.</p>}
      <p><Link className="text-link" to="/standings">See the AP Top 25</Link></p>
    </div>
  )
}

export function Tournament() {
  const [params, change] = useParamState()
  const teams = useTeamMap()
  const favourites = useFavourites()
  const [traced, setTraced] = useState<number | null>(null)
  const shared: Shared = { teams, traced }
  const trace = (event: PointerEvent | FocusEvent) => {
    if ('pointerType' in event && event.pointerType !== 'mouse') return // a finger's first touch should open the team
    const id = (event.target as Element).closest<HTMLElement>('[data-team]')?.dataset.team
    setTraced(id ? Number(id) : null)
  }
  return (
    <div className="stack-md">
      <Title>Tournament bracket</Title>
      <Load queries={[useTournament(), useAllTeams()]}>
        {(data, _teams) => {
          if (!data.regions.length) return <Waiting starts={data.starts} />
          const names = data.regions.map((r) => r.name)
          // Opens where the interest is: the last games once they are set, or else a favourite's region.
          const mine = data.regions.find((r) => [...r.opening, ...r.rounds[0]!].some((g) => g.teams.some((t) => t && favourites.has(t.team_id))))
          const start = data.final_four.some((g) => g.teams.every(Boolean)) ? FINAL_FOUR : mine?.name ?? names[0]!
          const asked = params.get('region')
          const shown = asked && [...names, FINAL_FOUR].includes(asked) ? asked : start
          const region = data.regions.find((r) => r.name === shown)
          return (
            <>
              <Segments label="Region" options={[...names, FINAL_FOUR].map((name) => ({ value: name, label: name }))} value={shown} onChange={(v) => change({ region: v }, true)} />
              <div className={`bracket-page tournament${traced ? ' tracing' : ''}`} style={{ '--team': accent(teams.get(traced ?? 0)) } as CSSProperties}
                onPointerOver={trace} onPointerLeave={() => setTraced(null)} onFocus={trace} onBlur={() => setTraced(null)}>
                {region ? <RegionView key={shown} region={region} {...shared} /> : <FinalFour data={data} {...shared} />}
              </div>
            </>
          )
        }}
      </Load>
    </div>
  )
}
