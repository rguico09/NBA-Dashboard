import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

from logic import build_bracket, game_log, leaders, player_averages  # noqa: E402

GAMES = pd.DataFrame({"game_id": [1, 2, 3, 4], "game_type": ["STD", "STD", "CC", "STD"]})


def line(game_id, player_id=7, team_id=10, minutes=30, points=20, fgm=5, fga=10,
         fg3m=0, fg3a=0, season_type=2):
    return {
        "game_id": game_id, "player_id": player_id, "player_name": f"P{player_id}",
        "team_id": team_id, "game_date": f"2026-11-0{game_id}", "season_type": season_type,
        "minutes": minutes, "points": points, "rebounds": 4, "assists": 2, "steals": 1,
        "blocks": 0, "turnovers": 3, "fgm": fgm, "fga": fga, "fg3m": fg3m, "fg3a": fg3a,
        "ftm": 1, "fta": 2,
    }


def averages(*lines):
    return player_averages(pd.DataFrame(lines), GAMES).set_index("player_id")


def test_games_not_played_are_excluded():
    out = averages(line(1, points=20), line(2, minutes=None, points=None),
                   line(4, minutes=0, points=0)).loc[7]
    assert out.GP == 1
    assert out.PPG == 20


def test_player_who_never_played_has_no_row():
    assert averages(line(1), line(1, player_id=8, minutes=None)).index.tolist() == [7]


def test_cup_final_is_excluded():
    out = averages(line(1, points=10), line(3, points=50)).loc[7]
    assert (out.GP, out.PPG) == (1, 10)


def test_only_regular_season_counts():
    out = averages(line(1, points=10), line(2, points=50, season_type=1)).loc[7]
    assert (out.GP, out.PPG) == (1, 10)


def test_traded_player_is_combined_under_latest_team():
    out = averages(line(4, team_id=20, points=30), line(1, team_id=10, points=10))
    assert len(out) == 1
    assert (out.loc[7].GP, out.loc[7].PPG, out.loc[7].team_id) == (2, 20, 20)


def test_percentages_use_totals_not_game_averages():
    out = averages(line(1, fgm=1, fga=1), line(2, fgm=0, fga=9)).loc[7]
    assert out["FG%"] == pytest.approx(10.0)  # mean of game percentages would be 50


def test_percentage_is_missing_without_attempts():
    assert pd.isna(averages(line(1)).loc[7]["3P%"])


def test_leaders_apply_games_and_makes_minimums():
    out = player_averages(pd.DataFrame([
        line(1, player_id=1, points=30, fgm=1, fga=1), line(2, player_id=1, points=30, fgm=1, fga=1),
        line(1, player_id=2, points=20, fgm=6), line(2, player_id=2, points=20, fgm=6),
        line(1, player_id=3, points=50, fgm=9),
    ]), GAMES)
    assert leaders(out, "PPG", 2)["player_id"].tolist() == [1, 2]
    assert leaders(out, "FG%", 2)["player_id"].tolist() == [2]


def test_game_log_finds_opponent_and_result_from_either_side():
    games = pd.DataFrame({
        "game_id": [1, 2, 3], "tipoff_et": ["2026-11-01", "2026-11-02", "2026-11-03"],
        "home_id": [10, 99, 10], "away_id": [88, 10, 77], "home_score": [100, 90, 80],
        "away_score": [95, 85, 81], "game_type": ["STD", "STD", "CC"],
    })
    log = game_log(pd.DataFrame([line(1), line(2), line(3), line(1, player_id=8)]), games, 7)
    assert log["opponent_id"].tolist() == [77, 99, 88]  # newest first
    assert log["won"].tolist() == [False, False, True]
    assert log["counts"].tolist() == [False, True, True]


SEEDS = {seed: f"T{seed}" for seed in range(1, 16)}


def test_first_round_pairings_and_order():
    pairs = [(a["seed"], b["seed"]) for a, b in build_bracket(SEEDS)["first_round"]]
    # 1/8 winner meets 4/5 winner; 3/6 winner meets 2/7 winner
    assert pairs == [(1, 8), (4, 5), (3, 6), (2, 7)]


def test_teams_sit_in_their_own_seed_and_only_7_and_8_are_provisional():
    slots = [s for pair in build_bracket(SEEDS)["first_round"] for s in pair]
    assert all(s["team"] == f"T{s['seed']}" for s in slots)
    assert {s["seed"] for s in slots if s["provisional"]} == {7, 8}


def test_play_in_matchups():
    play_in = build_bracket(SEEDS)["play_in"]
    assert [[t["team"] for t in g["teams"]] for g in play_in[:2]] == [["T7", "T8"], ["T9", "T10"]]
    assert play_in[2]["teams"] == ["Loser of 7 v 8", "Winner of 9 v 10"]


def test_missing_seed_is_an_error():
    with pytest.raises(ValueError, match="8"):
        build_bracket({s: t for s, t in SEEDS.items() if s != 8})
