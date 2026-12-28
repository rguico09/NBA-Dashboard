import { Link } from 'react-router'
import { Load, Section, Segments, Title, useTeamMap, type TeamMap } from '../components/Page'
import { Logo, record } from '../components/teams'
import { dayLabel, easternToday } from '../lib/dates'
import { useParamState } from '../lib/params'
import { useBracket, useMeta, useTeams, type ConferenceBracket, type Slot } from '../lib/query'

const SIDES = [{ value: 'West', label: 'West' }, { value: 'East', label: 'East' }] as const
type Conference = (typeof SIDES)[number]['value']

function TeamLine({ slot, teams, full }: { slot: Slot; teams: TeamMap; full?: boolean }) {
  const team = teams.get(slot.team_id)
  if (!team) return null
  return (
    <Link className="bracket-team" to={`/teams/${team.team_id}`} aria-label={`${slot.seed}, ${team.full_name}, ${record(team)}`}>
      <span className={slot.provisional && !full ? 'rank play-in-seed' : 'rank'}>{slot.seed}</span><Logo team={team} size={22} />
      <span className="name">{full ? team.name : team.abbreviation}</span><span className="end muted">{record(team)}</span>
    </Link>
  )
}

function Tree({ bracket, teams }: { bracket: ConferenceBracket; teams: TeamMap }) {
  const matches = bracket.first_round.map(([a, b], i) => (
    <div className="cell" key={i}><div className="match">{a && <TeamLine slot={a} teams={teams} />}{b && <TeamLine slot={b} teams={teams} />}</div></div>
  ))
  const waiting = <div className="cell in"><div className="match tbd">TBD</div></div>
  return (
    <div className="tree">
      <div className="round"><div className="pair join">{matches.slice(0, 2)}</div><div className="pair join">{matches.slice(2)}</div></div>
      <div className="round"><div className="pair join">{waiting}{waiting}</div></div>
      <div className="round"><div className="pair">{waiting}</div></div>
    </div>
  )
}

export function Bracket() {
  const [params, change] = useParamState()
  const { data: meta } = useMeta()
  const teams = useTeamMap()
  const side: Conference = params.get('conf') === 'East' ? 'East' : 'West'
  return (
    <div className="stack-md">
      <Title>Playoff bracket</Title>
      <p className="muted">
        If the season ended today{meta && `, based on standings as of ${dayLabel(easternToday(new Date(meta.updated)))}`}.
      </p>
      {/* Phones show one conference at a time; wider screens show both and hide this. */}
      <div className="narrow-only"><Segments<Conference> label="Conference" options={SIDES} value={side} onChange={(v) => change({ conf: v }, true)} /></div>
      <Load queries={[useBracket(), useTeams()]}>
        {(brackets, _teams) => {
          const [west, east] = SIDES.map((s) => brackets.find((b) => b.conference === s.value)!) as [ConferenceBracket, ConferenceBracket]
          const hide = (conference: string) => (conference === side ? '' : ' wide-only')
          return (
            <>
              <div className="bracket">
                <div className={`conf${hide('West')}`}><h2>West</h2><Tree bracket={west} teams={teams} /></div>
                <div className="finals"><h2>NBA Finals</h2><div className="match tbd">TBD</div></div>
                <div className={`conf right${hide('East')}`}><h2>East</h2><Tree bracket={east} teams={teams} /></div>
              </div>
              <p className="note">Each side runs from the first round to the conference finals. Seeds 7 and 8 (blue numbers) are provisional. The play-in decides them.</p>
              {[west, east].map((bracket) => (
                <div key={bracket.conference} className={hide(bracket.conference)}>
                  <Section title={`${bracket.conference} play-in`}>
                    <div className="play-in">
                      {bracket.play_in.map((game) => (
                        <div className="card" key={game.label}>
                          <h3>{game.label}</h3>
                          {game.teams.map((t) => (typeof t === 'string'
                            ? <p key={t} className="bracket-team muted">{t}</p>
                            : <TeamLine key={t.seed} slot={t} teams={teams} full />))}
                        </div>
                      ))}
                    </div>
                  </Section>
                </div>
              ))}
            </>
          )
        }}
      </Load>
    </div>
  )
}
