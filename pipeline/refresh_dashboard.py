"""Fetch NBA data with sportsdataverse and store it in data/dashboard.db.

The Streamlit app only reads that database; this script is the only place that
touches the network.

Usage:
    python pipeline/refresh_dashboard.py

Every table is fetched, checked, then replaced in one transaction. If a fetch
fails, the table keeps the data from the last successful run and the script
exits with status 1.
"""

import os
import sqlite3
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import certifi

# python.org builds of Python on macOS ship without CA certificates, which
# breaks sportsdataverse's load_* functions. Must be set before the import.
os.environ.setdefault("SSL_CERT_FILE", certifi.where())

import pandas as pd  # noqa: E402
import sportsdataverse.nba as nba  # noqa: E402

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "dashboard.db"
EASTERN = ZoneInfo("America/New_York")
PAUSE_SECONDS = 0.5
MAX_ATTEMPTS = 3

SCHEMA = {
    "teams": """team_id INTEGER PRIMARY KEY, abbreviation TEXT, name TEXT, full_name TEXT,
        location TEXT, color TEXT, alt_color TEXT, logo TEXT""",
    "rosters": """team_id INTEGER, player_id INTEGER, name TEXT, jersey TEXT, position TEXT,
        age INTEGER, height TEXT, weight TEXT, experience INTEGER, headshot TEXT,
        PRIMARY KEY (team_id, player_id)""",
    "standings": """team_id INTEGER PRIMARY KEY, conference TEXT, seed INTEGER, wins INTEGER,
        losses INTEGER, pct REAL, games_behind TEXT, home TEXT, road TEXT, division TEXT,
        conf_record TEXT, last_ten TEXT, streak TEXT, point_diff REAL""",
    "games": """game_id INTEGER PRIMARY KEY, game_date TEXT, tipoff_et TEXT, home_id INTEGER,
        away_id INTEGER, home_score INTEGER, away_score INTEGER, state TEXT, detail TEXT,
        tv TEXT, venue TEXT, city TEXT, note TEXT, season_type INTEGER, game_type TEXT""",
    "player_games": """game_id INTEGER, player_id INTEGER, player_name TEXT, team_id INTEGER,
        game_date TEXT, season_type INTEGER, minutes REAL, points REAL, rebounds REAL,
        assists REAL, steals REAL, blocks REAL, turnovers REAL, fgm REAL, fga REAL,
        fg3m REAL, fg3a REAL, ftm REAL, fta REAL, PRIMARY KEY (game_id, player_id)""",
    "injuries": """team_id INTEGER, player_name TEXT, position TEXT, status TEXT, injury TEXT,
        return_date TEXT, updated TEXT""",
    # x runs 0-50 across the court and y is the distance out from the hoop, both in feet.
    "shots": """game_id INTEGER, player_id INTEGER, x REAL, y REAL, value INTEGER, made INTEGER""",
}


def call(func, *args, **kwargs):
    """Call an API function with a pause, retrying up to MAX_ATTEMPTS times."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        time.sleep(PAUSE_SECONDS * attempt)
        try:
            return func(*args, **kwargs)
        except Exception as exc:
            if attempt == MAX_ATTEMPTS:
                raise
            print(f"  {func.__name__} attempt {attempt} failed ({exc}); retrying")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fetch_teams():
    df = call(nba.espn_nba_teams, return_as_pandas=True)
    logos = [
        next((x["href"] for x in items if "dark" in list(x["rel"])), items[0]["href"])
        for items in df["team_logos"]
    ]
    out = pd.DataFrame({
        "team_id": df["team_id"].astype(int),
        "abbreviation": df["team_abbreviation"],
        "name": df["team_name"],
        "full_name": df["team_display_name"],
        "location": df["team_location"],
        "color": df["team_color"],
        "alt_color": df["team_alternate_color"],
        "logo": logos,
    })
    require(len(out) == 30, f"expected 30 teams, got {len(out)}")
    return out


def fetch_rosters(team_ids):
    frames = []
    for team_id in team_ids:
        df = call(nba.espn_nba_team_roster, team_id=team_id, return_as_pandas=True)
        require(len(df) > 0, f"empty roster for team {team_id}")
        df = df.reindex(columns=[
            "id", "display_name", "jersey", "position_abbreviation", "age",
            "display_height", "display_weight", "experience_years", "headshot_href",
        ])
        df.columns = ["player_id", "name", "jersey", "position", "age", "height",
                      "weight", "experience", "headshot"]
        df.insert(0, "team_id", team_id)
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def fetch_standings(season):
    # The parsed frame drops home/road/conference/last-10 records, so read the raw JSON.
    raw = call(nba.espn_nba_standings, season=season, return_parsed=False)
    rows = []
    for conference in raw["children"]:
        for entry in conference["standings"]["entries"]:
            stats = {s["name"].lower(): s for s in entry["stats"]}

            def text(key):
                return stats[key]["displayValue"]

            rows.append({
                "team_id": int(entry["team"]["id"]),
                "conference": conference["abbreviation"],
                "seed": int(stats["playoffseed"]["value"]),
                "wins": int(stats["wins"]["value"]),
                "losses": int(stats["losses"]["value"]),
                "pct": float(stats["winpercent"]["value"]),
                "games_behind": text("gamesbehind"),
                "home": text("home"),
                "road": text("road"),
                "division": text("vs. div."),
                "conf_record": text("vs. conf."),
                "last_ten": text("last ten games"),
                "streak": text("streak"),
                "point_diff": float(stats["differential"]["value"]),
            })
    out = pd.DataFrame(rows)
    require(len(out) == 30, f"expected 30 standings rows, got {len(out)}")
    return out


def _shape_games(df):
    tipoff = pd.to_datetime(df["date"].astype(str), utc=True).dt.tz_convert(EASTERN)
    tv = df["broadcast"].astype("object").where(df["broadcast"].fillna("") != "",
                                                 df["broadcast_name"])
    return pd.DataFrame({
        "game_id": df["game_id"].astype(int),
        "game_date": tipoff.dt.strftime("%Y-%m-%d"),
        "tipoff_et": tipoff.dt.strftime("%Y-%m-%dT%H:%M"),
        "home_id": df["home_id"].astype(int),
        "away_id": df["away_id"].astype(int),
        "home_score": pd.to_numeric(df["home_score"], errors="coerce"),
        "away_score": pd.to_numeric(df["away_score"], errors="coerce"),
        "state": df["status_type_state"],
        "detail": df["status_type_detail"],
        "tv": tv,
        "venue": df["venue_full_name"],
        "city": df["venue_address_city"],
        "note": df["notes_headline"],
        "season_type": df["season_type"].astype(int),
        "game_type": df["type_abbreviation"],
    })


def fetch_games(season):
    """Full-season schedule, with the days around today overlaid from the live scoreboard."""
    frames = [_shape_games(call(nba.load_nba_schedule, [season], return_as_pandas=True))]
    today = datetime.now(EASTERN).date()
    for offset in range(-2, 3):
        day = (today + timedelta(days=offset)).strftime("%Y%m%d")
        df = call(nba.espn_nba_schedule, dates=int(day), return_as_pandas=True)
        if df is not None and len(df):
            frames.append(_shape_games(df))
    out = pd.concat(frames, ignore_index=True).drop_duplicates("game_id", keep="last")
    require(len(out) >= 1200, f"expected a full schedule, got {len(out)} games")
    played = out["state"] == "post"
    final = played & out["detail"].astype(str).str.startswith("Final")
    bad = final & (out["home_score"].isna() | out["away_score"].isna())
    require(not bad.any(), f"{int(bad.sum())} final games have no score")
    return out


def fetch_player_games(season, final_ids):
    """Every box score this season. The season file runs about a day behind, so finished
    games it does not have yet are fetched one at a time."""
    out = _shape_player_games(call(nba.load_nba_player_boxscore, [season], return_as_pandas=True))
    require(len(out) > 0, "no player box scores returned")
    frames = [out]
    for game_id in sorted(set(final_ids) - set(out["game_id"])):
        try:
            frames.append(_shape_player_games(
                call(nba.espn_nba_player_box, game_id=game_id, return_as_pandas=True)))
        except Exception as exc:  # one missing game should not hold back the rest
            print(f"  no box score for game {game_id} ({type(exc).__name__}: {exc})")
    return pd.concat(frames, ignore_index=True).drop_duplicates(["game_id", "player_id"])


def _shape_player_games(df):
    columns = {
        "game_id": "game_id", "athlete_id": "player_id", "athlete_display_name": "player_name",
        "team_id": "team_id", "game_date": "game_date", "season_type": "season_type",
        "minutes": "minutes", "points": "points", "rebounds": "rebounds", "assists": "assists",
        "steals": "steals", "blocks": "blocks", "turnovers": "turnovers",
        "field_goals_made": "fgm", "field_goals_attempted": "fga",
        "three_point_field_goals_made": "fg3m", "three_point_field_goals_attempted": "fg3a",
        "free_throws_made": "ftm", "free_throws_attempted": "fta",
    }
    out = df[list(columns)].rename(columns=columns)
    out["game_date"] = out["game_date"].astype(str).str[:10]
    return out


def fetch_shots(season, final_ids):
    """Every field goal attempt this season. As with box scores, finished games the season
    file does not have yet are fetched one at a time."""
    plays = call(nba.load_nba_pbp, [season], return_as_pandas=True)
    require(len(plays) > 0, "no play-by-play returned")
    frames = [_shape_shots(plays)]
    for game_id in sorted(set(final_ids) - set(plays["game_id"])):
        try:
            frames.append(_shape_shots(call(nba.espn_nba_pbp, game_id=game_id, return_as_pandas=True)))
        except Exception as exc:  # one missing game should not hold back the rest
            print(f"  no shots for game {game_id} ({type(exc).__name__}: {exc})")
    out = pd.concat(frames, ignore_index=True)
    require(len(out) > 0, "no shots found in the play-by-play")
    return out


def _shape_shots(df):
    x, y = (pd.to_numeric(df[c], errors="coerce") for c in ("coordinate_x_raw", "coordinate_y_raw"))
    # End-of-quarter heaves count as team attempts, not the player's. Plays with no location
    # have huge negative coordinates.
    keep = (
        df["is_field_goal"].fillna(False).astype(bool)
        & ~df["type_text"].fillna("").str.contains("Heave")
        & df["athlete_id_1"].notna()
        & x.between(0, 50) & y.between(-6, 90)
    )
    shots = df[keep].drop_duplicates(["game_id", "id"])
    return pd.DataFrame({
        "game_id": shots["game_id"].astype(int),
        "player_id": shots["athlete_id_1"].astype(int),
        "x": x[shots.index].astype(float),
        "y": y[shots.index].astype(float),
        "value": shots["points_attempted"].astype(int),
        "made": shots["is_made_shot"].astype(int),
    })


def fetch_injuries():
    # The parsed frame stringifies the nested list, so read the raw JSON.
    raw = call(nba.espn_nba_injuries, return_parsed=False)
    rows = []
    for team in raw["injuries"]:
        for item in team["injuries"]:
            athlete = item.get("athlete") or {}
            details = item.get("details") or {}
            injury = " ".join(
                part for part in (details.get("side"), details.get("type"), details.get("detail"))
                if part and part != "Not Specified"
            )
            rows.append({
                "team_id": int(team["id"]),
                "player_name": athlete.get("displayName"),
                "position": (athlete.get("position") or {}).get("abbreviation"),
                "status": item.get("status"),
                "injury": injury,
                "return_date": details.get("returnDate"),
                "updated": (item.get("date") or "")[:10],
            })
    return pd.DataFrame(rows, columns=[
        "team_id", "player_name", "position", "status", "injury", "return_date",
        "updated",
    ])


def _plain(value):
    """Convert pandas/numpy/pyarrow scalars to types sqlite3 accepts."""
    if value is None or pd.isna(value):
        return None
    return value.item() if hasattr(value, "item") else value


def replace_table(conn, table, df):
    """Swap a table's contents atomically and stamp when it was refreshed."""
    columns = list(df.columns)
    rows = [tuple(_plain(v) for v in row) for row in df.itertuples(index=False, name=None)]
    marks = ", ".join("?" for _ in columns)
    with conn:
        conn.execute(f"DELETE FROM {table}")
        conn.executemany(f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({marks})", rows)
        conn.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)",
                     (table, datetime.now(timezone.utc).isoformat(timespec="seconds")))
    print(f"{table}: {len(rows)} rows")


def main():
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)")
    for table, columns in SCHEMA.items():
        conn.execute(f"CREATE TABLE IF NOT EXISTS {table} ({columns})")

    season = nba.most_recent_nba_season()
    print(f"Season {season - 1}-{season % 100:02d}")
    with conn:
        conn.execute("INSERT OR REPLACE INTO meta VALUES ('season', ?)", (str(season),))

    def team_ids():
        ids = [row[0] for row in conn.execute("SELECT team_id FROM teams ORDER BY team_id")]
        require(ids, "no teams stored yet")
        return ids

    def final_ids():
        return [row[0] for row in conn.execute(
            "SELECT game_id FROM games WHERE state = 'post' AND detail LIKE 'Final%'")]

    jobs = {
        "teams": fetch_teams,
        "standings": lambda: fetch_standings(season),
        "games": lambda: fetch_games(season),
        "player_games": lambda: fetch_player_games(season, final_ids()),
        "shots": lambda: fetch_shots(season, final_ids()),
        "injuries": fetch_injuries,
        "rosters": lambda: fetch_rosters(team_ids()),
    }
    failed = []
    for table, job in jobs.items():
        try:
            replace_table(conn, table, job())
        except Exception as exc:
            failed.append(table)
            print(f"{table}: FAILED, keeping previous data ({type(exc).__name__}: {exc})")
    conn.close()
    if failed:
        sys.exit(f"Finished with failures: {', '.join(failed)}")
    print("Refresh complete.")


if __name__ == "__main__":
    main()
