"""FastAPI application entrypoint serving both REST API and interactive Web UI."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.api.routes import router as api_router

WEB_DIR = Path(__file__).resolve().parent / "web"


def create_app() -> FastAPI:
    app = FastAPI(
        title="Rally & Rep — Sports Buddy & Live Venue Finder",
        description=(
            "Privacy-first sports social network for Basketball, Golf, Pickleball, and Gym Workouts. "
            "Features 90-minute decaying live venue occupancy and deterministic multi-factor partner matching."
        ),
        version="0.1.0",
    )
    app.include_router(api_router)

    if WEB_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")

        @app.get("/", include_in_schema=False)
        def serve_index() -> FileResponse:
            return FileResponse(WEB_DIR / "index.html")

    return app


app = create_app()
