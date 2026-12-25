"""Read-only access to data/dashboard.db and the history CSVs. Only the refresh script calls an API."""

import sqlite3
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

from logic import player_averages, season_name, season_shots, zone_shooting

DATA = Path(__file__).resolve().parent.parent / "data"
DB_PATH = DATA / "dashboard.db"
EASTERN = ZoneInfo("America/New_York")


def _version():
    """Changes whenever the refresh script writes, so cached reads are dropped."""
    return DB_PATH.stat().st_mtime


@st.cache_data(show_spinner=False, max_entries=20)
def _table(name, version):
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    try:
        return pd.read_sql_query(f"SELECT * FROM {name}", conn)
    finally:
        conn.close()


def table(name):
    return _table(name, _version())


@st.cache_data(show_spinner=False, max_entries=2)
def _averages(version):
    return player_averages(_table("player_games", version), _table("games", version))


def averages():
    return _averages(_version())


@st.cache_data(show_spinner=False, max_entries=2)
def _shots(version):
    return season_shots(_table("shots", version), _table("games", version))


def shots():
    """Every shot that counts toward season averages, with its zone."""
    return _shots(_version())


@st.cache_data(show_spinner=False, max_entries=2)
def _league_zones(version):
    return zone_shooting(_shots(version))


def league_zones():
    return _league_zones(_version())


def teams():
    """Team info keyed by team_id, including the current standings columns."""
    return table("teams").merge(table("standings"), on="team_id").set_index("team_id", drop=False)


def games():
    df = table("games").sort_values(["tipoff_et", "game_id"]).copy()
    df["final"] = (df["state"] == "post") & df["detail"].fillna("").str.startswith("Final")
    return df


@st.cache_data(show_spinner=False, max_entries=4)
def _csv(name, version):
    return pd.read_csv(DATA / name, dtype={"team_id": "Int64", "champion_id": "Int64", "runner_up_id": "Int64"},
                       keep_default_na=False, na_values={c: [""] for c in ("team_id", "champion_id", "runner_up_id")})


def history(name):
    """Past seasons: "finals" (one row each) or "awards" (one row per winner)."""
    path = DATA / f"history_{name}.csv"
    return _csv(path.name, path.stat().st_mtime)


def records():
    """All-time records: single-game, career and team, one row per place in each ranking."""
    path = DATA / "records.csv"
    return _csv(path.name, path.stat().st_mtime)


def current_season():
    """The year the season in the database ends in."""
    return int(table("meta").set_index("key").loc["season", "value"])


def last_updated():
    """The oldest table refresh time, so one stale table is not hidden by the others."""
    meta = table("meta")
    stamps = meta.loc[meta["key"] != "season", "value"]
    return datetime.fromisoformat(stamps.min()).astimezone(EASTERN)


def season_label():
    return season_name(current_season())


def today():
    return datetime.now(EASTERN).strftime("%Y-%m-%d")


def default_min_games():
    """70% of games played by the average team, matching the NBA's qualifying pace."""
    standings = table("standings")
    return max(1, round(0.7 * (standings["wins"] + standings["losses"]).mean()))
