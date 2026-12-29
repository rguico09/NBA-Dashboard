import { useState } from 'react'
import { Link } from '../components/Link'
import { Load, Segments, TeamSelect, Title, useTeamMap, type TeamMap } from '../components/Page'
import { Logo, PlayerName } from '../components/teams'
import { dayLabel } from '../lib/dates'
import { useLeague } from '../lib/league'
import { useParamState } from '../lib/params'
import { useTeams, useTransactions, type Move, type Transaction } from '../lib/query'
import { byDay, involves, isKind, sides, summary, type Kind } from '../lib/transactions'

const VIEWS = [
  { value: 'all', label: 'All' }, { value: 'trades', label: 'Trades' }, { value: 'signings', label: 'Signings' },
  { value: 'two-way', label: 'Call-ups and two-way' }, { value: 'waived', label: 'Waived' },
] as const satisfies readonly { value: Kind | 'all'; label: string }[]
type View = (typeof VIEWS)[number]['value']

const DAYS_SHOWN = 15

const capital = (text: string) => text[0]!.toUpperCase() + text.slice(1)

function Asset({ move, from }: { move: Move; from?: string }) {
  return (
    <li>
      {move.position ? <PlayerName id={move.player_id}>{move.name}</PlayerName> : <span>{capital(move.name)}</span>}
      {(move.position || from) && <span className="muted">{[move.position && capital(move.position), from && `from the ${from}`].filter(Boolean).join(', ')}</span>}
    </li>
  )
}

function Trade({ trade, teams }: { trade: Transaction; teams: TeamMap }) {
  const all = sides(trade)
  return (
    <article className="card trade" aria-label={`Trade between the ${all.map((s) => teams.get(s.teamId)?.name).join(', ')}`}>
      {all.map(({ teamId, received }) => {
        const team = teams.get(teamId)
        return (
          <div key={teamId}>
            <h3><Link className="cell-team" to={`/teams/${teamId}`}><Logo team={team} size={28} /><span className="name">{team?.name} receive</span></Link></h3>
            {received.length
              // With two teams, it is clear who each player came from.
              ? <ul>{received.map((m, i) => <Asset key={i} move={m} from={all.length > 2 ? teams.get(m.from_team_id ?? 0)?.name : undefined} />)}</ul>
              : <p className="muted">Nothing listed</p>}
          </div>
        )
      })}
    </article>
  )
}

function Single({ item, teams }: { item: Transaction; teams: TeamMap }) {
  const move = item.moves[0]!
  const team = teams.get(move.team_id)
  return (
    <li>
      <Link to={`/teams/${move.team_id}`} aria-label={team?.full_name}><Logo team={team} size={32} /></Link>
      <div>
        <p className="absent"><PlayerName id={move.player_id}>{move.name}</PlayerName>
          {move.position && <span className="points">{capital(move.position)}</span>}
          {move.called_up && <span className="pill called-up">Call-up</span>}</p>
        <p className="muted">{summary(item.kind, move, team?.name ?? 'team')}</p>
      </div>
    </li>
  )
}

export const Transactions = () => (useLeague().transactions ? <Log /> : <NoLog />)

function NoLog() {
  return (
    <div className="stack-md">
      <Title>Transactions</Title>
      <div className="card explain">
        <h2>College transfers are not available</h2>
        <p>Colleges do not trade, sign or waive players as NBA teams do. Players change schools through the transfer portal, and this dashboard has no source for those moves.</p>
        <p>To see who is on a team now, open its roster.</p>
        <p><Link className="text-link" to="/teams">Find a team</Link></p>
      </div>
    </div>
  )
}

function Log() {
  const [params, change] = useParamState()
  const teamMap = useTeamMap()
  const chosen = params.get('team') ?? ''
  const view = VIEWS.find((v) => v.value === params.get('show'))?.value ?? 'all'
  const [shown, setShown] = useState(DAYS_SHOWN)
  const filter = (changes: Parameters<typeof change>[0]) => {
    setShown(DAYS_SHOWN)
    change(changes, true)
  }
  return (
    <div className="stack-md">
      <Title>Transactions</Title>
      <Load queries={[useTeams(), useTransactions()]}>
        {(teams, log) => {
          const team = teams.find((t) => String(t.team_id) === chosen)
          const list = log.filter((t) => (view === 'all' || isKind(t, view)) && (!team || involves(t, team.team_id)))
          const days = byDay(list, teamMap)
          return (
            <>
              <div className="filters">
                <Segments<View> label="Kind of move" options={VIEWS} value={view} onChange={(v) => filter({ show: v === 'all' ? null : v })} />
                <TeamSelect teams={teams} value={team ? chosen : ''} onChange={(id) => filter({ team: id })} />
              </div>
              {days.slice(0, shown).map(({ day, trades, others }) => (
                <section key={day} className="report-group">
                  <h2>{dayLabel(day)}</h2>
                  <div className="reports">
                    {trades.map((t) => <Trade key={t.transaction_id} trade={t} teams={teamMap} />)}
                    {others.length > 0 && <ul className="card moves">{others.map((t) => <Single key={t.transaction_id} item={t} teams={teamMap} />)}</ul>}
                  </div>
                </section>
              ))}
              {!days.length && <p className="muted">{log.length ? 'No moves like this since 1 July.' : 'No moves have been loaded yet.'}</p>}
              {days.length > shown && <button className="button quiet more-days" onClick={() => setShown(shown + DAYS_SHOWN)}>Show earlier moves</button>}
              <p className="note">
                Every trade, signing and waiver since 1 July, from NBA.com. Players on two-way contracts split their time between the NBA and the G League. A call-up is one whose team then gave them a standard contract. Short G League assignments and recalls are not included.
              </p>
            </>
          )
        }}
      </Load>
    </div>
  )
}
