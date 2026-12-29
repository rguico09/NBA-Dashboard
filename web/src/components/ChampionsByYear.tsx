import { ChevronRight, Star } from 'lucide-react'
import { useRef, useState } from 'react'
import { Link } from './Link'
import { byDecade, decider, matchesTeam, ordinal, type ChampionRow } from '../lib/champions'
import { useFavourites } from '../lib/favourites'
import { useLeague } from '../lib/league'
import type { History, HistorySeason } from '../lib/query'
import type { TeamMap } from './Page'
import { useRowLink } from './Table'
import { Crest, teamColor } from './teams'

/** Keeps its own copy of the text, because the URL updates a moment later and would drop letters. */
export function FindTeam({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  const [text, setText] = useState(value)
  return (
    <input type="search" className="find-team" placeholder="Find a team" aria-label="Find a team" value={text}
      onChange={(event) => { setText(event.target.value); onChange(event.target.value) }} />
  )
}

const winners = (season: HistorySeason, key: string) => season.awards.find((a) => a.key === key)?.winners ?? []

/** Who won an award, or a dash that says why nobody did. */
function AwardCell({ season, award, label, since, both }: { season: HistorySeason; award: string; label: string; since?: HistorySeason; both?: boolean }) {
  const names = winners(season, award).map((w) => w.name).join(', ')
  const reason = since && season.season < since.season ? `Not awarded until ${since.label}` : 'Not awarded'
  return (
    <td role="cell" data-label={label}>
      {names || <span className="not-yet" title={reason}><span aria-hidden>–</span><span className="visually-hidden">{reason}</span></span>}
      {both && <span className="new-tag" title="Won both awards in the same season">Both<span className="visually-hidden"> awards</span></span>}
    </td>
  )
}

interface RowProps {
  row: ChampionRow
  teams: TeamMap
  found: (side: HistorySeason['champion']) => boolean
  since: Record<string, HistorySeason | undefined>
}

/** The whole row opens the season, where every name has its own link. */
function Row({ row: { season: s, joinsAbove, joinsBelow }, teams, found, since }: RowProps) {
  const favourites = useFavourites()
  const open = useRowLink()
  const { awards } = useLeague().finals
  const [first, second] = awards.map((a) => a.key) as [string, string]
  const team = teams.get(s.champion.team_id ?? 0)
  const path = `?season=${s.season}`
  const star = (id: number | null) => id !== null && favourites.has(id) && <Star className="favourite-mark" size={14} role="img" aria-label="Favourite" />
  const both = winners(s, second).some((w) => winners(s, first).some((f) => f.page === w.page))
  return (
    <tr role="row" className={['champion-row', joinsAbove && 'joins-above', joinsBelow && 'joins-below'].filter(Boolean).join(' ')} style={teamColor(team)} onClick={(event) => open(event, path)}>
      <td role="cell" className={`season-cell${joinsAbove || joinsBelow ? ' streak-line' : ''}`}><Link to={path}>{s.label}</Link></td>
      <td role="cell" className="champion-cell">
        <div>
          <Crest badge={s.champion.badge} team={team} size={30} />
          <span>{s.champion.name}</span>
          {star(s.champion.team_id)}
          <span className="title-number">{s.vacated ? 'Vacated' : `${ordinal(s.title_number)} title`}</span>
        </div>
      </td>
      <td role="cell" className="result-cell">{decider(s).join('–')}</td>
      <td role="cell" className={`runner-cell${found(s.runner_up) ? ' found' : ''}`}>{s.runner_up.name}{star(s.runner_up.team_id)}</td>
      {awards.map(({ key, label }) => <AwardCell key={key} season={s} award={key} label={label} since={since[key]} both={both && key === second} />)}
      <td role="cell" className="go"><ChevronRight size={18} aria-hidden /></td>
    </tr>
  )
}

export function ChampionsByYear({ data, teams, find }: { data: History; teams: TeamMap; find: string }) {
  const table = useRef<HTMLTableElement>(null)
  const { finals } = useLeague()
  // Today's name counts too, so "Thunder" also finds the SuperSonics.
  const matches = (side: HistorySeason['champion']) => matchesTeam(find, [side.name, teams.get(side.team_id ?? 0)?.full_name])
  const decades = byDecade(data.seasons.filter((s) => matches(s.champion) || matches(s.runner_up)))
  const count = decades.reduce((sum, d) => sum + d.rows.length, 0)
  const first = (award: string) => data.seasons.findLast((s) => winners(s, award).length)
  const since = Object.fromEntries(finals.awards.map(({ key }) => [key, first(key)]))
  const jump = (decade: number) => {
    const body = table.current?.querySelector<HTMLElement>(`#decade-${decade}`)
    body?.scrollIntoView()
    body?.querySelector<HTMLElement>('.decade')?.focus({ preventScroll: true })
  }
  return (
    <div>
      <p role="status" className={find.trim() ? 'muted' : 'visually-hidden'}>
        {find.trim() && (count ? `${count} ${count === 1 ? finals.many.replace(/games$/, 'game') : finals.many}` : `No team called “${find.trim()}” has reached ${finals.the}.`)}
      </p>
      {decades.length > 1 && (
        <nav className="decade-links" aria-label="Decades">
          {decades.map(({ decade }) => <button key={decade} onClick={() => jump(decade)}>{decade}s</button>)}
        </nav>
      )}
      {count > 0 && (
        <table className="champions" role="table" aria-label="Champions by year" ref={table}>
          <thead role="rowgroup">
            <tr role="row">
              {['Season', 'Champion', finals.result, 'Runner-up', ...finals.awards.map((a) => a.label)].map((label) => <th key={label} role="columnheader" scope="col" className={{ [finals.result]: 'result-cell', 'Runner-up': 'runner-cell' }[label]}>{label}</th>)}
              <th role="columnheader" scope="col"><span className="visually-hidden">Open</span></th>
            </tr>
          </thead>
          {decades.map(({ decade, rows }) => (
            <tbody key={decade} role="rowgroup" id={`decade-${decade}`}>
              <tr role="row" className="decade" tabIndex={-1}><th role="rowheader" scope="rowgroup" colSpan={7}>{decade}s</th></tr>
              {rows.map((row) => <Row key={row.season.season} {...{ row, teams, since }} found={(side) => !!find.trim() && matches(side)} />)}
            </tbody>
          ))}
        </table>
      )}
    </div>
  )
}
