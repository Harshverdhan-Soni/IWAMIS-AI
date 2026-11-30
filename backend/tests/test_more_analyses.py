# Contractor validity, QC stage reviews, safety planned vs audited, accounting
# desk delays / work balance, maintenance DLP & length by FY — sample data is
# coherent and every new analysis is reachable from the assistant.
import os

from engine import demo
from engine.auth.rbac import Principal
from engine.domain import load_domain

pack = load_domain(os.environ["DOMAIN_DIR"])
S = Principal("s", "dcw", "state")
rows = lambda tid, params=None: demo.rows_for(pack.templates[tid], S, params or {})


def test_safety_planned_vs_audited_adds_up():
    r = rows("safety.planned_vs_audited")[0]
    assert r["audits_done"] + r["audits_pending"] == r["audits_planned"] and r["pending_past_schedule"] <= r["audits_pending"]


def test_asset_type_breakdowns_add_up():
    for r in rows("quality.by_asset_type"):
        assert r["satisfactory"] + r["requires_improvement"] + r["unsatisfactory"] == r["inspections"]
    for r in rows("safety.audits_by_asset"):
        assert r["atr_submitted"] + r["atr_pending"] == r["issues_raised"]


def test_accounting_rows():
    desk = rows("billing.bill_desk_delay")
    assert [d["stage"] for d in desk][0] == "Received → JE" and len(desk) == 6          # natural desk order kept
    for r in rows("billing.work_balance"):
        assert abs(r["progressive_expenditure"] - r["allotment"] - r["excess_over_allotment"]) < 0.02
    for r in rows("contractor.contractors_vs_suppliers"):
        assert r["contractors"] + r["suppliers"] == r["registered"]


def test_length_by_fy_one_row_per_year():
    fy = [r["financial_year"] for r in rows("maintenance.length_by_fy")]
    assert fy[0] == "2025-26" and len(fy) == len(set(fy))


def test_new_charts_are_featured_on_their_modules():
    feat = {t.id for t in pack.templates.values() if t.featured}
    assert {"contractor.validity_buckets", "quality.by_asset_type", "safety.audits_by_asset",
            "billing.bill_desk_delay", "maintenance.dlp_status", "maintenance.length_by_fy"} <= feat


# ── GIS map ─────────────────────────────────────────────────────────
def test_map_layers_valid_scoped_and_capped():
    from engine.sqlbuild import render
    ee = Principal("e", "ee", "divisions", (12,))
    for lay in pack.domain["map"]["layers"]:
        t = pack.templates[lay["template"]]
        assert t.hidden and t.chart["type"] == "map"
        sql, b = render(t, ee, {"limit": 99999})
        assert b["limit"] == 15000 and b["_scope_ids"] == [12]
        assert "BETWEEN 32 AND 37.5" in sql                     # only coordinates inside J&K are plotted
    pts = demo.rows_for(pack.templates["safety.map_accidents"], ee, {})
    assert pts and all(32 < p["lat"] < 37.5 and 72.5 < p["lng"] < 80.5 for p in pts)
    assert demo.rows_for(pack.templates["snow.map_clearance"], ee, {}) == []    # Jammu South clears no snow
    assert len(demo.rows_for(pack.templates["safety.map_accidents"], S, {})) > len(pts)


def test_ordinary_analyses_keep_200_cap():
    from engine.sqlbuild import render
    _, b = render(pack.templates["execution.delayed_works_list"], S, {"limit": 5000})
    assert b["limit"] == 200


def test_sample_data_honours_asset_and_district_filters():
    T = pack.templates
    pts = demo.rows_for(T["execution.map_works"], S, {"asset_type": "bridge"})
    assert pts and {p["asset_type"] for p in pts} == {"Bridge"}
    # Mechanical Division Jammu does not cover Anantnag district → nothing to show
    assert demo.rows_for(T["execution.map_works"], S, {"division": 31, "district": 5}) == []
    assert {p["division_name"] for p in demo.rows_for(T["execution.map_works"], S, {"district": 5})} == {"R&B Division Anantnag"}
    for r in demo.rows_for(T["execution.delayed_works_list"], S, {"asset_type": "building"}):
        assert demo.work(r["project_id"])["asset_type"] == "Building"


def test_filtered_sample_figures_never_exceed_the_whole():
    T = pack.templates["execution.kpi_overview"]
    whole = demo.rows_for(T, S, {"fy": "2025-26"})[0]
    parts = [demo.rows_for(T, S, {"fy": "2025-26", "asset_type": a})[0] for a in ("road", "bridge", "building")]
    for k in ("works_in_progress", "works_completed", "works_delayed"):
        assert all(p[k] <= whole[k] for p in parts) and sum(p[k] for p in parts) <= whole[k]
    assert demo.rows_for(T, S, {"fy": "2025-26"})[0]["works_delayed"] <= demo.rows_for(T, S, {})[0]["works_delayed"]
    # a filter the analysis cannot use changes nothing (contractor register has no FY field)
    C = pack.templates["contractor.kpi_register"]
    assert demo.rows_for(C, S, {"fy": "2025-26"}) == demo.rows_for(C, S, {})
