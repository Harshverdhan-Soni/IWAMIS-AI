# End-to-end orchestrator with DB + LLM stubbed: proves strict AF-11 replaces
# a hallucinated figure with computed numbers, and RBAC blocks other modules.
import asyncio
import os

from engine import orchestrator, verification
from engine.auth.rbac import Principal
from engine.config import settings
from engine.domain import load_domain
from engine.entities import EntityIndex

pack = load_domain(os.environ["DOMAIN_DIR"])
verification.ID_PREFIXES = tuple(pack.domain["verification"]["id_prefixes"])
ROWS = [{"works_in_progress": 412, "works_completed": 1033, "works_delayed": 187, "avg_progress_ongoing": 46.3}]
EE = Principal("ee1", "ee", "divisions", (12,))


def _run(coro):
    return asyncio.get_event_loop().run_until_complete(coro) if False else asyncio.run(coro)


def test_strict_af11(monkeypatch):
    captured = {}

    async def fake_select(sql, params):
        captured["sql"], captured["params"] = sql, params
        return ROWS

    async def lying_llm(system, data, q):
        return "There are 412 works in progress and 2,150 works delayed."

    monkeypatch.setattr(orchestrator, "run_select", fake_select)
    monkeypatch.setattr(orchestrator.llm, "narrate", lying_llm)
    monkeypatch.setattr(settings, "LLM_ENABLED", True)
    res = _run(orchestrator.answer(pack, EntityIndex(), EE, "How many works are behind schedule?"))
    assert res["template"] == "execution.kpi_overview"
    assert res["mode"] == "deterministic" and res["verification"]["status"] == "flagged"
    assert "2,150" not in res["answer"] and "187" in res["answer"]
    assert captured["params"]["_scope_ids"] == [12]


def test_honest_narration_passes(monkeypatch):
    async def fake_select(sql, params):
        return ROWS

    async def honest_llm(system, data, q):
        return "Of AA-approved works, 412 are in progress and 1,033 are completed; 187 are delayed."

    monkeypatch.setattr(orchestrator, "run_select", fake_select)
    monkeypatch.setattr(orchestrator.llm, "narrate", honest_llm)
    monkeypatch.setattr(settings, "LLM_ENABLED", True)
    res = _run(orchestrator.answer(pack, EntityIndex(), EE, "How many works are behind schedule?"))
    assert res["mode"] == "narrated" and res["verification"]["status"] == "verified"


def test_accounts_cannot_reach_execution(monkeypatch):
    async def boom(sql, params):
        raise AssertionError("must not query")

    async def no_choice(q, opts):
        return None

    monkeypatch.setattr(orchestrator, "run_select", boom)
    monkeypatch.setattr(orchestrator.llm, "choose_template", no_choice)
    acc = Principal("a", "accounts", "divisions", (12,))
    res = _run(orchestrator.answer(pack, EntityIndex(), acc, "Which works are delayed?"))
    assert res["template"] is None or not res["template"].startswith("execution")


def test_pending_approvals_digest_respects_rbac(monkeypatch):
    seen = []

    async def fake_select(sql, params):
        seen.append(sql)
        return [{"a": 1}]

    monkeypatch.setattr(orchestrator, "run_select", fake_select)
    monkeypatch.setattr(settings, "LLM_ENABLED", False)
    acc = Principal("a", "accounts", "divisions", (12,))           # billing, tendering, contractor only
    res = _run(orchestrator.answer(pack, EntityIndex(), acc, "What are my pending approvals?"))
    assert res["shape"] == "digest"
    assert {x["module"] for x in res["parts"]} == {"billing"}      # proposal/execution skipped
    ee = Principal("e", "ee", "divisions", (12,))
    res = _run(orchestrator.answer(pack, EntityIndex(), ee, "What are my pending approvals?"))
    assert {x["module"] for x in res["parts"]} == {"proposal", "execution", "billing", "maintenance", "citizen"}
    # module-specific wording goes to the specific template, not the digest
    res = _run(orchestrator.answer(pack, EntityIndex(), ee, "EOT pending verification"))
    assert res["template"] == "execution.eot_pipeline"



def test_hr_denied_to_division_roles():
    from engine.auth.rbac import allowed_modules
    assert "hr" not in allowed_modules(pack.roles, pack.enabled_modules, "ee")
    assert "hr" in allowed_modules(pack.roles, pack.enabled_modules, "dcw")
