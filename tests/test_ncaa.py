"""The college half of the API: what it does differently, and that neither league can disturb the other."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend import data
from backend.leagues import NBA, NCAA
from backend.logic import REGION_PODS, schedule_ratings, tournament_bracket
from backend.main import app
from test_api import game, line, write_database

DUKE, KANSAS, SMALL = 1, 2, 900  # Duke has the same id here as an NBA team. SMALL is outside Division I.
STAR = 101  # the same id as a player in the NBA's test data


def college(team_id, name, division_one=1):
    return {"team_id": team_id, "abbreviation": name[:4].upper(), "name": name, "full_name": f"{name} Mascots", "location": name,
            "color": "001a57", "alt_color": "000000", "logo": "", "division_one": division_one}


def fixture(game_id, home, away, score, **changes):
    return game(game_id, home, away, score, neutral=0, time_tbd=0) | changes


def write_college_database(path):
    standing = {"conference": "ACC", "conference_name": "Atlantic Coast Conference", "wins": 2, "losses": 1, "pct": 0.667,
                "games_behind": "-", "home": "1-0", "road": "1-0", "conf_record": "0-0", "last_ten": "2-1", "streak": "W1", "point_diff": 9.0}
    tables = {
        "meta": [{"key": "season", "value": "2027"}, {"key": "games", "value": "2026-11-09T10:00:00+00:00"},
                 {"key": "tournament_start", "value": "2027-03-16"}],
        "teams": [college(DUKE, "Duke"), college(KANSAS, "Kansas"), college(SMALL, "Small", 0)],
        "standings": [{"team_id": DUKE, "seed": 1, "rating": 15.0, **standing}, {"team_id": KANSAS, "seed": 2, "rating": 10.0, **standing}],
        "rankings": [{"team_id": DUKE, "rank": 4, "week": 8}],
        "rosters": [{"team_id": DUKE, "player_id": STAR, "name": "College Star", "jersey": "1", "position": "G", "age": None,
                     "height": None, "weight": None, "experience": 0, "headshot": None, "class_year": "Freshman"}],
        "games": [fixture(1, DUKE, SMALL, (100, 50)), fixture(2, DUKE, KANSAS, (80, 70), season_type=3, neutral=1),
                  fixture(4, DUKE, SMALL, None), fixture(5, DUKE, KANSAS, None), fixture(6, DUKE, KANSAS, None, neutral=1),
                  fixture(7, KANSAS, DUKE, None, game_date="2026-11-06", tipoff_et="2026-11-06T00:00", time_tbd=1)],
        "player_games": [line(1, STAR, DUKE, 30), line(1, 700, SMALL, 40), line(2, STAR, DUKE, 10, season_type=3)],
        "shots": [{"player_id": STAR, "game_id": 1, "number": n, "x": 25.0, "y": 1.0, "value": 2, "made": n} for n in (0, 1)],
        "zones": [{"zone": zone, "made": 6, "attempts": 10} for zone in ("At the rim", "Paint", "Mid-range", "Corner 3", "Above-the-break 3")],
        "tournament": [],
    }
    conn = sqlite3.connect(path)
    for name, table in tables.items():
        columns = None if table else ["game_id", "tipoff_et", "home_id", "away_id", "home_seed", "away_seed", "home_score", "away_score", "state", "detail", "note"]
        pd.DataFrame(table, columns=columns).to_sql(name, conn, index=False)
    conn.close()


@pytest.fixture
def api(tmp_path, monkeypatch):
    for name in ("DATA_URL", "VERCEL_GIT_REPO_OWNER"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(NBA, "db_path", tmp_path / "dashboard.db")
    monkeypatch.setattr(NCAA, "db_path", tmp_path / "ncaa.db")
    for league in (NBA, NCAA):
        monkeypatch.setattr(league.source, "downloaded", tmp_path / f"downloaded-{league.key}.db")
        monkeypatch.setattr(league.source, "_last_check", None)
        monkeypatch.setattr(league.source, "_etag", None)
    monkeypatch.setattr(data, "_current", {})
    write_database(NBA.db_path)
    write_college_database(NCAA.db_path)
    return TestClient(app)


def get(api, path):
    response = api.get(f"/api/ncaa/{path}")
    assert response.status_code == 200, response.text
    return response.json()


def test_the_same_ids_mean_different_things_in_each_league(api):
    assert get(api, "teams/1")["team"]["full_name"] == "Duke Mascots"
    assert api.get("/api/teams/1").json()["team"]["league"] == "nba"
    assert get(api, "players/101")["name"] == "College Star"
    assert api.get("/api/players/101").json()["name"] == "Player 101"


def test_teams_have_ranks_and_those_outside_the_division_are_marked(api):
    teams = {t["name"]: t for t in get(api, "teams")}
    assert [teams[n]["rank"] for n in ("Duke", "Kansas", "Small")] == [4, None, None]
    assert [teams[n]["division_one"] for n in ("Duke", "Kansas", "Small")] == [True, True, False]
    assert teams["Duke"]["color"] != "#001a57"  # too dark to see on the page
    assert api.get("/api/ncaa/teams/900").status_code == 404


def test_win_chances_use_the_rating_and_the_place(api):
    games = {g["game_id"]: g for g in get(api, "schedule")}
    assert games[4]["home_chance"] is None  # nothing is known about the opponent
    assert games[5]["home_chance"] > games[6]["home_chance"] > 50  # at home, then on a neutral court
    assert games[7]["time_tbd"] and [g["game_id"] for g in get(api, "schedule")].index(7) == 5


def test_averages_include_the_postseason_and_leave_out_other_divisions(api):
    assert [(p["player_id"], p["gp"], p["stats"]["PPG"]) for p in get(api, "players")] == [(STAR, 2, 20)]
    player = get(api, "players/101")
    assert player["bio"]["class_year"] == "Freshman"
    assert [g["neutral"] for g in player["log"]] == [True, False]
    assert (len(player["shots"]), player["zones"][0]["league_pct"]) == (2, 60)
    assert len(get(api, "games/1")["box"]) == 2  # the box score still has both sides


def test_there_are_no_injuries_and_no_bracket_before_the_field(api):
    assert api.get("/api/ncaa/injuries").status_code == 404
    assert get(api, "bracket") == {"starts": "2027-03-16", "regions": [], "final_four": [], "final": None, "champion": None}


def test_one_league_missing_leaves_the_other_working(api):
    NCAA.db_path.unlink()
    assert api.get("/api/ncaa/teams").status_code == 503
    assert api.get("/api/teams").status_code == 200


def test_each_league_downloads_its_own_file_only_when_asked_for(api, tmp_path, monkeypatch):
    published = tmp_path / "published"
    published.mkdir()
    write_database(published / "dashboard.db")
    monkeypatch.setenv("DATA_URL", (published / "dashboard.db").as_uri())
    monkeypatch.setattr(NBA.source, "minimum_rows", {"teams": 30})
    monkeypatch.setattr(NCAA.source, "minimum_rows", {"teams": 3})
    NCAA.db_path.unlink()
    assert api.get("/api/health").json()["source"] == "downloaded"
    assert NCAA.source._last_check is None  # an NBA visit does not wait for college data
    assert api.get("/api/ncaa/teams").status_code == 503
    write_college_database(published / "ncaa.db")
    monkeypatch.setattr(NCAA.source, "_last_check", NCAA.source._last_check - 16)  # it tries again soon, not in five minutes
    assert get(api, "health")["source"] == "downloaded"


def test_requests_that_arrive_together_load_the_data_once(api, monkeypatch):
    loads, load = [], data.Snapshot.__init__

    def counted(self, league, path):
        loads.append(league.key)
        load(self, league, path)

    monkeypatch.setattr(data.Snapshot, "__init__", counted)
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda path: get(api, path), ["teams", "schedule", "players", "leaders", "meta", "teams/1", "players/101", "bracket"]))
    assert loads == ["ncaa"]


def test_vacated_titles_are_shown_but_not_counted(api):
    seasons = {s["season"]: s for s in get(api, "history")["seasons"]}
    assert 2020 not in seasons
    assert (seasons[2013]["champion"]["name"], seasons[2013]["vacated"], seasons[2013]["title_number"]) == ("Louisville", True, 0)
    assert seasons[1986]["title_number"] == 2
    assert api.get("/api/history").json()["seasons"][0]["vacated"] is False


def test_ratings_reward_a_harder_schedule():
    # A and B both win by 10, but A does it against C, who beats B's opponent D by 20.
    rows = [(1, 3, 10), (2, 4, 10), (3, 4, 20)] * 6
    games = pd.DataFrame([{"game_id": i, "game_date": "2026-12-01", "home_id": h, "away_id": a, "home_score": 70 + m, "away_score": 70,
                           "state": "post", "detail": "Final", "neutral": 1} for i, (h, a, m) in enumerate(rows)])
    ratings = schedule_ratings(games, [1, 2, 3, 4], 3.5)
    assert ratings[1] > ratings[2] and ratings[3] > ratings[4]


# The tournament

REGIONS = ["East", "South", "Midwest", "West"]
ROUNDS = ["1st Round", "2nd Round", "Sweet 16", "Elite 8"]


def team_of(region, seed):
    return 1000 + 100 * region + seed


def tie(game_id, note, home=(None, None), away=(None, None), score=None):
    """A tournament game. Each side is (team id, seed)."""
    return {"game_id": game_id, "tipoff_et": "2027-03-18T12:00", "home_id": home[0], "away_id": away[0], "home_seed": home[1],
            "away_seed": away[1], "home_score": score and score[0], "away_score": score and score[1],
            "state": "post" if score else "pre", "detail": "Final" if score else "Scheduled",
            "note": f"NCAA Men's Basketball Championship - {note}"}


def first_round(open_seeds=(11, 12, 16)):
    """The 76-team field: three places in each region wait for one of the twelve opening round games."""
    games = []
    for r, region in enumerate(REGIONS):
        for high, low in REGION_PODS:
            away = (None, None) if low in open_seeds else (team_of(r, low), low)
            games.append(tie(len(games) + 1, f"{region} Region - 1st Round", (team_of(r, high), high), away))
        for seed in open_seeds:
            games.append(tie(len(games) + 1, f"{region} Region - Opening Round", (team_of(r, seed), seed), (team_of(r, seed) + 50, seed)))
    return games


def test_opening_round_winners_fill_the_open_places():
    games = first_round()
    bracket = tournament_bracket(games)
    assert sum(len(r["opening"]) for r in bracket["regions"]) == 12
    east = next(r for r in bracket["regions"] if r["name"] == "East")
    top = east["rounds"][0][0]
    assert (top["teams"][0]["seed"], top["teams"][1], sorted(top["candidates"])) == (1, None, [1016, 1066])

    opener = next(g for g in games if "Opening" in g["note"] and g["home_id"] == 1016)
    opener.update(state="post", detail="Final", home_score=60, away_score=70)
    top = next(r for r in tournament_bracket(games)["regions"] if r["name"] == "East")["rounds"][0][0]
    assert (top["teams"][1]["team_id"], top["teams"][1]["score"], top["candidates"]) == (1066, None, [])


def test_winners_move_on_before_their_next_game_is_listed():
    games = first_round(open_seeds=())
    games[0].update(state="post", detail="Final", home_score=80, away_score=60)  # 1 beats 16
    games[1].update(state="post", detail="Final/OT", home_score=70, away_score=75)  # 9 beats 8
    east = next(r for r in tournament_bracket(games)["regions"] if r["name"] == "East")
    assert [t["seed"] for t in east["rounds"][1][0]["teams"]] == [1, 9]
    assert east["rounds"][1][0]["game_id"] is None


def test_regions_are_paired_by_the_final_four_and_the_title_decides_the_champion():
    games = first_round(open_seeds=())
    for number, name in enumerate(ROUNDS):
        if number:
            for r, region in enumerate(REGIONS):
                for pods in range(8 >> number):
                    other = [2, 3, 4][number - 1] if pods == 0 else 9
                    games.append(tie(len(games) + 1, f"{region} Region - {name}", (team_of(r, 1), 1), (team_of(r, other), other), (80, 70)) if pods == 0
                                 else tie(len(games) + 1, f"{region} Region - {name}"))
    games += [tie(200, "Final Four", (team_of(0, 1), 1), (team_of(3, 1), 1), (80, 70)), tie(201, "Final Four", (team_of(1, 1), 1), (team_of(2, 1), 1), (60, 70)),
              tie(202, "National Championship", (team_of(0, 1), 1), (team_of(2, 1), 1), (65, 66))]
    bracket = tournament_bracket(games)
    assert bracket["champion"] == team_of(2, 1)
    names = [r["name"] for r in bracket["regions"]]
    assert [set(names[:2]), set(names[2:])] == [{"East", "West"}, {"South", "Midwest"}]


def test_the_field_is_not_shown_until_it_is_announced():
    empty = [tie(i, f"{region} Region - 1st Round") for i, region in enumerate(REGIONS * 8)]
    assert tournament_bracket(empty)["regions"] == []
