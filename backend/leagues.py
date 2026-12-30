"""What differs between the leagues. Everything else in the API is shared."""

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from backend import names
from backend.live import Scoreboard
from backend.logic import NBA_RULES, Rules
from backend.sync import Source

DATA = Path(__file__).resolve().parent.parent / "data"

# College averages include the postseason. The straight part of the college three-point line is shorter. The makes
# needed to rank are those on NCAA.com, and home advantage and spread come from a backtest on 2025-26 and 2026-27.
NCAA_RULES = Rules(season_types=(2, 3), min_makes={"FG%": 5.0, "3P%": 2.5, "FT%": 2.5},
                   home_advantage=3.5, margin_spread=12.5, corner_depth=4)

LEADERS = {"Points": "Points", "Rebounds": "Rebounds", "Assists": "Assists"}


@dataclass
class League:
    key: str
    db_path: Path
    source: Source
    scoreboard: Scoreboard
    tables: list[str]
    files: str  # what the names of its history files start with
    rules: Rules
    qualifying_share: float  # of the average team's games, to rank among the leaders
    badge: Callable  # (team, team_id) -> the letters to show in place of a logo, or None
    awards: dict[str, str]
    repeat_awards: dict[str, str]  # award: ranking title on the Records page
    coach_award: str
    champion_titles: tuple[str, str]  # rankings of titles by coach and by team
    appearances: str
    first_season: int
    record_since: dict[str, int]  # the first season a statistic was counted
    record_notes: dict[str, str]
    notes: dict[int, str] = field(default_factory=dict)  # what made a season unusual, for reading its results in context
    leaders: dict[str, str] = field(default_factory=lambda: LEADERS)


NBA = League(
    key="nba",
    db_path=DATA / "dashboard.db",
    source=Source("dashboard.db", {"teams": 30, "standings": 30, "games": 1000, "player_games": 1, "rosters": 300,
                                   "injuries": 0, "transactions": 0, "shots": 0}, "nba-dashboard.db"),
    scoreboard=Scoreboard("nba/scoreboard?limit=100"),
    tables=["teams", "rosters", "standings", "games", "player_games", "injuries", "transactions", "shots", "meta"],
    files="",
    rules=NBA_RULES,
    qualifying_share=0.7,  # the NBA's qualifying pace
    badge=lambda team, team_id: names.badge(team),
    awards={
        "MVP": "Most Valuable Player", "Finals MVP": "Finals MVP", "Defensive Player": "Defensive Player of the Year",
        "Rookie": "Rookie of the Year", "Sixth Man": "Sixth Man of the Year", "Most Improved": "Most Improved Player",
        "Clutch Player": "Clutch Player of the Year", "Coach": "Coach of the Year",
    },
    repeat_awards={
        "MVP": "MVP awards", "Finals MVP": "Finals MVP awards",
        "Defensive Player": "Defensive Player of the Year awards", "Sixth Man": "Sixth Man of the Year awards",
        "Points": "Scoring titles", "Rebounds": "Rebounding titles", "Assists": "Assists titles",
        "Coach": "Coach of the Year awards",
    },
    coach_award="Coach",
    champion_titles=("Championships by a head coach", "Championships by a team"),
    appearances="Finals",
    first_season=1947,
    record_since={"Steals": 1974, "Blocks": 1974, "Three-pointers": 1980},
    record_notes={
        "game": "Regular season only, as of {as_of}. Source: Wikipedia.",
        "career": "Regular-season totals as of {as_of}. Each player is shown with the team they spent most years with. "
                  "Source: Wikipedia.",
        "team": "Ranked by regular-season winning percentage, because seasons have had different lengths. "
                "The current season is not included. Source: Wikipedia.",
        "awards": "Only repeat winners are listed, with the years their seasons ended. Before 1969-70, scoring, rebounding "
                  "and assists titles were decided by season totals. Titles won before a team moved or changed names count "
                  "toward today’s team. Source: Wikipedia.",
    },
    notes={
        1947: "The league’s first season, played as the Basketball Association of America (BAA).",
        1950: "First season as the NBA, after the BAA merged with the National Basketball League.",
        1955: "The 24-second shot clock was introduced.",
        1977: "Four ABA teams joined: the Nuggets, Pacers, Nets and Spurs.",
        1980: "The three-point line was introduced.",
        1999: "A lockout shortened the season to 50 games.",
        2012: "A lockout shortened the season to 66 games.",
        2020: "The season paused in March for COVID-19 and finished in a bubble at Walt Disney World.",
        2021: "The season was shortened to 72 games because of COVID-19.",
        2024: "First season of the in-season tournament, now the NBA Cup.",
    },
)

NCAA = League(
    key="ncaa",
    db_path=DATA / "ncaa.db",
    source=Source("ncaa.db", {"teams": 350, "standings": 350, "games": 4000, "player_games": 1, "rosters": 4000,
                              "rankings": 25, "shots": 0, "zones": 5, "tournament": 0}, "ncaa-dashboard.db"),
    scoreboard=Scoreboard("mens-college-basketball/scoreboard?groups=50&limit=500"),  # group 50 is all of Division I
    tables=["teams", "rosters", "standings", "rankings", "games", "player_games", "zones", "tournament", "meta"],
    files="ncaa_",
    rules=NCAA_RULES,
    qualifying_share=0.75,  # the NCAA's rule
    badge=lambda team, team_id: names.initials(team) if team_id is None else None,
    awards={
        "MOP": "Most Outstanding Player", "Player": "AP Player of the Year",
        "Defensive Player": "NABC Defensive Player of the Year", "Coach": "AP Coach of the Year",
    },
    repeat_awards={
        "MOP": "Most Outstanding Player awards", "Player": "AP Player of the Year awards",
        "Defensive Player": "NABC Defensive Player of the Year awards",
        "Points": "Scoring titles", "Rebounds": "Rebounding titles", "Assists": "Assists titles",
        "Coach": "AP Coach of the Year awards",
    },
    coach_award="Coach",
    champion_titles=("Championships by a head coach", "Championships by a school"),
    appearances="title games",
    first_season=1939,
    record_since={},
    record_notes={
        "game": "As of {as_of}, in the regular season and postseason. Points are from games against Division I teams only. "
                "Source: Wikipedia, which has no list for three-pointers in a game.",
        "career": "Career totals as of {as_of}. Players who changed schools are shown with their last one. Source: Wikipedia.",
        "awards": "Only repeat winners are listed, with the years their seasons ended. Titles the NCAA later took away are not "
                  "counted. Source: Wikipedia.",
    },
    notes={
        1939: "The first NCAA tournament, with eight teams.",
        1971: "Villanova’s place in the tournament was later vacated by the NCAA.",
        1980: "UCLA’s place in the tournament was later vacated by the NCAA.",
        1985: "The first tournament with 64 teams.",
        1987: "The three-point line was adopted across college basketball.",
        1992: "Michigan’s place in the final was later vacated by the NCAA.",
        1993: "Michigan’s place in the final was later vacated by the NCAA.",
        2008: "Memphis’s season was later vacated by the NCAA.",
        2011: "The first tournament with 68 teams.",
        2013: "Louisville’s title was later vacated by the NCAA, so it does not count toward the school’s total.",
        2021: "The 2020 tournament was cancelled because of COVID-19. This one was played entirely in Indiana.",
    },
)

LEAGUES = [NBA, NCAA]
