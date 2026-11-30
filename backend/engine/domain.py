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

    def templates_for(self, module_id: str) -> list:
        return [t for t in self.templates.values() if t.module == module_id]


def _load_yaml(p: Path) -> Any:
    with open(p, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _strip_placeholders(sql: str) -> str:
    return PLACEHOLDER_RE.sub(" ", sql)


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
            for e in validate_template(t, schema_map, snapshot):
                problems.append(f"{t.id}: {e}")
            templates[t.id] = t

    for rid, r in roles.items():
        mods = r.get("modules")
        if mods != "*":
            for m in mods or []:
                if m not in module_ids:
                    problems.append(f"role {rid}: unknown module {m}")
        if r.get("scope_level") not in ("state", "divisions"):
            problems.append(f"role {rid}: scope_level must be state|divisions")

    for dname, dg in (domain.get("digests") or {}).items():
        for tid in dg.get("templates", []):
            if tid not in templates:
                problems.append(f"digest {dname}: unknown template {tid}")

    if problems:
        raise ValueError("Domain pack invalid:\n  - " + "\n  - ".join(problems))
    return DomainPack(root, domain, modules, roles, schema_map, glossary, templates, snapshot)
