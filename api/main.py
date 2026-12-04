import logging
import secrets
import sqlite3
import string
import time
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, HttpUrl

from config import Settings, get_settings
from db import get_db, init_db

ALPHABET = string.ascii_lowercase + string.digits
MAX_CODE_ATTEMPTS = 10


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db(get_settings().db_path)
    yield


app = FastAPI(title="Skracacz linków", lifespan=lifespan)

# Logger uvicorna: linia dostaje prefiks "INFO:", który parsuje Alloy (etykieta level).
logger = logging.getLogger("uvicorn.error")


@app.middleware("http")
async def log_request_timing(request: Request, call_next):
    """Loguje czas obsługi żądania w formacie logfmt (panele czasu odpowiedzi w Grafanie).

    Pomija ścieżki spoza schematu (/docs, /openapi.json - w tym healthcheck) i nieznane ścieżki.
    """
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = (time.perf_counter() - start) * 1000
    route = request.scope.get("route")
    if isinstance(route, APIRoute) and route.include_in_schema:
        logger.info(
            "request method=%s route=%s status=%d duration_ms=%.2f",
            request.method,
            route.path,
            response.status_code,
            duration_ms,
        )
    return response


class LinkIn(BaseModel):
    url: HttpUrl


class LinkOut(BaseModel):
    code: str
    short_url: str
    url: str


class LinkStats(BaseModel):
    code: str
    url: str
    clicks: int


def generate_code(length: int) -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(length))


@app.post("/links", response_model=LinkOut, status_code=201)
def create_link(
    payload: LinkIn,
    db: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> LinkOut:
    url = str(payload.url)
    for _ in range(MAX_CODE_ATTEMPTS):
        code = generate_code(settings.code_length)
        try:
            db.execute("INSERT INTO links (code, url) VALUES (?, ?)", (code, url))
            db.commit()
        except sqlite3.IntegrityError:  # kolizja kodu - losujemy ponownie
            continue
        return LinkOut(code=code, short_url=f"/r/{code}", url=url)
    raise HTTPException(status_code=503, detail="Nie udało się wygenerować kodu")


@app.get("/r/{code}")
def redirect(
    code: str,
    db: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> RedirectResponse:
    row = db.execute(
        "UPDATE links SET clicks = clicks + 1 WHERE code = ? RETURNING url", (code,)
    ).fetchone()
    db.commit()
    if row is None:
        raise HTTPException(status_code=404, detail="Nie ma takiego kodu")
    return RedirectResponse(row["url"], status_code=settings.redirect_status)


@app.get("/links/{code}/stats", response_model=LinkStats)
def stats(code: str, db: sqlite3.Connection = Depends(get_db)) -> LinkStats:
    row = db.execute("SELECT code, url, clicks FROM links WHERE code = ?", (code,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Nie ma takiego kodu")
    return LinkStats(**dict(row))
