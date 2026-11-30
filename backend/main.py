# backend/main.py — IWAMS AI API gateway (repo: IWAMIS-AI)
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes import router
from api.state import entities, pack
from engine.config import settings
from engine.db import create_state_tables, data_engine, ping, state_engine

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("iwamis")

app = FastAPI(title="IWAMS AI", version="0.1.0", docs_url="/api/docs", openapi_url="/api/openapi.json")
app.include_router(router)
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()],
                   allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type"])


@app.on_event("startup")
async def startup():
    if settings.REQUIRE_SOURCE_DATA and settings.DATA_MODE == "demo":
        # Figure integrity: production must never show generated figures
        raise RuntimeError("REQUIRE_SOURCE_DATA=true but DATA_MODE=demo — refusing to serve generated sample "
                           "figures. Set DATA_MODE=dump (restored dump) or connect the read-only source DB.")
    log.info(f"domain pack '{pack.domain['id']}': {len(pack.templates)} templates, "
             f"{len(pack.enabled_modules)} enabled modules — DATA_MODE={settings.DATA_MODE}")
    try:
        await create_state_tables()
        log.info("✓ state DB ready")
    except Exception as e:
        log.warning(f"⚠ state DB not ready: {e}")
    await entities.load(pack.schema_map.get("entities"))


@app.get("/api/health")
async def health():
    data = "demo (no database)" if settings.DATA_MODE == "demo" else await ping(data_engine)
    return {"status": "running", "data_mode": settings.DATA_MODE, "data_db": data, "state_db": await ping(state_engine),
            "domain": pack.domain["id"], "templates": len(pack.templates)}
