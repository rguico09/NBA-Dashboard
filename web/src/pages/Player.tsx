import { useState } from 'react'
import { useParams } from 'react-router'
import { Link } from '../components/Link'
import { PointsChart, ShotChart } from '../components/charts'
import { BOX_COLUMNS } from '../components/GameSheet'
import { Load, Section, TabTitle, useTeamMap, type TeamMap } from '../components/Page'
import { Table, type Column } from '../components/Table'
import { Logo, teamColor } from '../components/teams'
import { shortDay } from '../lib/dates'
import { useLeague } from '../lib/league'
import { withParams } from '../lib/params'
import { useMeta, usePlayer, type LogGame, type PlayerDetail } from '../lib/query'
import { headshot, MEANINGS, one, STATS } from '../lib/text'

const RECENT = 10
const MAIN = ['PPG', 'RPG', 'APG']

const zoneColumns = (ncaa: boolean): Column<PlayerDetail['zones'][number]>[] => [
  { key: 'zone', label: 'Area', left: true, cell: (z) => z.zone },
  { key: 'fg', label: 'FG', help: 'Field goals made-attempted', cell: (z) => `${z.made}-${z.attempts}` },
  { key: 'pct', label: 'FG%', help: 'Field goal percentage from this area', cell: (z) => one(z.pct) },
  { key: 'league', label: ncaa ? 'Div. I' : 'NBA', help: ncaa ? 'Division I field goal percentage from this area' : 'League field goal percentage from this area', cell: (z) => one(z.league_pct) },
  { key: 'share', label: 'Shots', help: "Share of this player's shots", cell: (z) => `${z.share.toFixed(0)}%` },
]

const opponent = (game: LogGame, teams: TeamMap) => `${game.home || (game.neutral && teams.get(game.opponent_id)?.league === 'ncaa') ? 'vs' : 'at'} ${teams.get(game.opponent_id)?.abbreviation ?? ''}`

function logColumns(teams: TeamMap): Column<LogGame>[] {
  return [
    {
      key: 'game', label: 'Game', left: true,
      cell: (g) => (
        <Link className="cell-game" to={withParams(new URLSearchParams(), { game: g.game_id })} state={{ opened: true }} preventScrollReset>
          <Logo team={teams.get(g.opponent_id)} size={24} />
          <span><b>{opponent(g, teams)}</b><small className="muted">{shortDay(g.tipoff_et.slice(0, 10))}{!g.counts && ' · Cup final*'}</small></span>
        </Link>
      ),
    },
    {
      key: 'result', label: 'Result', left: true,
      cell: (g) => <><b className={g.won ? 'win' : 'loss'}>{g.won ? 'W' : 'L'}</b> {g.team_score}-{g.opponent_score}</>,
    },
    ...BOX_COLUMNS.map((c) => ({ key: c.label, label: c.label, help: c.help, cell: c.show })),
  ]
}

function Hero({ player, teams }: { player: PlayerDetail; teams: TeamMap }) {
  const team = teams.get(player.team_id)
  const ncaa = useLeague().key === 'ncaa'
  const { bio } = player
  const photo = headshot(bio?.headshot, 300)
  const facts = bio ? [
    bio.jersey && `No. ${bio.jersey}`, bio.position, bio.height, bio.weight, bio.age !== null && `Age ${bio.age}`,
    ncaa ? bio.class_year : bio.experience === null ? '' : bio.experience === 0 ? 'Rookie' : bio.experience === 1 ? '1 year in the NBA' : `${bio.experience} years in the NBA`,
  ] : ['Not on a current roster']
  return (
    <header className="card glow hero" style={teamColor(team)}>
      {photo && <img className="photo" src={photo} crossOrigin="anonymous" width={150} height={109} alt="" />}
      <div>
        <h1>{player.name}</h1>
        {team && <Link className="cell-team" to={`/teams/${team.team_id}`}><Logo team={team} /><span className="name">{team.full_name}</span></Link>}
        <p className="muted">{facts.filter(Boolean).join(' · ')}</p>
      </div>
    </header>
  )
}

function Season({ player, teams }: { player: PlayerDetail; teams: TeamMap }) {
  const { data: meta } = useMeta()
  const [all, setAll] = useState(false)
  const ncaa = useLeague().key === 'ncaa'
  const { averages, log } = player
  if (!averages) return <p className="muted">{player.name} has not played this season.</p>
  const counted = log.filter((g) => g.counts).reverse()
  const shown = all ? log : log.slice(0, RECENT)
  const tile = (label: string, value: string | number) => (
    <div key={label} className="card"><dt><abbr title={MEANINGS[label]}>{label}</abbr></dt><dd>{value}</dd></div>
  )
  return (
    <>
      <Section title={`${meta?.season_label ?? 'Season'} averages`}>
        <dl className="tiles main">{MAIN.map((s) => tile(s, one(averages.stats[s])))}</dl>
        <dl className="tiles">{tile('GP', averages.gp)}{STATS.filter((s) => !MAIN.includes(s)).map((s) => tile(s, one(averages.stats[s])))}</dl>
      </Section>
      {counted.length > 0 && (
        <Section title="Points by game">
          <PointsChart average={averages.stats.PPG ?? 0}
            bars={counted.map((g) => ({ key: g.game_id, value: g.points, label: `${shortDay(g.tipoff_et.slice(0, 10))} ${opponent(g, teams)}, ${g.minutes.toFixed(0)} min` }))} />
        </Section>
      )}
      <Section title="Shot chart">
        {player.shots.length ? (
          <div className="shots">
            <ShotChart college={ncaa} shots={player.shots} name={player.name} />
            <div>
              <Table label="Shooting by area" columns={zoneColumns(ncaa)} rows={player.zones} rowKey={(z) => z.zone} />
              <p className="note">{ncaa ? 'Shots without a recorded position are not shown. End-of-half heaves' : 'Regular season only. End-of-quarter heaves'} are left out because they do not count as a player's attempts.</p>
            </div>
          </div>
        ) : <p className="muted">No shots recorded this season.</p>}
      </Section>
      <Section title="Game log" note="Select a game to see its box score."
        action={log.length > RECENT && <button className="text-link" onClick={() => setAll(!all)}>{all ? `Show last ${RECENT}` : `Show all ${log.length}`}</button>}>
        <Table label="Game log" columns={logColumns(teams)} rows={shown} rowKey={(g) => g.game_id} />
        {shown.some((g) => !g.counts) && <p className="note">*The NBA Cup final does not count toward season averages.</p>}
      </Section>
    </>
  )
}

export function Player() {
  const { id = '' } = useParams()
  const teams = useTeamMap()
  return (
    <Load queries={[usePlayer(id)]} missing="Player not found">
      {(player) => (
        <div className="stack-lg" key={id}>
          <TabTitle>{player.name}</TabTitle>
          <Hero {...{ player, teams }} />
          <Season {...{ player, teams }} />
        </div>
      )}
    </Load>
  )
}
