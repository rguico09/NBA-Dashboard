"""Loads the database and history files once, and again only when the database changes."""

import sqlite3
from datetime import datetime
from functools import cached_property
from pathlib import Path

import pandas as pd

from backend import sync
from backend.logic import player_averages, season_shots, zone_shooting

DATA = Path(__file__).resolve().parent.parent / "data"
DB_PATH = DATA / "dashboard.db"
TABLES = ["teams", "rosters", "standings", "games", "player_games", "injuries", "shots", "meta"]
ID_COLUMNS = ("team_id", "champion_id", "runner_up_id")


class Snapshot:
    """One version of the data. A request uses a single snapshot, so its numbers always agree."""

    def __init__(self, path):
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            self.tables = {name: pd.read_sql_query(f"SELECT * FROM {name}", conn) for name in TABLES}
        finally:
            conn.close()
        self.pages = {}  # finished page data, filled in by services.py

        meta = self.tables["meta"].set_index("key")["value"]
        self.season = int(meta["season"])
        # The oldest refresh time, so one stale table is not hidden by the others.
        self.updated = datetime.fromisoformat(meta.drop("season").min())
        self.injuries_updated = datetime.fromisoformat(meta.get("injuries", meta.drop("season").min()))

        standings = self.tables["standings"]
        self.teams = self.tables["teams"].merge(standings, on="team_id").set_index("team_id", drop=False)
        # 70% of games played by the average team, matching the NBA's qualifying pace.
        self.default_min_games = max(1, round(0.7 * (standings["wins"] + standings["losses"]).mean()))

        games = self.tables["games"].sort_values(["tipoff_et", "game_id"])
        games["final"] = (games["state"] == "post") & games["detail"].fillna("").str.startswith("Final")
        self.games = games

    @cached_property
    def averages(self):
        return player_averages(self.tables["player_games"], self.tables["games"])

    @cached_property
    def shots(self):
        return season_shots(self.tables["shots"], self.tables["games"])

    @cached_property
    def league_zones(self):
        return zone_shooting(self.shots)

    @cached_property
    def finals(self):
        return _csv("history_finals.csv")

    @cached_property
    def finals_games(self):
        return _csv("history_games.csv")

    @cached_property
    def awards(self):
        return _csv("history_awards.csv")

    @cached_property
    def records(self):
        return _csv("records.csv")


def _csv(name):
    return pd.read_csv(DATA / name, dtype={c: "Int64" for c in ID_COLUMNS}, keep_default_na=False,
                       na_values={c: [""] for c in ID_COLUMNS})


_current = (None, None)  # (version, snapshot)


def snapshot():
    global _current
    sync.ensure_fresh()
    path = sync.DOWNLOADED if sync.source_url() and sync.DOWNLOADED.exists() else DB_PATH
    version = (path, path.stat().st_mtime_ns)
    if _current[0] != version:
        _current = (version, Snapshot(path))
    return _current[1]
