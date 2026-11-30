# backend/engine/orchestrator.py
# question → (RBAC) → template routing → SQL in code → AF-11-verified narration
#
#   1. definition questions answered from the glossary
#   2. deterministic routing (glossary + keywords), restricted to modules the
#      user may access; small-model fallback picks from a shortlist only
#   3. template rendered with scope + filters as BOUND params, run read-only
#   4. small model narrates the computed block; AF-11 verifies every figure.
#      strict mode: an unverified narration is replaced by the deterministic
#      answer (numbers straight from code), so no unverified figure is shown.
from __future__ import annotations

import logging

from engine import verification
from engine.auth.rbac import AccessDenied, Principal, allowed_modules, check_module
from engine.config import settings
from engine import demo
from engine.db import run_select
from engine.domain import DomainPack, Template
from engine.entities import EntityIndex
from engine.formatting import data_block, deterministic_answer
from engine.llm import client as llm
from engine.routing import definition_answer, is_confident, matched_terms, rank
from engine.sqlbuild import render

log = logging.getLogger("iwamis.orchestrator")


def scope_label(p: Principal, labels: dict) -> str:
    base = "all divisions" if p.scope_level == "state" else f"your {len(p.scope_ids)} assigned division(s)"
    if settings.DATA_MODE == "demo":
        base += " — DEMO sample data"
    extra = ", ".join(f"{k}: {v}" for k, v in labels.items())
    return f"{base}{' — ' + extra if extra else ''}"


async def run_template(pack: DomainPack, t: Template, p: Principal, params: dict) -> list[dict]:
    check_module(pack.roles, pack.enabled_modules, p, t.module)
    sql, bound = render(t, p, params)          # RBAC/scope enforced in both modes
    if settings.DATA_MODE == "demo":
        return demo.rows_for(t, p, params)
    return await run_select(sql, bound)


async def _narrate_verified(pack: DomainPack, result: dict, block: str, computed: str, question: str) -> dict:
    """Small model narrates the computed block; AF-11 checks every figure."""
    if not settings.LLM_ENABLED:
        return {**result, "answer": computed, "mode": "deterministic",
                "verification": {"status": "computed", "note": "Figures computed directly from WAMIS data."}}
    try:
        narr = await llm.narrate(pack.domain["narration"]["system_prompt"], block, question)
    except Exception as e:
        log.warning(f"narration failed, using computed answer: {e}")
        return {**result, "answer": computed, "mode": "deterministic",
                "verification": {"status": "computed", "note": "LLM unavailable — figures computed directly."}}
    vr = verification.verify_answer(narr, block)
    vmode = pack.domain.get("verification", {}).get("mode", "strict")
    if vr.status == "flagged" and vmode == "strict":
        return {**result, "answer": computed, "mode": "deterministic",
                "verification": {**vr.to_dict(), "note": vr.note + " The narration was withheld; "
                                 "the figures shown are computed directly from WAMIS data."}}
    if vr.status == "flagged":
        narr += f"\n\n⚠ VERIFICATION — {vr.note}"
    return {**result, "answer": narr, "mode": "narrated", "verification": vr.to_dict()}


def _pick_digest(pack: DomainPack, question: str):
    terms = set(matched_terms(pack, question))
    for name, dg in (pack.domain.get("digests") or {}).items():
        if terms & set(dg.get("trigger_terms", [])) and not terms & set(dg.get("unless_terms", [])):
            return name, dg
    return None, None


async def run_digest(pack: DomainPack, p: Principal, name: str, dg: dict, question: str, labels: dict, params: dict) -> dict:
    mods = allowed_modules(pack.roles, pack.enabled_modules, p.role)
    sl = scope_label(p, labels)
    parts, blocks, lines = [], [], []
    for tid in dg["templates"]:
        t = pack.templates[tid]
        if t.module not in mods:
            continue
        try:
            rows = await run_template(pack, t, p, params)
        except AccessDenied:
            continue
        parts.append({"template": t.id, "title": t.title, "module": t.module, "rows": rows,
                      "labels": t.labels, "shape": t.shape})
        blocks.append(data_block(t, rows, sl))
        lines.append("• " + deterministic_answer(t, rows, sl).replace(f" (Scope: {sl}.)", ""))
    base = {"question": question, "template": f"digest.{name}", "title": dg.get("title", name),
            "module": None, "rows": [], "shape": "digest", "parts": parts, "entities": labels,
            "scope": sl, "suggestions": [], "labels": {}}
    if not parts:
        return {**base, "answer": "None of the approval workflows are available to your role.",
                "mode": "denied", "verification": None}
    computed = f"{dg.get('title', name)} ({sl}):\n" + "\n".join(lines)
    return await _narrate_verified(pack, base, "\n\n".join(blocks), computed, question)


async def answer(pack: DomainPack, entities: EntityIndex, p: Principal, question: str,
                 module_hint: str | None = None) -> dict:
    mods = allowed_modules(pack.roles, pack.enabled_modules, p.role)
    base = {"question": question, "template": None, "rows": [], "shape": None,
            "verification": None, "mode": "none", "entities": {}, "suggestions": []}

    d = definition_answer(pack, question)
    if d:
        return {**base, "answer": d, "mode": "glossary"}

    dname, dg = _pick_digest(pack, question)
    if dg:
        params, labels = entities.extract(question)
        return await run_digest(pack, p, dname, dg, question, labels, params)

    cands = rank(pack, question, mods, module_hint)
    chosen: Template | None = cands[0].template if is_confident(cands) else None
    if not chosen and cands and settings.LLM_ENABLED:
        tid = await llm.choose_template(question, [(c.template.id, c.template.title) for c in cands[:5]])
        chosen = pack.templates.get(tid) if tid else None
    if not chosen:
        pool = [c.template for c in cands[:4]] or [t for t in pack.templates.values() if t.module in mods][:6]
        return {**base, "answer": "I couldn't match that to one of the analyses you have access to. "
                                  "Try one of these, or rephrase:",
                "mode": "clarify", "suggestions": [{"id": t.id, "title": t.title, "module": t.module} for t in pool]}

    params, labels = entities.extract(question)
    try:
        rows = await run_template(pack, chosen, p, params)
    except AccessDenied as e:
        return {**base, "answer": f"Access denied: {e}", "mode": "denied", "template": chosen.id}

    sl = scope_label(p, labels)
    computed = deterministic_answer(chosen, rows, sl)
    block = data_block(chosen, rows, sl, pack.domain.get("narration", {}).get("max_rows_in_prompt", 15))
    result = {**base, "template": chosen.id, "title": chosen.title, "module": chosen.module,
              "rows": rows, "shape": chosen.shape, "labels": chosen.labels, "entities": labels,
              "scope": sl}

    if not rows:
        return {**result, "answer": computed, "mode": "deterministic",
                "verification": {"status": "computed", "note": "Figures computed directly from WAMIS data."}}
    return await _narrate_verified(pack, result, block, computed, question)
