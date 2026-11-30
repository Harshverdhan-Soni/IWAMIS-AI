# ★ Figure integrity: no figure may be made up — every figure comes from the source data.
import asyncio
import os
import re

import pytest

from engine import verification
from engine.config import settings
from engine.domain import load_domain

pack = load_domain(os.environ["DOMAIN_DIR"])


def test_backend_refuses_generated_figures_when_source_data_required(monkeypatch):
    import main
    monkeypatch.setattr(settings, "REQUIRE_SOURCE_DATA", True)
    monkeypatch.setattr(settings, "DATA_MODE", "demo")
    with pytest.raises(RuntimeError, match="REQUIRE_SOURCE_DATA"):
        asyncio.run(main.startup())


def test_every_figure_comes_from_a_validated_select():
    # each analysis is a single SELECT on allow-listed tables (validated at load); no literal result rows
    for t in pack.templates.values():
        body = t.sql.strip().lower()
        assert body.startswith(("select", "with")), t.id
        assert "values (" not in body, t.id                      # no hard-coded result sets


def test_answer_texts_hold_no_hard_coded_figures():
    # answer sentences may only insert computed fields ({field}); literal figures would be made up
    for t in pack.templates.values():
        text = re.sub(r"\{[a-z_0-9]+\}", "", t.answer or "")
        text = re.sub(r"\b(last|next|within|in|beyond)\s+\d+(–\d+)?\s+(days|months)\b", "", text)   # period names, not figures
        text = re.sub(r"above (₹1,000 crore|100%)", "", text)      # data-quality thresholds (definitions), not figures
        assert not re.search(r"\d{2,}", text), (t.id, t.answer)


def test_narration_with_an_invented_number_is_withheld():
    block = "RESULT: Works delayed\n- Works delayed: 141"
    assert verification.verify_answer("141 works are delayed.", block).status == "verified"
    assert verification.verify_answer("1,410 works are delayed.", block).status == "flagged"


def test_non_finite_source_values_are_passed_as_recorded_text():
    import json
    from decimal import Decimal
    from engine.db import _jsonable
    vals = [_jsonable(x) for x in (float("inf"), float("-inf"), float("nan"), Decimal("Infinity"), Decimal("NaN"), Decimal("7.5"))]
    assert vals == ["Infinity", "-Infinity", "NaN", "Infinity", "NaN", 7.5]
    json.dumps(vals, allow_nan=False)                          # always valid JSON
