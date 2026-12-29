"""Fetch NCAA Division I men's basketball data with sportsdataverse and store it in data/ncaa.db.

Usage:
    python pipeline/refresh_ncaa.py

Works like refresh_dashboard.py: every table is fetched, checked, then replaced in one
transaction, and a table that fails keeps the data from the last successful run.
"""

import json
import sqlite3
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from urllib.request import urlopen

# Also points Python at its CA certificates, so it comes before sportsdataverse.
from common import EASTERN, call, replace_table, require, shape_games, shape_player_games, shape_shots

import pandas as pd
import sportsdataverse.mbb as mbb

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT))

from backend.leagues import NCAA_RULES  # noqa: E402
from backend.logic import schedule_ratings, season_shots, zone_shooting  # noqa: E402

DB_PATH = ROOT / "data" / "ncaa.db"
CORE = "https://sports.core.api.espn.com/v2/sports/basketball/leagues/mens-college-basketball"
TEAMS = 350  # Division I has had more than this since 2018
WORKERS = 4
RECENT_DAYS = 4  # how long to keep asking for a box score that a finished game does not have
LAST_SEASON = 0.7  # how much of last season's rating a team starts with. Backtested on 2025-26 and 2026-27.
TOURNAMENT = "NCAA Men's Basketball Championship"

SCHEMA = {
    # Opponents from outside Division I are listed too, because their games count in a team's record.
    "teams": """team_id INTEGER PRIMARY KEY, abbreviation TEXT, name TEXT, full_name TEXT,
        location TEXT, color TEXT, alt_color TEXT, logo TEXT, division_one INTEGER""",
    "rosters": """team_id INTEGER, player_id INTEGER, name TEXT, jersey TEXT, position TEXT,
        age INTEGER, height TEXT, weight TEXT, experience INTEGER, headshot TEXT, class_year TEXT,
        PRIMARY KEY (team_id, player_id)""",
    "standings": """team_id INTEGER PRIMARY KEY, conference TEXT, conference_name TEXT, seed INTEGER, wins INTEGER,
        losses INTEGER, pct REAL, games_behind TEXT, home TEXT, road TEXT,
        conf_record TEXT, last_ten TEXT, streak TEXT, point_diff REAL, rating REAL""",
    "rankings": "team_id INTEGER PRIMARY KEY, rank INTEGER, week TEXT",
    "games": """game_id INTEGER PRIMARY KEY, game_date TEXT, tipoff_et TEXT, home_id INTEGER,
        away_id INTEGER, home_score INTEGER, away_score INTEGER, state TEXT, detail TEXT,
        tv TEXT, venue TEXT, city TEXT, note TEXT, season_type INTEGER, game_type TEXT,
        neutral INTEGER, time_tbd INTEGER""",
    # The NCAA tournament's games, including those with a place still to be decided, which `games` leaves out.
    "tournament": """game_id INTEGER PRIMARY KEY, tipoff_et TEXT, home_id INTEGER, away_id INTEGER, home_seed INTEGER,
        away_seed INTEGER, home_score INTEGER, away_score INTEGER, state TEXT, detail TEXT, note TEXT""",
    "player_games": """game_id INTEGER, player_id INTEGER, player_name TEXT, team_id INTEGER,
        game_date TEXT, season_type INTEGER, minutes REAL, points REAL, rebounds REAL,
        assists REAL, steals REAL, blocks REAL, turnovers REAL, fgm REAL, fga REAL,
        fg3m REAL, fg3a REAL, ftm REAL, fta REAL, PRIMARY KEY (game_id, player_id)""",
    # Sorted by player, so the API can read one player's shots without loading everyone's.
    "shots": """player_id INTEGER, game_id INTEGER, number INTEGER, x REAL, y REAL, value INTEGER, made INTEGER,
        PRIMARY KEY (player_id, game_id, number)) WITHOUT ROWID --""",
    "zones": "zone TEXT PRIMARY KEY, made INTEGER, attempts INTEGER",
}


def fetch_teams(schedule):
    df = call(mbb.espn_mbb_teams, return_as_pandas=True)
    logos = [next((x["href"] for x in items if "dark" in list(x["rel"])), items[0]["href"]) if len(items) else ""
             for items in df["team_logos"]]
    # The school's name is what everyone uses, so it stands where the NBA has "Lakers".
    members = pd.DataFrame({
        "team_id": df["team_id"].astype(int), "abbreviation": df["team_abbreviation"], "name": df["team_location"],
        "full_name": df["team_display_name"], "location": df["team_location"], "color": df["team_color"],
        "alt_color": df["team_alternate_color"], "logo": logos, "division_one": 1})
    require(len(members) >= TEAMS, f"expected at least {TEAMS} teams, got {len(members)}")
    sides = pd.concat([pd.DataFrame({
        "team_id": schedule[f"{side}_id"].astype(int), "abbreviation": schedule[f"{side}_abbreviation"],
        "name": schedule[f"{side}_location"], "full_name": schedule[f"{side}_display_name"],
        "location": schedule[f"{side}_location"], "color": schedule[f"{side}_color"],
        "alt_color": schedule[f"{side}_alternate_color"], "logo": schedule[f"{side}_logo"], "division_one": 0,
    }) for side in ("home", "away")])
    sides["logo"] = sides["logo"].fillna("")
    sides["abbreviation"] = sides["abbreviation"].fillna(sides["location"].str[:4].str.upper())
    others = sides[(sides["team_id"] > 0) & ~sides["team_id"].isin(members["team_id"])].drop_duplicates("team_id")
    return pd.concat([members, others], ignore_index=True)


def fetch_rosters(season, members):
    df = call(mbb.load_mbb_rosters, [season], return_as_pandas=True)
    df = df[df["team_id"].astype(int).isin(members)]
    out = pd.DataFrame({
        "team_id": df["team_id"].astype(int), "player_id": df["athlete_id"].astype(int), "name": df["display_name"],
        "jersey": df["jersey"], "position": df["position_abbreviation"], "age": df["age"],
        "height": [None if pd.isna(h) else f"{int(h) // 12}' {int(h) % 12}\"" for h in pd.to_numeric(df["height"], errors="coerce")],
        "weight": [None if pd.isna(w) else f"{int(w)} lbs" for w in pd.to_numeric(df["weight"], errors="coerce")],
        "experience": pd.to_numeric(df["experience_years"], errors="coerce") - 1,  # ESPN counts a freshman's first season as one
        "headshot": df["headshot_href"], "class_year": df["experience_display_value"],
    }).drop_duplicates(["team_id", "player_id"])
    require(out["team_id"].nunique() >= TEAMS, f"rosters for only {out['team_id'].nunique()} teams")
    return out


def finished(games):
    return games[(games["state"] == "post") & games["detail"].astype(str).str.startswith("Final")].sort_values("tipoff_et")


def last_ten(games, team_id):
    """Wins and losses in a team's latest ten games, as "7-3". `games` are finished and in order."""
    mine = games[(games["home_id"] == team_id) | (games["away_id"] == team_id)].tail(10)
    won = int(((mine["home_score"] > mine["away_score"]) == (mine["home_id"] == team_id)).sum())
    return f"{won}-{len(mine) - won}"


def fetch_ratings(season, games, members):
    """Every team's schedule-adjusted margin, starting from where it finished last season."""
    try:
        raw = call(mbb.load_mbb_schedule, [season - 1], return_as_pandas=True)
        before = schedule_ratings(finished(shape(raw)), members, NCAA_RULES.home_advantage, weight=1)
    except Exception as exc:  # the ratings still work without it, only less well in November
        print(f"  no ratings from last season ({type(exc).__name__}: {exc})")
        before = {}
    return schedule_ratings(finished(games), members, NCAA_RULES.home_advantage,
                            {team_id: LAST_SEASON * rating for team_id, rating in before.items()})


def fetch_standings(season, games, members):
    raw = call(mbb.espn_mbb_standings, season=season, return_parsed=False)
    ratings = fetch_ratings(season, games, members)
    played = finished(games)
    rows = []
    for conference in raw["children"]:
        for entry in conference["standings"]["entries"]:
            # Names such as "wins" repeat for every split. The types do not.
            stats = {s["type"]: s for s in entry["stats"]}
            team_id = int(entry["team"]["id"])
            wins, losses = (int(stats[key]["value"]) for key in ("wins", "losses"))
            total = wins + losses
            rows.append({
                "team_id": team_id, "conference": conference.get("shortName") or conference["name"],
                "conference_name": conference["name"], "seed": int(stats["playoffseed"]["value"]),
                "wins": wins, "losses": losses, "pct": wins / total if total else 0.0,
                "games_behind": stats["gamesbehind"]["displayValue"],
                "home": stats["home"]["displayValue"], "road": stats["road"]["displayValue"],
                "conf_record": next(s["displayValue"] for key, s in stats.items() if key.startswith("vsconf") and "_" not in key),
                "last_ten": last_ten(played, team_id),
                "streak": None if stats["streak"]["displayValue"] == "-" else stats["streak"]["displayValue"],
                "point_diff": stats["pointdifferential"]["value"] / total if total else 0.0,
                "rating": ratings.get(team_id, 0.0),
            })
    out = pd.DataFrame(rows).drop_duplicates("team_id")
    require(set(out["team_id"]) == set(members), f"standings and teams differ: {set(out['team_id']) ^ set(members)}")
    # ESPN gives every team in a conference the same place until conference games begin.
    share = out["conf_record"].map(lambda r: (lambda w, l: w / (w + l) if w + l else 0.5)(*map(int, r.split("-"))))
    order = out.assign(share=share).sort_values(["conference", "share", "seed", "pct", "rating"],
                                               ascending=[True, False, True, False, False])
    out["seed"] = order.groupby("conference").cumcount() + 1
    return out


def fetch_rankings(season, members):
    """The latest AP Top 25. A new week's coaches poll can come out first, so this may be last week's."""
    raw = call(mbb.espn_mbb_rankings, return_parsed=False)
    for poll in raw["rankings"]:
        if poll.get("type") == "ap":
            week = poll["occurrence"]["displayValue"]
            ranks = {int(r["team"]["id"]): r["current"] for r in poll["ranks"]}
            break
    else:
        for number in range(raw["rankings"][0]["occurrence"]["number"], 0, -1):
            try:
                poll = json.load(urlopen(f"{CORE}/seasons/{season}/types/2/weeks/{number}/rankings/1", timeout=30))
            except OSError:
                continue
            week = f"Week {number}"
            ranks = {int(r["team"]["$ref"].split("/teams/")[1].split("?")[0]): r["current"] for r in poll["ranks"]}
            break
        else:
            raise ValueError("no AP poll found")
    ranks = {team_id: rank for team_id, rank in ranks.items() if rank and team_id in members}
    require(len(ranks) >= 25, f"the AP poll has {len(ranks)} teams")
    return pd.DataFrame([{"team_id": t, "rank": r, "week": week} for t, r in ranks.items()])


def shape(df):
    """The shared game columns, with those only college games need."""
    out = shape_games(df)
    out["note"] = out["note"].astype("object").where(out["note"].fillna("") != "", None)
    out["neutral"] = df["neutral_site"].fillna(False).astype(bool).astype(int)
    out["time_tbd"] = (~df["time_valid"].fillna(True).astype(bool)).astype(int)
    # In NCAA tournament games ESPN puts the seed where the poll ranking usually is.
    in_tournament = out["note"].fillna("").str.startswith(TOURNAMENT)
    for side in ("home", "away"):
        seed = pd.to_numeric(df[f"{side}_current_rank"], errors="coerce")
        out[f"{side}_seed"] = seed.where(in_tournament & seed.between(1, 16))
    return out


def fetch_games(schedule):
    """Full-season schedule, with the days around today overlaid from the live scoreboard."""
    frames = [shape(schedule)]
    today = datetime.now(EASTERN).date()
    for offset in range(-2, 3):
        df = call(mbb.espn_mbb_schedule, dates=int(f"{today + timedelta(days=offset):%Y%m%d}"), return_as_pandas=True)
        if df is not None and len(df):
            frames.append(shape(df))
    out = pd.concat([f.astype(object) for f in frames], ignore_index=True).drop_duplicates("game_id", keep="last")
    require(len(out) >= 4000, f"expected a full schedule, got {len(out)} games")
    final = finished(out)
    bad = final["home_score"].isna() | final["away_score"].isna()
    require(not bad.any(), f"{int(bad.sum())} final games have no score")
    return out


SEEDS = ["home_seed", "away_seed"]


def known_games(every):
    """Without the tournament games that still have a place nobody has reached."""
    return every[(every["home_id"] > 0) & (every["away_id"] > 0)].drop(columns=SEEDS)


def tournament_games(every):
    out = every[every["note"].fillna("").str.startswith(TOURNAMENT)].copy()
    for side in ("home", "away"):
        out[f"{side}_id"] = out[f"{side}_id"].where(out[f"{side}_id"] > 0, None)
    return out[["game_id", "tipoff_et", "home_id", "away_id", *SEEDS, "home_score", "away_score", "state", "detail", "note"]]


def stored(conn, table):
    return pd.read_sql_query(f"SELECT * FROM {table}", conn)


def with_missing(conn, table, season_file, games, fetch):
    """The season file, which runs about a day behind, with finished games it does not have yet.

    Those stored by an earlier run are kept. The rest are fetched, a few at a time, because a Saturday has over 150.
    """
    final = finished(games)
    have = set(season_file["game_id"].astype(int))
    kept = stored(conn, table)
    kept = kept[kept["game_id"].isin(set(final["game_id"]) - have)]
    since = f"{datetime.now(EASTERN).date() - timedelta(days=RECENT_DAYS):%Y-%m-%d}"
    needed = set(final.loc[final["game_date"] >= since, "game_id"]) - have - set(kept["game_id"])

    def one(game_id):
        try:
            return fetch(int(game_id))
        except Exception as exc:  # one missing game should not hold back the rest
            print(f"  nothing in {table} for game {game_id} ({type(exc).__name__}: {exc})")

    with ThreadPoolExecutor(WORKERS) as pool:
        fetched = [df for df in pool.map(one, sorted(needed)) if df is not None and len(df)]
    return pd.concat([df for df in (season_file, kept, *fetched) if len(df)], ignore_index=True)


def fetch_player_games(conn, season, games):
    out = shape_player_games(call(mbb.load_mbb_player_boxscore, [season], return_as_pandas=True))
    require(len(out) > 0, "no player box scores returned")
    out = with_missing(conn, "player_games", out, games, lambda game_id: shape_player_games(
        call(mbb.espn_mbb_player_box, game_id=game_id, return_as_pandas=True)))
    return out[out["player_id"].notna()].drop_duplicates(["game_id", "player_id"])


def fetch_shots(conn, season, games):
    plays = call(mbb.load_mbb_pbp, [season], return_as_pandas=True)
    require(len(plays) > 0, "no play-by-play returned")
    out = with_missing(conn, "shots", shape_shots(plays), games, lambda game_id: shape_shots(
        call(mbb.espn_mbb_pbp, game_id=game_id, return_as_pandas=True)))
    require(len(out) > 0, "no shots found in the play-by-play")
    out["number"] = out.groupby(["player_id", "game_id"]).cumcount()
    return out.sort_values(["player_id", "game_id", "number"])


def main():
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)")
    for table, columns in SCHEMA.items():
        conn.execute(f"CREATE TABLE IF NOT EXISTS {table} ({columns}\n)" if not columns.endswith("--")
                     else f"CREATE TABLE IF NOT EXISTS {table} ({columns[:-2]}")

    season = mbb.most_recent_mbb_season()
    print(f"Season {season - 1}-{season % 100:02d}")
    schedule = call(mbb.load_mbb_schedule, [season], return_as_pandas=True)
    rounds = schedule[schedule["notes_headline"].fillna("").str.startswith(TOURNAMENT)]
    with conn:
        conn.execute("INSERT OR REPLACE INTO meta VALUES ('season', ?)", (str(season),))
        if len(rounds):
            start = pd.to_datetime(rounds["date"].astype(str), utc=True).min().tz_convert(EASTERN)
            conn.execute("INSERT OR REPLACE INTO meta VALUES ('tournament_start', ?)", (f"{start:%Y-%m-%d}",))

    def members():
        ids = [row[0] for row in conn.execute("SELECT team_id FROM teams WHERE division_one ORDER BY team_id")]
        require(ids, "no teams stored yet")
        return ids

    def fetch_zones():
        counted = season_shots(stored(conn, "shots"), stored(conn, "games"), NCAA_RULES)
        return zone_shooting(counted).reset_index()[["zone", "made", "attempts"]]

    every = []

    def fetch_known():
        every.append(fetch_games(schedule))
        return known_games(every[0])

    jobs = {
        "teams": lambda: fetch_teams(schedule),
        "games": fetch_known,
        "tournament": lambda: tournament_games(every[0]),
        "standings": lambda: fetch_standings(season, stored(conn, "games"), members()),
        "rankings": lambda: fetch_rankings(season, set(members())),
        "player_games": lambda: fetch_player_games(conn, season, stored(conn, "games")),
        "shots": lambda: fetch_shots(conn, season, stored(conn, "games")),
        "zones": fetch_zones,
        "rosters": lambda: fetch_rosters(season, members()),
    }
    failed = []
    for table, job in jobs.items():
        try:
            replace_table(conn, table, job())
        except Exception as exc:
            failed.append(table)
            print(f"{table}: FAILED, keeping previous data ({type(exc).__name__}: {exc})")
    conn.execute("VACUUM")
    conn.close()
    if failed:
        sys.exit(f"Finished with failures: {', '.join(failed)}")
    print("Refresh complete.")


if __name__ == "__main__":
    main()
