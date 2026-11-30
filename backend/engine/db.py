# backend/engine/db.py
# Two engines, never mixed (same pattern as SAHAYAK's ihrms_db / sahayak_db):
#   data  — restored WAMIS dump, READ-ONLY (SELECT-only role + read-only txns + timeout)
#   state — IWAMIS-AI's own tables (users, audit)
from __future__ import annotations

import logging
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
    if isinstance(v, Decimal):
        return float(v)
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
