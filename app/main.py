"""HTTP entry point for the Touchline valuation workbench."""
import logging
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, HTTPException, Path, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.schemas import Estimate, EstimateRequest
from app.service import ValuationService
from ml.features import ROOT

logger = logging.getLogger("uvicorn.error")
STATIC = ROOT / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.valuation = ValuationService()
    logger.info("Loaded valuation model %s", app.state.valuation.report["version"])
    yield


app = FastAPI(title="Touchline Valuation API", version="1.0.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, error: RequestValidationError):
    details = [{key: item[key] for key in ("loc", "msg", "type")} for item in error.errors()]
    return JSONResponse({"detail": details}, status_code=422)


@app.middleware("http")
async def response_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-Frame-Options"] = "DENY"
    if request.url.path == "/":
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; "
            "img-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"
        )
    return response


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/healthz", tags=["Operations"])
def health(request: Request):
    return {"status": "ready", "model_version": request.app.state.valuation.report["version"]}


@app.get("/api/v1/model", tags=["Models"])
def model_report(request: Request):
    return request.app.state.valuation.report


@app.get("/api/v1/players", tags=["Players"])
def list_players(
    request: Request,
    q: Annotated[str, Query(max_length=80)] = "",
    role: Annotated[str, Query(max_length=20)] = "",
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    roster = request.app.state.valuation.roster
    if q.strip():
        query = q.strip().casefold()
        roster = roster[
            roster["name"].str.casefold().str.contains(query, regex=False)
            | roster["club"].str.casefold().str.contains(query, regex=False)
        ]
    if role:
        roster = roster[roster["role"].str.casefold() == role.casefold()]
    return {"total": len(roster), "items": roster.iloc[offset:offset + limit].to_dict("records")}


@app.get("/api/v1/players/{player_id}", tags=["Players"])
def get_player(request: Request, player_id: Annotated[int, Path(ge=1)]):
    engine = request.app.state.valuation
    if player_id not in engine.players.index:
        raise HTTPException(404, "Player not found")
    return engine.get_player(player_id)


@app.post("/api/v1/estimate", response_model=Estimate, tags=["Models"])
def estimate(request: Request, payload: EstimateRequest):
    engine = request.app.state.valuation
    if payload.player_id is not None and payload.player_id not in engine.players.index:
        raise HTTPException(404, "Player not found")
    return engine.estimate(payload)
