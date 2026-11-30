import os

from engine import verification
from engine.domain import load_domain
from engine.entities import EntityIndex
from engine.formatting import data_block, deterministic_answer, indian
from engine.routing import definition_answer, is_confident, rank

pack = load_domain(os.environ["DOMAIN_DIR"])
ALL = [m["id"] for m in pack.enabled_modules]


def top(q, mods=ALL, hint=None):
    c = rank(pack, q, mods, hint)
    return c[0].template.id if c else None


def test_routes_common_questions():
    assert top("Which works are delayed?") == "execution.delayed_works_list"
    assert top("How many works are behind schedule") == "execution.kpi_overview"
    assert top("list works awaiting technical sanction") == "proposal.awaiting_ts_list"
    assert top("contractors whose enlistment is expiring") == "contractor.expiring_list"
    assert top("roads in poor condition with low pci") == "infrastructure.poor_roads"
    assert top("quality grade distribution") == "quality.grade_distribution"
    assert top("total amount passed in bill box") == "billing.bill_box_summary"
    assert top("upcoming bid opening tenders") == "tendering.upcoming_bid_openings"


def test_rbac_restricts_routing():
    assert all(c.template.module in ("billing", "tendering", "contractor")
               for c in rank(pack, "Which works are delayed?", ["billing", "tendering", "contractor"]))


def test_confidence():
    assert is_confident(rank(pack, "Which works are delayed?", ALL))
    assert not is_confident(rank(pack, "hello there", ALL))


def test_glossary_definitions():
    assert "Technical Sanction" in definition_answer(pack, "What is TS?")
    assert definition_answer(pack, "how many tenders") is None


def test_entities():
    idx = EntityIndex(pack.schema_map["entity_stopwords"])
    idx.add("division", [(12, "R&B Division Kathua"), (14, "R&B Division Jammu South"), (15, "Mechanical Division Jammu")])
    p, lbl = idx.extract("delayed works in Jammu South division for 2024-25, top 5")
    assert p["division"] == 14 and p["fy"] == "2024-25" and p["limit"] == 5


def test_indian_format():
    assert indian(1098400) == "10,98,400" and indian(12568) == "12,568" and indian(1234.5) == "1,234.50"


def test_af11_end_to_end():
    t = pack.templates["proposal.kpi_pipeline"]
    rows = [{"proposals": 1840, "aa_approved": 1210, "ts_approved": 950, "aa_awaiting_ts": 260,
             "aa_sanctioned_amount": 1098400.5}]
    block = data_block(t, rows, "all divisions")
    good = deterministic_answer(t, rows, "all divisions")
    assert verification.verify_answer(good, block).status == "verified"
    bad = "There are 1,840 proposals worth a total of 22,40,000."
    assert verification.verify_answer(bad, block).status == "flagged"


def test_routes_ppt_features():
    assert top("pending bills") == "billing.ra_bill_pipeline"
    assert top("roads by category") == "infrastructure.roads_by_category"
    assert top("department wise contractors") == "contractor.by_department"
