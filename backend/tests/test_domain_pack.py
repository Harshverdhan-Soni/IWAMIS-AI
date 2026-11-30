# The domain pack must load cleanly: every template is a single SELECT over
# allowlisted tables, uses only columns that exist in the real dump schema,
# and never selects a PII column.
import os

import pytest

from engine.domain import Template, load_domain, validate_template


@pytest.fixture(scope="module")
def pack():
    return load_domain(os.environ["DOMAIN_DIR"])


def test_loads(pack):
    assert len(pack.templates) >= 20
    assert {m["id"] for m in pack.enabled_modules} == {
        "hr", "contractor", "infrastructure", "proposal", "tendering", "execution", "quality", "billing",
        "maintenance", "safety", "snow", "citizen"}


def test_every_enabled_module_has_kpi(pack):
    for m in pack.enabled_modules:
        assert any(t.kpi for t in pack.templates_for(m["id"])), m["id"]


def test_template_terms_exist_in_glossary(pack):
    terms = set(pack.glossary["terms"])
    for t in pack.templates.values():
        assert set(t.terms) <= terms, (t.id, set(t.terms) - terms)


def _t(sql, scope=None, filters=None):
    return Template(id="x.y", module="execution", title="x", sql=sql,
                    scope=scope or {"level": "division", "column": "p.division"}, filters=filters or {})


def test_rejects_unknown_column(pack):
    errs = validate_template(_t("SELECT p.no_such_col FROM jkpwd.project p WHERE true {{scope}}"),
                             pack.schema_map, pack.snapshot)
    assert any("unknown column" in e for e in errs)


def test_rejects_pii(pack):
    errs = validate_template(_t("SELECT c.aadhaar_no FROM jkpwd.contractor c WHERE true {{scope}}",
                                scope={"level": "public"}), pack.schema_map, pack.snapshot)
    assert any("PII" in e for e in errs)


def test_rejects_non_allowlisted_table(pack):
    errs = validate_template(_t("SELECT count(*) FROM hrms.emp_salary e WHERE true {{scope}}",
                                scope={"level": "public"}), pack.schema_map, pack.snapshot)
    assert any("allowlist" in e for e in errs)


def test_rejects_writes(pack):
    errs = validate_template(_t("DELETE FROM jkpwd.project p WHERE true {{scope}}"),
                             pack.schema_map, pack.snapshot)
    assert errs


def test_module_codes_are_strings(pack):
    # guards the YAML 1.1 pitfall where a key named `no:` loads as boolean False
    assert all(isinstance(m.get("code"), str) for m in pack.modules)


def test_charts_valid_and_every_module_has_visuals(pack):
    from engine.domain import validate_chart
    for t in pack.templates.values():
        assert validate_chart(t) == [], t.id
    for m in pack.enabled_modules:
        assert any(t.featured for t in pack.templates_for(m["id"])), m["id"]


def test_rejects_bad_chart(pack):
    from engine.domain import validate_chart
    t = pack.templates["proposal.by_scheme"]
    bad = Template(**{**t.__dict__, "chart": {"type": "hbar", "label": "scheme_name", "value": "nope"}})
    assert validate_chart(bad)


def test_hr_is_state_only_and_never_selects_personal_columns(pack):
    for t in pack.templates_for("hr"):
        assert t.scope["level"] == "state", t.id
    errs = validate_template(_t("SELECT e.aadhar_no, e.birth_date FROM hrms.employee e WHERE true {{scope}}",
                                scope={"level": "state"}), pack.schema_map, pack.snapshot)
    assert sum("PII" in e for e in errs) == 2
    errs = validate_template(_t("SELECT g.mobile_number FROM jkpwd.complaint g WHERE true {{scope}}",
                                scope={"level": "public"}), pack.schema_map, pack.snapshot)
    assert any("PII" in e for e in errs)
