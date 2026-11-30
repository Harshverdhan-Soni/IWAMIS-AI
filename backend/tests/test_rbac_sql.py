import os

import pytest

from engine.auth.rbac import AccessDenied, Principal, allowed_modules, check_module
from engine.domain import load_domain
from engine.sqlbuild import render

pack = load_domain(os.environ["DOMAIN_DIR"])
STATE = Principal("dcw1", "dcw", "state")
EE = Principal("ee1", "ee", "divisions", (12, 14))
NO_DIV = Principal("ee2", "ee", "divisions", ())
ACC = Principal("acc1", "accounts", "divisions", (12,))


def test_module_matrix():
    assert set(allowed_modules(pack.roles, pack.enabled_modules, "accounts")) == {"billing", "tendering", "contractor"}
    assert "billing" not in allowed_modules(pack.roles, pack.enabled_modules, "je")
    assert allowed_modules(pack.roles, pack.enabled_modules, "nonexistent") == []
    with pytest.raises(AccessDenied):
        check_module(pack.roles, pack.enabled_modules, ACC, "execution")


def test_state_user_unscoped():
    sql, params = render(pack.templates["execution.kpi_overview"], STATE)
    assert "_scope_ids" not in sql and params == {}


def test_division_user_scoped_and_bound():
    sql, params = render(pack.templates["execution.kpi_overview"], EE, {"district": 3})
    assert "p.division = ANY(:_scope_ids)" in sql
    assert params["_scope_ids"] == [12, 14] and params["district"] == 3


def test_subquery_scope_columns():
    sql, params = render(pack.templates["infrastructure.kpi_assets"], EE, {"division": 12})
    assert "b.division_id = ANY(:_scope_ids)" in sql and "g.division_id = ANY(:_scope_ids)" in sql
    assert sql.count("= :division") == 3


def test_unknown_params_dropped_and_limit_capped():
    sql, params = render(pack.templates["execution.delayed_works_list"], EE, {"evil": "1;drop", "limit": 99999})
    assert "evil" not in params and params["limit"] == 200


def test_fail_closed_without_divisions():
    with pytest.raises(AccessDenied):
        render(pack.templates["execution.kpi_overview"], NO_DIV)


def test_public_template_for_division_user():
    sql, params = render(pack.templates["contractor.kpi_register"], ACC)
    assert "_scope_ids" not in params
