"""Sakshyam backend. Run from backend/:  .venv/Scripts/uvicorn app.main:app --reload --port 8000"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .areas import load_areas
from .config import settings
from .db import SessionLocal, init_db
from .ingest import scheduler
from .models import DATA_LABELS
from .passport_client import trust_router
from .routers import admin, alerts, events, passkeys, replay, stats, ui, zones

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    with SessionLocal() as db:
        from . import backend_store
        if backend_store.enabled():
            backend_store.status["enabled"] = True
            logging.getLogger("sakshyam").info("backend tables pulled from Supabase: %s", backend_store.pull(db))
        if load_areas(db) and backend_store.enabled():
            backend_store.push(db)
        if settings.trust_mode == "mirror":
            from .trust_sync import sync
            logging.getLogger("sakshyam").info("trust mirror sync at startup: %s", sync(db))
    scheduler.start()
    yield
    scheduler.stop()


app = FastAPI(title="Sakshyam API", version="0.1.0",
              description="Evidence-checked early warning for emerging urban crime trends. No passport, no alert.",
              lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["*"], allow_headers=["*"])

for r in (events.router, alerts.router, zones.router, stats.router, replay.router, admin.router, ui.router, passkeys.router):
    app.include_router(r)

_trust = trust_router()  # POST /trust/passport from sakshyam_trust (Harishram B), if installed
if _trust is not None:
    app.include_router(_trust)


@app.get("/", tags=["health"])
def health():
    return {"service": "sakshyam", "status": "ok",
            "database": "postgres" if settings.is_postgres else "sqlite (offline dev)",
            "llm_extraction": settings.llm_enabled, "ingest_scheduler": settings.ingest_enabled,
            "trust_mode": settings.trust_mode, "backend_store": settings.backend_store, "trust_passport_api": _trust is not None,
            "data_labels": DATA_LABELS}
