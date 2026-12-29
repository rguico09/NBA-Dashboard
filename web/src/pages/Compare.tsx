import { ArrowLeftRight } from 'lucide-react'
import { Fragment, useEffect, useRef, useState, type CSSProperties } from 'react'
import { Link } from '../components/Link'
import { Load, Segments, Title, useTeamMap, type TeamMap } from '../components/Page'
import { PlayerPicker } from '../components/PlayerPicker'
import { accent, Logo, record } from '../components/teams'
import { barColors } from '../lib/colors'
import { useLeague } from '../lib/league'
import { useParamState } from '../lib/params'
import { leagueBest, perMinutes, positionName, SCALE_MINUTES, statOf } from '../lib/players'
import { useLeaders, usePlayer, usePlayers, type Leaders, type PlayerAverages } from '../lib/query'
import { MEANINGS, one } from '../lib/text'

const GROUPS = [
  { name: 'Scoring', stats: [['PPG', 'Points']] },
  { name: 'Playmaking', stats: [['APG', 'Assists'], ['TOPG', 'Turnovers']] },
  { name: 'Rebounding and defence', stats: [['RPG', 'Rebounds'], ['SPG', 'Steals'], ['BPG', 'Blocks']] },
  { name: 'Shooting', stats: [['FG%', 'Field goal %'], ['3P%', 'Three-point %'], ['FT%', 'Free throw %']] },
] as const

type Mode = 'game' | 'minutes'

interface RowProps {
  stat: string
  label: string
  a: PlayerAverages
  b: PlayerAverages
  /** Minutes to show the numbers over, or null for per game. */
  over: number | null
  /** The value that fills a bar. */
  full: number
}

function Row({ stat, label, a, b, over, full }: RowProps) {
  const value = (p: PlayerAverages) => (over ? perMinutes(p, stat, over) : statOf(p, stat))
  const [first, second] = [value(a), value(b)]
  // Numbers that look the same are a tie, whatever their hidden decimals say.
  const decided = first !== null && second !== null && one(first) !== one(second)
  const best = decided ? ((first > second) !== (stat === 'TOPG') ? 'a' : 'b') : null
  const width = (number: number | null) => `${full ? Math.min(100, (100 * (number ?? 0)) / full) : 0}%`
  const cells = (side: 'a' | 'b', player: PlayerAverages, number: number | null) => {
    const won = best === side ? ' best' : ''
    return [
      <td key="value" className={`value ${side}${won}`}>{one(number)}</td>,
      // A new player gets a new bar, which grows from the middle again.
      <td key="bar" className={`bar ${side}${won}`} aria-hidden><span><i key={player.player_id} style={{ width: width(number) }} /></span></td>,
    ]
  }
  return (
    <tr>
      {cells('a', a, first)}
      <th scope="row"><abbr title={over ? MEANINGS[stat]!.replace('per game', `per ${over} minutes`) : MEANINGS[stat]}>{label}</abbr></th>
      {cells('b', b, second).reverse()}
    </tr>
  )
}

interface SideProps {
  player: PlayerAverages
  other: PlayerAverages
  players: PlayerAverages[]
  teams: TeamMap
  onPick: (player: PlayerAverages) => void
}

function Side({ player, other, players, teams, onPick }: SideProps) {
  const { data } = usePlayer(String(player.player_id)) // only for the position, so nothing waits for it
  const team = teams.get(player.team_id)
  const position = data?.bio?.position
  return (
    <div className="compare-side">
      <Logo team={team} size={104} />
      <h2><Link to={`/players/${player.player_id}`}>{player.player_name}</Link></h2>
      <p>
        {team && <span><span className="full">{team.full_name}</span><span className="short">{team.name}</span></span>}
        {position && <span>{positionName(position)}</span>}
        {team && <span>{record(team)}</span>}
      </p>
      <p className="muted"><span>{player.gp} {player.gp === 1 ? 'game' : 'games'}</span><span>{one(player.stats.MPG)} min<span className="full">utes</span> a game</span></p>
      <PlayerPicker current={player} players={players.filter((p) => p !== other && p !== player)} teams={teams} onPick={onPick} />
    </div>
  )
}

interface ComparisonProps {
  players: PlayerAverages[]
  points: Leaders
  /** The leaders of each shooting percentage, who have made enough shots to count. */
  shooting: Leaders[]
  teams: TeamMap
}

function Comparison({ players, points, shooting, teams }: ComparisonProps) {
  const [params, change] = useParamState()
  const header = useRef<HTMLElement>(null)
  const [passed, setPassed] = useState(false)
  const asked = (key: string) => players.find((p) => String(p.player_id) === params.get(key))
  // The top scorers fill any empty place, without repeating a player.
  const other = (taken?: PlayerAverages) => [...points.players, ...players].find((p) => p.player_id !== taken?.player_id)
  const a = asked('a') ?? other(asked('b'))
  const second = asked('b')
  const b = second && second !== a ? second : other(a)
  const { minutes } = useLeague()
  const over = params.get('per') === String(minutes) ? minutes : null
  const [idA, idB] = [a?.player_id, b?.player_id]

  // The address always names both players, so it can be saved or sent as it is.
  useEffect(() => {
    if (idA && idB && (params.get('a') !== String(idA) || params.get('b') !== String(idB))) change({ a: idA, b: idB }, true)
  }, [idA, idB, params, change])

  // A slim copy of the header takes over once the names in the real one start to scroll away.
  const ready = Boolean(a && b)
  useEffect(() => {
    const names = header.current?.querySelector('h2')
    if (!names) return
    const watcher = new IntersectionObserver(([entry]) => setPassed(entry!.intersectionRatio < 1 && entry!.boundingClientRect.top < 100), { rootMargin: '-64px 0px 0px', threshold: 1 })
    watcher.observe(names)
    return () => watcher.disconnect()
  }, [ready])

  if (!a || !b) return <p className="muted">Fewer than two players have appeared this season.</p>
  const [teamA, teamB] = [teams.get(a.team_id), teams.get(b.team_id)]
  const [colorA, colorB] = barColors(accent(teamA), accent(teamB))
  const full = (stat: string) => {
    const leaders = shooting.find((l) => l.stat === stat)
    return leaders ? leaders.players[0]?.stats[stat] ?? 0 : leagueBest(players, stat, points.min_games, over)
  }
  return (
    <div className="versus-page" style={{ '--a': colorA, '--b': colorB } as CSSProperties}>
      <div className={`compare-stuck${passed ? ' shown' : ''}`} aria-hidden>
        <div>
          <Logo team={teamA} size={28} /><span className="name">{a.player_name}</span>
          <span className="name">{b.player_name}</span><Logo team={teamB} size={28} />
        </div>
      </div>
      <header className="card compare-head" ref={header}>
        <Side player={a} other={b} {...{ players, teams }} onPick={(p) => change({ a: p.player_id, b: b.player_id }, true)} />
        <button className="icon-button swap" aria-label="Swap sides" title="Swap sides" onClick={() => change({ a: b.player_id, b: a.player_id }, true)}>
          <ArrowLeftRight size={20} aria-hidden />
        </button>
        <Side player={b} other={a} {...{ players, teams }} onPick={(p) => change({ a: a.player_id, b: p.player_id }, true)} />
      </header>
      <Segments<Mode> label="Numbers shown" options={[{ value: 'game', label: 'Per game' }, { value: 'minutes', label: `Per ${minutes} minutes` }]}
        value={over ? 'minutes' : 'game'} onChange={(mode) => change({ per: mode === 'minutes' ? minutes : null }, true)} />
      <table className="compare-table">
        <colgroup><col className="value" /><col /><col className="label" /><col /><col className="value" /></colgroup>
        <thead className="visually-hidden"><tr><th>{a.player_name}</th><td /><th>Stat</th><td /><th>{b.player_name}</th></tr></thead>
        <tbody>
          {GROUPS.map((group) => (
            <Fragment key={group.name}>
              <tr className="stat-group"><th colSpan={5} scope="colgroup">{group.name}</th></tr>
              {group.stats.map(([stat, label]) => <Row key={stat} {...{ stat, label, a, b, over }} full={full(stat)} />)}
            </Fragment>
          ))}
        </tbody>
      </table>
      <p className="note">
        A full bar is the highest in the league among players with at least {points.min_games} games{over && ` and ${SCALE_MINUTES} minutes a game`}, and enough
        makes for the percentages. The better number has its team's colour. For turnovers, that is the lower one.
      </p>
    </div>
  )
}

export function Compare() {
  const teams = useTeamMap()
  return (
    <div className="compare">
      <Title>Compare players</Title>
      <Load queries={[usePlayers(), useLeaders('PPG'), useLeaders('FG%'), useLeaders('3P%'), useLeaders('FT%')]} skeleton={<div className="skeleton compare-shape" />}>
        {(players, points, ...shooting) => <Comparison {...{ players, points, shooting, teams }} />}
      </Load>
    </div>
  )
}
