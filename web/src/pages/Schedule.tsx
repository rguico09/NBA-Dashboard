import { CalendarDays, ChevronLeft, ChevronRight } from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { GameGrid } from '../components/GameCard'
import { Load, Section, Segments, TeamSelect, Title, useTeamMap, type TeamMap } from '../components/Page'
import { fullDay, shortDay, useToday, weekday } from '../lib/dates'
import { useParamState } from '../lib/params'
import { useSchedule, useTeams, type Game } from '../lib/query'

const DAYS_PER_PAGE = 7
const VIEWS = [{ value: 'day', label: 'By day' }, { value: 'upcoming', label: 'Upcoming' }, { value: 'completed', label: 'Completed' }] as const
type View = (typeof VIEWS)[number]['value']

interface ViewProps { games: Game[]; teams: TeamMap; today: string }

function byDay(games: Game[]): Map<string, Game[]> {
  const days = new Map<string, Game[]>()
  for (const game of games) {
    const day = days.get(game.game_date)
    if (day) day.push(game)
    else days.set(game.game_date, [game])
  }
  return days
}

function DayView({ games, teams, today, day, first, last, onDay }: ViewProps & { day: string; first: string; last: string; onDay: (day: string) => void }) {
  const days = useMemo(() => byDay(games), [games])
  // Days without games are left out, except the one being shown.
  const list = useMemo(() => [...new Set([...days.keys(), day])].sort(), [days, day])
  const index = list.indexOf(day)
  const strip = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const box = strip.current
    const chosen = box?.querySelector<HTMLElement>('[aria-current]')
    if (box && chosen) box.scrollTo({ left: chosen.offsetLeft - (box.clientWidth - chosen.offsetWidth) / 2 })
  }, [day, list])
  const shown = days.get(day)
  const step = (to: string | undefined, label: string, icon: React.ReactNode) => (
    <button className="icon-button" aria-label={label} disabled={!to} onClick={() => to && onDay(to)}>{icon}</button>
  )
  return (
    <>
      <div className="day-nav">
        {step(list[index - 1], 'Previous day with games', <ChevronLeft aria-hidden />)}
        <div className="day-strip" ref={strip}>
          {list.map((d) => (
            <button key={d} aria-current={d === day ? 'date' : undefined} onClick={() => onDay(d)} aria-label={fullDay(d)}>
              <small>{d === today ? 'Today' : weekday(d)}</small><b>{Number(d.slice(8))}</b><small>{shortDay(d).split(' ')[0]}</small>
            </button>
          ))}
        </div>
        {step(list[index + 1], 'Next day with games', <ChevronRight aria-hidden />)}
      </div>
      <Section title={fullDay(day)} action={
        <span className="day-actions">
          {day !== today && today >= first && today <= last && <button className="text-link" onClick={() => onDay(today)}>Today</button>}
          <span className="date-pick">
            <input type="date" aria-label="Go to a date" value={day} min={first} max={last}
              onChange={(event) => event.target.value && onDay(event.target.value)} />
            <CalendarDays aria-hidden />
          </span>
        </span>
      }>
        {shown ? <GameGrid games={shown} teams={teams} showChance /> : <p className="muted">No games on this day. Use the arrows to jump to the next one.</p>}
      </Section>
    </>
  )
}

function ListView({ games, teams, today, completed }: ViewProps & { completed: boolean }) {
  const [limit, setLimit] = useState(DAYS_PER_PAGE)
  const days = [...byDay(games.filter((g) => (completed ? g.final : !g.final && g.game_date >= today)))]
  if (completed) days.reverse()
  if (!days.length) return <p className="muted">No {completed ? 'completed' : 'upcoming'} games.</p>
  return (
    <>
      {days.slice(0, limit).map(([day, list]) => (
        <Section key={day} title={fullDay(day)}><GameGrid games={list} teams={teams} showChance /></Section>
      ))}
      {days.length > limit && <button className="button quiet" onClick={() => setLimit(limit + DAYS_PER_PAGE)}>Show more days</button>}
    </>
  )
}

function ChanceHelp() {
  return (
    <details className="card help">
      <summary>How are the win percentages calculated?</summary>
      <p>The percentage beside each team in an upcoming game is our estimate of how likely they are to win. It is based on two things:</p>
      <ul>
        <li><b>How each team has played this season.</b> We look at how many points they usually win or lose by. Results count for less early in the season, when there are only a few games to go on.</li>
        <li><b>Who is playing at home.</b> The home team gets a small boost, unless the game is at a neutral site, such as one played abroad.</li>
      </ul>
      <p><b>Good to know</b></p>
      <ul>
        <li>Injuries, rest days and trades are not included.</li>
        <li>A team with a worse record can still be the favourite, because the size of wins and losses matters, not just how many there are.</li>
        <li>Games further away are less certain, since they are based on how teams are playing now. The percentages change as new results come in.</li>
        <li>These are estimates, not guarantees. A team with a 70% chance would still lose about 3 times in 10.</li>
      </ul>
    </details>
  )
}

export function Schedule() {
  const [params, change] = useParamState()
  const today = useToday()
  const teams = useTeamMap()
  const view = VIEWS.find((v) => v.value === params.get('view'))?.value ?? 'day'
  const team = params.get('team') ?? ''
  return (
    <div className="stack-md">
      <Title>Schedule</Title>
      <Load queries={[useTeams(), useSchedule()]}>
        {(teamList, all) => {
          const first = all[0]?.game_date ?? today
          const last = all.at(-1)?.game_date ?? today
          const wanted = params.get('day') ?? ''
          const asked = /^\d{4}-\d{2}-\d{2}$/.test(wanted) && !Number.isNaN(Date.parse(wanted)) ? wanted : today
          const day = asked < first ? first : asked > last ? last : asked
          const games = team ? all.filter((g) => String(g.home_id) === team || String(g.away_id) === team) : all
          return (
            <>
              <div className="filters">
                <Segments<View> label="View" options={VIEWS} value={view} onChange={(v) => change({ view: v === 'day' ? null : v })} />
                <TeamSelect teams={teamList} value={team} onChange={(id) => change({ team: id }, true)} />
              </div>
              {view === 'day'
                ? <DayView {...{ games, teams, today, day, first, last }} onDay={(d) => change({ day: d }, true)} />
                : <ListView key={view + team} {...{ games, teams, today }} completed={view === 'completed'} />}
              {view !== 'completed' && <ChanceHelp />}
            </>
          )
        }}
      </Load>
    </div>
  )
}
