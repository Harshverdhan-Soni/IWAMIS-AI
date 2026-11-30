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
from engine.domain import Template, output_columns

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

DESIGNATIONS = ["Junior Engineer", "Assistant Engineer", "Assistant Executive Engineer", "Executive Engineer",
                "Superintending Engineer", "Chief Engineer", "Draftsman", "Head Draftsman", "Accounts Assistant",
                "Divisional Accountant", "Senior Assistant", "Work Inspector"]
OFFICES = ["R&B Division Jammu South", "R&B Division Kathua", "R&B Division Udhampur", "R&B Division Srinagar",
           "R&B Division Anantnag", "R&B Division Baramulla", "R&B Division Rajouri", "Mechanical Division Jammu",
           "Circle Office Jammu", "Circle Office Srinagar"]
COMPLAINT_TYPES = ["Potholes / road surface", "Waterlogging / drainage", "Street-light / road furniture",
                   "Encroachment on road", "Unsafe road cutting", "Delay in work", "Building maintenance"]
UTILITIES = ["Water supply pipeline", "Optical fibre cable", "Electric cable (LT/HT)", "Sewerage line", "Gas pipeline"]
RSA_GRADES = ["Safe", "Needs minor improvement", "Needs major improvement", "Unsafe — urgent action"]

GROUP_KEYS = {"division_name": [n for _, n in DIVISIONS], "scheme_name": [n for _, n in SCHEMES],
              "class": [n for _, n in CLASSES], "grade": GRADES + ["(ungraded)"],
              "road_category": [n for _, n in ROAD_CATS], "department": DEPTS,
              "designation": DESIGNATIONS, "office": OFFICES, "complaint_type": COMPLAINT_TYPES,
              "utility_category": UTILITIES, "rsa_grade": RSA_GRADES, "road_name": [r + " Road" for r in ROADS]}


def _rng(*parts) -> random.Random:
    h = hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()
    return random.Random(int(h[:16], 16))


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
    if "date" in c or c in ("last_resurfaced", "scheduled_completion", "projected_completion"):
        return _date(r)
    if "pct" in c or "progress" in c:
        return round(r.uniform(12, 96), 1)
    if c in ("pci_value", "avg_pci"):
        return r.randint(18, 92) if c == "pci_value" else round(r.uniform(48, 71), 1)
    if c.startswith("days") or c.endswith("_days") or "days_" in c:
        return r.randint(20, 420)
    if "length" in c:     # per-road 2–60 km; grouped totals 40–420 km
        return round(r.uniform(40, 420) * max(scale, .3), 2) if "total" in c else round(r.uniform(2, 60), 2)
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
    small = ("awaiting", "delayed", "expired", "expiring", "terminated", "blacklisted", "joint", "last_", "barred", "slip",
             "killed", "escalated", "high_priority", "left_", "joined_")
    for k in t.labels:
        kl = k.lower()
        if "marks" in kl:
            out[k] = round(r.uniform(58, 86), 1)
        elif "hours" in kl:
            out[k] = round(r.uniform(6, 30), 1)
        elif kl.startswith("avg"):
            out[k] = round(r.uniform(38, 68), 1)
        elif "hours" in kl:
            out[k] = round(r.uniform(6, 30), 1)
        elif "marks" in kl:
            out[k] = round(r.uniform(58, 86), 1)
        elif any(x in kl for x in ("amount", "cost", "value", "expenditure")):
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


def _stages(t: Template, r: random.Random, scale: float) -> dict:
    """Workflow stages: most items have finished; each earlier stage holds fewer."""
    parts = t.chart["parts"]
    total = max(20, int(r.uniform(250, 1400) * scale))
    weights = [r.uniform(.05, .14) for _ in parts[:-1]] + [0]
    out = {p: max(1, int(total * w)) for p, w in zip(parts, weights)}
    out[parts[-1]] = max(1, total - sum(out[p] for p in parts[:-1]))
    return {k: out.get(k, 0) for k in t.labels}


def _split_parts(row: dict, r: random.Random) -> dict:
    """Asset-type breakdowns (roads/bridges/buildings maintained) split the total."""
    parts = [k for k in row if k.endswith("_maintained")]
    total_key = next(iter(row))
    if parts:
        w = [r.uniform(.5, 1.5) for _ in parts]
        tot = row[total_key]
        for k, x in zip(parts, w):
            row[k] = int(tot * x / sum(w))
    return row


def rows_for(t: Template, p: Principal, params: dict) -> list[dict]:
    key = (t.id, p.scope_level, tuple(sorted(p.scope_ids)), tuple(sorted((k, str(v)) for k, v in params.items())))
    r = _rng(*key)
    scale = _scale(p, params)
    if t.shape == "scalar":
        if t.chart and t.chart.get("type") == "segments" and set(t.chart["parts"]) == set(t.labels):
            return [_stages(t, r, scale)]
        return [_split_parts(_scalar(t, r, scale), r)]
    cols = output_columns(t.sql)
    limit = max(1, min(int(params.get("limit") or t.default_limit), 200))
    if cols and cols[0] == "month":                      # monthly trend series
        return _monthly(t, cols, r, scale, limit)
    group = next((c for c in cols if c in GROUP_KEYS), None) if cols and cols[0] in GROUP_KEYS else None
    n = min(limit, len(GROUP_KEYS[group])) if group else min(limit, r.randint(8, 14))
    rows = []
    for i in range(n):
        rr = _rng(*key, i)
        row = {c: _value(c, rr, i, scale) for c in cols}
        if group:
            row[group] = GROUP_KEYS[group][i]
        rows.append(row)
    if {"sanctioned_posts", "engineers_posted", "vacant_posts"} <= set(cols):    # vacancy = sanctioned − posted
        for i, row in enumerate(rows):
            rr = _rng(*key, "vac", i)
            sanc = rr.randint(12, 60); posted = int(sanc * rr.uniform(.55, .97))
            row.update(sanctioned_posts=sanc, engineers_posted=posted, vacant_posts=sanc - posted)
    if "persons_killed" in cols and "accidents" in cols:
        for i, row in enumerate(rows):
            row["persons_killed"] = max(0, int(row["accidents"] * _rng(*key, "k", i).uniform(.1, .35)))
    if "projected_slip_days" in cols:        # delay-risk coherence: due in future, projected = due + slip
        for i, row in enumerate(rows):
            rr = _rng(*key, "risk", i)
            due = date.today() + timedelta(days=rr.randint(20, 320))
            slip = rr.randint(12, 260)
            row.update(scheduled_completion=due.isoformat(), projected_completion=(due + timedelta(days=slip)).isoformat(),
                       projected_slip_days=slip, progress_pct=round(rr.uniform(8, 70), 1))
    m = re.search(r"order by\s+(?:[a-z_]+\.)?([a-z_]+)(\s+desc)?", t.sql, re.I)
    if m and m.group(1) in cols:
        col, desc = m.group(1), bool(m.group(2))
        rows.sort(key=lambda x: (x[col] is None, x[col]), reverse=desc)
    return rows


def _monthly(t: Template, cols: list, r: random.Random, scale: float, limit: int) -> list[dict]:
    """Newest-first months ending Dec 2025 with a gentle trend + seasonality
    (J&K working season peaks Apr–Oct; winter dip)."""
    import math
    n = min(limit, 36)
    y, m = 2025, 12
    base = r.uniform(20, 60) * max(scale, .25)
    winter = t.module == "snow"            # snow clearance peaks Dec–Feb, ~zero in summer
    rows = []
    for i in range(n):
        if winter:
            season = max(0.0, math.cos((m - 1) / 12 * 2 * math.pi)) ** 1.5 * 2.2 + 0.02
        else:
            season = 1 + .35 * math.sin((m - 4) / 12 * 2 * math.pi)
        level = base * (1 + .015 * (n - i)) * season * r.uniform(.85, 1.15)
        row = {"month": f"{y}-{m:02d}"}
        for c in cols[1:]:
            cl = c.lower()
            if any(k in cl for k in ("amount", "cost", "value")):
                row[c] = round(level * r.uniform(9, 14) * 100000, 2)
            elif "days" in cl:
                row[c] = int(level * r.uniform(8, 14))
            elif "killed" in cl:
                row[c] = max(0, int(level * r.uniform(.12, .3)))
            elif "km" in cl or "length" in cl:
                row[c] = round(level * r.uniform(3, 6), 2)
            else:
                row[c] = max(0, int(level))
        rows.append(row)
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    return rows


def entity_values() -> dict:
    return {"division": DIVISIONS, "district": DISTRICTS, "scheme": SCHEMES,
            "contractor_class": CLASSES, "road_category": ROAD_CATS}
