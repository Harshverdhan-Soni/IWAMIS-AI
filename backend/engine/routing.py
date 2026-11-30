# backend/engine/routing.py
# Deterministic question → template routing using the glossary (semantic
# layer) and template keywords. No LLM involved; the LLM is only a fallback
# chooser among the top candidates (see orchestrator).
from __future__ import annotations

import re
from dataclasses import dataclass

from engine.domain import DomainPack, Template

LIST_WORDS = ("which", "whose", "list", "show", "name the", "top", "worst", "highest", "lowest", "most", "recent")
BREAKDOWN_RE = re.compile(r"\b(by|wise|distribution|breakdown|split|per)\b", re.I)
STAGE_RE = re.compile(r"\b(stage|stages|status|pending)\b", re.I)
COUNT_WORDS = ("how many", "number of", "count", "total", "how much", "summary", "overview")
DEFINE_RE = re.compile(r"^\s*(what is|what's|what does|define|meaning of|explain the term)\b", re.I)


def _has(phrase: str, q: str) -> bool:
    """Whole-phrase match, tolerant of simple plurals (opening/openings, grade/grades)."""
    return re.search(r"(?<![a-z0-9])" + re.escape(phrase.lower()) + r"(?:s|es)?(?![a-z0-9])", q) is not None


@dataclass
class Candidate:
    template: Template
    score: float
    matched_terms: list


def matched_terms(pack: DomainPack, q: str) -> list[str]:
    ql = q.lower()
    out = []
    for term, spec in (pack.glossary.get("terms") or {}).items():
        if any(_has(s, ql) for s in spec.get("synonyms", [])):
            out.append(term)
    return out


def rank(pack: DomainPack, question: str, allowed_modules: list[str],
         module_hint: str | None = None) -> list[Candidate]:
    ql = question.lower()
    terms = set(matched_terms(pack, ql))
    wants_list = any(_has(w, ql) for w in LIST_WORDS)
    wants_count = any(_has(w, ql) for w in COUNT_WORDS)
    wants_breakdown = bool(BREAKDOWN_RE.search(ql)) and not wants_count
    wants_stage = bool(STAGE_RE.search(ql))
    cands = []
    for t in pack.templates.values():
        if t.hidden:
            continue
        if t.module not in allowed_modules:
            continue
        term_hits = [x for x in t.terms if x in terms]
        kw_hits = [k for k in t.keywords if _has(k, ql)]
        gl = pack.glossary.get("terms") or {}
        score = sum(gl[x].get("weight", 3) for x in term_hits) + 2 * len(kw_hits)
        if score == 0:
            continue
        mod = pack.module(t.module) or {}
        if module_hint and t.module == module_hint:
            score += 2
        if any(_has(w, ql) for w in mod.get("name", "").lower().split() if len(w) > 4):
            score += 1
        if "forecast" in terms and t.forecast:     # forecasting question → forecastable series
            score += 5
        if t.shape == "table" and wants_list:
            score += 2
        if wants_breakdown and t.shape == "table" and not (t.chart or {}).get("type") == "line":
            score += 2                                   # "by scheme", "class wise", "grade distribution"
        if wants_stage and (t.chart or {}).get("type") == "segments":
            score += 2                                   # "stage", "pending", "status" → workflow stage bar
        if t.shape == "scalar" and wants_count:
            score += 2
        elif t.shape == "scalar" and not wants_list and not wants_breakdown:
            score += 1
        cands.append(Candidate(t, score, term_hits))
    cands.sort(key=lambda c: (-c.score, c.template.id))
    return cands


def is_confident(cands: list[Candidate]) -> bool:
    if not cands or cands[0].score < 4:
        return False
    return len(cands) == 1 or cands[0].score - cands[1].score >= 2


def definition_answer(pack: DomainPack, question: str) -> str | None:
    if not DEFINE_RE.search(question):
        return None
    terms = matched_terms(pack, question)
    if not terms:
        return None
    spec = pack.glossary["terms"][terms[0]]
    note = "" if spec.get("status") == "confirmed" else " (working definition — to be confirmed with PWD)"
    unit = f" Unit: {spec['unit']}." if spec.get("unit") else ""
    return f"**{terms[0].replace('_', ' ').upper()}** — {spec['definition'].strip()}{unit}{note}"
