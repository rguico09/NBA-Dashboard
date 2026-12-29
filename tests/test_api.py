import os
import sqlite3

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend import sync
from backend.leagues import NBA
from backend.logic import DIVISIONS
from backend.main import app

HOME, AWAY, OTHER = 1, 2, 3  # team ids; every division member gets the next id in order
STAR, TRADED, BENCH = 101, 102, 103


def line(game_id, player_id, team_id, points=20, minutes=30.0, **changes):
    row = {"game_id": game_id, "player_id": player_id, "player_name": f"Player {player_id}", "team_id": team_id,
           "game_date": f"2026-11-0{game_id}", "season_type": 2, "minutes": minutes, "points": points,
           "rebounds": 5, "assists": 4, "steals": 1, "blocks": 1, "turnovers": 2, "fgm": 8, "fga": 16,
           "fg3m": 0, "fg3a": 0, "ftm": 4, "fta": 5} | changes
    if minutes is None:
        row |= dict.fromkeys(["points", "rebounds", "assists", "steals", "blocks", "turnovers", "fgm", "fga",
                              "fg3m", "fg3a", "ftm", "fta"])
    return row


def game(game_id, home, away, score, **changes):
    return {"game_id": game_id, "game_date": f"2026-11-0{game_id}", "tipoff_et": f"2026-11-0{game_id}T19:30",
            "home_id": home, "away_id": away, "home_score": score and score[0], "away_score": score and score[1],
            "state": "post" if score else "pre", "detail": "Final" if score else "Scheduled", "tv": None,
            "venue": "Arena", "city": "City", "note": None, "season_type": 2, "game_type": "STD"} | changes


def write_database(path):
    members = [(conference, abbreviation) for conference, divisions in DIVISIONS.items()
               for teams in divisions.values() for abbreviation in teams]
    ids = range(1, len(members) + 1)
    tables = {
        "meta": [{"key": "season", "value": "2027"}, {"key": "games", "value": "2026-11-09T10:00:00+00:00"},
                 {"key": "teams", "value": "2026-11-08T10:00:00+00:00"}],
        "teams": [{"team_id": i, "abbreviation": a, "name": a, "full_name": f"Team {a}", "location": a,
                   "color": "000000", "alt_color": "ffcc00", "logo": f"https://example.com/{a}.png"}
                  for i, (_, a) in zip(ids, members)],
        "standings": [{"team_id": i, "conference": c, "seed": (i - 1) % 15 + 1, "wins": 20 - i % 15,
                       "losses": 10, "pct": 0.5, "games_behind": "-", "home": "1-1", "road": "1-1",
                       "division": "1-1", "conf_record": "1-1", "last_ten": "5-5", "streak": "W1",
                       "point_diff": 1.0} for i, (c, _) in zip(ids, members)],
        "rosters": [{"team_id": t, "player_id": p, "name": f"Player {p}", "jersey": "1", "position": "G",
                     "age": None, "height": None, "weight": None, "experience": 3, "headshot": None}
                    for p, t in ((STAR, HOME), (TRADED, AWAY), (BENCH, HOME))],
        "games": [game(1, HOME, AWAY, (110, 100)), game(2, HOME, OTHER, (90, 95)),
                  game(3, HOME, AWAY, (120, 80), game_type="CC", note="NBA Cup Championship"),
                  game(4, HOME, AWAY, None), game(5, OTHER, AWAY, (101, 99))],
        "player_games": [line(1, STAR, HOME, 30), line(1, TRADED, AWAY, 10), line(1, BENCH, HOME, minutes=None),
                         line(2, STAR, HOME, 20), line(2, TRADED, OTHER, 20), line(3, STAR, HOME, 60),
                         line(3, TRADED, AWAY, 60)],
        "injuries": [{"team_id": HOME, "player_name": name, "position": "G", "status": "Out", "injury": "Knee",
                      "return_date": None, "updated": ""} for name in ("Player 103", "Nobody Known")],
        "transactions": [
            {"transaction_id": i, "date": day, "kind": kind, "team_id": team, "from_team_id": source, "player_name": player,
             "asset": None if player else "draft consideration", "position": player and "guard", "contract": contract, "called_up": up}
            for i, day, kind, team, source, player, contract, up in (
                ("Signing 1", "2026-07-02", "signed", HOME, None, "Pláyer 101", "Two-Way Contract", 0),
                ("Trade 1", "2026-11-05", "trade", AWAY, OTHER, "Player 102", None, 0),
                ("Trade 1", "2026-11-05", "trade", OTHER, AWAY, None, None, 0),
                ("Waive 1", "2026-11-06", "waived", HOME, None, "Nobody Known", None, 0),
                ("Signing 2", "2026-11-07", "re-signed", HOME, None, "Player 101", "Rest-of-Season Contract", 1))],
        "shots": [{"game_id": g, "player_id": STAR, "x": 25.0, "y": 1.0, "value": 2, "made": 1} for g in (1, 3)],
    }
    path.unlink(missing_ok=True)
    conn = sqlite3.connect(path)
    for name, table in tables.items():
        pd.DataFrame(table).to_sql(name, conn, index=False)
    conn.close()


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.delenv("DATA_URL", raising=False)
    monkeypatch.delenv("VERCEL_GIT_REPO_OWNER", raising=False)
    path = tmp_path / "dashboard.db"
    write_database(path)
    monkeypatch.setattr(NBA, "db_path", path)
    client = TestClient(app)

    def get(route, status=200):
        response = client.get(f"/api/{route}")
        assert response.status_code == status, response.text
        assert "NaN" not in response.text
        return response.json()
    return get


@pytest.mark.parametrize("route", ["health", "meta", "teams", "teams/1", "schedule", "games/1", "players", "players/101",
                                   "leaders", "bracket", "injuries", "transactions", "history", "records"])
def test_every_route_answers(api, route):
    assert api(route)


@pytest.mark.parametrize("route", ["teams/99", "games/99", "players/99"])
def test_unknown_ids_are_not_found(api, route):
    api(route, status=404)


def test_unfinished_game_has_no_details(api):
    api("games/4", status=404)


def test_players_can_be_ranked_by_games(api):
    games = [p["gp"] for p in api("leaders?stat=GP&min_games=1")["players"]]
    assert games and games == sorted(games, reverse=True)


def test_unknown_stat_is_rejected(api):
    api("leaders?stat=nope", status=422)


def test_meta_reports_the_oldest_table(api):
    assert api("meta")["updated"].startswith("2026-11-08")
    assert api("meta")["injuries_updated"] >= api("meta")["updated"]


def test_cup_final_is_in_the_log_but_not_the_averages_or_shots(api):
    player = api(f"players/{STAR}")
    assert (player["averages"]["gp"], player["averages"]["stats"]["PPG"]) == (2, 25)
    assert [(g["game_id"], g["counts"]) for g in player["log"]] == [(3, False), (2, True), (1, True)]
    assert len(player["shots"]) == 1
    assert player["averages"]["stats"]["3P%"] is None


def test_traded_player_is_combined_and_shown_on_their_current_team(api):
    player = api(f"players/{TRADED}")
    assert (player["team_id"], player["averages"]["gp"], player["averages"]["stats"]["PPG"]) == (AWAY, 2, 15)
    assert TRADED in [p["player_id"] for p in api(f"teams/{AWAY}")["roster"]]


def test_player_who_never_played_still_has_a_page(api):
    player = api(f"players/{BENCH}")
    assert (player["averages"], player["log"], player["shots"]) == (None, [], [])
    assert player["bio"]["experience"] == 3


def test_box_score_lists_the_away_team_first_and_who_did_not_play(api):
    box = api("games/1")["box"]
    assert [side["team_id"] for side in box] == [AWAY, HOME]
    assert box[1]["did_not_play"] == ["Player 103"]
    assert (box[1]["totals"]["points"], box[1]["totals"]["percentages"]["FG%"]) == (30, 50)


def test_box_score_is_missing_until_downloaded(api):
    assert api("games/5")["box"] is None


def test_only_upcoming_games_have_win_chances(api):
    chances = {g["game_id"]: g["home_chance"] for g in api("schedule")}
    assert chances[1] is None and 1 <= chances[4] <= 99


def test_unmatched_injured_player_has_no_link(api):
    assert [i["player_id"] for i in api("injuries")] == [BENCH, None]


def test_transactions_are_newest_first_with_each_trade_as_one(api):
    log = api("transactions")
    assert [(t["kind"], [m["player_id"] for m in t["moves"]]) for t in log] == [
        ("re-signed", [STAR]), ("waived", [None]), ("trade", [TRADED, None]), ("signed", [STAR])]
    assert log[0]["moves"][0]["called_up"] is True
    assert [(m["team_id"], m["from_team_id"], m["name"]) for m in log[2]["moves"]] == [
        (AWAY, OTHER, "Player 102"), (OTHER, AWAY, "draft consideration")]


def test_team_codes_have_three_letters_and_keep_their_division(api):
    teams = api("teams")
    assert {len(t["abbreviation"]) for t in teams} == {3}
    assert next(t for t in teams if t["abbreviation"] == "NYK")["division"] == "Atlantic"


def test_dark_team_colors_use_the_alternate(api):
    assert api("teams")[0]["color"] == "#ffcc00"


def test_history_counts_titles_by_franchise(api):
    by_season = {s["season"]: s for s in api("history")["seasons"]}
    assert by_season[1947]["title_number"] == 1
    assert by_season[1949]["title_number"] == 1  # the Lakers’ first, won in Minneapolis
    lakers = [s for s in by_season.values() if s["champion"]["team_id"] == 13]
    assert max(s["title_number"] for s in lakers) == len(lakers)


def test_every_finals_game_adds_up_to_the_series(api):
    seasons = api("history")["seasons"]
    for s in seasons:
        won = [g["champion_score"] > g["runner_up_score"] for g in s["games"]]
        assert [g["game"] for g in s["games"]] == list(range(1, len(won) + 1))
        assert (sum(won), len(won) - sum(won)) == (s["wins"], s["losses"]) and won[-1], s["label"]
    # Wikipedia lists this score two ways. The quarters add up to this one.
    assert [(g["champion_score"], g["runner_up_score"]) for s in seasons if s["season"] == 1968 for g in s["games"]][3] == (105, 118)


def test_every_award_has_one_number_and_a_plain_name(api):
    winners = [w for s in api("history")["seasons"] for a in s["awards"] + s["leaders"] for w in a["winners"]]
    assert all(w["detail"] and " · " not in w["detail"] and w["page"] for w in winners)
    assert all(w["name"].isascii() for w in winners)


@pytest.fixture
def rankings(api):
    return {(view["key"], r["title"]): r for view in api("records") for r in view["rankings"]}


def test_records_count_each_player_once_when_asked(rankings):
    points = rankings["game", "Points"]
    assert [r["name"] for r in points["rows"][:5]].count("Wilt Chamberlain") == 3
    assert [(r["rank"], r["name"]) for r in points["players"][:4]] == [
        (1, "Wilt Chamberlain"), (2, "Bam Adebayo"), (3, "Kobe Bryant"), (4, "David Thompson")]
    assert points["floor"] is None and points["players"][-1]["rank"] <= 10 <= len(points["players"])
    # The source stops at 38 rebounds, which only six players have reached.
    assert (len(rankings["game", "Rebounds"]["players"]), rankings["game", "Rebounds"]["floor"]) == (6, "38")
    assert rankings["career", "Points"]["players"] is None


def test_records_use_short_names_and_badges_for_former_teams(rankings):
    record = rankings["game", "Points"]["rows"][0]
    assert (record["game"]["team_code"], record["game"]["opponent_code"], record["badge"]) == ("PHW", "NYK", "PHW")
    assert rankings["game", "Points"]["rows"][1]["badge"] is None
    assert rankings["awards", "MVP awards"]["rows"][0]["note"] == "1971–72, 1974, 1976–77, 1980"
    assert rankings["game", "Blocks"]["since"] == "1973-74" and rankings["game", "Points"]["since"] is None


def test_records_are_compared_with_this_season(rankings):
    # 60 points in the Cup final do not count.
    high = rankings["game", "Points"]["this_season"]
    assert (high["value"], high["player_id"], high["game_id"], high["others"]) == ("30", STAR, 1, 0)
    assert rankings["career", "Points"]["this_season"]["value"] == "50"
    assert rankings["team", "Best record"]["this_season"]["label"] == "This season"
    assert rankings["awards", "Coach of the Year awards"]["this_season"]["name"] == "Joe Mazzulla"


def test_real_schedule_fits_in_a_vercel_response():
    assert len(TestClient(app).get("/api/schedule").content) < 1_000_000


@pytest.fixture
def published(api, tmp_path, monkeypatch):
    """A second database "published" at a URL, checked for on every request."""
    source = tmp_path / "published.db"
    write_database(source)
    conn = sqlite3.connect(source)
    conn.execute("UPDATE meta SET value = '2028' WHERE key = 'season'")
    conn.commit()
    conn.close()
    monkeypatch.setenv("DATA_URL", source.as_uri())
    monkeypatch.setattr(NBA.source, "downloaded", tmp_path / "downloaded.db")
    monkeypatch.setattr(NBA.source, "minimum_rows", {"teams": 30, "games": 1})
    monkeypatch.setattr(sync, "CHECK_SECONDS", 0)
    monkeypatch.setattr(NBA.source, "_last_check", None)
    monkeypatch.setattr(NBA.source, "_etag", None)
    return source


def test_published_data_replaces_the_bundled_copy(api, published):
    assert api("meta")["season"] == 2028
    assert api("health")["source"] == "downloaded"


@pytest.mark.parametrize("break_it", [
    lambda path: path.unlink(),
    lambda path: path.write_bytes(b"<html>not a database</html>"),
    lambda path: path.write_bytes(path.read_bytes()[:20_000]),
])
def test_a_bad_download_keeps_the_last_good_data(api, published, break_it):
    assert api("meta")["season"] == 2028
    break_it(published)
    assert api("meta")["season"] == 2028


def test_a_bad_first_download_falls_back_to_the_bundled_copy(api, published):
    published.write_bytes(b"broken")
    assert api("meta")["season"] == 2027


def test_an_incomplete_database_is_refused(api, published):
    conn = sqlite3.connect(published)
    conn.execute("DELETE FROM teams WHERE team_id > 5")
    conn.commit()
    conn.close()
    assert api("meta")["season"] == 2027


def test_new_data_appears_without_a_restart(api, published):
    assert api("meta")["season"] == 2028
    conn = sqlite3.connect(published)
    conn.execute("UPDATE meta SET value = '2029' WHERE key = 'season'")
    conn.commit()
    conn.close()
    os.utime(published)
    assert api("meta")["season"] == 2029


def test_front_end_types_match_the_api():
    from backend.export_schema import PATH, schema
    assert PATH.read_text() == schema(), "The API changed. Run: npm --prefix web run types"
