# backend/engine/db.py
# Two engines, never mixed (same pattern as SAHAYAK's ihrms_db / sahayak_db):
#   data  — restored WAMIS dump, READ-ONLY (SELECT-only role + read-only txns + timeout)
#   state — IWAMIS-AI's own tables (users, audit)
from __future__ import annotations

import logging
import math
from decimal import Decimal
from datetime import date, datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import declarative_base

from engine.config import settings

log = logging.getLogger("iwamis.db")

data_engine = create_async_engine(
    settings.DATA_DB_URL,
    pool_size=5, max_overflow=5, pool_pre_ping=True, pool_recycle=1800,
    connect_args={"server_settings": {
        "default_transaction_read_only": "on",
        "statement_timeout": str(settings.DATA_STATEMENT_TIMEOUT_MS),
        "application_name": "iwamis-ai",
    }},
)
DataSession = async_sessionmaker(data_engine, class_=AsyncSession, expire_on_commit=False)


# Source data can hold impossible dates (year 0 or 275760) that Python's date type cannot
# represent; decoding them would crash the whole analysis. Read date/time columns as the
# database's own text instead ("2025-03-14", "2025-03-14 10:22:00"): every value is shown
# exactly as stored, nothing is altered or dropped.
from sqlalchemy import event as _event


@_event.listens_for(data_engine.sync_engine, "connect")
def _dates_as_text(dbapi_conn, _record):
    async def _set(conn):
        for typ in ("date", "timestamp", "timestamptz"):
            await conn.set_type_codec(typ, schema="pg_catalog", encoder=str, decoder=str, format="text")
    dbapi_conn.run_async(_set)

if settings.STATE_DB_URL.startswith("sqlite"):
    import os as _os
    _path = settings.STATE_DB_URL.split(":///", 1)[-1]
    _os.makedirs(_os.path.dirname(_os.path.abspath(_path)) or ".", exist_ok=True)
    state_engine = create_async_engine(settings.STATE_DB_URL)
else:
    state_engine = create_async_engine(settings.STATE_DB_URL, pool_size=5, max_overflow=5,
                                       pool_pre_ping=True, pool_recycle=1800)
StateSession = async_sessionmaker(state_engine, class_=AsyncSession, expire_on_commit=False)
StateBase = declarative_base()


def _jsonable(v):
    # Source data can hold Infinity / NaN in numeric columns (e.g. project.progress). JSON cannot
    # carry them, so they are passed on as the database's own text ("Infinity", "NaN") — shown
    # exactly as recorded, never replaced by a number.
    if isinstance(v, Decimal):
        if not v.is_finite():
            return "NaN" if v.is_nan() else ("-Infinity" if v < 0 else "Infinity")
        return float(v)
    if isinstance(v, float) and not math.isfinite(v):
        return "NaN" if math.isnan(v) else ("-Infinity" if v < 0 else "Infinity")
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    return v


async def run_select(sql: str, params: dict) -> list[dict]:
    """Execute one rendered template inside a read-only transaction."""
    async with DataSession() as s:
        async with s.begin():
            await s.execute(text("SET TRANSACTION READ ONLY"))
            res = await s.execute(text(sql), params)
            cols = list(res.keys())
            return [{c: _jsonable(v) for c, v in zip(cols, row)} for row in res.fetchall()]


async def ping(engine) -> bool:
    try:
        async with engine.connect() as c:
            await c.execute(text("SELECT 1"))
        return True
    except Exception as e:  # pragma: no cover
        log.warning(f"db ping failed: {e}")
        return False


async def create_state_tables() -> None:
    import engine.models  # noqa: F401  (register models)
    async with state_engine.begin() as conn:
        await conn.run_sync(StateBase.metadata.create_all)
