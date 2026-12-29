import { useParams } from 'react-router'
import { GameRows } from '../components/GameRow'
import { Load, Section, TabTitle, useTeamMap } from '../components/Page'
import { Table, type Column } from '../components/Table'
import { Logo, PlayerName, record, StarButton, teamColor } from '../components/teams'
import { useToday } from '../lib/dates'
import { useLeague } from '../lib/league'
import { ordinal } from '../lib/champions'
import { useSchedule, useTeam, type RosterPlayer } from '../lib/query'
import { dashed, headshot, MEANINGS, one, STATS } from '../lib/text'

// Points, rebounds and assists sit next to the name so phones show them without scrolling.
const FIRST = ['PPG', 'RPG', 'APG']
const stat = (key: string): Column<RosterPlayer> => (
  { key, label: key, help: MEANINGS[key], sort: (p) => p.stats?.[key] ?? null, cell: (p) => one(p.stats?.[key]) })
const fact = (key: 'class_year' | 'jersey' | 'position' | 'height' | 'weight' | 'age' | 'experience', label: string, help?: string): Column<RosterPlayer> => (
  { key, label, help, cell: (p) => p[key] ?? '–' })

const columns = (ncaa: boolean): Column<RosterPlayer>[] => [
  {
    key: 'player', label: 'Player', left: true, sort: (p) => p.name,
    cell: (p) => {
      const photo = headshot(p.headshot, 96)
      return (
        <span className="cell-player">
          {photo ? <img src={photo} crossOrigin="anonymous" width={40} height={29} alt="" loading="lazy" /> : <span className="no-photo" />}
          <PlayerName id={p.player_id}>{p.name}</PlayerName>
        </span>
      )
    },
  },
  ...FIRST.map(stat),
  { key: 'GP', label: 'GP', help: MEANINGS.GP, sort: (p) => p.gp, cell: (p) => p.gp ?? '–' },
  ...STATS.filter((s) => !FIRST.includes(s)).map(stat),
  fact('jersey', 'No.'), fact('position', 'Pos', 'Position'),
  ...(ncaa ? [{ ...fact('class_year', 'Class'), sort: (p: RosterPlayer) => p.experience }] : [{ ...fact('age', 'Age'), sort: (p: RosterPlayer) => p.age }]),
  fact('height', 'Height'), fact('weight', 'Weight'),
  ...(ncaa ? [] : [{ ...fact('experience', 'Exp', 'Years in the NBA'), sort: (p: RosterPlayer) => p.experience }]),
]

export function Team() {
  const { id = '' } = useParams()
  const today = useToday()
  const ncaa = useLeague().key === 'ncaa'
  const teams = useTeamMap()
  return (
    <Load queries={[useTeam(id), useSchedule()]} missing="Team not found">
      {({ team, roster }, games) => {
        const next = games.filter((g) => (g.home_id === team.team_id || g.away_id === team.team_id) && g.state === 'pre' && g.game_date >= today).slice(0, 5)
        return (
          <div className="stack-lg">
            <TabTitle>{team.full_name}</TabTitle>
            <header className="card glow hero starred" style={teamColor(team)}>
              <Logo team={team} size={76} />
              <div>
                <h1>{team.full_name}</h1>
                <p>{record(team)} · {ncaa && team.rank && `No. ${team.rank} in the AP poll · `}{ncaa ? `${ordinal(team.seed)} in the ${team.conference_name}` : `No. ${team.seed} in the ${team.conference}`}</p>
                <p className="muted">{ncaa && `Conference ${dashed(team.conf_record)} · `}Home {dashed(team.home)} · Road {dashed(team.road)} · Last 10 {dashed(team.last_ten)} · Streak {team.streak ?? '–'}</p>
              </div>
              <StarButton team={team} />
            </header>
            <Section title="Next games" note={next.length ? 'Shown in your local time' : undefined}>
              {next.length ? <GameRows games={next} teams={teams} withDate /> : <p className="muted">No games scheduled.</p>}
            </Section>
            <Section title="Roster and averages" note="Select a column heading to sort.">
              <Table key={id} label="Roster and averages" columns={columns(ncaa)} rows={roster} rowKey={(p) => p.player_id} />
              <p className="note">{ncaa ? 'Averages from every game this season.' : 'Regular-season averages across all teams this season.'} “–” means no games played or no attempts.</p>
            </Section>
          </div>
        )
      }}
    </Load>
  )
}
