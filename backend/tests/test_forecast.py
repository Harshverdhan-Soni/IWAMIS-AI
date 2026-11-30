import asyncio
import math
import os
import random

from engine import forecast as F, orchestrator, verification
from engine.auth.rbac import Principal
from engine.config import settings
from engine.domain import load_domain
from engine.entities import EntityIndex
from engine.routing import rank

pack = load_domain(os.environ["DOMAIN_DIR"])
ALL = [m["id"] for m in pack.enabled_modules]


def seasonal(n=48, seed=1):
    random.seed(seed)
    pts, m = [], "2022-01"
    for i in range(n):
        mo = int(m[5:])
        pts.append((m, 100 + 1.5 * i + 40 * math.sin((mo - 4) / 12 * 2 * math.pi) + random.gauss(0, 6)))
        m = F.month_add(m, 1)
    return pts


def test_holt_winters_captures_season_and_is_accurate():
    f = F.forecast(seasonal())
    assert f.ok and f.method.startswith("Holt-Winters")
    assert f.accuracy_pct is not None and f.accuracy_pct > 85
    vals = [p["value"] for p in f.points]                 # Jan..Jun: rising into the working season
    assert vals[-1] > vals[0]
    assert all(p["lo"] <= p["value"] <= p["hi"] for p in f.points)
    widths = [p["hi"] - p["lo"] for p in f.points]
    assert widths[-1] >= widths[0]                        # band widens with horizon


def test_short_and_insufficient_history():
    assert F.forecast(seasonal()[:10]).method == "Holt damped trend"
    f = F.forecast(seasonal()[:4])
    assert not f.ok and "at least 6" in f.reason


def test_gaps_filled_as_zero_and_non_negative():
    pts = [("2025-01", 5), ("2025-03", 7), ("2025-06", 2), ("2025-07", 0), ("2025-08", 1), ("2025-09", 0)]
    f = F.forecast(pts)
    assert len(f.history) == 9 and all(p["value"] >= 0 and p["lo"] >= 0 for p in f.points)


def test_advice_rules():
    f = F.forecast(seasonal())
    f.metrics["headline_change_pct"] = -25.0
    spec = pack.templates["billing.monthly_ra_bills"].forecast
    adv = F.advice(f, spec, lambda v: str(v))
    assert any("fall 25.0%" in a and "same months last year" in a for a in adv) and any("Lowest billing month" in a for a in adv)


def test_routing_forecast_and_delay_risk():
    top = lambda q: rank(pack, q, ALL)[0].template.id
    assert top("Which works are at risk of delay?") == "execution.delay_risk_list"
    assert top("forecast RA bill value per month") == "billing.monthly_ra_bills"


def test_forecast_answer_verified_and_rbac(monkeypatch):
    monkeypatch.setattr(settings, "DATA_MODE", "demo")
    monkeypatch.setattr(settings, "LLM_ENABLED", True)
    verification.ID_PREFIXES = tuple(pack.domain["verification"]["id_prefixes"])

    async def honest(system, data, q):          # restate one computed line verbatim
        line = next(l for l in data.splitlines() if l.startswith("- Next 6 months forecast total"))
        return "The outlook: " + line[2:] + "."

    async def lying(system, data, q):
        return "Billing will reach 9,99,99,999 next quarter."

    ee = Principal("e", "ee", "divisions", (12,))
    monkeypatch.setattr(orchestrator.llm, "narrate", honest)
    r = asyncio.run(orchestrator.answer(pack, EntityIndex(), ee, "Forecast RA bill value for the next months"))
    assert r["shape"] == "forecast" and r["forecast"]["ok"] and r["verification"]["status"] == "verified"
    monkeypatch.setattr(orchestrator.llm, "narrate", lying)
    r = asyncio.run(orchestrator.answer(pack, EntityIndex(), ee, "Forecast RA bill value for the next months"))
    assert r["mode"] == "deterministic" and "9,99,99,999" not in r["answer"] and "Suggested measures" in r["answer"]
    acc = Principal("a", "accounts", "divisions", (12,))   # no execution module → EOT forecast not offered
    r = asyncio.run(orchestrator.answer(pack, EntityIndex(), acc, "forecast EOT requests"))
    assert r.get("template") != "execution.monthly_eot"
