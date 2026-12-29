"""Fetch the newest databases that the refresh workflow published on GitHub.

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
from urllib.parse import urljoin

CHECK_SECONDS = 300
RETRY_SECONDS = 15  # after a failure that leaves nothing at all to show
TIMEOUT_SECONDS = 8

log = logging.getLogger("uvicorn.error")


class Source:
    """One league's published database, and the copy of it kept on this machine."""

    def __init__(self, file, minimum_rows, download_name):
        self.file = file
        self.minimum_rows = minimum_rows
        self.downloaded = Path(tempfile.gettempdir()) / download_name
        self._lock = threading.Lock()
        self._last_check = None
        self._etag = None

    def url(self):
        """Where to download from, or None when running locally, where the copy in data/ is used."""
        if url := os.environ.get("DATA_URL"):
            # This is the address of dashboard.db. Any other league's file is beside it.
            return url if self.file == "dashboard.db" else urljoin(url, self.file)
        owner, repo = os.environ.get("VERCEL_GIT_REPO_OWNER"), os.environ.get("VERCEL_GIT_REPO_SLUG")
        if owner and repo:
            return f"https://github.com/{owner}/{repo}/releases/download/data-latest/{self.file}"
        return None

    def current(self, bundled):
        """The database to read: the downloaded one if there is one, or else the one that came with the code."""
        return self.downloaded if self.url() and self.downloaded.exists() else bundled

    def check(self, path):
        """Raise ValueError or sqlite3.Error unless the file is a complete database."""
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            for table, minimum in self.minimum_rows.items():
                count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                if count < minimum:
                    raise ValueError(f"{table} has {count} rows, expected at least {minimum}")
            if not conn.execute("SELECT value FROM meta WHERE key = 'season'").fetchone():
                raise ValueError("no season stored")
        finally:
            conn.close()

    def _download(self, url):
        request = urllib.request.Request(url, headers={"User-Agent": "dashboard-api"})
        if self._etag and self.downloaded.exists():
            request.add_header("If-None-Match", self._etag)
        draft = self.downloaded.with_suffix(".tmp")
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
                draft.write_bytes(response.read())
                etag = response.headers.get("ETag")
            self.check(draft)
            draft.replace(self.downloaded)
            self._etag = etag
        except urllib.error.HTTPError as exc:
            if exc.code != 304:  # 304 means we already have the newest file
                raise
        finally:
            draft.unlink(missing_ok=True)

    def _checked_lately(self, bundled):
        wait = CHECK_SECONDS if self.current(bundled).exists() else min(RETRY_SECONDS, CHECK_SECONDS)
        return self._last_check is not None and time.monotonic() - self._last_check < wait

    def ensure_fresh(self, bundled):
        """Download new data if it is time to look. Other requests carry on with the current data."""
        url = self.url()
        if url is None or self._checked_lately(bundled):
            return
        # The very first requests wait for the download, so they do not show the older copy from the repo.
        if not self._lock.acquire(blocking=not self.current(bundled).exists() or self._last_check is None):
            return
        try:
            if self._checked_lately(bundled):
                return
            self._download(url)
        except Exception as exc:
            log.warning("Could not load new data from %s, keeping the current data (%s: %s)", self.file, type(exc).__name__, exc)
        finally:
            self._last_check = time.monotonic()
            self._lock.release()
