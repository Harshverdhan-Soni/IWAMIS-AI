# Demo mode: every template yields plausible rows with exactly the template's
# output columns; RBAC is still enforced; full API flow works on SQLite state.
import asyncio
import os

import pytest

from engine import demo, orchestrator
from engine.domain import output_columns
from engine.auth.rbac import AccessDenied, Principal
from engine.config import settings
from engine.domain import load_domain

pack = load_domain(os.environ["DOMAIN_DIR"])
STATE = Principal("s", "dcw", "state")
EE = Principal("e", "ee", "divisions", (12,))


def test_every_template_generates_rows():
    for t in pack.templates.values():
        # Work Trace sections need a work id (1050 = a started, completed sample work)
        rows = demo.rows_for(t, STATE, {"project": 1050} if t.group else {})
        if t.group and not rows:      # a work may legitimately have no EOT / maintenance records
            continue
        assert rows, t.id
        expected = list(t.labels) if t.shape == "scalar" else output_columns(t.sql)
        assert list(rows[0].keys()) == expected, t.id


def test_deterministic_and_scoped():
    t = pack.templates["execution.kpi_overview"]
    assert demo.rows_for(t, EE, {}) == demo.rows_for(t, EE, {})
    assert demo.rows_for(t, EE, {})[0]["works_completed"] < demo.rows_for(t, STATE, {})[0]["works_completed"] * 1.5


def test_rbac_still_enforced_in_demo(monkeypatch):
    monkeypatch.setattr(settings, "DATA_MODE", "demo")
    acc = Principal("a", "accounts", "divisions", (12,))
    with pytest.raises(AccessDenied):
        asyncio.run(orchestrator.run_template(pack, pack.templates["execution.kpi_overview"], acc, {}))
    nodiv = Principal("n", "ee", "divisions", ())
    with pytest.raises(AccessDenied):
        asyncio.run(orchestrator.run_template(pack, pack.templates["execution.kpi_overview"], nodiv, {}))


def test_api_flow_demo(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "DATA_MODE", "demo")
    monkeypatch.setattr(settings, "LLM_ENABLED", False)
    from fastapi.testclient import TestClient
    import main
    from engine.auth.security import hash_password
    from engine.db import StateSession, create_state_tables
    from engine.models import AppUser

    async def seed():
        await create_state_tables()
        async with StateSession() as s:
            from sqlalchemy import delete
            await s.execute(delete(AppUser).where(AppUser.username == "ee.demo"))
            s.add(AppUser(username="ee.demo", password_hash=hash_password("demo-pass-123"), role="ee",
                          scope_level="divisions", scope_ids="12,14", full_name="Demo EE"))
            await s.commit()
    asyncio.run(seed())
    with TestClient(main.app) as c:
        assert c.post("/api/auth/login", json={"username": "ee.demo", "password": "wrong"}).status_code == 401
        tok = c.post("/api/auth/login", json={"username": "ee.demo", "password": "demo-pass-123"}).json()["token"]
        h = {"Authorization": f"Bearer {tok}"}
        assert c.get("/api/domain").json()["data_mode"] == "demo"
        mods = c.get("/api/modules", headers=h).json()
        assert {m["id"] for m in mods} >= {"execution", "billing"}
        k = c.get("/api/modules/execution/kpis", headers=h).json()
        assert k["kpis"] and all(x["error"] is None for x in k["kpis"]) and "demo" not in k["scope"].lower()
        assert c.get("/api/domain").json()["show_data_notice"] is False
        r = c.post("/api/chat", json={"message": "Which works are delayed?"}, headers=h).json()
        assert r["template"] == "execution.delayed_works_list" and r["rows"]
        r = c.post("/api/chat", json={"message": "What are my pending approvals?"}, headers=h).json()
        assert r["shape"] == "digest" and len(r["parts"]) == 7
        assert c.get("/api/audit", headers=h).status_code == 403          # EE cannot view audit
        assert c.post("/api/audit/export", json={"what": "csv", "name": "x", "template": "execution.kpi_overview"}, headers=h).json()["ok"]
        assert c.post("/api/audit/export", json={"what": "csv"}).status_code == 401   # must be logged in


def test_scalar_subcounts_never_exceed_total():
    for t in pack.templates.values():
        if t.shape != "scalar":
            continue
        row = demo.rows_for(t, STATE, {})[0]
        keys = list(row)
        counts = [k for k in keys if not any(x in k for x in ("avg", "amount", "cost", "value", "length", "days", "expenditure", "marks", "hours"))]
        is_stages = bool(t.chart and t.chart.get("type") == "segments" and set(t.chart["parts"]) == set(t.labels))
        if counts and not is_stages:
            assert all(row[k] <= row[counts[0]] for k in counts), (t.id, row)


def test_monthly_series_newest_first():
    rows = demo.rows_for(pack.templates["billing.monthly_ra_bills"], STATE, {})
    assert len(rows) == 24 and rows[0]["month"] == "2025-12" and rows[-1]["month"] == "2024-01"
