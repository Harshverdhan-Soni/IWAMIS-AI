# Every suggested question shown in a module must be answered from THAT module
# (never a dead end / clarification), for a role that can see the module.
import asyncio
import os

import pytest

from engine import orchestrator
from engine.auth.rbac import Principal
from engine.config import settings
from engine.domain import load_domain
from engine.entities import EntityIndex

pack = load_domain(os.environ["DOMAIN_DIR"])
DCW = Principal("d", "dcw", "state")


def _ask(q, module):
    return asyncio.run(orchestrator.answer(pack, EntityIndex(), DCW, q, module))


@pytest.mark.parametrize("mid,sg", [(m["id"], s) for m in pack.enabled_modules for s in m.get("suggestions", [])])
def test_module_suggestion_answers_from_its_module(monkeypatch, mid, sg):
    monkeypatch.setattr(settings, "DATA_MODE", "demo")
    monkeypatch.setattr(settings, "LLM_ENABLED", False)
    r = _ask(sg["q"], mid)
    assert r["mode"] not in ("clarify", "denied", "none"), (mid, sg, r.get("answer"))
    assert r.get("module") == mid, (mid, sg["q"], r.get("template"))


def test_every_module_has_suggestions():
    for m in pack.enabled_modules:
        assert 3 <= len(m.get("suggestions", [])) <= 6, m["id"]


def test_home_suggestions_answer(monkeypatch):
    monkeypatch.setattr(settings, "DATA_MODE", "demo")
    monkeypatch.setattr(settings, "LLM_ENABLED", False)
    for sg in pack.domain["home_suggestions"]:
        r = _ask(sg["q"], None)
        assert r["mode"] not in ("clarify", "denied", "none"), sg
