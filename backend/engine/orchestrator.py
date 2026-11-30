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
from engine.formatting import data_block, deterministic_answer, fmt as _fmt
from engine import forecast as fcast
from engine.llm import client as llm
from engine.routing import definition_answer, is_confident, matched_terms, rank
from engine.sqlbuild import render

log = logging.getLogger("iwamis.orchestrator")


def scope_label(p: Principal, labels: dict) -> str:
    base = "all divisions" if p.scope_level == "state" else f"your {len(p.scope_ids)} assigned division(s)"
    if settings.DATA_MODE == "demo" and settings.SHOW_DATA_NOTICE:
        base += " — sample data"
    extra = ", ".join(f"{k}: {v}" for k, v in labels.items())
    return f"{base}{' — ' + extra if extra else ''}"


async def run_template(pack: DomainPack, t: Template, p: Principal, params: dict) -> list[dict]:
    check_module(pack.roles, pack.enabled_modules, p, t.module)
    sql, bound = render(t, p, params)          # RBAC/scope enforced in both modes
    if settings.DATA_MODE == "demo":
        demo._PACK_TEMPLATES = pack.templates          # lets sample cards stay consistent with each other
        return demo.rows_for(t, p, params)
    return await run_select(sql, bound)


async def _narrate_verified(pack: DomainPack, result: dict, block: str, computed: str, question: str) -> dict:
    """Small model narrates the computed block; AF-11 checks every figure."""
    if not settings.LLM_ENABLED:
        return {**result, "answer": computed, "mode": "deterministic",
                "verification": {"status": "computed", "note": "Figures computed directly from the data."}}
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
                                 "the figures shown are computed directly from the data."}}
    if vr.status == "flagged":
        narr += f"\n\n⚠ VERIFICATION — {vr.note}"
    return {**result, "answer": narr, "mode": "narrated", "verification": vr.to_dict()}


async def compute_forecast(pack: DomainPack, t: Template, p: Principal, params: dict | None = None) -> dict:
    """History via the (RBAC-checked) template → forecast + advice, all in code."""
    spec = t.forecast or {}
    q = {**(params or {}), "limit": spec.get("history", 48)}
    rows = await run_template(pack, t, p, q)
    pts = [(r["month"], r.get(spec["value"]) or 0) for r in rows if r.get("month")]
    fc = fcast.forecast(pts, horizon=spec.get("horizon", 6), integer=spec.get("integer", True))
    out = fc.to_dict()
    out.update({"template": t.id, "title": t.title, "module": t.module, "series": spec.get("series", t.title),
                "good_direction": spec.get("good_direction", "up"),
                "value_label": t.labels.get(spec["value"], spec["value"].replace("_", " ")),
                "advice": fcast.advice(fc, spec, _fmt), "scope": scope_label(p, {})})
    return out


def _forecast_block(f: dict) -> str:
    if not f["ok"]:
        return f"FORECAST: {f['series']}\n{f['reason']}"
    m = f["metrics"]
    lines = [f"FORECAST: {f['series']} (method: {f['method']}; from last month in data {m['last_month_in_data']})",
             f"- Last 6 months total: {_fmt(m['last_6_total'])}",
             f"- Next 6 months forecast total: {_fmt(m['next_6_total'])}",
             f"- Change vs last 6 months: {m['change_pct']:.1f}%" if m["change_pct"] is not None else "",
             f"- Change vs same months last year: {m['yoy_change_pct']:.1f}%" if m["yoy_change_pct"] is not None else "",
             f"- Backtested accuracy: {f['accuracy_pct']:.1f}%" if f["accuracy_pct"] is not None else "",
             f"- Lowest month: {m['low_month']}; highest month: {m['peak_month']}"]
    lines += [f"- {fcast.month_name(x['month'])}: {_fmt(x['value'])} (80% range {_fmt(x['lo'])}–{_fmt(x['hi'])})" for x in f["points"]]
    return "\n".join(l for l in lines if l)


async def answer_forecast(pack: DomainPack, p: Principal, question: str, cands: list, params: dict, labels: dict) -> dict | None:
    t = next((c.template for c in cands if c.template.forecast), None)
    if not t:
        mods = allowed_modules(pack.roles, pack.enabled_modules, p.role)
        pool = [x for x in pack.templates.values() if x.forecast and x.module in mods]
        if not pool:
            return None
        return {"question": question, "answer": "I can forecast these series for you — pick one:", "mode": "clarify",
                "template": None, "rows": [], "shape": None, "verification": None, "entities": {},
                "suggestions": [{"id": x.id, "title": f"Forecast: {x.forecast.get('series', x.title)}", "module": x.module} for x in pool]}
    f = await compute_forecast(pack, t, p, params)
    if not f["ok"]:
        computed = f"Not enough history to forecast {f['series']}: {f['reason']}"
    else:
        m = f["metrics"]
        hc = m["headline_change_pct"]
        ch = f" ({'+' if hc > 0 else ''}{hc:.1f}% vs {m['basis']})" if hc is not None else ""
        acc = f" Backtested accuracy: {f['accuracy_pct']:.1f}%." if f["accuracy_pct"] is not None else ""
        computed = (f"Forecast of {f['series']} for the 6 months after {fcast.month_name(m['last_month_in_data'])}: "
                    f"{_fmt(m['next_6_total'])} in total{ch}. Lowest month {m['low_month']}, highest {m['peak_month']}.{acc}"
                    + ("\n\nSuggested measures (for officer decision):\n" + "\n".join("• " + a for a in f["advice"]) if f["advice"] else ""))
    result = {"question": question, "template": t.id, "title": f"Forecast — {f['series']}", "module": t.module,
              "rows": [], "shape": "forecast", "forecast": f, "entities": labels, "scope": f["scope"],
              "suggestions": [], "labels": {}}
    if not f["ok"]:
        return {**result, "answer": computed, "mode": "deterministic", "verification": None}
    return await _narrate_verified(pack, result, _forecast_block(f), computed, question)


def _pick_digest(pack: DomainPack, question: str, module_hint: str | None = None):
    terms = set(matched_terms(pack, question))
    # Inside a module that has its own workflow stages, "pending" means that module's workflow.
    if module_hint and any(t.module == module_hint and "approval_pipeline" in t.terms for t in pack.templates.values()):
        return None, None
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
                      "labels": t.labels, "shape": t.shape, "chart": t.chart})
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

    tres = await _maybe_trace(pack, p, question, base)
    if tres:
        return tres

    dname, dg = _pick_digest(pack, question, module_hint)
    if dg:
        params, labels = entities.extract(question)
        return await run_digest(pack, p, dname, dg, question, labels, params)

    cands = rank(pack, question, mods, module_hint)
    if "forecast" in matched_terms(pack, question):
        params, labels = entities.extract(question)
        fres = await answer_forecast(pack, p, question, cands, params, labels)
        if fres:
            return fres
    chosen: Template | None = cands[0].template if is_confident(cands) else None
    if not chosen and cands and settings.LLM_ENABLED:
        tid = await llm.choose_template(question, [(c.template.id, c.template.title) for c in cands[:5]])
        chosen = pack.templates.get(tid) if tid else None
    if not chosen:
        pool = [c.template for c in cands[:4]] or [t for t in pack.templates.values() if t.module in mods and not t.hidden][:6]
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
              "rows": rows, "shape": chosen.shape, "labels": chosen.labels, "chart": chosen.chart, "entities": labels,
              "scope": sl}

    if not rows:
        return {**result, "answer": computed, "mode": "deterministic",
                "verification": {"status": "computed", "note": "Figures computed directly from the data."}}
    return await _narrate_verified(pack, result, block, computed, question)


async def _maybe_trace(pack: DomainPack, p: Principal, question: str, base: dict) -> dict | None:
    """'trace work 1050' / 'track Kathua–Basohli road' → Work Trace (a page, not a narration)."""
    from engine import trace
    is_trace, pid, words = trace.parse(question)
    if not is_trace or not trace.available(pack, p) or (not pid and len(words) < 3):
        return None
    if pid:
        tr = await trace.full(pack, p, pid)
        if not tr:
            return {**base, "mode": "deterministic", "answer": f"No work with ID {pid} was found within your scope."}
        o = tr["overview"]
        done = [s["title"] for s in tr["sections"] if s["status"] == "ok" and s["rows"]]
        return {**base, "mode": "trace", "shape": "trace", "title": "Work Trace", "trace": {"project_id": pid, "title": o.get("project_title")},
                "scope": tr["scope"],
                "answer": f"Work {pid} — {o.get('project_title')} ({o.get('division_name')}). "
                          f"Physical progress {_fmt(o.get('progress_pct'))}%. "
                          + (f"Records found: {', '.join(done)}." if done else "No tender, inspection or bill records yet.")
                          + " Open the Work Trace for the full timeline.",
                "verification": {"status": "computed", "note": "Figures computed directly from the data."}}
    rows = await trace.search(pack, p, words, limit=8)
    if not rows:
        return {**base, "mode": "deterministic", "answer": f"No work matching “{words}” was found within your scope."}
    return {**base, "mode": "trace_pick", "shape": "trace_pick", "title": "Work Trace — pick a work",
            "answer": f"{len(rows)} work(s) match “{words}”. Pick one to open its trace:",
            "works": [{"project_id": r["project_id"], "title": r["project_title"], "division": r.get("division_name")} for r in rows]}
