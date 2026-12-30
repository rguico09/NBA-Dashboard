"""Current scores for games that were not over when the stored data was made.

The refresh workflow runs when GitHub gets round to it, which can be hours apart. So when a schedule is asked for,
any game that has started but has no result yet is looked up on ESPN's scoreboard. If ESPN does not answer, the
last scores seen are used, or else the stored ones.
"""

import json
import logging
import ssl
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from zoneinfo import ZoneInfo

CHECK_SECONDS = 20
TIMEOUT_SECONDS = 4
MAX_DAYS = 3  # of games looked up at once, newest first
EASTERN = ZoneInfo("America/New_York")
URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/{path}&dates={day}"

log = logging.getLogger("uvicorn.error")


def _certificates():
    try:
        import certifi  # python.org builds of Python on macOS come without any
    except ImportError:
        return ssl.create_default_context()
    return ssl.create_default_context(cafile=certifi.where())


def download(path, day):
    """ESPN's scoreboard for one day, such as "2026-12-29"."""
    request = urllib.request.Request(URL.format(path=path, day=day.replace("-", "")), headers={"User-Agent": "dashboard-api"})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS, context=_certificates()) as response:
        return json.load(response)


def read(scoreboard):
    """{game id: its state, detail and scores}. A game that cannot be read is left out."""
    out = {}
    for event in scoreboard["events"]:
        try:
            game = event["competitions"][0]
            scores = {side["homeAway"]: int(side["score"]) for side in game["competitors"]}
            status = game["status"]["type"]
            out[int(event["id"])] = {"state": status["state"], "detail": status["detail"],
                                     "home_score": scores["home"], "away_score": scores["away"]}
        except (KeyError, IndexError, TypeError, ValueError):
            continue
    return out


class Scoreboard:
    """One league's current scores, looked up at most once every CHECK_SECONDS."""

    def __init__(self, path):
        self.path = path
        self._lock = threading.Lock()
        self._days = {}  # day: (when it was looked up, its games)

    def _look_up(self, day):
        try:
            games = read(download(self.path, day))
        except Exception as exc:
            log.warning("Could not load scores for %s, keeping the last ones (%s: %s)", day, type(exc).__name__, exc)
            games = self._days.get(day, (None, {}))[1]
        return day, (time.monotonic(), games)

    def scores(self, days):
        with self._lock:  # requests that arrive together wait for the first one's answer
            old = [day for day in days if day not in self._days or time.monotonic() - self._days[day][0] >= CHECK_SECONDS]
            if old:
                with ThreadPoolExecutor(len(old)) as pool:
                    self._days.update(pool.map(self._look_up, old))
            self._days = {day: self._days[day] for day in days}
            return {game_id: game for _, games in self._days.values() for game_id, game in games.items()}

    def update(self, games, now=None):
        """The same games, with the current score of each that has started and has no stored result."""
        now = f"{now or datetime.now(EASTERN):%Y-%m-%dT%H:%M}"
        open_ids = {g["game_id"] for g in games if g["state"] != "post" and g["tipoff_et"] <= now}
        if not open_ids:
            return games
        days = sorted({g["tipoff_et"][:10] for g in games if g["game_id"] in open_ids})[-MAX_DAYS:]
        scores = self.scores(days)
        return [{**g, **scores[g["game_id"]]} if g["game_id"] in open_ids and g["game_id"] in scores else g for g in games]
