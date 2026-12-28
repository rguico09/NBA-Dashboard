import { Plus, Star } from 'lucide-react'
import { useMemo, useState, type ReactNode } from 'react'
import { Link } from 'react-router'
import { GameCard, type TeamMap } from '../components/GameCard'
import { Sheet } from '../components/Sheet'
import { FavouritePicker, Logo, record, teamColor } from '../components/teams'
import { dayLabel, shortDay, tipoff, useToday } from '../lib/dates'
import { useFavourites } from '../lib/favourites'
import { favouritesFirst, lastAndNext, latestResults, nextSlate } from '../lib/games'
import { useLeaders, useMeta, useSchedule, useTeams, type Game, type Team } from '../lib/query'

const RESULTS_SHOWN = 6

function Section({ title, note, action, children }: { title: string; note?: string; action?: ReactNode; children: ReactNode }) {
  return (
    <section>
      <div className="section-head">
        <div><h2>{title}</h2>{note && <p className="muted">{note}</p>}</div>
        {action}
      </div>
      {children}
    </section>
  )
}

function FavouriteCard({ team, games, teams, today }: { team: Team; games: Game[]; teams: TeamMap; today: string }) {
  const { last, next } = lastAndNext(games, team.team_id, today)
  const opponent = (game: Game) => {
    const home = game.home_id === team.team_id
    return `${home ? 'vs' : 'at'} ${teams.get(home ? game.away_id : game.home_id)?.abbreviation ?? ''}`
  }
  let result: ReactNode = 'No games yet'
  if (last) {
    const home = last.home_id === team.team_id
    const [mine, theirs] = home ? [last.home_score, last.away_score] : [last.away_score, last.home_score]
    const won = (mine ?? 0) > (theirs ?? 0)
    result = <><b className={won ? 'win' : 'loss'}>{won ? 'Won' : 'Lost'}</b> {mine}–{theirs} {opponent(last)}</>
  }
  let upcoming = 'None scheduled'
  if (next?.state === 'in') upcoming = `${opponent(next)} · ${next.detail}`
  else if (next) upcoming = `${opponent(next)} · ${next.game_date === today ? 'Today' : shortDay(next.game_date)}, ${tipoff(next.tipoff_et)}`

  return (
    <Link className="card favourite" style={teamColor(team)} to={`/teams/${team.team_id}`}>
      <div className="favourite-head">
        <Logo team={team} size={48} />
        <div><h3>{team.full_name}</h3><p className="muted">{record(team)} · No. {team.seed} {team.conference}</p></div>
      </div>
      <dl>
        <dt>Streak</dt><dd>{team.streak ?? '–'}</dd>
        <dt>Last</dt><dd>{result}</dd>
        <dt>{next?.state === 'in' ? 'Live' : 'Next'}</dt><dd>{upcoming}</dd>
      </dl>
    </Link>
  )
}

function Favourites({ list, games, teams, today }: { list: Team[]; games: Game[]; teams: TeamMap; today: string }) {
  const favourites = useFavourites()
  const [choosing, setChoosing] = useState(false)
  const mine = list.filter((team) => favourites.has(team.team_id))
  return (
    <Section title="Favourite teams"
      action={mine.length > 0 && <button className="text-link" onClick={() => setChoosing(true)}>Edit</button>}>
      {mine.length ? (
        <div className="shelf">
          {mine.map((team) => <FavouriteCard key={team.team_id} {...{ team, games, teams, today }} />)}
        </div>
      ) : (
        <button className="card add-favourites" onClick={() => setChoosing(true)}>
          <Star size={22} aria-hidden />
          <span><b>Choose your teams</b><span className="muted">See their streak, last result and next game here.</span></span>
          <Plus size={20} aria-hidden />
        </button>
      )}
      <Sheet title="Favourite teams" open={choosing} onClose={() => setChoosing(false)}>
        <FavouritePicker teams={list} />
      </Sheet>
    </Section>
  )
}

function ConferenceLeaders({ teams }: { teams: Team[] }) {
  return (
    <Section title="Conference leaders">
      <div className="conferences">
        {['East', 'West'].map((conference) => (
          <div className="card list" key={conference}>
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

function LeaderList({ stat, label, teams }: { stat: string; label: string; teams: TeamMap }) {
  const { data } = useLeaders(stat)
  return (
    <div className="card list">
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
  const teamList = useTeams()
  const schedule = useSchedule()
  const favourites = useFavourites()
  const today = useToday()
  const teams = useMemo(() => new Map(teamList.data?.map((t) => [t.team_id, t])), [teamList.data])

  if (!teamList.data || !schedule.data) {
    if (teamList.isError || schedule.isError || teamList.fetchStatus === 'paused') {
      return (
        <section className="empty-page">
          <h1>Could not load the data</h1>
          <p className="muted">Check your connection, then try again.</p>
          <button className="button" onClick={() => { teamList.refetch(); schedule.refetch() }}>Try again</button>
        </section>
      )
    }
    return (
      <div className="loading" role="status" aria-label="Loading">
        {[160, 96, 96, 96].map((height, i) => <div key={i} className="skeleton" style={{ height }} />)}
      </div>
    )
  }

  const slate = nextSlate(schedule.data, today)
  const results = latestResults(schedule.data)
  const isToday = slate.day === today

  return (
    <>
      <h1 className="visually-hidden">NBA {meta?.season_label}</h1>
      <div className="home">
        <div className="home-main">
          <Favourites list={teamList.data} games={schedule.data} teams={teams} today={today} />

          <Section title={isToday ? "Today's games" : 'Next games'} note={`${dayLabel(slate.day)}${slate.games.length ? ' · Times are ET' : ''}`}>
            {slate.games.length
              ? <div className="games">{favouritesFirst(slate.games, favourites).map((g) => <GameCard key={g.game_id} game={g} teams={teams} />)}</div>
              : <p className="muted">No games scheduled.</p>}
          </Section>

          {results && (
            <Section title="Latest results" note={dayLabel(results.day)}
              action={<Link className="text-link" to={`/schedule?day=${results.day}`}>{results.games.length > RESULTS_SHOWN ? `See all ${results.games.length}` : 'See schedule'}</Link>}>
              <div className="games">
                {favouritesFirst(results.games, favourites).slice(0, RESULTS_SHOWN).map((g) => <GameCard key={g.game_id} game={g} teams={teams} />)}
              </div>
            </Section>
          )}
        </div>

        <div className="home-side">
          <ConferenceLeaders teams={teamList.data} />
          <Section title="Player leaders" note={meta && `At least ${meta.default_min_games} games played`}>
            <div className="stack">
              <LeaderList stat="PPG" label="Points" teams={teams} />
              <LeaderList stat="RPG" label="Rebounds" teams={teams} />
              <LeaderList stat="APG" label="Assists" teams={teams} />
            </div>
          </Section>
        </div>
      </div>
    </>
  )
}
