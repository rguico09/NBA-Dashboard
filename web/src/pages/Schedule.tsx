import { CalendarDays, ChevronLeft, ChevronRight, Star } from 'lucide-react'
import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { GameRows } from '../components/GameRow'
import { Load, Segments, TeamSelect, Title, useTeamMap, type TeamMap } from '../components/Page'
import { allDays, dayLabel, fullDay, monthOf, timesNote, isNight, useToday, weekday } from '../lib/dates'
import { useFavourites } from '../lib/favourites'
import { useLeague } from '../lib/league'
import { useParamState } from '../lib/params'
import { useSchedule, useTeams, type Game, type Team } from '../lib/query'

const DAYS_PER_PAGE = 7
const VIEWS = [{ value: 'calendar', label: 'Calendar' }, { value: 'list', label: 'List' }] as const
const STATUSES = [{ value: 'upcoming', label: 'Upcoming' }, { value: 'completed', label: 'Completed' }] as const
type View = (typeof VIEWS)[number]['value']
type Status = (typeof STATUSES)[number]['value']

interface ViewProps { games: Game[]; teams: TeamMap; today: string }

function groupBy(games: Game[], key: (game: Game) => string): Map<string, Game[]> {
  const groups = new Map<string, Game[]>()
  for (const game of games) {
    const group = groups.get(key(game))
    if (group) group.push(game)
    else groups.set(key(game), [game])
  }
  return groups
}
const byDay = (games: Game[]) => groupBy(games, (game) => game.game_date)
const tipoffs = (games: Game[]) => games.filter((g) => g.state === 'pre' && !g.time_tbd).map((g) => g.tipoff_et)

/** "Monday, December 28", or "Monday night, December 28" when some games start after midnight for the visitor. */
function dayTitle(day: string, games: Game[]) {
  return isNight(day, tipoffs(games)) ? dayLabel(day).replace(' ', ' night, ') : dayLabel(day)
}

function PredictionHelp() {
  const ncaa = useLeague().key === 'ncaa'
  return (
    <>
      <button className="quiet-link help-link" popoverTarget="prediction-help">How predictions work</button>
      <div id="prediction-help" popover="auto" className="popover" role="dialog" aria-label="How predictions work">
        <p>The bar shows our estimate of how likely each team is to win. It is based on two things:</p>
        <ul>
          <li><b>How each team has played this season.</b> We look at how many points they usually win or lose by{ncaa && ', and how strong their opponents were'}. Results count for less early in the season, when there are only a few games to go on.</li>
          <li><b>Who is playing at home.</b> The home team gets a small boost, unless the game is at a neutral site, such as {ncaa ? 'a tournament' : 'one played abroad'}.</li>
        </ul>
        <p><b>Good to know</b></p>
        <ul>
          <li>Injuries{ncaa ? ' and rest days' : ', rest days and trades'} are not included.</li>
          <li>A team with a worse record can still be the favourite, because the size of wins and losses matters, not just how many there are.</li>
          <li>Games further away are less certain, and the numbers change as new results come in.</li>
          {ncaa && <li>There is no estimate for games against teams from outside Division I.</li>}
          <li>A team with a 70% chance would still lose about 3 times in 10.</li>
        </ul>
      </div>
    </>
  )
}

/** The time zone and the prediction help, for when upcoming games are on show. */
function UpcomingNotes({ games }: { games: Game[] }) {
  const times = tipoffs(games)
  if (!games.some((g) => g.state === 'pre')) return null
  return <>{times.length > 0 && <span className="muted">{timesNote(times)}</span>}<PredictionHelp /></>
}

interface StripProps { days: Map<string, Game[]>; day: string; first: string; last: string; today: string; onDay: (day: string) => void }

/** Every day of the season, with how many games it has. Days without any are dimmed. */
function DateStrip({ days, day, first, last, today, onDay }: StripProps) {
  const favourites = useFavourites()
  const months = useMemo(() => {
    const groups = new Map<string, string[]>()
    for (const d of allDays(first, last)) groups.set(d.slice(0, 7), [...(groups.get(d.slice(0, 7)) ?? []), d])
    return [...groups.values()]
  }, [first, last])
  const strip = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const box = strip.current
    const chosen = box?.querySelector<HTMLElement>('[aria-current]')
    if (box && chosen) box.scrollTo({ left: chosen.offsetLeft - (box.clientWidth - chosen.offsetWidth) / 2 })
  }, [day, months])
  const withGames = [...days.keys()]
  const step = (to: string | undefined, label: string, icon: ReactNode) => (
    <button className="icon-button" aria-label={label} disabled={!to} onClick={() => to && onDay(to)}>{icon}</button>
  )
  return (
    <div className="day-nav">
      {step(withGames.findLast((d) => d < day), 'Previous day with games', <ChevronLeft aria-hidden />)}
      <div className="day-strip" ref={strip}>
        {months.map((list) => (
          <div key={list[0]} className="month">
            <span className="month-name" aria-hidden>{monthOf(list[0]!)}</span>
            <div>
              {list.map((d) => {
                const games = days.get(d) ?? []
                const favourite = games.some((g) => favourites.has(g.home_id) || favourites.has(g.away_id))
                const count = games.length === 1 ? '1 game' : games.length ? `${games.length} games` : 'no games'
                return (
                  <button key={d} className={games.length ? undefined : 'no-games'} aria-current={d === day ? 'date' : undefined}
                    aria-label={`${fullDay(d)}, ${count}${favourite ? ', a favourite plays' : ''}`} title={count + (favourite ? ', a favourite plays' : '')} onClick={() => onDay(d)}>
                    <small>{d === today ? 'Today' : weekday(d)}</small>
                    <b>{Number(d.slice(8))}</b>
                    <small className="count">{games.length || '–'}{favourite && <Star size={9} aria-hidden />}</small>
                  </button>
                )
              })}
            </div>
          </div>
        ))}
      </div>
      {step(withGames.find((d) => d > day), 'Next day with games', <ChevronRight aria-hidden />)}
      <span className="date-pick" title="Go to a date">
        <input type="date" aria-label="Go to a date" value={day} min={first} max={last}
          onChange={(event) => event.target.value && onDay(event.target.value)} />
        <CalendarDays aria-hidden />
      </span>
    </div>
  )
}

function CalendarView({ games, teams, today, all, ...strip }: ViewProps & { all: boolean } & Omit<StripProps, 'days'>) {
  const { day, first, last, onDay } = strip
  const days = useMemo(() => byDay(games), [games])
  const shown = days.get(day) ?? []
  return (
    <>
      <DateStrip {...strip} days={days} today={today} />
      <section>
        <div className="day-head">
          <h2>{dayTitle(day, shown)}</h2>
          <UpcomingNotes games={shown} />
          {day !== today && today >= first && today <= last && <button className="quiet-link to-today" onClick={() => onDay(today)}><span className="full">Back to today</span><span className="short">Today</span></button>}
        </div>
        {shown.length ? <GameRows key={day} games={shown} teams={teams} /> : <p className="muted">No {all ? '' : 'matching '}games on this day. Use the arrows to jump to the next one.</p>}
      </section>
    </>
  )
}

function ListView({ games, teams, today, status, onStatus }: ViewProps & { status: Status; onStatus: (status: Status) => void }) {
  const [limit, setLimit] = useState(DAYS_PER_PAGE)
  const completed = status === 'completed'
  const days = [...byDay(games.filter((g) => (completed ? g.final : !g.final && g.game_date >= today)))]
  if (completed) days.reverse()
  const visible = days.slice(0, limit)
  return (
    <>
      <div className="day-head list-head">
        <Segments<Status> label="Status" options={STATUSES} value={status} onChange={onStatus} />
        <UpcomingNotes games={visible.flatMap(([, list]) => list)} />
      </div>
      {!days.length && <p className="muted">No {status} games.</p>}
      {visible.map(([day, list]) => (
        <section key={day}><div className="day-head"><h2>{dayTitle(day, list)}</h2></div><GameRows games={list} teams={teams} /></section>
      ))}
      {days.length > limit && <button className="button quiet" onClick={() => setLimit(limit + DAYS_PER_PAGE)}>Show more days</button>}
    </>
  )
}

/** Which college games to show. A day can have 180, so the page opens on the ranked teams. */
function CollegeFilter({ teams, show, team, onChange }: { teams: Team[]; show: string; team: string; onChange: (changes: { show?: string; team?: string }) => void }) {
  const conferences = [...new Map(teams.map((t) => [t.conference, t.conference_name]))].sort(([, a], [, b]) => a.localeCompare(b))
  return (
    <label className="field">
      <span className="visually-hidden">Games shown</span>
      <select value={team ? `team ${team}` : show} onChange={(event) => {
        const { value } = event.target
        onChange(value.startsWith('team ') ? { team: value.slice(5) } : { show: value })
      }}>
        <option value="">Top 25 teams</option>
        <option value="favourites">Favourite teams</option>
        <option value="all">All games</option>
        <optgroup label="Conferences">{conferences.map(([short, name]) => <option key={short} value={short}>{name}</option>)}</optgroup>
        <optgroup label="Teams">{teams.map((t) => <option key={t.team_id} value={`team ${t.team_id}`}>{t.full_name}</option>)}</optgroup>
      </select>
    </label>
  )
}

function ScheduleSkeleton() {
  return (
    <div className="stack-md">
      <div className="skeleton controls-shape" />
      <div className="skeleton strip-shape" />
      <section className="rows-loading"><div className="day-head"><div className="skeleton heading" /></div>
        <div className="rows">{[1, 2, 3, 4, 5].map((n) => <div key={n} className="skeleton row-shape" />)}</div></section>
    </div>
  )
}

export function Schedule() {
  const [params, change] = useParamState()
  const today = useToday()
  const teams = useTeamMap()
  const asked = params.get('view')
  // Older links used the status itself as the view.
  const view: View = asked === 'list' || asked === 'upcoming' || asked === 'completed' ? 'list' : 'calendar'
  const status: Status = asked === 'completed' || params.get('status') === 'completed' ? 'completed' : 'upcoming'
  const team = params.get('team') ?? ''
  const show = params.get('show') ?? ''
  const ncaa = useLeague().key === 'ncaa'
  const favourites = useFavourites()
  return (
    <div className="stack-md">
      <Title>Schedule</Title>
      <Load queries={[useTeams(), useSchedule()]} skeleton={<ScheduleSkeleton />}>
        {(teamList, all) => {
          const first = all[0]?.game_date ?? today
          const last = all.at(-1)?.game_date ?? today
          const wanted = params.get('day') ?? ''
          const valid = /^\d{4}-\d{2}-\d{2}$/.test(wanted) && !Number.isNaN(Date.parse(wanted)) ? wanted : today
          const day = valid < first ? first : valid > last ? last : valid
          const included = (id: number) => {
            const side = teams.get(id)
            return show === 'favourites' ? favourites.has(id) : show ? side?.conference === show : !!side?.rank
          }
          const everything = !team && (!ncaa || show === 'all')
          const games = team ? all.filter((g) => String(g.home_id) === team || String(g.away_id) === team)
            : everything ? all : all.filter((g) => included(g.home_id) || included(g.away_id))
          return (
            <>
              <div className="filters">
                <Segments<View> label="View" options={VIEWS} value={view} onChange={(v) => change({ view: v === 'list' ? v : null, status: null })} />
                {ncaa
                  ? <CollegeFilter teams={teamList} {...{ show, team }} onChange={(next) => change({ team: null, show: null, ...next }, true)} />
                  : <TeamSelect teams={teamList} value={team} onChange={(id) => change({ team: id }, true)} />}
              </div>
              {view === 'calendar'
                ? <CalendarView {...{ games, teams, today, day, first, last }} all={everything} onDay={(d) => change({ day: d }, true)} />
                : <ListView key={status + team + show} {...{ games, teams, today, status }}
                    onStatus={(s) => change({ view: 'list', status: s === 'completed' ? s : null }, true)} />}
            </>
          )
        }}
      </Load>
    </div>
  )
}
