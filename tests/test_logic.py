import pandas as pd
import pytest

from backend.logic import (
    DIVISIONS, award_counts, box_score, build_bracket, favourites_first, game_log, is_neutral, last_and_next, leaders, match_player, player_averages, playoff_odds, season_name,
    series_chance,
    season_shots, team_totals, teams_in, one_per_player, titles_by_franchise, top_places, win_chance, zone_shooting)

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


SLATE = pd.DataFrame(
    [(1, "2026-12-22", "post", True, 10, 20), (2, "2026-12-23", "post", True, 30, 40),
     (3, "2026-12-23", "post", True, 50, 10), (4, "2026-12-23", "pre", False, 10, 30),
     (5, "2026-12-25", "post", False, 10, 40), (6, "2026-12-26", "pre", False, 20, 10),
     (7, "2026-12-27", "pre", False, 10, 50)],
    columns=["game_id", "game_date", "state", "final", "home_id", "away_id"])


def test_favourites_come_first_and_the_rest_keep_their_order():
    assert favourites_first(SLATE.head(4), {50, 40})["game_id"].tolist() == [2, 3, 1, 4]
    assert favourites_first(SLATE, set())["game_id"].tolist() == SLATE["game_id"].tolist()


def test_last_and_next_skip_stale_and_postponed_games():
    last, coming = last_and_next(SLATE, 10, "2026-12-24")
    assert (last["game_id"], coming["game_id"]) == (3, 6)


def test_last_and_next_are_none_without_games():
    assert last_and_next(SLATE, 99, "2026-12-24") == (None, None)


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


def test_season_name_crosses_the_century():
    assert [season_name(s) for s in (1947, 2000, 2026)] == ["1946-47", "1999-00", "2025-26"]


def test_titles_follow_a_franchise_through_a_move_but_not_a_folded_namesake():
    finals = pd.DataFrame({
        "season": [1948, 1971, 1978, 1979],
        "champion": ["Baltimore Bullets", "Bucks", "Washington Bullets", "Sonics"],
        "champion_id": pd.array([None, 15, 27, 25], dtype="Int64"),
        "runner_up": ["Warriors", "Baltimore Bullets", "Sonics", "Washington Bullets"],
        "runner_up_id": pd.array([9, 27, 25, 27], dtype="Int64"),
    })
    out = titles_by_franchise(finals)
    wizards = out[out["team_id"].eq(27).fillna(False)].iloc[0]
    assert (wizards.titles, wizards.appearances, wizards.years_won) == (1, 3, [1978])
    folded = out[out["team_id"].isna()].iloc[0]
    assert (folded["name"], folded.titles, folded.appearances) == ("Baltimore Bullets", 1, 1)


def test_award_counts_combine_a_changed_name_and_rank_ties_together():
    awards = pd.DataFrame(
        [(1971, "MVP", "Lew Alcindor"), (1972, "MVP", "Kareem Abdul-Jabbar"), (1974, "MVP", "Kareem Abdul-Jabbar"),
         (1984, "MVP", "Larry Bird"), (1985, "MVP", "Larry Bird"), (1990, "MVP", "Magic Johnson"),
         (1989, "MVP", "Magic Johnson"), (1993, "MVP", "Charles Barkley"), (1986, "Finals MVP", "Larry Bird")],
        columns=["season", "award", "winner"])
    out = award_counts(awards, "MVP")
    assert out["name"].tolist() == ["Kareem Abdul-Jabbar", "Larry Bird", "Magic Johnson"]
    assert out["rank"].tolist() == [1, 2, 2]
    assert out["seasons"].iloc[0] == [1971, 1972, 1974]


def test_one_per_player_ranks_best_games_again():
    ranking = pd.DataFrame({"name": ["Wilt", "Bam", "Wilt", "Kobe", "Luka"], "rank": [1, 2, 3, 4, 4]})
    out = one_per_player(ranking)
    assert list(zip(out["name"], out["rank"])) == [("Wilt", 1), ("Bam", 2), ("Kobe", 3), ("Luka", 3)]


def test_top_places_counts_ties_that_were_cut_off():
    ranking = pd.DataFrame({"rank": [1, 2, 2, 2, 5]})
    assert [(len(shown), tied) for shown, tied in (top_places(ranking, n) for n in (1, 2, 4, 9))] == [
        (1, 0), (2, 2), (4, 0), (5, 0)]


def test_match_player_ignores_accents_and_skips_later_namesakes():
    rosters = pd.DataFrame({"player_id": [1, 2], "name": ["Nikola Jokic", "Larry Johnson"],
                            "experience": [12, 3]})
    assert match_player("Nikola Jokić", 2021, rosters, 2027) == 1
    assert match_player("Larry Johnson", 1992, rosters, 2027) is None
    assert match_player("Nobody", 2021, rosters, 2027) is None


def test_box_score_lists_one_game_by_minutes_with_absent_players_last():
    lines = pd.DataFrame([line(1, player_id=1, minutes=None), line(1, player_id=2, minutes=12),
                          line(1, player_id=3, minutes=35), line(2, player_id=4)])
    assert box_score(lines, 1)["player_id"].tolist() == [3, 2, 1]


def test_team_totals_add_players_up_and_leave_percentage_missing_without_attempts():
    out = team_totals(pd.DataFrame([line(1, fgm=1, fga=2, fg3m=0, fg3a=0), line(1, player_id=8, fgm=2, fga=8, fg3m=0, fg3a=0)]))
    assert (out["points"], out["rebounds"], out["FG%"]) == (40, 8, 30)
    assert pd.isna(out["3P%"])


def shot(x, y, value=2, made=1, game_id=1):
    return {"game_id": game_id, "player_id": 7, "x": x, "y": y, "value": value, "made": made}


SHOT_GAMES = pd.DataFrame({"game_id": [1, 2, 3], "season_type": [2, 2, 1], "game_type": ["STD", "CC", "STD"]})


@pytest.mark.parametrize("x, y, value, zone", [
    (25, 1, 2, "At the rim"), (25, 10, 2, "Paint"), (10, 10, 2, "Mid-range"), (25, 18, 2, "Mid-range"),
    (2, 3, 3, "Corner 3"), (48, 3, 3, "Corner 3"), (25, 25, 3, "Above-the-break 3"),
    (3, 3, 2, "Mid-range"),  # a foot on the line: the value decides, not the position
])
def test_shot_zones(x, y, value, zone):
    assert season_shots(pd.DataFrame([shot(x, y, value)]), SHOT_GAMES)["zone"].tolist() == [zone]


def test_shots_outside_season_averages_are_left_out():
    shots = pd.DataFrame([shot(25, 1, game_id=g) for g in (1, 2, 3)])
    assert season_shots(shots, SHOT_GAMES)["game_id"].tolist() == [1]


def test_zone_shooting_covers_every_zone():
    shots = pd.DataFrame([shot(25, 1), shot(25, 1, made=0), shot(2, 3, 3, made=0), shot(48, 3, 3)])
    out = zone_shooting(season_shots(shots, SHOT_GAMES))
    assert out.loc["At the rim", ["made", "attempts", "pct", "share"]].tolist() == [1, 2, 50, 50]
    assert out.loc["Paint", "attempts"] == 0 and pd.isna(out.loc["Paint", "pct"])


def test_teams_in_a_conference_a_division_or_neither():
    teams = pd.DataFrame([{"abbreviation": team, "conference": conference}
                          for conference, divisions in DIVISIONS.items()
                          for members in divisions.values() for team in members])
    assert teams["abbreviation"].nunique() == 30
    assert len(teams_in(teams, "East")) == len(teams_in(teams, "West")) == 15
    assert teams_in(teams, "Pacific")["abbreviation"].tolist() == ["GS", "LAC", "LAL", "PHX", "SAC"]
    assert len(teams_in(teams, "")) == len(teams_in(teams, "Unknown")) == 30


def side(point_diff, wins=15, losses=15):
    return {"wins": wins, "losses": losses, "point_diff": point_diff}


def test_win_chance_favours_home_court_and_the_better_team():
    assert win_chance(side(3), side(3)) > 50
    assert win_chance(side(3), side(3), neutral=True) == 50
    assert win_chance(side(8), side(0)) > win_chance(side(4), side(0))


def test_win_chance_mirrors_when_teams_swap_at_a_neutral_site():
    a, b = side(7), side(-2)
    assert win_chance(a, b, neutral=True) + win_chance(b, a, neutral=True) == 100


def test_win_chance_counts_a_small_sample_for_less():
    assert win_chance(side(10, 2, 0), side(0)) < win_chance(side(10, 20, 10), side(0))
    assert win_chance(side(0, 0, 0), side(0, 0, 0), neutral=True) == 50


def test_win_chance_is_never_certain():
    assert win_chance(side(90), side(-90)) == 99
    assert win_chance(side(-90), side(90)) == 1


@pytest.mark.parametrize("note, neutral", [
    ("NBA Paris Game", True), ("NBA Manchester Game", True), ("NBA Cup Championship", True),
    ("NBA Cup - Semifinals", False), ("NBA Cup - Group Play", False), ("", False), (None, False),
    (float("nan"), False),
])
def test_neutral_sites(note, neutral):
    assert is_neutral(note) is neutral


def test_a_series_favours_the_better_team_more_than_one_game_does():
    even = series_chance(side(3), side(3))
    assert 0.5 < even < win_chance(side(3), side(3)) / 100  # home court in four games of seven, not in every one
    assert series_chance(side(8), side(0)) > win_chance(side(8), side(0)) / 100
    assert series_chance(side(-80), side(80)) < 0.001


def test_playoff_odds_add_up_in_every_round():
    conferences = {name: {seed: side(12 - seed - shift, 50 - seed, 32 + seed) for seed in range(1, 16)}
                   for name, shift in (("West", 0), ("East", 3))}
    odds = playoff_odds(conferences)
    for teams in odds.values():
        total = lambda key: sum(t[key] for t in teams.values())
        assert teams[7]["play_in"] + teams[8]["play_in"] == pytest.approx(1)
        assert teams[9]["play_in"] + teams[10]["play_in"] == pytest.approx(1)
        assert [total(key) for key in ("eighth", "first_round", "semifinals", "conference_finals")] == pytest.approx([1, 4, 2, 1])
        assert all(t["first_round"] >= t["semifinals"] >= t["conference_finals"] >= t["finals"] for t in teams.values())
        # Nobody can win a round without first getting into the playoffs.
        assert teams[9]["first_round"] <= teams[9]["eighth"] <= teams[9]["play_in"]
    assert sum(t["finals"] for teams in odds.values() for t in teams.values()) == pytest.approx(1)
    assert odds["West"][1]["finals"] > odds["East"][1]["finals"]
