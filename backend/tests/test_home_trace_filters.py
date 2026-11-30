# Common filters (division / district / FY / asset type), home headline +
# sidebar badges + budget, and Work Trace — RBAC and scope enforced throughout.
import asyncio
import os

import pytest

from engine import demo, orchestrator, trace
from engine.auth.rbac import Principal
from engine.config import settings
from engine.domain import load_domain
from engine.sqlbuild import clean_params, render

pack = load_domain(os.environ["DOMAIN_DIR"])
STATE = Principal("s", "dcw", "state")
EE = Principal("e", "ee", "divisions", (12,))
ACC = Principal("a", "accounts", "divisions", (12,))
JE = Principal("j", "je", "divisions", (12,))


def _pid_in(div_id: int) -> int:
    return next(i for i in range(1001, 3000) if demo.DIVISIONS[i % len(demo.DIVISIONS)][0] == div_id
                and demo.work(i)["_elapsed"] > 400)


# ── filters ─────────────────────────────────────────────────────────
def test_clean_params_types_and_rejects():
    assert clean_params({"fy": "2024-25", "asset_type": "Bridge", "division": "12", "district": 3}) == \
        {"fy": "2024-25", "asset_type": "bridge", "division": 12, "district": 3}
    assert clean_params({"fy": "2024-27", "asset_type": "tunnel", "division": "12;drop", "district": ""}) == {}
    assert clean_params({"fy": "24-25"}) == {}


def test_fy_and_asset_filters_bound_not_inlined():
    t = pack.templates["quality.kpi_inspections"]
    sql, b = render(t, EE, {"fy": "2024-25", "asset_type": "road", "district": 4})
    assert b["fy"] == "2024-25" and b["asset_type"] == "road" and b["district"] == 4
    assert "2024-25" not in sql and ":fy" in sql and "infra_road" in sql
    sql2, b2 = render(pack.templates["contractor.kpi_register"], STATE, {"fy": "2024-25"})
    assert "fy" not in b2 and ":fy" not in sql2           # unsupported filter is simply not applied


def test_most_analyses_support_common_filters():
    vis = [t for t in pack.templates.values() if not t.hidden]
    assert sum("fy" in t.filters for t in vis) >= 35
    assert sum("asset_type" in t.filters for t in vis) >= 25


# ── Work Trace ──────────────────────────────────────────────────────
def test_trace_parse():
    assert trace.parse("trace work 1050")[:2] == (True, 1050)
    assert trace.parse("track snow clearance progress")[0] is False      # 'track' needs a work id
    assert trace.parse("show full history of project 1043")[:2] == (True, 1043)
    assert trace.parse("trace Kathua–Basohli road")[2] == "Kathua–Basohli road"


def test_trace_scope_and_section_rbac(monkeypatch):
    monkeypatch.setattr(settings, "DATA_MODE", "demo")
    mine, other = _pid_in(12), _pid_in(21)
    tr = asyncio.run(trace.full(pack, EE, mine))
    assert tr["overview"]["project_id"] == mine and tr["overview"]["division_name"].endswith("Jammu South")
    assert all(s["status"] == "ok" for s in tr["sections"])
    assert asyncio.run(trace.full(pack, EE, other)) is None              # outside the EE's divisions
    acc = asyncio.run(trace.full(pack, ACC, mine))                       # accounts: overview via billing
    st = {s["module"]: s["status"] for s in acc["sections"]}
    assert st["billing"] == "ok" and st["tendering"] == "ok"
    assert st["quality"] == "not_permitted" and st["execution"] == "not_permitted"
    je = asyncio.run(trace.full(pack, JE, mine))
    assert {s["module"]: s["status"] for s in je["sections"]}["billing"] == "not_permitted"


def test_trace_title_consistent_with_lists(monkeypatch):
    monkeypatch.setattr(settings, "DATA_MODE", "demo")
    rows = demo.rows_for(pack.templates["execution.delayed_works_list"], STATE, {})
    r0 = rows[0]
    o = asyncio.run(trace.full(pack, STATE, r0["project_id"]))["overview"]
    assert o["project_title"] == r0["project_title"] and o["progress_pct"] == r0["progress_pct"]


def test_trace_from_chat(monkeypatch):
    monkeypatch.setattr(settings, "DATA_MODE", "demo")
    from engine.entities import EntityIndex
    pid = _pid_in(12)
    r = asyncio.run(orchestrator.answer(pack, EntityIndex(), EE, f"trace work {pid}"))
    assert r["mode"] == "trace" and r["trace"]["project_id"] == pid
    r = asyncio.run(orchestrator.answer(pack, EntityIndex(), EE, f"trace work {_pid_in(21)}"))
    assert "No work" in r["answer"]                                      # never leaks another division
    r = asyncio.run(orchestrator.answer(pack, EntityIndex(), EE, "trace Akhnoor–Pargwal road"))
    assert r["mode"] == "trace_pick" and r["works"]


# ── API: home, filters, trace ───────────────────────────────────────
def test_api_home_filters_trace(monkeypatch):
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
            await s.execute(delete(AppUser).where(AppUser.username.in_(["ht.ee", "ht.dcw", "ht.acc"])))
            pw = hash_password("demo-pass-123")
            s.add(AppUser(username="ht.ee", password_hash=pw, role="ee", scope_level="divisions", scope_ids="12"))
            s.add(AppUser(username="ht.dcw", password_hash=pw, role="dcw", scope_level="state", scope_ids=""))
            s.add(AppUser(username="ht.acc", password_hash=pw, role="accounts", scope_level="divisions", scope_ids="12"))
            await s.commit()
    asyncio.run(seed())
    with TestClient(main.app) as c:
        def login(u):
            return {"Authorization": "Bearer " + c.post("/api/auth/login", json={"username": u, "password": "demo-pass-123"}).json()["token"]}
        ee, dcw, acc = login("ht.ee"), login("ht.dcw"), login("ht.acc")

        h = c.get("/api/home", headers=dcw).json()
        labels = [t["label"] for t in h["headline"]]
        assert "Road length (km)" in labels and "Pending approvals" in labels and h["budget"]["rows"]
        pend = next(t for t in h["headline"] if t["label"] == "Pending approvals")["value"]
        assert pend == sum(b["count"] for b in h["badges"].values()) and h["badges"]["proposal"]["count"] > 0
        ha = c.get("/api/home", headers=acc).json()
        assert not any(t.get("module") == "infrastructure" for t in ha["headline"])     # not in accounts' modules
        assert ha["budget"] is None and set(ha["badges"]) <= {"billing", "tendering", "contractor"}
        assert c.get("/api/home", headers=ee).json()["budget"] is None                 # budget is state-level only

        f = c.get("/api/filters", headers=ee).json()
        assert [d["id"] for d in f["division"]] == [12] and len(f["fy"]) == 6

        k = c.get("/api/modules/quality/kpis?fy=2024-25&asset_type=bridge", headers=ee).json()
        assert "FY: 2024-25" in k["scope"] and all(x["error"] is None for x in k["kpis"])
        assert all(x["not_applied"] == [] for x in k["kpis"])
        kc = c.get("/api/modules/contractor/kpis?fy=2024-25", headers=ee).json()
        assert kc["kpis"][0]["not_applied"] == ["fy"]
        assert c.get("/api/modules/quality/kpis?fy=bogus", headers=ee).status_code == 200  # dropped, not an error

        s = c.get("/api/trace/search?q=Akhnoor", headers=ee).json()
        assert s["rows"] and all("Akhnoor" in r["project_title"] for r in s["rows"])
        pid = s["rows"][0]["project_id"]
        t = c.get(f"/api/trace/{pid}", headers=ee).json()
        assert t["overview"]["project_id"] == pid and len(t["sections"]) == 6
        assert c.get(f"/api/trace/{_pid_in(21)}", headers=ee).status_code == 404
        assert c.get(f"/api/trace/{pid}").status_code == 401

        m = c.get("/api/map", headers=acc).json()                        # accounts: none of the map modules
        assert m["layers"] == [] and c.get("/api/home", headers=acc).json()["map_available"] is False
        m = c.get("/api/map", headers=ee).json()
        assert {l["template"] for l in m["layers"]} >= {"safety.map_accidents", "execution.map_works"}
        r = c.post("/api/templates/safety.map_accidents/run", json={"params": {"limit": 15000}}, headers=ee).json()
        assert r["rows"] and r["chart"]["type"] == "map"
