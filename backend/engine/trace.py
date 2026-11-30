# backend/engine/trace.py
# Work Trace — one work's journey across modules. Every section is an ordinary
# (hidden) template run through run_template, so RBAC, division scope and
# template validation apply exactly as everywhere else; a section whose module
# the role cannot open is listed as "not available to your role", never run.
from __future__ import annotations

import re

from engine.auth.rbac import AccessDenied, Principal, allowed_modules
from engine.domain import DomainPack

ID_RE = re.compile(r"(?<![\d-])(\d{3,9})(?![\d-])")
STRONG_RE = re.compile(r"\b(trace|360)\b", re.I)                    # "trace <title words>" searches by title
WEAK_RE = re.compile(r"\b(track|tracking|history of|full history|everything about|journey of|status of (?:work|project))\b", re.I)  # needs an id
STRIP = re.compile(r"\b(trace|track|tracking|the|works?|projects?|history|of|full|everything|about|show|me|give|360|view|journey|status|id|no|please|for|a|open)\b|\b20\d{2}\s*[-/]\s*\d{2}\b|[#?]", re.I)


def _cfg(pack: DomainPack) -> dict:
    return pack.domain.get("trace") or {}


def _first_allowed(pack: DomainPack, p: Principal, ids: list[str]):
    mods = allowed_modules(pack.roles, pack.enabled_modules, p.role)
    return next((pack.templates[i] for i in ids if pack.templates[i].module in mods), None)


def available(pack: DomainPack, p: Principal) -> bool:
    return _first_allowed(pack, p, _cfg(pack).get("overview", [])) is not None


def clean_query(q: str) -> str:
    return re.sub(r"[%_\\\\]", " ", q or "").strip()[:80]


async def search(pack: DomainPack, p: Principal, q: str = "", project: int | None = None, limit: int = 15) -> list[dict]:
    from engine.orchestrator import run_template
    t = _first_allowed(pack, p, _cfg(pack).get("search", []))
    if not t:
        raise AccessDenied("Work Trace is not available to your role")
    params = {"limit": limit}
    if project:
        params["project"] = project
    else:
        # every word must occur in the title (up to the 3 longest words), so word order does not matter
        words = sorted({w for w in re.split(r"[\s,–\-/&()]+", clean_query(q)) if len(w) >= 2}, key=len, reverse=True)[:3]
        if not words:
            return []
        params.update({f"q{i + 1}": w for i, w in enumerate(words)})
    return await run_template(pack, t, p, params)


async def full(pack: DomainPack, p: Principal, project: int) -> dict | None:
    """Overview + every section. None when the work does not exist or is outside the user's scope."""
    from engine.orchestrator import run_template, scope_label
    cfg = _cfg(pack)
    ov_t = _first_allowed(pack, p, cfg.get("overview", []))
    if not ov_t:
        raise AccessDenied("Work Trace is not available to your role")
    ov = await run_template(pack, ov_t, p, {"project": project, "limit": 1})
    if not ov:
        return None
    mods = allowed_modules(pack.roles, pack.enabled_modules, p.role)
    sections = []
    for tid in cfg.get("sections", []):
        t = pack.templates[tid]
        mod = pack.module(t.module) or {}
        base = {"id": t.id, "group": t.group, "title": t.title, "module": t.module,
                "module_name": mod.get("menu_label") or mod.get("name"), "labels": t.labels}
        if t.module not in mods:
            sections.append({**base, "rows": [], "status": "not_permitted"})
            continue
        try:
            rows = await run_template(pack, t, p, {"project": project})
            sections.append({**base, "rows": rows, "status": "ok"})
        except AccessDenied:
            sections.append({**base, "rows": [], "status": "not_permitted"})
    return {"project_id": project, "overview": ov[0], "overview_labels": ov_t.labels,
            "sections": sections, "scope": scope_label(p, {})}


def parse(question: str) -> tuple[bool, int | None, str]:
    """(is_trace_question, work id if given, leftover title words)."""
    strong, weak = bool(STRONG_RE.search(question or "")), bool(WEAK_RE.search(question or ""))
    m = ID_RE.search(question or "")
    pid = int(m.group(1)) if m else None
    if not strong and not (weak and pid):
        return False, None, ""
    words = re.sub(r"\s+", " ", STRIP.sub(" ", re.sub(r"\d{3,9}", " ", question))).strip(" ?.,:-")
    return True, pid, words
