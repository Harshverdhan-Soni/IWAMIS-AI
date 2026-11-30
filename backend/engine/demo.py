# backend/engine/demo.py
# DEMO data mode — realistic, deterministic SAMPLE rows for UI design and
# demos without any database. NOT real WAMIS data and NOT connected to the
# live IWAMS application. The template is still rendered (so RBAC/scope
# checks and template validation run exactly as in dump mode); only the
# final SQL execution is replaced by this generator.
from __future__ import annotations

import hashlib
import random
import re
from datetime import date, timedelta

from engine.auth.rbac import Principal
from engine.domain import Template

DIVISIONS = [(12, "R&B Division Jammu South"), (14, "R&B Division Kathua"), (15, "R&B Division Udhampur"),
             (21, "R&B Division Srinagar"), (22, "R&B Division Anantnag"), (23, "R&B Division Baramulla"),
             (24, "R&B Division Rajouri"), (31, "Mechanical Division Jammu")]
DISTRICTS = [(1, "Jammu"), (2, "Kathua"), (3, "Udhampur"), (4, "Srinagar"), (5, "Anantnag"),
             (6, "Baramulla"), (7, "Rajouri"), (8, "Poonch"), (9, "Doda"), (10, "Kupwara")]
SCHEMES = [(1, "CAPEX Budget"), (2, "NABARD RIDF"), (3, "PMGSY"), (4, "Central Road Fund"), (5, "District Capex")]
CLASSES = [(1, "Class AA"), (2, "Class A"), (3, "Class B"), (4, "Class C"), (5, "Class D")]
ROAD_CATS = [(1, "Major District Road (MDR)"), (2, "National Highway (NH)"), (3, "State Highway (SH)"),
             (4, "Other District Road (ODR)"), (5, "Village Road (VR)"), (6, "Municipality Road (MR)")]
GRADES = ["Satisfactory", "Satisfactory Improvement Required", "Unsatisfactory"]
DEPTS = ["R&B (Roads & Buildings)", "Mechanical Engineering", "PHE / Jal Shakti", "Irrigation & Flood Control"]
ROADS = ["Akhnoor–Pargwal", "Anantnag–Bihara", "Kathua–Basohli", "Batote–Doda", "Sopore–Kupwara",
         "Udhampur–Ramnagar", "Rajouri–Thanamandi", "Bandipora–Gurez", "Jammu–Purmandal", "Pahalgam–Aru"]
RIVERS = ["Tawi", "Chenab", "Jhelum", "Ujh", "Lidder", "Ravi"]
PLACES = ["Sidhra", "R.S. Pura", "Hiranagar", "Chenani", "Bijbehara", "Pattan", "Nowshera", "Mendhar"]
BUILDINGS = ["Sub-District Hospital", "Govt. Higher Secondary School", "Tehsil Office Complex", "Community Health Centre"]
FIRMS = ["Sharma", "Bhat", "Wani", "Gupta", "Mir", "Kotwal", "Dogra", "Lone", "Raina", "Malik"]
FIRM_SUFFIX = ["Constructions", "Infra Pvt. Ltd.", "& Sons Builders", "Engineering Works", "Infratech"]
MONITORS = ["Executive Engineer (QC)", "Assistant Executive Engineer (QC)", "State Quality Monitor", "Junior Engineer (QC)"]

GROUP_KEYS = {"division_name": [n for _, n in DIVISIONS], "scheme_name": [n for _, n in SCHEMES],
              "class": [n for _, n in CLASSES], "grade": GRADES + ["(ungraded)"],
              "road_category": [n for _, n in ROAD_CATS], "department": DEPTS}


def _rng(*parts) -> random.Random:
    h = hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()
    return random.Random(int(h[:16], 16))


def output_columns(sql: str) -> list[str]:
    """Column aliases of the top-level SELECT list."""
    m = re.search(r"\bselect\b(.*?)\bfrom\b(?![^()]*\))", sql, re.I | re.S)
    body = m.group(1) if m else ""
    items, depth, cur = [], 0, ""
    for ch in body:
        depth += ch == "("
        depth -= ch == ")"
        if ch == "," and depth == 0:
            items.append(cur); cur = ""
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


def _title(r: random.Random) -> str:
    k = r.randint(0, 2)
    if k == 0:
        return f"Improvement & upgradation of {r.choice(ROADS)} road"
    if k == 1:
        return f"Construction of bridge over {r.choice(RIVERS)} at {r.choice(PLACES)}"
    return f"Construction of {r.choice(BUILDINGS)}, {r.choice(PLACES)}"


def _date(r: random.Random, back=900, fwd=0) -> str:
    return (date(2025, 12, 31) - timedelta(days=r.randint(-fwd, back))).isoformat()


def _value(col: str, r: random.Random, i: int, scale: float):
    c = col.lower()
    if c.endswith("_id"):
        return 1000 + i * 7 + r.randint(0, 6)
    if c in ("project_title",):
        return _title(r)
    if c == "tender_title":
        return "NIT: " + _title(r)
    if c == "division_name":
        return r.choice(DIVISIONS)[1]
    if c in ("firm_name",):
        return f"M/s {r.choice(FIRMS)} {r.choice(FIRM_SUFFIX)}"
    if c == "class":
        return r.choice(CLASSES)[1]
    if c == "grade":
        return r.choices(GRADES, weights=[6, 3, 1])[0]
    if c in ("road_name",):
        return r.choice(ROADS) + " Road"
    if c == "road_number":
        return f"{r.choice(['JMU','KTH','SGR','ANT','BLA'])}/{r.choice(['AKH','BAS','PTN','BIJ'])}/{r.randint(100, 399)}"
    if c in ("enlistment_no",):
        return f"JKPWD/ENL/{r.randint(2016, 2023)}/{r.randint(10, 999):03d}"
    if c in ("agreement_number",):
        return f"AGR/{r.randint(2022, 2025)}/{r.randint(1, 450):03d}"
    if c == "monitor_designation":
        return r.choice(MONITORS)
    if c == "financial_year":
        y = r.choice([2023, 2024, 2025]); return f"{y}-{str(y + 1)[-2:]}"
    if c == "scheme_name":
        return r.choice(SCHEMES)[1]
    if c == "road_category":
        return r.choice(ROAD_CATS)[1]
    if c == "department":
        return r.choice(DEPTS)
    if c in ("valid_till", "bid_opening_date"):
        return (date.today() + timedelta(days=r.randint(3, 88))).isoformat()
    if "date" in c or c in ("last_resurfaced", "scheduled_completion"):
        return _date(r)
    if "pct" in c or "progress" in c:
        return round(r.uniform(12, 96), 1)
    if c in ("pci_value", "avg_pci"):
        return r.randint(18, 92) if c == "pci_value" else round(r.uniform(48, 71), 1)
    if c.startswith("days") or c.endswith("_days") or "days_" in c:
        return r.randint(20, 420)
    if "length" in c:
        return round(r.uniform(2, 60) * (scale if "total" in c else 1), 2)
    if any(k in c for k in ("amount", "cost", "value", "allocation")):
        return round(r.uniform(18, 950) * 100000 * scale, 2)
    return max(0, int(r.uniform(5, 400) * scale))


def _scale(p: Principal, params: dict) -> float:
    s = 1.0 if p.scope_level == "state" else max(0.12, len(p.scope_ids) / len(DIVISIONS))
    if any(params.get(k) is not None for k in ("division", "district", "scheme", "road_category", "contractor_class", "fy")):
        s *= 0.35
    return s


# Scalar KPIs: keep related figures coherent (e.g. pipeline stages, sub-counts ≤ totals)
def _scalar(t: Template, r: random.Random, scale: float) -> dict:
    """First count on a card is the total; every other count is a share of it,
    so sub-counts never exceed the total (e.g. AA approved <= proposals)."""
    out = {}
    base = max(20, int(r.uniform(300, 1800) * scale))
    total = prev = prev_amt = None
    small = ("awaiting", "delayed", "expired", "expiring", "terminated", "blacklisted", "joint", "last_", "barred")
    for k in t.labels:
        kl = k.lower()
        if kl.startswith("avg"):
            out[k] = round(r.uniform(38, 68), 1)
        elif any(x in kl for x in ("amount", "cost", "value")):
            # later amounts are a share of the first (allotted <= estimated, passed <= received)
            prev_amt = round(base * r.uniform(9, 40) * 10000, 2) if prev_amt is None else round(prev_amt * r.uniform(.72, .97), 2)
            out[k] = prev_amt
        elif "length" in kl:
            out[k] = round(base * r.uniform(3, 9), 2)
        elif kl.startswith("total_days") or kl.startswith("days"):
            out[k] = int(base * r.uniform(2, 6))
        elif total is None:
            total = prev = out[k] = base
        elif any(x in kl for x in small):
            out[k] = max(1, int(total * r.uniform(.04, .2)))
        else:   # funnel: each later stage is a share of the previous (AA ≥ TS, tenders ≥ awarded)
            prev = out[k] = max(1, int(prev * r.uniform(.6, .92)))
    return out


def rows_for(t: Template, p: Principal, params: dict) -> list[dict]:
    key = (t.id, p.scope_level, tuple(sorted(p.scope_ids)), tuple(sorted((k, str(v)) for k, v in params.items())))
    r = _rng(*key)
    scale = _scale(p, params)
    if t.shape == "scalar":
        return [_scalar(t, r, scale)]
    cols = output_columns(t.sql)
    limit = max(1, min(int(params.get("limit") or t.default_limit), 200))
    group = next((c for c in cols if c in GROUP_KEYS), None) if cols and cols[0] in GROUP_KEYS else None
    n = min(limit, len(GROUP_KEYS[group])) if group else min(limit, r.randint(8, 14))
    rows = []
    for i in range(n):
        rr = _rng(*key, i)
        row = {c: _value(c, rr, i, scale) for c in cols}
        if group:
            row[group] = GROUP_KEYS[group][i]
        rows.append(row)
    m = re.search(r"order by\s+(?:[a-z_]+\.)?([a-z_]+)(\s+desc)?", t.sql, re.I)
    if m and m.group(1) in cols:
        col, desc = m.group(1), bool(m.group(2))
        rows.sort(key=lambda x: (x[col] is None, x[col]), reverse=desc)
    return rows


def entity_values() -> dict:
    return {"division": DIVISIONS, "district": DISTRICTS, "scheme": SCHEMES,
            "contractor_class": CLASSES, "road_category": ROAD_CATS}
