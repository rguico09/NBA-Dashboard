import { Star, Trophy } from 'lucide-react'
import { useState, type CSSProperties, type FocusEvent, type PointerEvent, type ReactNode } from 'react'
import { Link } from '../components/Link'
import { Load, Segments, Title, useTeamMap, type TeamMap } from '../components/Page'
import { accent, Logo, record } from '../components/teams'
import { percent, podOf, project, type Place } from '../lib/bracket'
import { dayLabel, easternToday } from '../lib/dates'
import { useFavourites } from '../lib/favourites'
import { useParamState } from '../lib/params'
import { useBracket, useMeta, useTeams, type ConferenceBracket, type Team } from '../lib/query'

const SIDES = [{ value: 'West', label: 'West' }, { value: 'East', label: 'East' }] as const
const MODES = [{ value: 'current', label: 'Current seeds' }, { value: 'projected', label: 'Projected' }] as const
type Conference = (typeof SIDES)[number]['value']
type Mode = (typeof MODES)[number]['value']

interface Shared {
  teams: TeamMap
  projected: boolean
  /** The team whose route is lit up. */
  traced: number | null
}

interface TeamLineProps extends Shared {
  team?: Team
  seed?: number
  /** Replaces the record in projected mode. */
  chance?: number | null
  /** The weaker side of the matchup, shown a little dimmer. */
  behind?: boolean
  playIn?: boolean
  size?: number
}

function TeamLine({ team, seed, chance, behind, playIn, projected, traced, size = 22 }: TeamLineProps) {
  const favourite = useFavourites().has(team?.team_id ?? 0)
  if (!team) return null
  const value = projected && chance != null ? percent(chance) : record(team)
  const label = [seed, team.full_name, playIn && 'play-in', value, favourite && 'favourite'].filter(Boolean).join(', ')
  return (
    <Link className={`bracket-team${behind ? ' behind' : ''}${traced === team.team_id ? ' traced' : ''}`} data-team={team.team_id}
      to={`/teams/${team.team_id}`} aria-label={label}>
      {seed && <span className="rank">{seed}</span>}
      <Logo team={team} size={size} />
      <span className="name"><span className="long">{team.name}</span><span className="abbr">{team.abbreviation}</span></span>
      {favourite && <Star className="fav" size={12} aria-hidden />}
      {playIn && <span className="play-in-tag">Play-in</span>}
      <span className="end">{value}</span>
    </Link>
  )
}

/** A place nobody has reached yet: the teams that still could, dimmed. */
function Candidates({ ids, label, text, teams, traced, size = 20 }: Shared & { ids: number[]; label: string; text?: string; size?: number }) {
  return (
    <div className="candidates" role="img" aria-label={`${label}: ${ids.map((id) => teams.get(id)?.name).join(', ')}`} title={label}>
      {text && <span>{text}</span>}
      <span className="candidate-logos">
        {ids.map((id) => <span key={id} data-team={id} className={traced === id ? 'traced' : undefined}><Logo team={teams.get(id)} size={size} /></span>)}
      </span>
    </div>
  )
}

/** One matchup and the line that leads out of it. `on` means the traced team passes through. */
function Cell({ on, out = true, className = '', title, children }: { on: boolean; out?: boolean; className?: string; title?: string; children: ReactNode }) {
  return (
    <div className={`cell${on ? ' on' : ''}${out ? ' out' : ''}`}>
      <div className={`match ${className}`}>{title && <h4>{title}</h4>}{children}</div>
    </div>
  )
}

function Round({ name, children }: { name?: string; children: ReactNode }) {
  return <div className="round">{name !== undefined && <h3>{name}</h3>}<div className="round-games">{children}</div></div>
}

interface Side { bracket: ConferenceBracket; plan: ReturnType<typeof project> }

/** Which first-round matchup the traced team is heading for, or -1 when it is not in this conference. */
function tracedPod({ bracket, plan }: Side, { traced, projected }: Shared) {
  if (projected) {
    const pod = plan.first.findIndex((pair) => pair.some((place) => place.odds.team_id === traced))
    if (pod >= 0) return pod
  }
  const team = bracket.odds.find((t) => t.team_id === traced)
  return team ? podOf(team.seed) : -1
}

function Finals({ sides, ...shared }: Shared & { sides: Side[] }) {
  const { projected, teams } = shared
  const best = Math.max(...sides.map((s) => s.plan.champion.odds.finals))
  return (
    <Cell on={sides.some((side) => tracedPod(side, shared) >= 0)} out={false} className="finals-match">
      <h3><Trophy size={20} aria-hidden />NBA Finals</h3>
      {sides.map(({ bracket, plan }) => (
        <div className="finalist" key={bracket.conference}>
          <p className="muted">{bracket.conference} champion</p>
          {projected
            ? <TeamLine {...shared} team={teams.get(plan.champion.odds.team_id)} chance={plan.champion.odds.finals} behind={plan.champion.odds.finals < best} size={34} />
            : <Candidates {...shared} label={`${bracket.conference} champion, one of`} ids={bracket.first_round.flat().map((s) => s.team_id)} size={26} />}
        </div>
      ))}
      {projected && <p className="muted finals-note">Chance to win the title</p>}
    </Cell>
  )
}

function Tree({ side, finals, ...shared }: Shared & { side: Side; finals: ReactNode }) {
  const { bracket, plan } = side
  const { projected, teams } = shared
  const pod = tracedPod(side, shared)
  const slots = (i: number) => bracket.first_round[i]!.map((s) => s.team_id)
  const seeds = (i: number) => bracket.first_round[i]!.map((s) => s.seed).join(' v ')
  const pair = (places: Place[], round: 'first_round' | 'semifinals' | 'conference_finals') => {
    const best = Math.max(...places.map((p) => p.odds[round]))
    return places.map(({ seed, odds }) => (
      <TeamLine key={seed} {...shared} team={teams.get(odds.team_id)} chance={odds[round]} behind={odds[round] < best}
        seed={round === 'first_round' ? seed : undefined} playIn={round === 'first_round' && seed >= 7} />
    ))
  }
  return (
    <div className="tree rounds">
      <Round name="First round">
        {bracket.first_round.map((slotPair, i) => (
          <Cell key={i} on={pod === i}>
            {projected
              ? pair(plan.first[i]!, 'first_round')
              : slotPair.map((s, n) => <TeamLine key={s.seed} {...shared} team={teams.get(s.team_id)} seed={s.seed} playIn={s.provisional} behind={n === 1} />)}
          </Cell>
        ))}
      </Round>
      <Round name="Conference semis">
        {[0, 2].map((i) => (
          <Cell key={i} on={pod === i || pod === i + 1} className={projected ? '' : 'open'}>
            {projected
              ? pair(plan.semifinals[i / 2]!, 'semifinals')
              : [i, i + 1].map((n) => <Candidates key={n} {...shared} label={`Winner of ${seeds(n)}`} ids={slots(n)} />)}
          </Cell>
        ))}
      </Round>
      <Round name="Conference finals">
        <Cell on={pod >= 0} className={projected ? '' : 'open'}>
          {projected
            ? pair(plan.final, 'conference_finals')
            : [0, 2].map((i) => <Candidates key={i} {...shared} label={`Winner of ${seeds(i)} or ${seeds(i + 1)}`} ids={[...slots(i), ...slots(i + 1)]} />)}
        </Cell>
      </Round>
      <div className="own-finals"><Round name="NBA Finals">{finals}</Round></div>
    </div>
  )
}

/** The play-in: the loser of the first game and the winner of the second meet for the last place. */
function PlayIn({ side: { bracket, plan }, ...shared }: Shared & { side: Side }) {
  const { projected, teams, traced } = shared
  const seed = bracket.odds.find((t) => t.team_id === traced)?.seed ?? 0
  const [first, second, last] = bracket.play_in
  const odds = (id: number) => bracket.odds.find((t) => t.team_id === id)!
  const game = (index: number, { label, teams: slots }: ConferenceBracket['play_in'][number]) => {
    const real = slots.filter((s) => typeof s !== 'string')
    const best = projected ? Math.max(...real.map((s) => odds(s.team_id).play_in ?? 0)) : null
    return (
      <Cell key={label} title={label} on={index === 0 ? seed === 7 || seed === 8 : seed >= 9}>
        {real.map((s, n) => (
          <TeamLine key={s.seed} {...shared} team={teams.get(s.team_id)} seed={s.seed} chance={odds(s.team_id).play_in}
            behind={best === null ? n === 1 : odds(s.team_id).play_in! < best} />
        ))}
      </Cell>
    )
  }
  const lastTeams = [first!, second!].map((g) => g.teams.flatMap((s) => (typeof s === 'string' ? [] : [s.team_id])))
  const best = Math.max(...plan.lastPlayIn.map((t) => t.eighth))
  return (
    <div className="tree play-in">
      <Round>{game(0, first!)}{game(1, second!)}</Round>
      <Round>
        <Cell title={last!.label} on={seed >= 7} out={false} className={projected ? '' : 'open'}>
          {projected
            ? plan.lastPlayIn.map((t) => <TeamLine key={t.seed} {...shared} team={teams.get(t.team_id)} seed={t.seed} chance={t.eighth} behind={t.eighth < best} />)
            : last!.teams.map((text, i) => <Candidates key={i} {...shared} label={String(text)} text={String(text)} ids={lastTeams[i]!} />)}
        </Cell>
      </Round>
    </div>
  )
}

export function Bracket() {
  const [params, change] = useParamState()
  const { data: meta } = useMeta()
  const teams = useTeamMap()
  const [traced, setTraced] = useState<number | null>(null)
  const shown: Conference = params.get('conf') === 'East' ? 'East' : 'West'
  const mode: Mode = params.get('mode') === 'projected' ? 'projected' : 'current'
  const projected = mode === 'projected'
  const shared: Shared = { teams, projected, traced }

  const trace = (event: PointerEvent | FocusEvent) => {
    // A finger's first touch should open the team, not light up its route.
    if ('pointerType' in event && event.pointerType !== 'mouse') return
    const id = (event.target as Element).closest<HTMLElement>('[data-team]')?.dataset.team
    setTraced(id ? Number(id) : null)
  }
  const hide = (conference: string) => (conference === shown ? '' : ' other-side')

  return (
    <div className="stack-md">
      <Title>Playoff bracket</Title>
      <p className="muted">
        {projected ? 'The likeliest winner of every series, if the playoffs began today' : 'If the season ended today'}
        {meta && `, based on standings as of ${dayLabel(easternToday(new Date(meta.updated)))}`}.
      </p>
      <div className="filters">
        <Segments<Mode> label="Show" options={MODES} value={mode} onChange={(v) => change({ mode: v === 'current' ? null : v }, true)} />
        {/* Smaller screens show one conference at a time; wide ones show both and hide this. */}
        <div className="side-tabs"><Segments<Conference> label="Conference" options={SIDES} value={shown} onChange={(v) => change({ conf: v }, true)} /></div>
      </div>
      <Load queries={[useBracket(), useTeams()]}>
        {(brackets, _teams) => {
          const sides = SIDES.map((s) => {
            const bracket = brackets.find((b) => b.conference === s.value)!
            return { bracket, plan: project(bracket) }
          })
          const [west, east] = sides as [Side, Side]
          const finals = <Finals sides={sides} {...shared} />
          return (
            <div className={`bracket-page${traced ? ' tracing' : ''}`} style={{ '--team': accent(teams.get(traced ?? 0)) } as CSSProperties}
              onPointerOver={trace} onPointerLeave={() => setTraced(null)} onFocus={trace} onBlur={() => setTraced(null)}>
              <div className="bracket">
                <section className={`conf${hide('West')}`}><h2>West</h2><Tree side={west} finals={finals} {...shared} /></section>
                <div className={`finals${traced ? ` from-${teams.get(traced)?.conference}` : ''}`}>{finals}</div>
                <section className={`conf right${hide('East')}`}><h2>East</h2><Tree side={east} finals={finals} {...shared} /></section>
              </div>
              {projected && (
                <p className="note">
                  Each percentage is a team’s chance of getting through that round, including its chance of reaching it, so two opponents rarely add up to 100%.
                  The estimates use point margins this season and home court. They do not know about injuries, rest or trades.
                </p>
              )}
              <div className="play-ins">
                {sides.map((side) => (
                  <section key={side.bracket.conference} className={`conf${side.bracket.conference === 'East' ? ' right' : ''}${hide(side.bracket.conference)}`}>
                    <h2>{side.bracket.conference} play-in</h2>
                    <PlayIn side={side} {...shared} />
                  </section>
                ))}
              </div>
            </div>
          )
        }}
      </Load>
    </div>
  )
}
