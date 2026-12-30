import pytest

from backend import live
from backend.leagues import LEAGUES


@pytest.fixture(autouse=True)
def espn(monkeypatch):
    """Stands in for ESPN's scoreboard, so no test uses the network. Tests add events to it, or an exception to raise."""
    answer = {"events": [], "error": None, "asked": []}

    def download(path, day):
        answer["asked"].append(day)
        if answer["error"]:
            raise answer["error"]
        return {"events": answer["events"]}

    monkeypatch.setattr(live, "download", download)
    monkeypatch.setattr(live, "CHECK_SECONDS", 0)
    for league in LEAGUES:
        monkeypatch.setattr(league.scoreboard, "_days", {})
    return answer
