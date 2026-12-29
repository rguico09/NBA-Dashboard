"""Pure calculations behind the dashboard: averages, win chances, the playoff bracket and past titles."""

import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from functools import lru_cache
from itertools import product
from math import erf, sqrt

import numpy as np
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

HOOP_X = 25  # shot positions run 0-50 feet across the court, and y is the distance out from the hoop
SHOT_ZONES = ["At the rim", "Paint", "Mid-range", "Corner 3", "Above-the-break 3"]

# Award lists use the name from the time, so wins under both names must be added together.
RENAMED = {"Lew Alcindor": "Kareem Abdul-Jabbar"}

# The standings source only gives each team's record against its division, not which one it is in.
DIVISIONS = {
    "East": {
        "Atlantic": ["BOS", "BKN", "NY", "PHI", "TOR"],
        "Central": ["CHI", "CLE", "DET", "IND", "MIL"],
        "Southeast": ["ATL", "CHA", "MIA", "ORL", "WSH"],
    },
    "West": {
        "Northwest": ["DEN", "MIN", "OKC", "POR", "UTAH"],
        "Pacific": ["GS", "LAC", "LAL", "PHX", "SAC"],
        "Southwest": ["DAL", "HOU", "MEM", "NO", "SA"],
    },
}

# Win chances, in points. Backtested on 385 games of 2026-27.
HOME_ADVANTAGE = 2
MARGIN_SPREAD = 13.5  # standard deviation of results around the expected margin
AVERAGE_GAMES = 10  # average games mixed into each team's margin, so early results count for less

# First-round pairings in bracket order: neighbours meet in the second round.
FIRST_ROUND = [(1, 8), (4, 5), (3, 6), (2, 7)]
# Where a best-of-seven is played: True when the team with home-court advantage is at home.
SERIES_HOME = [True, True, False, False, True, False, True]


@dataclass(frozen=True)
class Rules:
    """How a league counts games and what its games are like. The defaults are the NBA's."""
    season_types: tuple = (REGULAR_SEASON,)  # the parts of the season in a player's averages
    min_makes: dict = field(default_factory=lambda: MIN_MAKES)
    home_advantage: float = HOME_ADVANTAGE
    margin_spread: float = MARGIN_SPREAD
    corner_depth: float = 9  # how far out from the hoop, in feet, the straight part of the three-point line runs


NBA_RULES = Rules()


def counted_lines(player_games: pd.DataFrame, games: pd.DataFrame, rules: Rules = NBA_RULES) -> pd.DataFrame:
    """Every line that counts toward averages, in order: not the NBA Cup final, nor games a player sat out."""
    cup_finals = games.loc[games["game_type"] == CUP_FINAL, "game_id"]
    return player_games[
        player_games["season_type"].isin(rules.season_types)
        & (player_games["minutes"].fillna(0) > 0)
        & ~player_games["game_id"].isin(cup_finals)
    ].sort_values(["game_date", "game_id"])


def player_averages(player_games: pd.DataFrame, games: pd.DataFrame, rules: Rules = NBA_RULES) -> pd.DataFrame:
    """Season averages, one row per player across all of their teams.

    Games a player sat out and the NBA Cup final are excluded. Shooting
    percentages are total makes over total attempts (NaN with no attempts).
    `team_id` is the team the player last appeared for.
    """
    played = counted_lines(player_games, games, rules)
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


def leaders(averages: pd.DataFrame, stat: str, min_games: int, rules: Rules = NBA_RULES) -> pd.DataFrame:
    """Players ranked by `stat`, limited to those with enough games (and makes, for percentages)."""
    keep = (averages["GP"] >= min_games) & averages[stat].notna()
    if stat in rules.min_makes:
        keep &= averages[f"{stat} makes"] >= rules.min_makes[stat]
    return averages[keep].sort_values([stat, "PPG"], ascending=False).reset_index(drop=True)


def game_log(player_games: pd.DataFrame, games: pd.DataFrame, player_id: int, rules: Rules = NBA_RULES) -> pd.DataFrame:
    """The season's games a player appeared in, newest first, with opponent and result.

    `counts` is False for the NBA Cup final, which is left out of season averages.
    """
    lines = player_games[
        (player_games["player_id"] == player_id)
        & player_games["season_type"].isin(rules.season_types)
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


def favourites_first(games: pd.DataFrame, team_ids: set) -> pd.DataFrame:
    """The same games with any involving `team_ids` moved to the front, otherwise in their original order."""
    mine = games["home_id"].isin(team_ids) | games["away_id"].isin(team_ids)
    return pd.concat([games[mine], games[~mine]])


def teams_in(teams: pd.DataFrame, group: str) -> pd.DataFrame:
    """The teams in a conference or division; every team when `group` is neither."""
    if group in DIVISIONS:
        return teams[teams["conference"] == group]
    for divisions in DIVISIONS.values():
        if group in divisions:
            return teams[teams["abbreviation"].isin(divisions[group])]
    return teams


def last_and_next(games: pd.DataFrame, team_id: int, today: str):
    """A team's latest finished game and its current or next one; None where there is none.

    `games` must be in tip-off order.
    """
    mine = games[(games["home_id"] == team_id) | (games["away_id"] == team_id)]
    finished = mine[mine["final"]]
    coming = mine[mine["state"].isin(["pre", "in"]) & (mine["game_date"] >= today)]
    return (finished.iloc[-1] if len(finished) else None, coming.iloc[0] if len(coming) else None)


def is_neutral(note) -> bool:
    """Whether a game's note marks a neutral site: games abroad and the NBA Cup final."""
    return isinstance(note, str) and bool(re.search(r"^NBA .+ Game$|Championship", note))


def game_chance(home, away, neutral=False, rules: Rules = NBA_RULES) -> float:
    """The home team's estimated chance to win one game, from 0 to 1."""
    def rating(team):
        if "rating" in team:  # already allows for the opponents faced, see schedule_ratings
            return team["rating"]
        played = team["wins"] + team["losses"]
        return team["point_diff"] * played / (played + AVERAGE_GAMES)

    margin = rating(home) - rating(away) + (0 if neutral else rules.home_advantage)
    return (1 + erf(margin / rules.margin_spread / sqrt(2))) / 2


def win_chance(home, away, neutral=False, rules: Rules = NBA_RULES) -> int:
    """`game_chance` as a whole percentage from 1 to 99."""
    return min(max(round(100 * game_chance(home, away, neutral, rules)), 1), 99)


def schedule_ratings(games: pd.DataFrame, team_ids, home_advantage: float, before: dict | None = None,
                     weight: float = 4) -> dict:
    """Each team's expected margin against an average one, allowing for who it has played.

    College schedules differ too much for plain point margins. The ratings are those that best explain every
    margin in `games`, pulled toward `before` (or zero) as if each team had also played `weight` games at that level.
    """
    ids = list(team_ids)
    place = {team_id: i for i, team_id in enumerate(ids)}
    games = games[games["home_id"].isin(place) & games["away_id"].isin(place)]
    home, away = (games[c].map(place).to_numpy(dtype=int) for c in ("home_id", "away_id"))
    margins = (games["home_score"].to_numpy(dtype=float) - games["away_score"].to_numpy(dtype=float)
               - home_advantage * ~games["neutral"].to_numpy(dtype=bool))
    matrix = np.eye(len(ids)) * weight
    totals = weight * np.array([(before or {}).get(team_id, 0.0) for team_id in ids])
    for a, b, sign in ((home, home, 1), (away, away, 1), (home, away, -1), (away, home, -1)):
        np.add.at(matrix, (a, b), sign)
    np.add.at(totals, home, margins)
    np.add.at(totals, away, -margins)
    return dict(zip(ids, np.linalg.solve(matrix, totals).tolist()))


def series_chance(high, low) -> float:
    """The chance that `high`, the team with home-court advantage, wins a best-of-seven."""
    at_home, on_road = game_chance(high, low), 1 - game_chance(low, high)
    scores, won = {(0, 0): 1.0}, 0.0  # each score still being played, and how likely it is
    for home in SERIES_HOME:
        p, following = at_home if home else on_road, defaultdict(float)
        for (a, b), chance in scores.items():
            if a == 3:
                won += chance * p
            else:
                following[a + 1, b] += chance * p
            if b < 3:
                following[a, b + 1] += chance * (1 - p)
        scores = following
    return won


def season_shots(shots: pd.DataFrame, games: pd.DataFrame, rules: Rules = NBA_RULES) -> pd.DataFrame:
    """Shots that count toward season averages, each labelled with its `zone`."""
    counted = games[games["season_type"].isin(rules.season_types) & (games["game_type"] != CUP_FINAL)]
    out = shots[shots["game_id"].isin(counted["game_id"])].copy()
    across, three = (out["x"] - HOOP_X).abs(), out["value"] == 3
    # Positions are rounded to the foot, so the shot's value decides 2 or 3, not its distance.
    out["zone"] = np.select(
        [three & (out["y"] <= rules.corner_depth) & (across >= 21), three, np.hypot(across, out["y"]) <= 4,
         (across <= 8) & (out["y"] <= 14)],
        ["Corner 3", "Above-the-break 3", "At the rim", "Paint"], default="Mid-range")
    return out


def zone_shooting(shots: pd.DataFrame) -> pd.DataFrame:
    """Makes, attempts, percentage and share of all shots for every zone (NaN with no attempts)."""
    out = shots.groupby("zone")["made"].agg(made="sum", attempts="size").reindex(SHOT_ZONES, fill_value=0)
    out["pct"] = 100 * out["made"] / out["attempts"].where(out["attempts"] > 0)
    out["share"] = 100 * out["attempts"] / max(1, out["attempts"].sum())
    return out


def box_score(player_games: pd.DataFrame, game_id: int) -> pd.DataFrame:
    """Every player listed for one game, most minutes first; those who sat out have no minutes."""
    lines = player_games[player_games["game_id"] == game_id]
    return lines.sort_values(["minutes", "points"], ascending=False, na_position="last")


def team_totals(lines: pd.DataFrame) -> pd.Series:
    """One team's box score added up, with shooting percentages (NaN with no attempts)."""
    totals = lines[[*PER_GAME.values(), *(c for pair in SHOOTING.values() for c in pair)]].sum()
    for label, (made, attempted) in SHOOTING.items():
        totals[label] = 100 * totals[made] / totals[attempted] if totals[attempted] else float("nan")
    return totals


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
            {"label": "For the 7 seed", "teams": [slot(7), slot(8)]},
            {"label": "Elimination game", "teams": [slot(9), slot(10)]},
            {"label": "For the 8 seed", "teams": ["Loser of 7 v 8", "Winner of 9 v 10"]},
        ],
        "first_round": [(slot(high), slot(low)) for high, low in FIRST_ROUND],
    }


ROUNDS = ["first_round", "semifinals", "conference_finals", "finals"]


def _conference_odds(seeds: dict) -> dict:
    """Each of seeds 1 to 10's chance of winning every step up to its conference title.

    Goes through every way the play-in can end, so the results are exact, not simulated.
    """
    odds = {seed: {"play_in": None, "eighth": 0.0} | dict.fromkeys(ROUNDS, 0.0) for seed in range(1, 11)}
    seventh, ninth = game_chance(seeds[7], seeds[8]), game_chance(seeds[9], seeds[10])
    odds[7]["play_in"], odds[8]["play_in"] = seventh, 1 - seventh
    odds[9]["play_in"], odds[10]["play_in"] = ninth, 1 - ninth

    @lru_cache(maxsize=None)
    def series(high, low):
        return series_chance(seeds[high], seeds[low])

    def play(left, right, name, scenario):
        """The chance of each team coming out of a series between two sets of possible teams."""
        out = defaultdict(float)
        for (a, p), (b, q) in product(left.items(), right.items()):
            high, low = sorted((a, b), key=lambda seed: place.get(seed, seed))
            wins = series(high, low)
            out[high] += p * q * wins
            out[low] += p * q * (1 - wins)
        for seed, chance in out.items():
            odds[seed][name] += scenario * chance
        return out

    for first, second in product((7, 8), (9, 10)):
        loser = 15 - first
        reached = odds[first]["play_in"] * odds[second]["play_in"]
        hosts = game_chance(seeds[loser], seeds[second])
        for last, chance in ((loser, hosts), (second, 1 - hosts)):
            scenario = reached * chance
            odds[last]["eighth"] += scenario
            place = {first: 7, last: 8}  # the seeds they take into the playoffs, which decide home court
            entrant = {7: first, 8: last}
            pods = [play({entrant.get(a, a): 1.0}, {entrant.get(b, b): 1.0}, ROUNDS[0], scenario) for a, b in FIRST_ROUND]
            halves = [play(pods[i], pods[i + 1], ROUNDS[1], scenario) for i in (0, 2)]
            play(*halves, ROUNDS[2], scenario)
    return odds


def playoff_odds(conferences: dict) -> dict:
    """For each conference, every play-in and playoff team's chance of winning each round.

    `conferences` maps two conferences to their {seed: team}. A chance includes getting that far, so
    `finals` is the chance of the title. Teams keep the strength they have shown so far this season.
    """
    odds = {name: _conference_odds(seeds) for name, seeds in conferences.items()}
    (one, two) = conferences
    for a, b in product(range(1, 11), repeat=2):
        first, second = conferences[one][a], conferences[two][b]
        meet = odds[one][a]["conference_finals"] * odds[two][b]["conference_finals"]
        # The better record has home court in the Finals.
        share = lambda team: team["wins"] / max(team["wins"] + team["losses"], 1)
        wins = series_chance(first, second) if share(first) >= share(second) else 1 - series_chance(second, first)
        odds[one][a]["finals"] += meet * wins
        odds[two][b]["finals"] += meet * (1 - wins)
    return odds


TOURNAMENT_ROUNDS = {"1st Round": 0, "2nd Round": 1, "Sweet 16": 2, "Elite 8": 3}
OPENING_ROUNDS = ("First Four", "Opening Round")  # it had four games until 2026 and has had twelve since
# Seeds that meet in the first round of a region, in bracket order. Neighbours meet in the next round.
REGION_PODS = [(1, 16), (8, 9), (5, 12), (4, 13), (6, 11), (3, 14), (7, 10), (2, 15)]
FIRST_ROUND_GAMES = 24  # fewer than this with a real team, of 32, means the field is not announced


def tournament_bracket(games: list[dict]) -> dict:
    """The NCAA tournament from its games, whose notes read "... - East Region - 1st Round".

    Places nobody has reached are None. A winner moves on as soon as its game ends, even if the next one is not listed yet.
    """
    def parts(game):
        *_, region, name = ["", *game["note"].split(" - ")]
        return (region.removesuffix(" Region") if region.endswith(" Region") else None), name

    def side(game, which):
        team_id, seed = game[f"{which}_id"], game[f"{which}_seed"]
        if team_id is None or seed is None:
            return None
        score, other = game[f"{which}_score"], game["away_score" if which == "home" else "home_score"]
        final = is_final(game)
        return {"team_id": team_id, "seed": int(seed), "score": None if game["state"] == "pre" else score,
                "won": bool(final and score > other)}

    def is_final(game):
        return game["state"] == "post" and str(game["detail"]).startswith("Final")

    def shown(game=None, teams=(None, None)):
        known = game is not None
        return {"game_id": game["game_id"] if known else None, "final": known and is_final(game),
                "live": known and game["state"] == "in", "detail": game["detail"] if known else None,
                "tipoff_et": game["tipoff_et"] if known else None, "teams": list(teams), "candidates": []}

    def pod(seed):
        return next(i for i, seeds in enumerate(REGION_PODS) if seed in seeds)

    def winner(game):
        return next(({**t, "score": None, "won": False} for t in game["teams"] if t and t["won"]), None)

    regions, last_two = {}, {"Final Four": [], "National Championship": []}
    for game in games:
        region, name = parts(game)
        teams = [t for t in (side(game, "away"), side(game, "home")) if t]
        if not teams:
            continue
        if name in last_two:
            last_two[name].append((game, teams))
        elif region:
            place = regions.setdefault(region, {"opening": [], "rounds": [[shown() for _ in range(8 >> r)] for r in range(4)]})
            if name in OPENING_ROUNDS:
                place["opening"].append(shown(game, sorted(teams, key=lambda t: t["team_id"]) + [None] * (2 - len(teams))))
            elif name in TOURNAMENT_ROUNDS:
                number = TOURNAMENT_ROUNDS[name]
                slots = [None, None]
                for team in teams:
                    at = pod(team["seed"])
                    slots[int(team["seed"] > 8) if number == 0 else at >> (number - 1) & 1] = team
                place["rounds"][number][pod(teams[0]["seed"]) >> number] = shown(game, slots)

    started = sum(game["game_id"] is not None for r in regions.values() for game in r["rounds"][0])
    if len(regions) != 4 or started < FIRST_ROUND_GAMES:
        return {"regions": [], "final_four": [], "final": None, "champion": None}

    for region in regions.values():
        for game in region["opening"]:
            seed = next(t["seed"] for t in game["teams"] if t)
            first = region["rounds"][0][pod(seed)]
            if first["teams"][int(seed > 8)] is None:
                first["teams"][int(seed > 8)] = winner(game)
                if not first["teams"][int(seed > 8)]:
                    first["candidates"] = [t["team_id"] for t in game["teams"] if t]
        for number in range(3):
            for i, game in enumerate(region["rounds"][number]):
                following = region["rounds"][number + 1][i // 2]["teams"]
                following[i % 2] = following[i % 2] or winner(game)

    champions = {name: winner(region["rounds"][3][0]) for name, region in regions.items()}
    home_region = {t["team_id"]: name for name, t in champions.items() if t}
    # Which regions meet is only known from the Final Four games themselves.
    semifinals, used = [], set()
    for game, teams in last_two["Final Four"]:
        semifinals.append(shown(game, teams + [None] * (2 - len(teams))))
        used |= {home_region.get(t["team_id"]) for t in teams}
    waiting = [t for name, t in champions.items() if t and name not in used]
    while len(semifinals) < 2:
        semifinals.append(shown())
    for game in semifinals:
        # Without its listing, a region's winner waits in the first open place only when its opponent cannot be mistaken.
        if game["teams"].count(None) == 1 and len(waiting) == 1 and len(used - {None}) == 3:
            game["teams"][game["teams"].index(None)] = waiting.pop()
    final = shown()
    if last_two["National Championship"]:
        game, teams = last_two["National Championship"][0]
        final = shown(game, teams + [None] * (2 - len(teams)))
    else:
        final["teams"] = [winner(game) for game in semifinals]
    champion = winner(final)
    # Regions that meet in the Final Four go next to each other.
    order = [home_region.get(t["team_id"]) for game in semifinals for t in game["teams"] if t]
    names = sorted(regions, key=lambda name: (order.index(name) if name in order else len(order), name))
    return {"regions": [{"name": name, **regions[name]} for name in names], "final_four": semifinals, "final": final,
            "champion": champion and champion["team_id"]}


def season_name(season: int) -> str:
    """2026 -> '2025-26'."""
    return f"{season - 1}-{season % 100:02d}"


def titles_by_franchise(finals: pd.DataFrame) -> pd.DataFrame:
    """Titles and Finals appearances per franchise, most titles first.

    Teams that moved or changed names count as one franchise (same id). Teams
    that folded have no id, so their name identifies them.
    """
    sides = []
    for side, won in (("champion", True), ("runner_up", False)):
        rows = finals[["season", side, f"{side}_id"]].copy()
        rows.columns = ["season", "name", "team_id"]
        rows["won"] = won
        sides.append(rows)
    rows = pd.concat(sides).sort_values("season")
    rows["franchise"] = rows["team_id"].astype("object").where(rows["team_id"].notna(), rows["name"])
    out = pd.DataFrame([
        {"team_id": group["team_id"].iloc[0], "name": group["name"].iloc[-1],
         "titles": int(group["won"].sum()), "appearances": len(group),
         "years_won": group.loc[group["won"], "season"].tolist()}
        for _, group in rows.groupby("franchise", sort=False)])
    return out.sort_values(["titles", "appearances", "name"], ascending=[False, False, True],
                           ignore_index=True)


def award_counts(awards: pd.DataFrame, award: str) -> pd.DataFrame:
    """Everyone who won `award` more than once, ranked by wins; equal counts share a rank."""
    rows = awards[awards["award"] == award].sort_values("season")
    return count_wins(rows["winner"].replace(RENAMED), rows["season"])


def count_wins(names: pd.Series, seasons: pd.Series) -> pd.DataFrame:
    """Repeat winners with their seasons, most wins first, then whoever got there first."""
    rows = pd.DataFrame({"name": names, "season": seasons})
    out = rows.groupby("name")["season"].agg(value="nunique", seasons=lambda s: sorted(set(s))).reset_index()
    out = out[out["value"] > 1].copy()
    out["last"] = out["seasons"].map(max)
    out["rank"] = out["value"].rank(method="min", ascending=False).astype(int)
    return out.sort_values(["rank", "last"], ignore_index=True)


def one_per_player(ranking: pd.DataFrame) -> pd.DataFrame:
    """Each player's best row, ranked again among those. `ranking` must be best first."""
    out = ranking.drop_duplicates("name").copy()
    out["rank"] = out["rank"].rank(method="min").astype(int)
    return out


def top_places(ranking: pd.DataFrame, size: int):
    """The first `size` rows, and how many more are tied with the last one shown."""
    shown = ranking.head(size)
    if shown.empty:
        return shown, 0
    return shown, int((ranking["rank"].iloc[size:] == shown["rank"].iloc[-1]).sum())


@lru_cache(maxsize=4096)
def _plain_name(name):
    letters = unicodedata.normalize("NFKD", name)
    return "".join(c for c in letters if c.isalnum()).lower()


def match_player(name: str, season: int, rosters: pd.DataFrame, current_season: int):
    """The player_id of a current player with this name, or None.

    Accents and punctuation are ignored. Players who were not yet in the league
    that season are skipped, so a namesake is not linked by mistake.
    """
    known = rosters[rosters["name"].map(_plain_name) == _plain_name(name)]
    known = known[current_season - known["experience"].fillna(0) <= season]
    return int(known["player_id"].iloc[0]) if len(known) == 1 else None
