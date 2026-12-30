"""Current scores laid over the stored schedule."""

from datetime import datetime

from backend import live
from backend.live import Scoreboard
from test_api import api  # noqa: F401


def event(game_id, state, detail, home="0", away="0"):
    return {"id": str(game_id), "competitions": [{
        "status": {"type": {"state": state, "detail": detail}},
        "competitors": [{"homeAway": "home", "score": home}, {"homeAway": "away", "score": away}]}]}


def by_id(games):
    return {g["game_id"]: g for g in games}


def test_a_game_that_ended_since_the_last_refresh_is_final(api, espn):  # noqa: F811
    espn["events"] = [event(4, "post", "Final/OT", "112", "110")]
    found = by_id(api("schedule"))[4]
    assert (found["state"], found["detail"], found["final"]) == ("post", "Final/OT", True)
    assert (found["home_score"], found["away_score"], found["home_chance"]) == (112, 110, None)
    detail = api("games/4")
    assert detail["game"]["final"] and detail["box"] is None


def test_a_game_being_played_has_its_score_but_is_not_final(api, espn):  # noqa: F811
    espn["events"] = [event(4, "in", "5:47 - 4th Quarter", "100", "97")]
    found = by_id(api("schedule"))[4]
    assert (found["state"], found["home_score"], found["final"]) == ("in", 100, False)
    api("games/4", status=404)


def test_stored_results_are_never_replaced(api, espn):  # noqa: F811
    espn["events"] = [event(1, "in", "1st Quarter", "2", "0")]
    assert by_id(api("schedule"))[1]["home_score"] == 110


def test_without_an_answer_the_last_scores_are_kept(api, espn):  # noqa: F811
    espn["error"] = TimeoutError()
    assert by_id(api("schedule"))[4]["state"] == "pre"
    espn.update(error=None, events=[event(4, "post", "Final", "99", "90")])
    assert by_id(api("schedule"))[4]["final"]
    espn["error"] = TimeoutError()
    assert by_id(api("schedule"))[4]["final"]


def test_an_unreadable_game_does_not_hide_the_others():
    assert list(live.read({"events": [{"id": "7"}, event(8, "in", "Halftime", "50", "48")]})) == [8]


def test_only_started_games_are_looked_up_and_not_too_often(espn, monkeypatch):
    monkeypatch.setattr(live, "CHECK_SECONDS", 20)
    games = [{"game_id": n, "state": state, "tipoff_et": tipoff} for n, state, tipoff in (
        (1, "post", "2026-12-28T19:00"), (2, "in", "2026-12-29T19:00"), (3, "pre", "2026-12-29T22:00"), (4, "pre", "2026-12-30T19:00"))]
    board, now = Scoreboard("nba"), datetime(2026, 12, 30, 5)
    board.update(games, now)
    board.update(games, now)
    assert espn["asked"] == ["2026-12-29"]
    assert board.update(games[:1], now) == games[:1]


def test_scores_are_not_kept_long_by_the_cdn(api):  # noqa: F811
    from fastapi.testclient import TestClient
    from backend.main import app
    assert TestClient(app).get("/api/schedule").headers["CDN-Cache-Control"] == "max-age=20, stale-while-revalidate=20"
    assert "max-age=60" in TestClient(app).get("/api/teams").headers["CDN-Cache-Control"]
