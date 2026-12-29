import { Plus, Star } from 'lucide-react'
import { useEffect, useState, type CSSProperties, type ReactNode } from 'react'
import { Link } from '../components/Link'
import { Score, Tipoff } from '../components/GameParts'
import { GameRows } from '../components/GameRow'
import { Load, Section, Title, useTeamMap, type TeamMap } from '../components/Page'
import { Sheet } from '../components/Sheet'
import { accent, FavouritePicker, LastTen, Logo, Rank, record, Streak, teamColor } from '../components/teams'
import { glowColor } from '../lib/colors'
import { countdown, dayLabel, tipoffMoment, useToday } from '../lib/dates'
import { useFavourites } from '../lib/favourites'
import { featuredGame, gameToWatch, lastAndNext, lastTen, latestResults, nextSlate, pickGames } from '../lib/games'
import { useLeague } from '../lib/league'
import { useLeaders, useMeta, useSchedule, useTeams, type Game, type Team } from '../lib/query'
import { channel } from '../lib/text'

const RESULTS_SHOWN = 6

interface GamesProps { games: Game[]; teams: TeamMap; today: string }

function FavouriteCard({ team, games, teams, today }: GamesProps & { team: Team }) {
  const { last, next } = lastAndNext(games, team.team_id, today)
  const ncaa = useLeague().key === 'ncaa'
  const opponent = (game: Game) => {
    const home = game.home_id === team.team_id
    return `${home || (ncaa && game.neutral) ? 'vs' : 'at'} ${teams.get(home ? game.away_id : game.home_id)?.abbreviation ?? ''}`
  }
  let result: ReactNode = 'No games yet'
  if (last) {
    const home = last.home_id === team.team_id
    const [mine, theirs] = home ? [last.home_score, last.away_score] : [last.away_score, last.home_score]
    const won = (mine ?? 0) > (theirs ?? 0)
    result = <><b className={won ? 'win' : 'loss'}>{won ? 'Won' : 'Lost'}</b> {mine}–{theirs} {opponent(last)}</>
  }
  return (
    <Link className="card glow favourite" style={teamColor(team)} to={`/teams/${team.team_id}`}>
      <div className="favourite-head">
        <Logo team={team} size={44} />
        <div>
          <h3><Rank team={team} />{team.name}</h3>
          <p className="muted"><span className="record">{record(team)}</span> <Streak team={team} /></p>
        </div>
        <LastTen team={team} results={lastTen(games, team.team_id)} />
      </div>
      <dl>
        <dt>Last</dt><dd>{result}</dd>
        <dt>{next?.state === 'in' ? 'Live' : 'Next'}</dt>
        <dd>{next ? <>{opponent(next)} · {next.state === 'in' ? next.detail : <Tipoff game={next} />}</> : 'None scheduled'}</dd>
      </dl>
    </Link>
  )
}

/** Ticks on its own so the rest of the page does not redraw every second. */
function Countdown({ to }: { to: Date }) {
  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 1000)
    return () => clearInterval(timer)
  }, [])
  const left = countdown(to, now)
  return (
    <>
      <span className="muted">{left ? 'Tips off in' : 'Tip-off'}</span>
      <b className="countdown" role="timer">{left ?? 'Any moment'}</b>
    </>
  )
}

/** Leads to the team's page, if it has one. */
const TeamSide = ({ team, children }: { team: Team; children: ReactNode }) => (team.division_one
  ? <Link className="matchup-side" to={`/teams/${team.team_id}`}>{children}</Link> : <div className="matchup-side">{children}</div>)

/** One game, large, with each team's color glowing behind its logo. */
function FeaturedGame({ game, games, away, home }: { game: Game; games: Game[]; away: Team; home: Team }) {
  const pre = game.state === 'pre'
  const ncaa = useLeague().key === 'ncaa'
  // The small line above the name: the city, or for a college its rank and conference.
  const above = (team: Team) => (ncaa ? [team.rank && `No. ${team.rank}`, team.conference].filter(Boolean).join(' · ') : team.full_name.slice(0, -team.name.length).trim())
  const side = (team: Team, score: number | null) => (
    <TeamSide team={team}>
      <Logo team={team} size={112} />
      <h3><span>{above(team)}</span>{team.name}</h3>
      {!pre && <Score value={score} />}
      <p><span className="record">{record(team)}</span> <Streak team={team} /></p>
      <LastTen team={team} results={lastTen(games, team.team_id)} />
    </TeamSide>
  )
  const colors = { '--away': glowColor(accent(away)), '--home': glowColor(accent(home)) } as CSSProperties
  return (
    <article className="card matchup" style={colors} aria-label={`${away.full_name} ${ncaa && game.neutral ? 'vs' : 'at'} ${home.full_name}`}>
      {side(away, game.away_score)}
      <div className="matchup-when">
        {pre && game.time_tbd ? <span className="muted">Tip-off</span> : pre ? <Countdown to={tipoffMoment(game.tipoff_et)} /> : <><span className="live-now">Live</span><b className="countdown">{game.detail}</b></>}
        {pre && <Tipoff game={game} />}
        <span className="muted">{[game.tv && channel(game.tv), game.venue].filter(Boolean).map((text) => <span key={text}>{text}</span>)}</span>
      </div>
      {side(home, game.home_score)}
    </article>
  )
}

function Favourites({ list, games, teams, today }: GamesProps & { list: Team[] }) {
  const ncaa = useLeague().key === 'ncaa'
  const favourites = useFavourites()
  const [choosing, setChoosing] = useState(false)
  const mine = list.filter((team) => favourites.has(team.team_id))
  // Without favourites, the page still opens on a game.
  const featured = mine.length ? featuredGame(games, favourites) : gameToWatch(nextSlate(games, today).games, teams, ncaa)
  const away = featured && teams.get(featured.away_id)
  const home = featured && teams.get(featured.home_id)
  const others = away && home ? mine.filter((team) => team !== away && team !== home) : mine
  return (
    <Section title={!mine.length && featured ? 'Game to watch' : 'Favourite teams'}
      action={mine.length > 0 && <button className="text-link" onClick={() => setChoosing(true)}>Edit</button>}>
      <div className="stack">
        {featured && away && home && <FeaturedGame key={featured.game_id} game={featured} {...{ games, away, home }} />}
        {mine.length ? (
          others.length > 0 && (
            <div className="shelf">
              {others.map((team) => <FavouriteCard key={team.team_id} {...{ team, games, teams, today }} />)}
            </div>
          )
        ) : (
          <button className="card add-favourites" onClick={() => setChoosing(true)}>
            <Star size={22} aria-hidden />
            <span><b>Choose your teams</b><span className="muted">See their next game, last result and recent form here.</span></span>
            <Plus size={20} aria-hidden />
          </button>
        )}
      </div>
      <Sheet title="Favourite teams" open={choosing} onClose={() => setChoosing(false)}>
        <FavouritePicker teams={list} />
      </Sheet>
    </Section>
  )
}

/** The page's shapes while it loads. Sizes follow the real cards in components.css. */
function HomeSkeleton({ favourites }: { favourites: number }) {
  const blocks = (count: number, className: string) => Array.from({ length: count }, (_, i) => <div key={i} className={`skeleton ${className}`} />)
  const heading = <div className="section-head"><div className="skeleton heading" /></div>
  return (
    <div className="home">
      <section className="wide">
        {heading}
        <div className="stack">
          {blocks(1, 'matchup-shape')}
          {!favourites && blocks(1, 'add-shape')}
          {favourites > 1 && <div className="shelf">{blocks(favourites - 1, 'favourite-shape')}</div>}
        </div>
      </section>
      <div className="stack-lg">{[4, 6].map((count) => <section key={count} className="noted">{heading}<div className="rows">{blocks(count, 'row-shape')}</div></section>)}</div>
      <div className="stack-lg"><section>{heading}<div className="list">{blocks(10, 'line')}</div></section></div>
    </div>
  )
}

function ConferenceLeaders({ teams }: { teams: Team[] }) {
  return (
    <Section title="Conference leaders">
      <div className="conferences">
        {['East', 'West'].map((conference) => (
          <div className="list" key={conference}>
            <h3>{conference}</h3>
            <ol>
              {teams.filter((t) => t.conference === conference && t.seed <= 5).sort((a, b) => a.seed - b.seed).map((team) => (
                <li key={team.team_id}>
                  <Link to={`/teams/${team.team_id}`}>
                    <span className="rank">{team.seed}</span><Logo team={team} />
                    <span className="name">{team.name}</span><span className="end">{record(team)}</span>
                  </Link>
                </li>
              ))}
            </ol>
          </div>
        ))}
      </div>
    </Section>
  )
}

function TopTwentyFive({ teams }: { teams: Team[] }) {
  const ranked = teams.filter((t) => t.rank).sort((a, b) => a.rank! - b.rank!)
  return (
    <Section title="AP Top 25" action={<Link className="text-link" to="/standings">See standings</Link>}>
      <div className="list ranked-list">
        <ol>
          {ranked.map((team) => (
            <li key={team.team_id}>
              <Link to={`/teams/${team.team_id}`}>
                <span className="rank">{team.rank}</span><Logo team={team} />
                <span className="name">{team.name}</span><span className="end">{record(team)}</span>
              </Link>
            </li>
          ))}
        </ol>
      </div>
    </Section>
  )
}

function LeaderList({ stat, label, teams }: { stat: string; label: string; teams: TeamMap }) {
  const { data } = useLeaders(stat)
  return (
    <div className="list">
      <h3>{label} per game</h3>
      <ol>
        {data?.players.slice(0, 3).map((player) => {
          const team = teams.get(player.team_id)
          return (
            <li key={player.player_id}>
              <Link to={`/players/${player.player_id}`}>
                {team && <Logo team={team} />}
                <span className="name">{player.player_name}</span>
                <span className="end">{player.stats[stat]?.toFixed(1)}</span>
              </Link>
            </li>
          )
        }) ?? [1, 2, 3].map((n) => <li key={n} className="skeleton line" />)}
      </ol>
    </div>
  )
}

export function Home() {
  const { data: meta } = useMeta()
  const favourites = useFavourites()
  const today = useToday()
  const teams = useTeamMap()
  const league = useLeague()
  return (
    <>
      <Title hidden>Home</Title>
      <Load queries={[useTeams(), useSchedule()]} skeleton={<HomeSkeleton favourites={favourites.size} />}>
        {(teamList, games) => {
          const slate = nextSlate(games, today)
          const results = latestResults(games)
          // Links to a day's full list, which for colleges is not what the schedule opens on.
          const seeDay = (day: string) => `/schedule?day=${day}${league.key === 'ncaa' ? '&show=all' : ''}`
          return (
            <div className="home">
              <div className="wide"><Favourites list={teamList} {...{ games, teams, today }} /></div>
              <div className="stack-lg">
                <Section title={slate.day === today ? "Today's games" : 'Next games'}
                  note={dayLabel(slate.day)}
                  action={slate.games.length > league.gamesOnHome && <Link className="text-link" to={seeDay(slate.day)}>See all {slate.games.length}</Link>}>
                  {slate.games.length
                    ? <GameRows games={pickGames(slate.games, favourites, teams, league.gamesOnHome)} teams={teams} />
                    : <p className="muted">No games scheduled.</p>}
                </Section>

                {results && (
                  <Section title="Latest results" note={dayLabel(results.day)}
                    action={<Link className="text-link" to={seeDay(results.day)}>{results.games.length > RESULTS_SHOWN ? `See all ${results.games.length}` : 'See schedule'}</Link>}>
                    <GameRows games={pickGames(results.games, favourites, teams, RESULTS_SHOWN)} teams={teams} />
                  </Section>
                )}
              </div>

              <div className="stack-lg">
                {league.key === 'ncaa' ? <TopTwentyFive teams={teamList} /> : <ConferenceLeaders teams={teamList} />}
                <Section title="Player leaders" note={meta && `At least ${meta.default_min_games} games played`}>
                  <div className="stack">
                    <LeaderList stat="PPG" label="Points" teams={teams} />
                    <LeaderList stat="RPG" label="Rebounds" teams={teams} />
                    <LeaderList stat="APG" label="Assists" teams={teams} />
                  </div>
                </Section>
              </div>
            </div>
          )
        }}
      </Load>
    </>
  )
}
