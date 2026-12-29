"""The shape of every API response. The front-end's TypeScript types are generated from these."""

from typing import Literal

from pydantic import BaseModel

Stats = dict[str, float | None]  # keyed by the names in logic.STATS; None means no attempts


class StatInfo(BaseModel):
    key: str
    meaning: str


class Meta(BaseModel):
    season: int
    season_label: str
    updated: str
    injuries_updated: str
    default_min_games: int
    stats: list[StatInfo]


class Health(BaseModel):
    status: str
    updated: str
    age_minutes: int
    source: str


class Team(BaseModel):
    league: Literal["nba", "ncaa"]
    team_id: int
    abbreviation: str
    name: str
    full_name: str
    color: str
    logo: str
    conference: str  # its short name
    conference_name: str
    division: str
    seed: int
    wins: int
    losses: int
    pct: float
    games_behind: str
    home: str
    road: str
    conf_record: str
    last_ten: str
    streak: str | None
    point_diff: float
    rank: int | None  # in the AP Top 25, for colleges
    division_one: bool  # False for a college's opponents from outside Division I, which have no standings


class RosterPlayer(BaseModel):
    player_id: int
    name: str
    jersey: str | None
    position: str | None
    age: int | None
    height: str | None
    weight: str | None
    experience: int | None
    class_year: str | None  # "Freshman", for colleges
    headshot: str | None
    gp: int | None
    stats: Stats | None


class TeamDetail(BaseModel):
    team: Team
    roster: list[RosterPlayer]


class Game(BaseModel):
    game_id: int
    game_date: str
    tipoff_et: str
    home_id: int
    away_id: int
    home_score: int | None
    away_score: int | None
    state: str
    detail: str | None
    final: bool
    tv: str | None
    venue: str | None
    city: str | None
    note: str | None
    home_chance: int | None
    neutral: bool
    time_tbd: bool  # the day is known, but not the time


class BoxNumbers(BaseModel):
    minutes: float
    points: int
    rebounds: int
    assists: int
    steals: int
    blocks: int
    turnovers: int
    fgm: int
    fga: int
    fg3m: int
    fg3a: int
    ftm: int
    fta: int


class BoxLine(BoxNumbers):
    player_id: int
    player_name: str


class BoxTotals(BoxNumbers):
    percentages: Stats


class BoxTeam(BaseModel):
    team_id: int
    totals: BoxTotals
    players: list[BoxLine]
    did_not_play: list[str]


class GameDetail(BaseModel):
    game: Game
    box: list[BoxTeam] | None  # away team, then home; None until the box score is downloaded


class PlayerAverages(BaseModel):
    player_id: int
    player_name: str
    team_id: int
    gp: int
    stats: Stats


class Leaders(BaseModel):
    stat: str
    min_games: int
    max_games: int
    min_makes: float | None
    players: list[PlayerAverages]


class LogGame(BoxNumbers):
    game_id: int
    tipoff_et: str
    home: bool
    neutral: bool
    opponent_id: int
    team_score: int
    opponent_score: int
    won: bool
    counts: bool


class Shot(BaseModel):
    x: float
    y: float
    made: bool


class Zone(BaseModel):
    zone: str
    made: int
    attempts: int
    pct: float | None
    share: float
    league_pct: float | None


class PlayerDetail(BaseModel):
    player_id: int
    name: str
    team_id: int
    bio: RosterPlayer | None
    averages: PlayerAverages | None
    log: list[LogGame]
    shots: list[Shot]
    zones: list[Zone]


class Slot(BaseModel):
    seed: int
    team_id: int
    provisional: bool


class PlayInGame(BaseModel):
    label: str
    teams: list[Slot | str]


class TeamOdds(BaseModel):
    """Chances from 0 to 1 of winning each round, counting the chance of getting that far."""
    team_id: int
    seed: int
    play_in: float | None  # its first play-in game, for seeds 7 to 10
    eighth: float  # the last play-in game
    first_round: float
    semifinals: float
    conference_finals: float
    finals: float


class ConferenceBracket(BaseModel):
    conference: str
    play_in: list[PlayInGame]
    first_round: list[list[Slot]]
    odds: list[TeamOdds]


class TournamentTeam(BaseModel):
    team_id: int
    seed: int
    score: int | None
    won: bool


class TournamentGame(BaseModel):
    game_id: int | None  # None until its teams are known
    final: bool
    live: bool
    detail: str | None
    tipoff_et: str | None  # None until it is scheduled
    teams: list[TournamentTeam | None]  # always two; None is a place not decided yet
    candidates: list[int]  # the teams that can still take a first-round place from the opening round


class Region(BaseModel):
    name: str
    opening: list[TournamentGame]
    rounds: list[list[TournamentGame]]  # 8, 4, 2 and 1 games; neighbours meet in the next round


class Tournament(BaseModel):
    """The NCAA tournament. There are no regions until the field is announced."""
    starts: str | None
    regions: list[Region]
    final_four: list[TournamentGame]
    final: TournamentGame | None
    champion: int | None


class Injury(BaseModel):
    team_id: int
    player_id: int | None
    player_name: str
    position: str | None
    status: str | None
    injury: str | None
    return_date: str | None


class Move(BaseModel):
    """A player or asset joining or leaving a team."""
    team_id: int  # in a trade, the team that received them
    from_team_id: int | None  # only in a trade
    player_id: int | None  # None unless they have a page
    name: str  # of the player, or "draft consideration"
    position: str | None
    contract: str | None  # "Two-Way Contract"
    called_up: bool  # given a standard contract by the team they were on a two-way contract with


class Transaction(BaseModel):
    transaction_id: str
    date: str
    kind: Literal["trade", "signed", "re-signed", "waived", "claimed", "converted"]
    moves: list[Move]  # one, except in a trade


class Finalist(BaseModel):
    name: str
    team_id: int | None
    seed: str
    coach: str
    badge: str | None


class Winner(BaseModel):
    name: str
    player_id: int | None
    team: str
    team_id: int | None
    badge: str | None  # a former team's code, shown in place of today's logo
    detail: str  # one number, such as "31.1 PPG" or a coach's "56–26"
    page: str  # on Wikipedia


class Award(BaseModel):
    key: str
    title: str
    winners: list[Winner]


class FinalsGame(BaseModel):
    """A game from the champion's side."""
    game: int
    date: str
    champion_score: int
    runner_up_score: int
    place: Literal["home", "away", ""]  # blank in the 2020 bubble
    overtimes: int


class HistorySeason(BaseModel):
    season: int
    label: str
    champion: Finalist
    runner_up: Finalist
    wins: int
    losses: int
    title_number: int  # 0 for a vacated title
    vacated: bool  # taken away later, as the NCAA can do
    note: str | None
    games: list[FinalsGame]
    awards: list[Award]
    leaders: list[Award]


class History(BaseModel):
    seasons: list[HistorySeason]


class RecordGame(BaseModel):
    team: str
    team_code: str
    opponent: str
    opponent_code: str
    date: str


class RecordRow(BaseModel):
    rank: int
    name: str
    value: str
    note: str = ""
    full_note: str | None = None  # the note without its abbreviations
    game: RecordGame | None = None  # shown in place of a note
    player_id: int | None = None
    team_id: int | None = None
    badge: str | None = None  # a former team's code, shown in place of today's logo
    links_to_team: bool = False


class ThisSeason(BaseModel):
    """How the season being played compares with a record."""
    label: str
    value: str
    name: str
    others: int = 0  # how many more have the same number
    player_id: int | None = None
    team_id: int | None = None
    game_id: int | None = None
    date: str | None = None


class Ranking(BaseModel):
    title: str
    since: str | None  # the first season with this statistic or award, if it was not the league's first
    rows: list[RecordRow]  # everyone placed 10th or better
    players: list[RecordRow] | None  # the same with one row per player, where someone can have several
    floor: str | None  # the lowest number the source lists, when that leaves fewer than 10 players
    this_season: ThisSeason | None


class RecordView(BaseModel):
    key: str
    label: str
    note: str
    rankings: list[Ranking]
