# backend/engine/domain.py
# Loads and VALIDATES a domain pack. Validation is fail-closed: a template that
# is not a single SELECT, reads a table outside the allowlist, selects a
# denylisted (PII) column, or names a column absent from the schema snapshot
# makes startup fail (and CI fail) instead of reaching users.
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

PLACEHOLDER_RE = re.compile(r"\{\{(scope|filters)(?::([^}]*))?\}\}")
TABLE_RE = re.compile(r"\b(?:FROM|JOIN)\s+([a-z_][a-z0-9_]*\.[a-z_][a-z0-9_]*)(?:\s+(?:AS\s+)?([a-z_][a-z0-9_]*))?", re.I)
COLREF_RE = re.compile(r"\b([a-z_][a-z0-9_]*)\.([a-z_][a-z0-9_]*)\b", re.I)
FORBIDDEN_RE = re.compile(r"\b(insert|update|delete|drop|alter|create|grant|revoke|truncate|copy|"
                          r"execute|call|do|vacuum|set|reset|lock|pg_sleep|pg_read|lo_import|dblink)\b", re.I)
AMOUNT_COL_RE = re.compile(r"(amount|_cost$|^cost$|_cost_|bill_value|allocation$|expenditure$)", re.I)
SQL_KEYWORDS_AFTER_TABLE = {"where", "on", "left", "right", "inner", "join", "group", "order",
                            "limit", "full", "cross", "union", "having"}


@dataclass
class Template:
    id: str
    module: str
    title: str
    sql: str
    scope: dict
    filters: dict = field(default_factory=dict)
    shape: str = "scalar"
    kpi: bool = False
    terms: list = field(default_factory=list)
    keywords: list = field(default_factory=list)
    labels: dict = field(default_factory=dict)
    answer: str = ""
    default_limit: int = 20
    chart: dict | None = None      # {type: hbar|line|segments, label/x, value, parts, unit}
    featured: bool = False         # shown in the module's "Visual analytics" section
    forecast: dict | None = None   # {value, integer, series, advice{decline,rise,stable,seasonal}}
    hidden: bool = False           # used by a page (e.g. Work Trace) — not listed or routed in chat
    group: str | None = None       # Work Trace section key


@dataclass
class DomainPack:
    root: Path
    domain: dict
    modules: list
    roles: dict
    schema_map: dict
    glossary: dict
    templates: dict            # id -> Template
    snapshot: dict             # "schema.table" -> [columns]

    # ── convenience ──────────────────────────────────────────────
    @property
    def enabled_modules(self) -> list:
        return [m for m in self.modules if m.get("enabled")]

    def module(self, mid: str) -> dict | None:
        return next((m for m in self.modules if m["id"] == mid), None)

    def templates_for(self, module_id: str, include_hidden: bool = False) -> list:
        return [t for t in self.templates.values() if t.module == module_id and (include_hidden or not t.hidden)]


def _load_yaml(p: Path) -> Any:
    with open(p, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _strip_placeholders(sql: str) -> str:
    return PLACEHOLDER_RE.sub(" ", sql)


def output_columns(sql: str) -> list[str]:
    """Column aliases of the top-level SELECT list (used for chart validation + demo data)."""
    m = re.search(r"\bselect\b(.*?)\bfrom\b(?![^()]*\))", sql, re.I | re.S)
    body = m.group(1) if m else ""
    items, depth, cur = [], 0, ""
    for ch in body:
        depth += ch == "("
        depth -= ch == ")"
        if ch == "," and depth == 0:
            items.append(cur)
            cur = ""
        else:
            cur += ch
    items.append(cur)
    cols = []
    for it in items:
        it = it.strip()
        if not it:
            continue
        a = re.search(r"\bas\s+([a-z_][a-z0-9_]*)\s*$", it, re.I)
        cols.append(a.group(1) if a else re.split(r"[.\s]", it)[-1])
    return cols


def validate_chart(t: Template) -> list[str]:
    c = t.chart
    if not c:
        return [] if not t.featured else ["featured template needs a chart"]
    kind = c.get("type")
    if kind == "segments":
        if t.shape != "scalar":
            return ["segments chart needs a scalar template"]
        missing = [x for x in c.get("parts", []) if x not in t.labels]
        return [f"chart part not in labels: {missing}"] if missing or not c.get("parts") else []
    if kind in ("hbar", "line"):
        if t.shape != "table":
            return [f"{kind} chart needs a table template"]
        cols = output_columns(t.sql)
        key = c.get("label") if kind == "hbar" else c.get("x")
        errs = []
        if key not in cols:
            errs.append(f"chart {'label' if kind == 'hbar' else 'x'} '{key}' not an output column")
        if c.get("value") not in cols:
            errs.append(f"chart value '{c.get('value')}' not an output column")
        return errs
    if kind == "map":           # points on the GIS map
        if t.shape != "table":
            return ["map chart needs a table template"]
        cols = output_columns(t.sql)
        return [f"map chart {k} '{c.get(k)}' not an output column" for k in ("lat", "lng", "label") if c.get(k) not in cols] + \
               ([f"map chart size '{c['size']}' not an output column"] if c.get("size") and c["size"] not in cols else [])
    if kind == "columns":       # grouped vertical bars, 2–3 series sharing one unit (e.g. budget vs spend)
        if t.shape != "table":
            return ["columns chart needs a table template"]
        cols = output_columns(t.sql)
        errs = [] if c.get("x") in cols else [f"chart x '{c.get('x')}' not an output column"]
        series = c.get("series") or []
        if not 2 <= len(series) <= 3:
            errs.append("columns chart needs 2–3 series")
        errs += [f"chart series '{s}' not an output column" for s in series if s not in cols]
        return errs
    return [f"unknown chart type {kind}"]


def validate_forecast(t: Template) -> list[str]:
    f = t.forecast
    if not f:
        return []
    cols = output_columns(t.sql)
    errs = []
    if t.shape != "table" or not cols or cols[0] != "month":
        errs.append("forecast needs a monthly table template whose first column is 'month'")
    if f.get("value") not in cols:
        errs.append(f"forecast value '{f.get('value')}' not an output column")
    if f.get("good_direction", "up") not in ("up", "down", "neutral"):
        errs.append("good_direction must be up|down|neutral")
    for k in (f.get("advice") or {}):
        if k not in ("decline", "rise", "stable", "seasonal"):
            errs.append(f"unknown advice rule {k}")
    return errs


def validate_template(t: Template, schema_map: dict, snapshot: dict) -> list[str]:
    """Return a list of problems (empty = valid)."""
    errs: list[str] = []
    body = _strip_placeholders(t.sql)
    # inline filter fragments are part of the SQL too
    frag_text = " ".join(t.filters.values())
    for m in PLACEHOLDER_RE.finditer(t.sql):
        if m.group(1) == "filters" and m.group(2):
            frag_text += " " + m.group(2).replace(";", " ").replace("=", " = ")
    full = body + " " + frag_text

    stripped = body.strip().lower()
    if not (stripped.startswith("select") or stripped.startswith("with")):
        errs.append("must start with SELECT/WITH")
    if ";" in body:
        errs.append("must not contain ';'")
    if FORBIDDEN_RE.search(re.sub(r"'[^']*'", "''", full)):
        errs.append(f"forbidden keyword: {FORBIDDEN_RE.search(full).group(0)}")
    if t.scope.get("level") not in ("division", "public", "state"):
        errs.append(f"scope.level must be division|public|state, got {t.scope.get('level')}")
    if t.scope.get("level") == "division" and not t.scope.get("column"):
        errs.append("division-scoped template needs scope.column")
    if "{{scope" not in t.sql:
        errs.append("missing {{scope}} placeholder")

    allowed = set(schema_map.get("allowed_tables", []))
    deny = {k: set(v) for k, v in (schema_map.get("pii_denylist") or {}).items()}

    aliases: dict[str, str] = {}
    for tbl, alias in TABLE_RE.findall(full):
        tbl = tbl.lower()
        if tbl not in allowed:
            errs.append(f"table not in allowlist: {tbl}")
        if tbl not in snapshot:
            errs.append(f"table not in schema snapshot: {tbl}")
        if alias and alias.lower() not in SQL_KEYWORDS_AFTER_TABLE:
            aliases[alias.lower()] = tbl
        aliases[tbl.split(".")[1]] = tbl

    scope_cols = [t.scope.get("column", "")]
    scope_cols += [m.group(2) for m in PLACEHOLDER_RE.finditer(t.sql) if m.group(1) == "scope" and m.group(2)]
    for ref in COLREF_RE.findall(full + " " + " ".join(c for c in scope_cols if c)):
        a, col = ref[0].lower(), ref[1].lower()
        if a == schema_map.get("data_schema", "jkpwd"):
            continue  # schema-qualified table name, not alias.column
        if a not in aliases:
            continue  # numeric literal like 0.5 or function-ish token
        tbl = aliases[a]
        cols = set(snapshot.get(tbl, []))
        if cols and col not in cols:
            errs.append(f"unknown column {tbl}.{col}")
        if col in deny.get(tbl, set()):
            errs.append(f"PII column not allowed: {tbl}.{col}")
    return errs


def load_domain(domain_dir: str | Path) -> DomainPack:
    root = Path(domain_dir).resolve()
    domain = _load_yaml(root / "domain.yaml")
    modules = _load_yaml(root / "modules.yaml")["modules"]
    roles = _load_yaml(root / "roles.yaml")["roles"]
    schema_map = _load_yaml(root / "schema_map.yaml")
    glossary = _load_yaml(root / "glossary.yaml")
    snap_path = root / "schema_snapshot.json"
    snapshot = json.loads(snap_path.read_text(encoding="utf-8")) if snap_path.exists() else {}

    module_ids = {m["id"] for m in modules}
    templates: dict[str, Template] = {}
    problems: list[str] = []
    for f in sorted((root / "templates").glob("*.yaml")):
        doc = _load_yaml(f)
        mod = doc.get("module")
        if mod not in module_ids:
            problems.append(f"{f.name}: unknown module {mod}")
            continue
        for raw in doc.get("templates", []):
            t = Template(module=mod, **raw)
            if t.id in templates:
                problems.append(f"duplicate template id {t.id}")
            for e in validate_template(t, schema_map, snapshot) + validate_chart(t) + validate_forecast(t):
                problems.append(f"{t.id}: {e}")
            templates[t.id] = t

    # amount columns carry the domain's unit in their label (e.g. "(₹ lakh)")
    unit = domain.get("amount_unit_label")
    if unit:
        for t in templates.values():
            for col in dict.fromkeys(output_columns(t.sql) + list(t.labels)):
                if AMOUNT_COL_RE.search(col) and not col.endswith(("_pct", "_days", "_id")):
                    lab = t.labels.get(col) or col.replace("_", " ").capitalize()
                    if unit not in lab and "lakh" not in lab.lower():
                        t.labels[col] = f"{lab} ({unit})"

    for i, h in enumerate(domain.get("headline") or []):
        if h.get("kind") == "pending_total":
            continue
        tpl = templates.get(h.get("template"))
        if not tpl or h.get("field") not in tpl.labels:
            problems.append(f"headline[{i}]: unknown template/field {h.get('template')}.{h.get('field')}")
    for mod, items in (domain.get("badges") or {}).items():
        if mod not in module_ids:
            problems.append(f"badges: unknown module {mod}")
        for b in items:
            tpl = templates.get(b.get("template"))
            if not tpl or tpl.module != mod:
                problems.append(f"badges.{mod}: template {b.get('template')} missing or in another module")
                continue
            fields = b.get("fields") or ((tpl.chart or {}).get("parts") or [])[:-1]
            if not fields or any(f not in tpl.labels for f in fields):
                problems.append(f"badges.{mod}: {tpl.id} needs fields or a stage bar")
    for i, lay in enumerate((domain.get("map") or {}).get("layers", [])):
        tpl = templates.get(lay.get("template"))
        if not tpl or (tpl.chart or {}).get("type") != "map":
            problems.append(f"map.layers[{i}]: {lay.get('template')} missing or not a map template")
    tr = domain.get("trace") or {}
    for key in ("overview", "search", "sections"):
        for tid in tr.get(key, []):
            if tid not in templates:
                problems.append(f"trace.{key}: unknown template {tid}")
            elif "project" not in templates[tid].filters:
                problems.append(f"trace.{key}: {tid} needs a 'project' filter")

    for rid, r in roles.items():
        mods = r.get("modules")
        if mods != "*":
            for m in mods or []:
                if m not in module_ids:
                    problems.append(f"role {rid}: unknown module {m}")
        if r.get("scope_level") not in ("state", "divisions"):
            problems.append(f"role {rid}: scope_level must be state|divisions")

    for m in modules:
        for sg in m.get("suggestions") or []:
            if not (isinstance(sg, dict) and sg.get("label") and sg.get("q")):
                problems.append(f"module {m['id']}: suggestion needs label and q")

    for dname, dg in (domain.get("digests") or {}).items():
        for tid in dg.get("templates", []):
            if tid not in templates:
                problems.append(f"digest {dname}: unknown template {tid}")

    if problems:
        raise ValueError("Domain pack invalid:\n  - " + "\n  - ".join(problems))
    return DomainPack(root, domain, modules, roles, schema_map, glossary, templates, snapshot)
