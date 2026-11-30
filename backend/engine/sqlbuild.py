# backend/engine/sqlbuild.py
# Renders a validated template into (sql, params). Values are ALWAYS bound
# parameters — user text is never concatenated into SQL. Filter fragments
# come only from the reviewed template YAML.
from __future__ import annotations

from engine.auth.rbac import Principal, scope_clause
from engine.domain import PLACEHOLDER_RE, Template

MAX_LIMIT = 200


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
    params = {k: v for k, v in (params or {}).items() if k in t.filters or k == "limit"}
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
        bound["limit"] = max(1, min(int(lim), MAX_LIMIT))
    return sql, bound
