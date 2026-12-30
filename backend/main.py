"""The dashboard's read-only API. Run locally with: python -m uvicorn backend.main:app --reload

The NBA is at /api and college basketball, with the same routes, at /api/ncaa.
"""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Response

from backend import data, schemas, services
from backend.leagues import NBA, NCAA
from backend.logic import STATS


def found(value, what):
    if value is None:
        raise HTTPException(404, f"{what} not found")
    return value


def read(league):
    try:
        return data.snapshot(league)
    except data.Unavailable:
        raise HTTPException(503, "This league's data is not available right now") from None


def league_routes(league, bracket_shape):
    def cached_snapshot(response: Response):
        # Vercel's CDN answers most visits itself. Browsers always check with it, so they never hold old data.
        response.headers["Cache-Control"] = "public, max-age=0, must-revalidate"
        response.headers["CDN-Cache-Control"] = "max-age=60, stale-while-revalidate=600"
        return read(league)

    def has_scores(response: Response):
        # Kept only briefly, or the first visitor in a while would see scores from the last visit.
        response.headers["CDN-Cache-Control"] = "max-age=20, stale-while-revalidate=20"

    Snap = Annotated[data.Snapshot, Depends(cached_snapshot)]
    router = APIRouter()

    @router.get("/health")
    def health(response: Response) -> schemas.Health:
        response.headers["Cache-Control"] = "no-store"
        return services.health(read(league), "bundled" if league.source.current(league.db_path) == league.db_path else "downloaded")

    @router.get("/meta")
    def meta(snap: Snap) -> schemas.Meta:
        return services.meta(snap)

    @router.get("/teams")
    def teams(snap: Snap) -> list[schemas.Team]:
        return services.teams(snap)

    @router.get("/teams/{team_id}")
    def team(team_id: int, snap: Snap) -> schemas.TeamDetail:
        return found(services.team(snap, team_id), "Team")

    @router.get("/schedule")
    def schedule(snap: Snap, response: Response) -> list[schemas.Game]:
        has_scores(response)
        return services.schedule(snap)

    @router.get("/games/{game_id}")
    def game(game_id: int, snap: Snap, response: Response) -> schemas.GameDetail:
        has_scores(response)
        return found(services.game(snap, game_id), "Finished game")

    @router.get("/players")
    def players(snap: Snap) -> list[schemas.PlayerAverages]:
        return services.players(snap)

    @router.get("/players/{player_id}")
    def player(player_id: int, snap: Snap) -> schemas.PlayerDetail:
        return found(services.player(snap, player_id), "Player")

    @router.get("/leaders")
    def leaders(snap: Snap, stat: Literal["GP", *STATS] = "PPG",
                min_games: Annotated[int | None, Query(ge=1)] = None) -> schemas.Leaders:
        return services.leaders(snap, stat, min_games)

    @router.get("/bracket", response_model=bracket_shape)
    def bracket(snap: Snap, response: Response):
        has_scores(response)
        return services.tournament(snap) if league is NCAA else services.bracket(snap)

    if "injuries" in league.tables:
        @router.get("/injuries")
        def injuries(snap: Snap) -> list[schemas.Injury]:
            return services.injuries(snap)

    if "transactions" in league.tables:
        @router.get("/transactions")
        def transactions(snap: Snap) -> list[schemas.Transaction]:
            return services.transactions(snap)

    @router.get("/history")
    def history(snap: Snap) -> schemas.History:
        return services.history(snap)

    @router.get("/records")
    def records(snap: Snap) -> list[schemas.RecordView]:
        return services.records(snap)

    if league is NCAA:
        for route in router.routes:  # the same as the NBA's, except the bracket
            route.include_in_schema = route.path == "/bracket"
    return router


app = FastAPI(title="NBA Dashboard API", docs_url="/api/docs", openapi_url="/api/openapi.json")
app.include_router(league_routes(NCAA, schemas.Tournament), prefix="/api/ncaa", tags=["ncaa"])
app.include_router(league_routes(NBA, list[schemas.ConferenceBracket]), prefix="/api")
