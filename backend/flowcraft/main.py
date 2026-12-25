from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from flowcraft.api import auth, credentials, runs, webhooks, workflows
from flowcraft.config import get_settings
from flowcraft.database import init_db
from flowcraft.scheduler import scheduler
from flowcraft.seed import seed
from flowcraft.worker import worker

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    if get_settings().seed_demo_data:
        seed()
    worker.start()
    scheduler.start()
    yield
    scheduler.stop()
    worker.stop()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Flowcraft", version="0.1.0", lifespan=lifespan)
    origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
    if not origins:
        raise RuntimeError("FLOWCRAFT_CORS_ORIGINS must list at least one origin")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-Flowcraft-Secret"],
    )
    app.include_router(auth.router)
    app.include_router(workflows.router)
    app.include_router(runs.router)
    app.include_router(webhooks.router)
    app.include_router(credentials.router)

    @app.get("/healthz")
    def healthz():
        return {"status": "ok"}

    return app


app = create_app()