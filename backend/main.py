"""The dashboard's read-only API. Run locally with: python -m uvicorn backend.main:app --reload"""

from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Response

from backend import data, schemas, services
from backend.logic import STATS

app = FastAPI(title="NBA Dashboard API", docs_url="/api/docs", openapi_url="/api/openapi.json")


def cached_snapshot(response: Response):
    # Vercel's CDN answers most visits itself. Browsers always check with it, so they never hold old data.
    response.headers["Cache-Control"] = "public, max-age=0, must-revalidate"
    response.headers["CDN-Cache-Control"] = "max-age=60, stale-while-revalidate=600"
    return data.snapshot()


Snap = Annotated[data.Snapshot, Depends(cached_snapshot)]


def found(value, what):
    if value is None:
        raise HTTPException(404, f"{what} not found")
    return value


@app.get("/api/health")
def health(response: Response) -> schemas.Health:
    response.headers["Cache-Control"] = "no-store"
    snap = data.snapshot()
    downloaded = data.sync.source_url() and data.sync.DOWNLOADED.exists()
    return services.health(snap, "downloaded" if downloaded else "bundled")


@app.get("/api/meta")
def meta(snap: Snap) -> schemas.Meta:
    return services.meta(snap)


@app.get("/api/teams")
def teams(snap: Snap) -> list[schemas.Team]:
    return services.teams(snap)


@app.get("/api/teams/{team_id}")
def team(team_id: int, snap: Snap) -> schemas.TeamDetail:
    return found(services.team(snap, team_id), "Team")


@app.get("/api/schedule")
def schedule(snap: Snap) -> list[schemas.Game]:
    return services.schedule(snap)


@app.get("/api/games/{game_id}")
def game(game_id: int, snap: Snap) -> schemas.GameDetail:
    return found(services.game(snap, game_id), "Finished game")


@app.get("/api/players")
def players(snap: Snap) -> list[schemas.PlayerAverages]:
    return services.players(snap)


@app.get("/api/players/{player_id}")
def player(player_id: int, snap: Snap) -> schemas.PlayerDetail:
    return found(services.player(snap, player_id), "Player")


@app.get("/api/leaders")
def leaders(snap: Snap, stat: Literal["GP", *STATS] = "PPG",
            min_games: Annotated[int | None, Query(ge=1)] = None) -> schemas.Leaders:
    return services.leaders(snap, stat, min_games)


@app.get("/api/bracket")
def bracket(snap: Snap) -> list[schemas.ConferenceBracket]:
    return services.bracket(snap)


@app.get("/api/injuries")
def injuries(snap: Snap) -> list[schemas.Injury]:
    return services.injuries(snap)


@app.get("/api/history")
def history(snap: Snap) -> schemas.History:
    return services.history(snap)


@app.get("/api/records")
def records(snap: Snap) -> list[schemas.RecordView]:
    return services.records(snap)
