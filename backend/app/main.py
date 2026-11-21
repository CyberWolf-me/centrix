"""The web server. Run with: uv run uvicorn app.main:app --reload"""

from __future__ import annotations

import mimetypes
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import db
from app.agent import runs
from app.api.geo import router as geo_router
from app.api.ledger import router as ledger_router
from app.api.money import router as money_router
from app.api.review import router as review_router
from app.api.routes import router
from app.api.voice import router as voice_router
from app.config import DATA_DIR, REPO_ROOT, get_settings
from app.market import suggest

# The built web app (`pnpm build` in web/). When it exists, this server serves it too,
# so one process is the whole product.
WEB_DIST = REPO_ROOT / "web" / "dist"
# The map's worker is an ES module (.mjs); some systems map that extension to text/plain,
# which browsers refuse to run as a module.
mimetypes.add_type("text/javascript", ".mjs")


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not db.engine_ready():
        DATA_DIR.mkdir(exist_ok=True)
        db.init_engine(get_settings().database_url)
        # No run survives a restart: close the ones the last process left unfinished.
        with db.session() as session:
            runs.close_interrupted(session)
    # Read the map data in the background, so the first map request does not wait for it; then
    # get the city-wide spot suggestions' candidate points ready (from disk after the first time).
    threading.Thread(target=suggest.warm_in_background, daemon=True).start()
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="Centrix", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=get_settings().cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)
    app.include_router(geo_router)
    app.include_router(voice_router)
    app.include_router(ledger_router)
    app.include_router(money_router)
    app.include_router(review_router)
    if (WEB_DIST / "index.html").exists():
        _serve_web(app)
    return app


def _serve_web(app: FastAPI) -> None:
    app.mount("/assets", StaticFiles(directory=WEB_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def web(path: str) -> FileResponse:
        if path.startswith("api/"):
            raise HTTPException(404)
        file = (WEB_DIST / path).resolve()
        # A real file in the build (the icon) is sent as is; every other address is a
        # screen of the app, which the browser draws from index.html.
        if path and file.is_file() and file.is_relative_to(WEB_DIST.resolve()):
            return FileResponse(file)
        return FileResponse(WEB_DIST / "index.html")


app = create_app()
