"""Loads a league's database and history files once, and again only when the database changes."""

import sqlite3
import threading
from datetime import datetime
from functools import cached_property

import pandas as pd

from backend.leagues import DATA, LEAGUES
from backend.logic import is_final, player_averages, season_shots, zone_shooting

ID_COLUMNS = ("team_id", "champion_id", "runner_up_id", "opponent_id")
NOT_TIMES = ["season", "tournament_start"]  # the rows of the meta table that are not refresh times


class Unavailable(Exception):
    """A league's data has not been downloaded yet."""


class worked_out_once(cached_property):
    """A cached property that simultaneous requests wait for, instead of each working it out."""

    def __get__(self, snap, owner=None):
        if snap is None:
            return self
        with snap.lock:
            return super().__get__(snap, owner)


class Snapshot:
    """One version of a league's data. A request uses a single snapshot, so its numbers always agree."""

    def __init__(self, league, path):
        self.league, self.path = league, path
        self.lock = threading.RLock()
        conn = self._connect()
        try:
            self.tables = {name: pd.read_sql_query(f"SELECT * FROM {name}", conn) for name in league.tables}
        finally:
            conn.close()
        self.pages = {}  # finished page data, filled in by services.py

        meta = self.tables["meta"].set_index("key")["value"]
        self.season = int(meta["season"])
        self.tournament_start = meta.get("tournament_start")
        # The oldest refresh time, so one stale table is not hidden by the others.
        oldest = meta.drop(NOT_TIMES, errors="ignore").min()
        self.updated = datetime.fromisoformat(oldest)
        self.injuries_updated = datetime.fromisoformat(meta.get("injuries", oldest))

        standings = self.tables["standings"]
        self.teams = self.tables["teams"].merge(standings, on="team_id").set_index("team_id", drop=False)
        if "rankings" in self.tables:
            self.teams["rank"] = self.tables["rankings"].set_index("team_id")["rank"]
        # Games played by the average team, times the share the league asks of its leaders.
        self.default_min_games = max(1, round(league.qualifying_share * (standings["wins"] + standings["losses"]).mean()))

        games = self.tables["games"]
        # A game without a time yet is stored as midnight, but belongs after the others that day.
        order = ["game_date", "time_tbd", "tipoff_et", "game_id"] if "time_tbd" in games else ["tipoff_et", "game_id"]
        games = games.sort_values(order)
        games["final"] = [is_final(game) for game in games[["state", "detail"]].to_dict("records")]
        self.games = games

    def _connect(self):
        return sqlite3.connect(f"file:{self.path}?mode=ro", uri=True)

    @worked_out_once
    def player_games(self):
        """Box score lines of the league's own teams. Colleges also play opponents from outside Division I."""
        lines = self.tables["player_games"]
        return lines[lines["team_id"].isin(self.teams.index)]

    @worked_out_once
    def averages(self):
        return player_averages(self.player_games, self.tables["games"], self.league.rules)

    @worked_out_once
    def _shots(self):
        return season_shots(self.tables["shots"], self.tables["games"], self.league.rules)

    def player_shots(self, player_id):
        """One player's shots. A league with too many to keep in memory reads them from the database."""
        if "shots" in self.tables:
            return self._shots[self._shots["player_id"] == player_id]
        conn = self._connect()
        try:
            mine = pd.read_sql_query("SELECT * FROM shots WHERE player_id = ? ORDER BY game_id, number", conn, params=(player_id,))
        finally:
            conn.close()
        return season_shots(mine, self.tables["games"], self.league.rules)

    @worked_out_once
    def league_zones(self):
        if "zones" not in self.tables:
            return zone_shooting(self._shots)
        zones = self.tables["zones"].set_index("zone")
        return zones.assign(pct=100 * zones["made"] / zones["attempts"].where(zones["attempts"] > 0))

    @worked_out_once
    def finals(self):
        return self._csv("history_finals.csv")

    @worked_out_once
    def finals_games(self):
        return self._csv("history_games.csv")

    @worked_out_once
    def awards(self):
        return self._csv("history_awards.csv")

    @worked_out_once
    def records(self):
        return self._csv("records.csv")

    def _csv(self, name):
        return pd.read_csv(DATA / f"{self.league.files}{name}", dtype={c: "Int64" for c in ID_COLUMNS}, keep_default_na=False,
                           na_values={c: [""] for c in ID_COLUMNS})


_current = {}  # league key: (version, snapshot)
_loading = {league.key: threading.Lock() for league in LEAGUES}


def snapshot(league):
    league.source.ensure_fresh(league.db_path)
    path = league.source.current(league.db_path)
    if not path.exists():
        raise Unavailable(league.key)
    version = (path, path.stat().st_mtime_ns)
    # A page asks for several things at once. Only the first request loads the database, and the others wait for it.
    with _loading[league.key]:
        if _current.get(league.key, (None,))[0] != version:
            _current[league.key] = (version, Snapshot(league, path))
        return _current[league.key][1]
