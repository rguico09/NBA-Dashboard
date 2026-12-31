"""What the refresh scripts for both leagues share: fetching with retries, shaping ESPN's tables and storing them."""

import os
import sqlite3
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import certifi

# python.org builds of Python on macOS ship without CA certificates, which
# breaks sportsdataverse's load_* functions. Must be set before that is imported.
os.environ.setdefault("SSL_CERT_FILE", certifi.where())

import pandas as pd  # noqa: E402

DATA = Path(__file__).resolve().parent.parent / "data"
EASTERN = ZoneInfo("America/New_York")
PAUSE_SECONDS = 0.5
MAX_ATTEMPTS = 3

# The columns both leagues' tables have.
TEAMS = """team_id INTEGER PRIMARY KEY, abbreviation TEXT, name TEXT, full_name TEXT,
    color TEXT, alt_color TEXT, logo TEXT"""
ROSTERS = """team_id INTEGER, player_id INTEGER, name TEXT, jersey TEXT, position TEXT,
    age INTEGER, height TEXT, weight TEXT, experience INTEGER, headshot TEXT"""
GAMES = """game_id INTEGER PRIMARY KEY, game_date TEXT, tipoff_et TEXT, home_id INTEGER,
    away_id INTEGER, home_score INTEGER, away_score INTEGER, state TEXT, detail TEXT,
    tv TEXT, venue TEXT, city TEXT, note TEXT, season_type INTEGER, game_type TEXT"""
PLAYER_GAMES = """game_id INTEGER, player_id INTEGER, player_name TEXT, team_id INTEGER,
    game_date TEXT, season_type INTEGER, minutes REAL, points REAL, rebounds REAL,
    assists REAL, steals REAL, blocks REAL, turnovers REAL, fgm REAL, fga REAL,
    fg3m REAL, fg3a REAL, ftm REAL, fta REAL, PRIMARY KEY (game_id, player_id)"""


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


def shape_games(df):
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


def finished(games):
    """The games with a result, in order. One that was postponed or called off is over too, but has none."""
    return games[(games["state"] == "post") & games["detail"].astype(str).str.startswith("Final")].sort_values("tipoff_et")


def fetch_games(season_file, scoreboard, expected, shape=shape_games):
    """Full-season schedule, with the days around today overlaid from the live scoreboard."""
    frames = [shape(season_file)]
    today = datetime.now(EASTERN).date()
    for offset in range(-2, 3):
        df = call(scoreboard, dates=int(f"{today + timedelta(days=offset):%Y%m%d}"), return_as_pandas=True)
        if df is not None and len(df):
            frames.append(shape(df))
    out = pd.concat([f.astype(object) for f in frames], ignore_index=True).drop_duplicates("game_id", keep="last")
    require(len(out) >= expected, f"expected a full schedule, got {len(out)} games")
    final = finished(out)
    bad = final["home_score"].isna() | final["away_score"].isna()
    require(not bad.any(), f"{int(bad.sum())} final games have no score")
    return out


def shape_player_games(df):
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


def shape_shots(df):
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


def stored(conn, table):
    return pd.read_sql_query(f"SELECT * FROM {table}", conn)


def open_database(path, schema, season, without_rowid=()):
    """The league's database, with any missing tables added and its season set."""
    path.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)")
    for table, columns in schema.items():
        conn.execute(f"CREATE TABLE IF NOT EXISTS {table} ({columns}){' WITHOUT ROWID' if table in without_rowid else ''}")
    print(f"Season {season - 1}-{season % 100:02d}")
    with conn:
        conn.execute("INSERT OR REPLACE INTO meta VALUES ('season', ?)", (str(season),))
    return conn


def refresh(conn, jobs, compact=False):
    """Replace every table with what its job returns. One that fails keeps its data, and the script then exits with an error."""
    failed = []
    for table, job in jobs.items():
        try:
            replace_table(conn, table, job())
        except Exception as exc:
            failed.append(table)
            print(f"{table}: FAILED, keeping previous data ({type(exc).__name__}: {exc})")
    if compact:
        conn.execute("VACUUM")
    conn.close()
    if failed:
        sys.exit(f"Finished with failures: {', '.join(failed)}")
    print("Refresh complete.")
