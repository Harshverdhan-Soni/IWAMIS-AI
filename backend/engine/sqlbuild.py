# backend/engine/sqlbuild.py
# Renders a validated template into (sql, params). Values are ALWAYS bound
# parameters — user text is never concatenated into SQL. Filter fragments
# come only from the reviewed template YAML.
from __future__ import annotations

import re

from engine.auth.rbac import Principal, scope_clause
from engine.domain import PLACEHOLDER_RE, Template

MAX_LIMIT = 200
MAP_LIMIT = 3000          # map layers plot points (coordinates only), so a larger cap applies
FY_RE = re.compile(r"^(20\d{2})-(\d{2})$")
ASSET_TYPES = ("road", "bridge", "building")
ID_FILTERS = ("division", "district", "scheme", "road_category", "contractor_class", "project")


def clean_params(params: dict | None) -> dict:
    """Type-check filter values before they are bound. Unknown or malformed
    values are dropped (fail-closed: an invalid filter never widens or breaks
    a query, it is simply not applied)."""
    out: dict = {}
    for k, v in (params or {}).items():
        if v is None or v == "":
            continue
        if k in ID_FILTERS or k == "limit":
            try:
                out[k] = int(v)
            except (TypeError, ValueError):
                continue
        elif k == "fy":
            m = FY_RE.match(str(v).strip())
            if m and int(m.group(2)) == (int(m.group(1)) + 1) % 100:
                out[k] = f"{m.group(1)}-{m.group(2)}"
        elif k == "asset_type":
            if str(v).lower() in ASSET_TYPES:
                out[k] = str(v).lower()
        else:
            out[k] = str(v)[:100]
    return out


def _filters_sql(fragments: dict, params: dict) -> str:
    parts = [f"AND ({frag})" for name, frag in fragments.items() if params.get(name) is not None]
    return " ".join(parts)


def _parse_inline(spec: str) -> dict:
    out = {}
    for item in spec.split(";"):
        if "=" in item:
            k, frag = item.split("=", 1)
            out[k.strip()] = frag.strip()
    return out


def render(t: Template, p: Principal, params: dict | None = None) -> tuple[str, dict]:
    params = {k: v for k, v in clean_params(params).items() if k in t.filters or k == "limit"}
    bound: dict = {}

    def repl(m):
        kind, arg = m.group(1), m.group(2)
        if kind == "scope":
            frag, sp = scope_clause(t.scope, p, column=arg)
            bound.update(sp)
            return frag
        frags = _parse_inline(arg) if arg else t.filters
        return _filters_sql(frags, params)

    sql = PLACEHOLDER_RE.sub(repl, t.sql)
    for name in t.filters:
        if params.get(name) is not None:
            bound[name] = params[name]
    if ":limit" in sql:
        lim = params.get("limit") or t.default_limit
        cap = MAP_LIMIT if (t.chart or {}).get("type") == "map" else MAX_LIMIT
        bound["limit"] = max(1, min(int(lim), cap))
    return sql, bound
