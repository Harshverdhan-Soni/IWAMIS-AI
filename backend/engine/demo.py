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
              "utility_category": UTILITIES, "rsa_grade": RSA_GRADES, "road_name": [r + " Road" for r in ROADS],
              "asset_type": ["Roads", "Bridges", "Buildings"],
              "stage": ["Received → JE", "JE → AEE", "AEE → EE", "EE → Divisional Accountant", "Div. Accountant → AAO", "AAO → EE final"],
              "ledger_type": ["Works", "Suspense", "Deposit works", "Stores", "Establishment", "Contingencies"],
              "head_of_account": ["5054 Roads & Bridges — Capital", "4059 Public Works — Capital", "3054 Roads & Bridges — Maintenance",
                                  "2059 Public Works — Maintenance", "4216 Housing — Capital", "Deposit works (8443)"],
              "dlp_status": ["Within DLP / maintenance period", "DLP / maintenance period ended", "No maintenance period recorded"]}
KEEP_ORDER = {"stage"}                    # natural order, not ranked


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
        return round(r.uniform(18, 950) * scale, 2)          # ₹ lakh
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
            prev_amt = round(base * r.uniform(9, 40) / 10, 2) if prev_amt is None else round(prev_amt * r.uniform(.72, .97), 2)   # ₹ lakh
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


# ── filters on sample data: a filtered figure is always a share of the unfiltered one ──
FILTER_KEYS = ("division", "district", "fy", "asset_type", "scheme", "road_category", "contractor_class")
ASSET_SHARE = {"road": .62, "bridge": .14, "building": .24}                  # shares add up to the whole
_DIV_W = dict(zip([d for d, _ in DIVISIONS], [1.3, .9, 1.0, 1.2, 1.0, .9, .8, .5]))
_DIST_W = dict(zip([d for d, _ in DISTRICTS], [1.4, .8, .9, 1.3, 1.0, .9, .9, .6, .6, .6]))
KEEP_AS_IS = ("avg", "marks", "pct", "hours", "percent")                     # averages/ratios are not shares


def _share(params: dict, p: Principal, monthly: bool) -> float:
    f = 1.0
    if params.get("asset_type"):
        f *= ASSET_SHARE.get(params["asset_type"], 1)
    if params.get("division"):
        pool = [d for d in _DIV_W if p.scope_level == "state" or d in p.scope_ids] or list(_DIV_W)
        f *= _DIV_W.get(params["division"], 0) / sum(_DIV_W[d] for d in pool) if params["division"] in pool else 0
    if params.get("district"):
        f *= _DIST_W.get(params["district"], .5) / sum(_DIST_W.values())
    if params.get("fy") and not monthly:                 # monthly series are cut to the FY's months instead
        age = max(0, 2025 - int(str(params["fy"])[:4]))
        f *= [.24, .2, .17, .14, .1, .07][min(age, 5)]
    for k in ("scheme", "road_category", "contractor_class"):
        if params.get(k):
            f *= .2
    return f


def _scaled(row: dict, f: float, r: random.Random | None = None) -> dict:
    out = {}
    for k, v in row.items():
        if isinstance(v, float) and any(x in k.lower() for x in KEEP_AS_IS) and r is not None:
            out[k] = round(min(100.0, v * r.uniform(.92, 1.08)), 1) if "pct" in k or "progress" in k else round(v * r.uniform(.92, 1.08), 1)
        elif isinstance(v, bool) or not isinstance(v, (int, float)) or k.endswith("_id") or any(x in k.lower() for x in KEEP_AS_IS):
            out[k] = v
        elif isinstance(v, int):
            out[k] = int(v * f)
        else:
            out[k] = round(v * f, 2)
    return out


def rows_for(t: Template, p: Principal, params: dict) -> list[dict]:
    """Sample rows. Filters an analysis does not support are ignored (as in SQL);
    for totals, breakdowns and trends a filtered result is the unfiltered one × a
    fixed share, so a subset never exceeds the whole (Buildings ≤ all assets)."""
    params = {k: v for k, v in params.items() if k in t.filters or k == "limit"}
    active = {k: v for k, v in params.items() if k in FILTER_KEYS and v is not None}
    if not active or t.group or (t.chart or {}).get("type") == "map":
        return _rows_raw(t, p, params)
    from engine.domain import output_columns as _oc
    cols = _oc(t.sql)
    if t.shape == "table" and "project_id" in cols:      # lists of works: re-picked to match the filters
        return _rows_raw(t, p, params)
    monthly = bool(cols) and cols[0] == "month"
    base = {k: v for k, v in params.items() if k not in FILTER_KEYS}
    rows = _rows_raw(t, p, {**base, **({"limit": 36} if monthly and active.get("fy") else {})})
    if monthly and active.get("fy"):
        y = int(str(active["fy"])[:4])
        rows = [x for x in rows if f"{y}-04" <= x["month"] <= f"{y + 1}-03"]
    f = _share(active, p, monthly)
    rr = _rng(t.id, "avg", tuple(sorted((k, str(v)) for k, v in active.items())))
    return [_scaled(x, f, rr) for x in rows]


def _rows_raw(t: Template, p: Principal, params: dict) -> list[dict]:
    if t.group:
        return trace_rows(t, p, params)
    if (t.chart or {}).get("type") == "map":
        return map_rows(t, p, params)
    key = (t.id, p.scope_level, tuple(sorted(p.scope_ids)), tuple(sorted((k, str(v)) for k, v in params.items())))
    r = _rng(*key)
    scale = _scale(p, params)
    if t.id == "contractor.validity_buckets":            # same register as contractor.kpi_register
        from engine.domain import Template as _T  # noqa
        reg = rows_for(_SIBLING(t, "contractor.kpi_register"), p, params)[0]
        e90 = reg["expiring_90_days"]; e30 = int(e90 * r.uniform(.25, .4))
        return [{"expired": reg["expired_enlistment"], "expiring_30_days": e30, "expiring_31_90_days": e90 - e30,
                 "valid_beyond_90_days": reg["valid_enlistment"] - e90,
                 "validity_not_recorded": reg.get("validity_not_recorded", 0)}]
    if t.id == "contractor.contractors_vs_suppliers":     # same totals as the department-wise list
        out = []
        for d in rows_for(_SIBLING(t, "contractor.by_department"), p, params):
            sup = int(d["contractors"] * _rng(*key, d["department"]).uniform(.15, .35))
            out.append({"department": d["department"], "contractors": d["contractors"] - sup, "suppliers": sup, "registered": d["contractors"]})
        return out
    if t.shape == "scalar":
        if t.chart and t.chart.get("type") == "segments" and set(t.chart["parts"]) == set(t.labels):
            return [_stages(t, r, scale)]
        row = _split_parts(_scalar(t, r, scale), r)
        if {"audits_planned", "audits_done", "audits_pending", "pending_past_schedule"} <= set(row):
            row["audits_done"] = rows_for(_SIBLING(t, "safety.kpi_audits"), p, params)[0]["audits"]   # same audits as the safety card
            row["audits_planned"] = int(row["audits_done"] / r.uniform(.68, .85))
            row["audits_pending"] = row["audits_planned"] - row["audits_done"]
            row["pending_past_schedule"] = int(row["audits_pending"] * r.uniform(.3, .6))
        return [row]
    cols = output_columns(t.sql)
    limit = max(1, min(int(params.get("limit") or t.default_limit), 200))
    if cols and cols[0] == "month":                      # monthly trend series
        rows = _monthly(t, cols, r, scale, limit if not params.get("fy") else 36)
        if params.get("fy"):                             # FY filter → that April–March only
            y = int(str(params["fy"])[:4])
            rows = [x for x in rows if f"{y}-04" <= x["month"] <= f"{y + 1}-03"]
        return rows
    group = next((c for c in cols if c in GROUP_KEYS), None) if cols and cols[0] in GROUP_KEYS else None
    n = min(limit, len(GROUP_KEYS[group])) if group else min(limit, r.randint(8, 14))
    rows = []
    for i in range(n):
        rr = _rng(*key, i)
        row = {c: _value(c, rr, i, scale) for c in cols}
        if group:
            row[group] = GROUP_KEYS[group][i]
        rows.append(row)
    if t.id.endswith("bill_desk_delay"):
        for row in rows:
            rr = _rng(*key, "desk", row["stage"])
            row["avg_days"] = round(rr.uniform(1.5, 4) * (3.2 if "Accountant" in row["stage"] else 1), 1)
            row["bills"] = max(5, int(rr.uniform(300, 900) * scale))
        return rows
    if group == "asset_type":                          # roads dominate; sub-counts add up
        for row in rows:
            rr = _rng(*key, "asset", row["asset_type"])
            n = max(5, int(rr.uniform(120, 260) * scale * {"Roads": 1.0, "Bridges": .35, "Buildings": .45}[row["asset_type"]]))
            if "inspections" in row:
                sat, imp = int(n * rr.uniform(.55, .7)), int(n * rr.uniform(.18, .3))
                row.update(satisfactory=sat, requires_improvement=imp, unsatisfactory=max(0, n - sat - imp), inspections=n)
            if "audits" in row:
                issues = int(n * rr.uniform(2, 4)); sub = int(issues * rr.uniform(.55, .85))
                row.update(audits=n, issues_raised=issues, atr_submitted=sub, atr_pending=issues - sub)
        if rows and "inspections" in rows[0]:            # rescale so grades match the grade-distribution card
            g = {x["grade"]: x["inspections"] for x in rows_for(_SIBLING(t, "quality.grade_distribution"), p, params)}
            tot = {"satisfactory": g.get("Satisfactory", 0), "requires_improvement": g.get("Satisfactory Improvement Required", 0),
                   "unsatisfactory": g.get("Unsatisfactory", 0)}
            for k, want in tot.items():
                have = sum(x[k] for x in rows) or 1
                for x in rows:
                    x[k] = round(x[k] * want / have)
            for x in rows:
                x["inspections"] = x["satisfactory"] + x["requires_improvement"] + x["unsatisfactory"]
        if rows and "audits" in rows[0]:                 # rescale so totals match the safety audit card
            card = rows_for(_SIBLING(t, "safety.kpi_audits"), p, params)[0]
            fa = card["audits"] / max(1, sum(x["audits"] for x in rows)); fi = card["issues_raised"] / max(1, sum(x["issues_raised"] for x in rows))
            for x in rows:
                x["audits"] = max(1, round(x["audits"] * fa)); iss = max(1, round(x["issues_raised"] * fi)); sub = round(iss * x["atr_submitted"] / max(1, x["issues_raised"]))
                x.update(issues_raised=iss, atr_submitted=sub, atr_pending=iss - sub)
        rows.sort(key=lambda x: -x.get("inspections", x.get("audits", 0)))
        return rows
    if {"contractors", "suppliers", "registered"} <= set(cols):
        for i, row in enumerate(rows):
            rr = _rng(*key, "sup", i)
            row["suppliers"] = int(row["contractors"] * rr.uniform(.15, .45))
            row["registered"] = row["contractors"] + row["suppliers"]
    if group == "dlp_status":
        for row, w in zip(rows, (1.0, 1.6, .25)):
            row["works"] = max(3, int(_rng(*key, row["dlp_status"]).uniform(90, 160) * scale * w))
    if {"allotment", "progressive_expenditure", "excess_over_allotment"} <= set(cols):
        for i, row in enumerate(rows):
            rr = _rng(*key, "wb", i)
            row["allotment"] = round(rr.uniform(60, 900) * max(scale, .3), 2)
            row["progressive_expenditure"] = round(row["allotment"] * rr.uniform(.55, 1.12), 2)
            row["excess_over_allotment"] = round(row["progressive_expenditure"] - row["allotment"], 2)
    if group in ("grade", "rsa_grade"):                 # realistic shape: most inspections are satisfactory
        w = {"Satisfactory": 1.0, "Satisfactory Improvement Required": .45, "Unsatisfactory": .12, "(ungraded)": .2,
             "Safe": .9, "Needs minor improvement": 1.0, "Needs major improvement": .4, "Unsafe — urgent action": .12}
        base = max(30, int(_rng(*key, "gw").uniform(250, 600) * scale))
        for row in rows:
            for c in cols:
                if c != group and isinstance(row[c], int):
                    row[c] = max(1, int(base * w.get(row[group], .3) * _rng(*key, row[group], c).uniform(.85, 1.15)))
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
    if {"budget_allocation", "expenditure"} <= set(cols):        # budget vs spend per FY
        rows = []
        for i in range(min(limit, 6)):
            y = 2025 - i
            rr = _rng(*key, "fy", y)
            bud = round(rr.uniform(1800, 2600) * (1 + .06 * (6 - i)) * scale, 2)
            util = rr.uniform(.48, .62) if i == 0 else rr.uniform(.78, .97)      # current FY part-spent
            rows.append({"financial_year": f"{y}-{str(y + 1)[-2:]}", "budget_allocation": bud,
                         "expenditure": round(bud * util, 2), "utilisation_pct": round(util * 100, 1)})
        return rows
    if cols and cols[0] == "financial_year" and "budget_allocation" not in cols:     # one row per FY, gentle growth
        rows = []
        for i in range(min(limit, 8)):
            y = 2025 - i
            rr = _rng(*key, "fyrow", y)
            grow = (1 - .09 * i) * (.5 if i == 0 else 1)           # current FY part-done
            row = {"financial_year": f"{y}-{str(y + 1)[-2:]}"}
            for c in cols[1:]:
                row[c] = round(rr.uniform(900, 1400) * scale * max(.2, grow), 2) if ("km" in c or "length" in c) else max(1, int(rr.uniform(60, 140) * scale * max(.2, grow)))
            rows.append(row)
        return rows
    if "project_id" in cols:                 # same work → same title/division everywhere (Work Trace links)
        if any(params.get(k) for k in ("asset_type", "district", "division")) or p.scope_level != "state":
            use_asset = "asset_type" in t.filters
            seen, kept = set(), []
            for i, row in enumerate(rows):
                pid = pick_work(row["project_id"] + 7 * i, p, params, use_asset)
                while pid in seen and pid is not None:
                    pid = pick_work(pid + 1, p, params, use_asset)
                if pid is None:
                    continue
                seen.add(pid); row["project_id"] = pid; kept.append(row)
            rows = kept
        for row in rows:
            w = work(row["project_id"])
            for c in ("project_title", "division_name"):
                if c in cols:
                    row[c] = w[c]
            # remember list-level facts so the work's trace agrees with the list it was opened from
            _HINTS[row["project_id"]] = {k: row[k] for k in ("progress_pct",) if k in row}
    if group in KEEP_ORDER:
        return rows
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
                row[c] = round(level * r.uniform(9, 14), 2)          # ₹ lakh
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


# ── Work Trace (demo) ───────────────────────────────────────────────
REGION = {12: ("Jammu", ["Akhnoor–Pargwal", "Jammu–Purmandal"]), 14: ("Kathua", ["Kathua–Basohli"]),
          15: ("Udhampur", ["Udhampur–Ramnagar", "Batote–Doda"]), 21: ("Srinagar", ["Bandipora–Gurez"]),
          22: ("Anantnag", ["Anantnag–Bihara", "Pahalgam–Aru"]), 23: ("Baramulla", ["Sopore–Kupwara"]),
          24: ("Rajouri", ["Rajouri–Thanamandi"]), 31: ("Jammu", ["Jammu–Purmandal"])}
_HINTS: dict = {}
_PACK_TEMPLATES: dict = {}


def _SIBLING(t: Template, tid: str) -> Template:
    """Another template of the same domain pack (for cross-card coherence in sample data)."""
    if tid not in _PACK_TEMPLATES:
        from engine.config import settings
        from engine.domain import load_domain
        _PACK_TEMPLATES.update(load_domain(settings.DOMAIN_DIR).templates)
    return _PACK_TEMPLATES[tid]


def work(pid: int) -> dict:
    """One coherent sample work per id (title, division, district, scheme, dates, amounts)."""
    r = _rng("work", pid)
    div = DIVISIONS[pid % len(DIVISIONS)]
    region = REGION[div[0]]
    kind = r.choices(["Road", "Bridge", "Building"], weights=[6, 2, 2])[0]
    title = (f"Improvement & upgradation of {r.choice(region[1])} road" if kind == "Road" else
             f"Construction of bridge over {r.choice(RIVERS)} at {r.choice(PLACES)}" if kind == "Bridge" else
             f"Construction of {r.choice(BUILDINGS)}, {r.choice(PLACES)}")
    proposed = date(2025, 12, 31) - timedelta(days=r.randint(240, 1300))
    aa = proposed + timedelta(days=r.randint(20, 120))
    ts = aa + timedelta(days=r.randint(15, 90))
    commence = ts + timedelta(days=r.randint(45, 150))
    sched = r.choice([180, 270, 365, 540, 730])
    aa_amt = round(r.uniform(45, 1400), 2)
    elapsed = (date(2025, 12, 31) - commence).days
    progress = 0.0 if elapsed <= 0 else round(min(100.0, max(4.0, elapsed / sched * 100 * r.uniform(.55, 1.05))), 1)
    h = _HINTS.get(pid, {})
    if h.get("progress_pct") is not None:
        progress = h["progress_pct"]
    return {"project_id": pid, "project_title": title, "division_id": div[0], "division_name": div[1],
            "district_name": region[0], "scheme_name": SCHEMES[pid % len(SCHEMES)][1],
            "asset_type": kind, "proposed_on": proposed.isoformat(),
            "aa_approval_date": aa.isoformat(), "aa_approval_no": f"AA/{aa.year}/{pid % 900 + 100}",
            "aa_amount": aa_amt, "ts_approval_date": ts.isoformat(), "ts_approval_no": f"TS/{ts.year}/{pid % 700 + 50}",
            "ts_amount": round(aa_amt * r.uniform(.9, 1.0), 2),
            "commence_date": commence.isoformat() if elapsed > 0 else None, "scheduled_days": sched,
            "scheduled_completion": (commence + timedelta(days=sched)).isoformat() if elapsed > 0 else None,
            "progress_pct": progress,
            "last_inspection_date": (date(2025, 12, 31) - timedelta(days=r.randint(3, 60))).isoformat() if elapsed > 0 else None,
            "_commence": commence, "_elapsed": elapsed, "_r": r}


_ASSET = {"road": "Road", "bridge": "Bridge", "building": "Building"}


def _district_name(params: dict):
    return dict(DISTRICTS).get(params.get("district")) if params.get("district") else None


def _div_ok(div_id: int, p: Principal, params: dict) -> bool:
    if p.scope_level != "state" and div_id not in p.scope_ids:
        return False
    if params.get("division") and div_id != params["division"]:
        return False
    dn = _district_name(params)
    return not dn or REGION[div_id][0] == dn


def pick_work(seed: int, p: Principal, params: dict, use_asset: bool = True):
    """First sample work id from `seed` that satisfies the user's scope and the active filters
    (division, district, asset type) — so filtered lists show only matching works."""
    want = _ASSET.get(params.get("asset_type")) if use_asset else None
    for pid in range(seed, seed + 4000):
        d = DIVISIONS[pid % len(DIVISIONS)][0]
        if _div_ok(d, p, params) and (not want or work(pid)["asset_type"] == want):
            return pid
    return None


def _visible(w: dict, p: Principal) -> bool:
    return p.scope_level == "state" or w["division_id"] in p.scope_ids


def trace_rows(t: Template, p: Principal, params: dict) -> list[dict]:
    from engine.domain import output_columns as _oc
    cols = _oc(t.sql)
    if t.group == "search":
        words = [str(params[k]).lower() for k in ("q1", "q2", "q3") if params.get(k)]
        pid = params.get("project")
        ids = [pid] if pid else list(range(1001, 1001 + 7 * 60, 7))
        out = []
        for i in ids:
            w = work(int(i))
            if _visible(w, p) and all(x in w["project_title"].lower() for x in words):
                out.append({c: w.get(c) for c in cols})
        return out[: int(params.get("limit") or t.default_limit)]
    pid = params.get("project")
    if not pid:
        return []
    w = work(int(pid))
    if not _visible(w, p):
        return []
    if t.group == "overview":
        return [{c: w.get(c) for c in cols}]
    r = _rng("trace", pid, t.group)
    start, el = w["_commence"], w["_elapsed"]
    if el <= 0:                           # not started: only the approvals exist
        return []
    days = lambda a, b: (start + timedelta(days=r.randint(a, max(a, b)))).isoformat()
    if t.group == "tender":
        est = round(w["ts_amount"] * r.uniform(.92, 1.0), 2)
        tdate = start - timedelta(days=r.randint(60, 110))
        return [{"tender_id": 5000 + int(pid), "tender_title": "NIT: " + w["project_title"], "tender_date": tdate.isoformat(),
                 "bid_opening_date": (tdate + timedelta(days=21)).isoformat(), "estimated_cost": est,
                 "allotted_cost": round(est * r.uniform(.82, .98), 2), "agreement_number": f"AGR/{start.year}/{int(pid) % 450:03d}",
                 "agreement_date": (start - timedelta(days=r.randint(7, 25))).isoformat(),
                 "contract_valid_till": (start + timedelta(days=w["scheduled_days"] + 365)).isoformat()}]
    if t.group == "eot":
        if el < w["scheduled_days"] * .7 or w["progress_pct"] >= 100 and r.random() < .5:
            return []
        n = r.randint(1, 2)
        out = []
        for k in range(n):
            ver = r.randint(30, 120)
            req = start + timedelta(days=r.randint(int(w["scheduled_days"] * .7), max(int(w["scheduled_days"] * .7), el - 40)))
            out.append({"request_date": req.isoformat(), "verified_days": ver,
                        "approved_days": int(ver * r.uniform(.6, 1.0)), "approved_date": (req + timedelta(days=r.randint(12, 40))).isoformat(),
                        "request_reason": r.choice(["Snowfall / weather closure", "Land acquisition delay",
                                                    "Utility shifting", "Design change approved by SE"])})
        return sorted(out, key=lambda x: x["request_date"], reverse=True)
    if t.group == "site":
        n = max(1, min(8, el // 75))
        pts = sorted(r.sample(range(15, max(16, el)), min(n, max(1, el - 15))), reverse=True)
        return [{"inspection_date": (start + timedelta(days=d)).isoformat(), "routine_inspection_type": r.choice(["Routine", "Surprise", "Stage completion"]),
                 "overall_grade_type": r.choices(GRADES, weights=[6, 3, 1])[0],
                 "overall_progress": round(min(w["progress_pct"], w["progress_pct"] * d / max(el, 1) * r.uniform(.9, 1.1)), 1)} for d in pts]
    if t.group == "quality":
        n = max(1, min(5, el // 140))
        pts = sorted(r.sample(range(30, max(31, el)), min(n, max(1, el - 30))), reverse=True)
        return [{"inspection_date": (start + timedelta(days=d)).isoformat(), "monitor_designation": r.choice(MONITORS),
                 "grade": r.choices(GRADES, weights=[6, 3, 1])[0], "joint_visit": r.random() < .3} for d in pts]
    if t.group == "bills":
        n = int(w["progress_pct"] // 18)
        total = w["ts_amount"] * w["progress_pct"] / 100 * r.uniform(.85, .95)
        out = []
        for k in range(n):
            d = int(el * (k + 1) / (n + 1))
            stage = "Approved" if k < n - 1 else r.choice(["Initiated", "Verified", "Approved"])
            out.append({"bill_date": (start + timedelta(days=d)).isoformat(), "bill_type": "Running" if k < n - 1 or w["progress_pct"] < 100 else "Final",
                        "bill_value": round(total / max(n, 1) * r.uniform(.8, 1.2), 2), "stage": stage})
        return list(reversed(out))
    if t.group == "maintenance":
        if w["progress_pct"] < 100:
            return []
        return [{"evaluation_date": (date(2025, 12, 31) - timedelta(days=90 * k + r.randint(0, 30))).isoformat(),
                 "maintenance_status": r.choice(["EE approved", "AEE verified", "JE inspected"]) if k == 0 else "EE approved",
                 "maintenance_cost": round(w["aa_amount"] * .02, 2), "maintenance_expenditure": round(w["aa_amount"] * .02 * r.uniform(.6, 1.0), 2),
                 "routine_inspections": r.randint(1, 4)} for k in range(r.randint(1, 3))]
    return []


# ── GIS map (demo) ─────────────────────────────────────────────────
# Sample points scattered around each division's headquarters town (real town
# coordinates); snow reports only in divisions that clear snow.
DIV_CENTRE = {12: (32.73, 74.86), 14: (32.37, 75.52), 15: (32.92, 75.14), 21: (34.08, 74.80),
              22: (33.73, 75.15), 23: (34.20, 74.34), 24: (33.38, 74.31), 31: (32.70, 74.90)}
SNOW_DIVS = {15, 21, 22, 23, 24}
MAP_N = {"execution.map_works": 160, "safety.map_accidents": 220, "quality.map_sites": 130,
         "snow.map_clearance": 110, "citizen.map_road_cutting": 70}


def map_rows(t: Template, p: Principal, params: dict) -> list[dict]:
    from engine.domain import output_columns as _oc
    cols = _oc(t.sql)
    divs = [d for d in DIV_CENTRE if _div_ok(d, p, params)]
    if t.id == "snow.map_clearance":
        divs = [d for d in divs if d in SNOW_DIVS]
    if not divs:
        return []                     # e.g. a district that the chosen division does not cover
    narrowed = params.get("fy") or (params.get("asset_type") and "asset_type" in t.filters)
    n = int(MAP_N.get(t.id, 100) * len(divs) / len(DIV_CENTRE) * (.4 if narrowed else 1))
    out = []
    for i in range(max(3, n)):
        rr = _rng(t.id, "pt", i, tuple(divs), str(params.get("fy")), str(params.get("asset_type")))
        d = divs[i % len(divs)]
        lat0, lng0 = DIV_CENTRE[d]
        spread = .35 if d in SNOW_DIVS else .22
        row = {"lat": round(lat0 + rr.gauss(0, spread * .6), 5), "lng": round(lng0 + rr.gauss(0, spread), 5)}
        road = rr.choice(REGION[d][1]) + " Road"
        if t.id == "execution.map_works":
            pid = pick_work(1001 + rr.randint(0, 400), p, {**params, "division": d}, True)
            if pid is None:
                continue
            w = work(pid)
            row.update(project_id=pid, project_title=w["project_title"], division_name=w["division_name"],
                       asset_type=w["asset_type"], progress_pct=w["progress_pct"],
                       location_source=f"Average of {rr.randint(1, 9)} QC inspection photo point(s)")
        elif t.id == "safety.map_accidents":
            killed = rr.choices([0, 1, 2, 3], weights=[62, 26, 9, 3])[0]
            row.update(place=f"{road.split('–')[0]} {rr.choice(['chowk', 'bridge', 'bend', 'crossing', 'market'])}",
                       road_name=road, accident_date=_date(rr, back=700),
                       persons_killed=killed, persons_injured=rr.randint(0, 5) + killed)
        elif t.id == "quality.map_sites":
            pid = pick_work(1001 + rr.randint(0, 400), p, {**params, "division": d}, True)
            if pid is None:
                continue
            row.update(project_id=pid, project_title=work(pid)["project_title"], inspection_date=_date(rr, back=600),
                       grade=rr.choices(GRADES, weights=[6, 3, 1])[0], photo_points=rr.randint(1, 6))
        elif t.id == "snow.map_clearance":
            y = rr.choice([2024, 2025]); m = rr.choice([12, 1, 2, 3])
            row.update(road_name=road,
                       clearance_date=date(y if m == 12 else y, m, rr.randint(1, 28)).isoformat(),
                       length_km=round(rr.uniform(.5, 14), 2))
        elif t.id == "citizen.map_road_cutting":
            row.update(road_name=road, utility=rr.choice(UTILITIES),
                       status=rr.choices(["Approved", "Pending"], weights=[7, 3])[0], applied_on=_date(rr, back=500))
        out.append({c: row.get(c) for c in cols})
    return out
