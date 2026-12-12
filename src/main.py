"""FastAPI application entrypoint for local demos and authenticated hosting."""

from __future__ import annotations

import json
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from src.api.routes import router as api_router
from src.store import InMemoryStore

WEB_DIR = Path(__file__).resolve().parent / "web"
PAGES_ORIGIN = "https://stevenl0823.github.io"


def create_app(
    *,
    project_id: str | None = None,
    database_path: str | Path | None = None,
    allowed_origin: str = PAGES_ORIGIN,
) -> FastAPI:
    if project_id is not None and not project_id.strip():
        raise ValueError("A Firebase project ID is required for account mode.")

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        try:
            yield
        finally:
            application.state.store.close()

    app = FastAPI(
        title="Rally & Rep — Sports Buddy & Live Venue Finder",
        description="Find sports partners, host games and check live occupancy.",
        version="0.2.0",
        lifespan=lifespan,
    )
    app.state.project_id = project_id
    app.state.store = InMemoryStore(
        database_path=database_path, demo_data=project_id is None, project_id=project_id
    )
    if project_id:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=[allowed_origin],
            allow_methods=["GET", "POST", "PATCH", "DELETE"],
            allow_headers=["Content-Type", "Authorization"],
        )
    app.include_router(api_router)

    @app.get("/static/runtime.js", include_in_schema=False)
    def runtime_config() -> Response:
        config = {"mode": "live" if project_id else "demo", "apiOrigin": ""}
        return Response(
            f"window.RALLY_RUNTIME = {json.dumps(config)};",
            media_type="application/javascript",
            headers={"Cache-Control": "no-store"},
        )

    if WEB_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")

        @app.get("/", include_in_schema=False)
        def serve_index() -> FileResponse:
            return FileResponse(WEB_DIR / "index.html")

    return app


def configured_app() -> FastAPI:
    project_id = os.getenv("RALLY_FIREBASE_PROJECT_ID")
    database = os.getenv("RALLY_DATABASE_PATH")
    if (
        os.getenv("RENDER") or os.getenv("RALLY_MODE") == "live"
        or project_id is not None or database is not None
    ):
        if not project_id or not database or database == ":memory:":
            raise RuntimeError("Live mode requires RALLY_FIREBASE_PROJECT_ID and RALLY_DATABASE_PATH.")
        return create_app(
            project_id=project_id,
            database_path=database,
            allowed_origin=os.getenv("RALLY_ALLOWED_ORIGIN", PAGES_ORIGIN),
        )
    return create_app(database_path=WEB_DIR.parent.parent / "sports_buddy.db")


app = configured_app()
