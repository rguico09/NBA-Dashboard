"""Fetch the newest dashboard.db that the refresh workflow published on GitHub.

Vercel functions have no reliable background timer, so ensure_fresh() is called on each request and
looks for a new file at most once every CHECK_SECONDS. Any failure keeps the data already in use.
"""

import logging
import os
import sqlite3
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

CHECK_SECONDS = 300
TIMEOUT_SECONDS = 8
MINIMUM_ROWS = {"teams": 30, "standings": 30, "games": 1000, "player_games": 1, "rosters": 300}

DOWNLOADED = Path(tempfile.gettempdir()) / "nba-dashboard.db"

log = logging.getLogger("uvicorn.error")
_lock = threading.Lock()
_last_check = None
_etag = None


def source_url():
    """Where to download from, or None when running locally, where data/dashboard.db is used."""
    if url := os.environ.get("DATA_URL"):
        return url
    owner, repo = os.environ.get("VERCEL_GIT_REPO_OWNER"), os.environ.get("VERCEL_GIT_REPO_SLUG")
    if owner and repo:
        return f"https://github.com/{owner}/{repo}/releases/download/data-latest/dashboard.db"
    return None


def check(path):
    """Raise ValueError or sqlite3.Error unless the file is a complete dashboard database."""
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        for table, minimum in MINIMUM_ROWS.items():
            count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            if count < minimum:
                raise ValueError(f"{table} has {count} rows, expected at least {minimum}")
        for table in ("injuries", "shots"):
            conn.execute(f"SELECT 1 FROM {table} LIMIT 1")
        if not conn.execute("SELECT value FROM meta WHERE key = 'season'").fetchone():
            raise ValueError("no season stored")
    finally:
        conn.close()


def _download(url):
    global _etag
    request = urllib.request.Request(url, headers={"User-Agent": "dashboard-api"})
    if _etag and DOWNLOADED.exists():
        request.add_header("If-None-Match", _etag)
    draft = DOWNLOADED.with_suffix(".tmp")
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            draft.write_bytes(response.read())
            etag = response.headers.get("ETag")
        check(draft)
        draft.replace(DOWNLOADED)
        _etag = etag
    except urllib.error.HTTPError as exc:
        if exc.code != 304:  # 304 means we already have the newest file
            raise
    finally:
        draft.unlink(missing_ok=True)


def ensure_fresh():
    """Download new data if it is time to look. Other requests carry on with the current data."""
    global _last_check
    url = source_url()
    if url is None or (_last_check is not None and time.monotonic() - _last_check < CHECK_SECONDS):
        return
    # The very first requests wait for the download, so they do not show the older copy from the repo.
    if not _lock.acquire(blocking=_last_check is None):
        return
    try:
        if _last_check is not None and time.monotonic() - _last_check < CHECK_SECONDS:
            return
        _download(url)
    except Exception as exc:
        log.warning("Could not load new data, keeping the current data (%s: %s)", type(exc).__name__, exc)
    finally:
        _last_check = time.monotonic()
        _lock.release()
