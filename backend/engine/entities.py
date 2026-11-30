# backend/engine/entities.py
# Recognises named entities (division, district, scheme…) and simple params
# (financial year, "top N") in a question. Entity values are loaded from the
# data DB at startup using the domain pack's schema_map.entities.
from __future__ import annotations

import logging
import re

from engine.db import run_select

log = logging.getLogger("iwamis.entities")
_WORD = re.compile(r"[a-z0-9&]+")
FY_RE = re.compile(r"\b(20\d{2})\s*[-/–]\s*(\d{2}|20\d{2})\b")
TOPN_RE = re.compile(r"\b(?:top|first|last)\s+(\d{1,3})\b")


def _tokens(s: str, stop: set) -> list[str]:
    return [w for w in _WORD.findall((s or "").lower()) if w not in stop and len(w) > 2]


class EntityIndex:
    def __init__(self, stopwords: list[str] | None = None):
        self.stop = set(stopwords or [])
        self.values: dict[str, list[tuple]] = {}     # entity -> [(id, name, tokens)]

    def add(self, entity: str, rows: list[tuple]) -> None:
        self.values[entity] = [(i, n, _tokens(n, self.stop)) for i, n in rows if n and _tokens(n, self.stop)]

    async def load(self, entities_cfg: dict) -> None:
        from engine.config import settings
        if settings.DATA_MODE == "demo":
            from engine.demo import entity_values
            for name, rows in entity_values().items():
                self.add(name, rows)
            log.info("entities: demo values loaded")
            return
        for name, cfg in (entities_cfg or {}).items():
            sql = f"SELECT {cfg['id']} AS id, {cfg['name']} AS name FROM {cfg['table']}"  # identifiers from reviewed YAML
            try:
                rows = await run_select(sql, {})
                self.add(name, [(r["id"], r["name"]) for r in rows])
                log.info(f"entities: {name} = {len(self.values[name])} values")
            except Exception as e:
                log.warning(f"entities: could not load {name}: {e}")
                self.values[name] = []

    def extract(self, question: str) -> tuple[dict, dict]:
        """Return (params, labels). A value matches when ALL its distinctive
        tokens occur in the question; the longest match per entity wins."""
        qtok = set(_tokens(question, self.stop))
        params, labels = {}, {}
        for entity, vals in self.values.items():
            best = None
            for vid, name, toks in vals:
                if toks and all(t in qtok for t in toks):
                    if best is None or len(toks) > len(best[2]):
                        best = (vid, name, toks)
            if best:
                params[entity], labels[entity] = best[0], best[1]
        q = question.lower()
        m = FY_RE.search(q)
        if m:
            a, b = m.group(1), m.group(2)
            params["fy"] = f"{a}-{b[-2:]}"
            labels["fy"] = params["fy"]
        m = TOPN_RE.search(q)
        if m:
            params["limit"] = int(m.group(1))
        return params, labels
