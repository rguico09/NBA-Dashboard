"""Pure calculations behind the dashboard: player averages and the playoff bracket."""

import pandas as pd

REGULAR_SEASON = 2
CUP_FINAL = "CC"  # the NBA Cup final does not count toward season stats

PER_GAME = {
    "MPG": "minutes", "PPG": "points", "RPG": "rebounds", "APG": "assists",
    "SPG": "steals", "BPG": "blocks", "TOPG": "turnovers",
}
SHOOTING = {"FG%": ("fgm", "fga"), "3P%": ("fg3m", "fg3a"), "FT%": ("ftm", "fta")}
STATS = [*PER_GAME, *SHOOTING]

# Makes per game needed to rank in a percentage (NBA rule: 300 FG, 82 3P, 125 FT over 82 games).
MIN_MAKES = {"FG%": 300 / 82, "3P%": 1.0, "FT%": 125 / 82}

HELP = {
    "GP": "Games played", "MPG": "Minutes per game", "PPG": "Points per game",
    "RPG": "Rebounds per game", "APG": "Assists per game", "SPG": "Steals per game",
    "BPG": "Blocks per game", "TOPG": "Turnovers per game", "FG%": "Field goal percentage",
    "3P%": "Three-point percentage", "FT%": "Free throw percentage",
}

# First-round pairings in bracket order: neighbours meet in the second round.
FIRST_ROUND = [(1, 8), (4, 5), (3, 6), (2, 7)]


def player_averages(player_games: pd.DataFrame, games: pd.DataFrame) -> pd.DataFrame:
    """Regular-season averages, one row per player across all of their teams.

    Games a player sat out and the NBA Cup final are excluded. Shooting
    percentages are total makes over total attempts (NaN with no attempts).
    `team_id` is the team the player last appeared for.
    """
    cup_finals = games.loc[games["game_type"] == CUP_FINAL, "game_id"]
    played = player_games[
        (player_games["season_type"] == REGULAR_SEASON)
        & (player_games["minutes"].fillna(0) > 0)
        & ~player_games["game_id"].isin(cup_finals)
    ].sort_values(["game_date", "game_id"])

    grouped = played.groupby("player_id")
    totals = grouped[[*PER_GAME.values(), *(c for pair in SHOOTING.values() for c in pair)]].sum()
    out = grouped.agg(
        player_name=("player_name", "last"), team_id=("team_id", "last"), GP=("game_id", "nunique")
    )
    for label, column in PER_GAME.items():
        out[label] = totals[column] / out["GP"]
    for label, (made, attempted) in SHOOTING.items():
        attempts = totals[attempted]
        out[label] = 100 * totals[made] / attempts.where(attempts > 0)
        out[f"{label} makes"] = totals[made] / out["GP"]
    return out.reset_index()


def leaders(averages: pd.DataFrame, stat: str, min_games: int) -> pd.DataFrame:
    """Players ranked by `stat`, limited to those with enough games (and makes, for percentages)."""
    keep = (averages["GP"] >= min_games) & averages[stat].notna()
    if stat in MIN_MAKES:
        keep &= averages[f"{stat} makes"] >= MIN_MAKES[stat]
    return averages[keep].sort_values([stat, "PPG"], ascending=False).reset_index(drop=True)


def game_log(player_games: pd.DataFrame, games: pd.DataFrame, player_id: int) -> pd.DataFrame:
    """Regular-season games a player appeared in, newest first, with opponent and result.

    `counts` is False for the NBA Cup final, which is left out of season averages.
    """
    lines = player_games[
        (player_games["player_id"] == player_id)
        & (player_games["season_type"] == REGULAR_SEASON)
        & (player_games["minutes"].fillna(0) > 0)
    ]
    info = games[["game_id", "tipoff_et", "home_id", "away_id", "home_score", "away_score", "game_type"]]
    log = lines.merge(info, on="game_id").sort_values("tipoff_et", ascending=False)
    log["home"] = log["team_id"] == log["home_id"]
    log["opponent_id"] = log["away_id"].where(log["home"], log["home_id"])
    log["team_score"] = log["home_score"].where(log["home"], log["away_score"])
    log["opponent_score"] = log["away_score"].where(log["home"], log["home_score"])
    log["won"] = log["team_score"] > log["opponent_score"]
    log["counts"] = log["game_type"] != CUP_FINAL
    return log.reset_index(drop=True)


def build_bracket(seeds: dict) -> dict:
    """Lay out one conference's play-in and first round from a {seed: team} mapping.

    Seeds 7 and 8 are provisional because the play-in decides them.
    """
    missing = [seed for seed in range(1, 11) if seed not in seeds]
    if missing:
        raise ValueError(f"missing seeds: {missing}")

    def slot(seed):
        return {"seed": seed, "team": seeds[seed], "provisional": seed in (7, 8)}

    return {
        "play_in": [
            {"label": "Winner is the 7 seed", "teams": [slot(7), slot(8)]},
            {"label": "Loser goes home", "teams": [slot(9), slot(10)]},
            {"label": "Winner is the 8 seed", "teams": ["Loser of 7 v 8", "Winner of 9 v 10"]},
        ],
        "first_round": [(slot(high), slot(low)) for high, low in FIRST_ROUND],
    }
