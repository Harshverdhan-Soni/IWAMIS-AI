# backend/engine/forecast.py
# Monthly forecasting — computed in CODE (AF-11 principle: the model only narrates).
#
#   ≥ 24 months of history → Holt-Winters additive (level + trend + 12-month season)
#   6–23 months            → Holt damped-trend (level + damped trend, no season)
#   < 6 months             → no forecast (reported honestly)
#
# Smoothing parameters are chosen by grid search on one-step-ahead error.
# The 80% band uses the one-step residual spread, widened with the horizon.
# A 6-month backtest (fit without the last 6 months, compare) gives an
# accuracy figure so officers can judge how much to trust the outlook.
# Pure Python — no numpy/statsmodels needed.
from __future__ import annotations

import math
from dataclasses import dataclass, field

Z80 = 1.2816
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def month_add(ym: str, k: int) -> str:
    y, m = map(int, ym.split("-"))
    t = y * 12 + (m - 1) + k
    return f"{t // 12}-{t % 12 + 1:02d}"


def month_name(ym: str) -> str:
    y, m = ym.split("-")
    return f"{MONTHS[int(m) - 1]} {y}"


def fill_months(points: list[tuple[str, float]]) -> list[tuple[str, float]]:
    """Ascending, gap-free monthly series (a month with no records = 0 activity)."""
    if not points:
        return []
    d = {m: float(v or 0) for m, v in points}
    first, last = min(d), max(d)
    out, cur = [], first
    while cur <= last:
        out.append((cur, d.get(cur, 0.0)))
        cur = month_add(cur, 1)
    return out


# ── models ────────────────────────────────────────────────────────────
def _holt_damped(y, a, b, phi=0.9):
    lvl, tr = y[0], (y[1] - y[0]) if len(y) > 1 else 0.0
    fitted = [y[0]]
    for t in range(1, len(y)):
        f = lvl + phi * tr
        fitted.append(f)
        new_l = a * y[t] + (1 - a) * (lvl + phi * tr)
        tr = b * (new_l - lvl) + (1 - b) * phi * tr
        lvl = new_l
    def fc(h):
        return [lvl + sum(phi ** i for i in range(1, k + 1)) * tr for k in range(1, h + 1)]
    return fitted, fc


def _holt_winters(y, a, b, g, m=12):
    season = [y[i] - sum(y[:m]) / m for i in range(m)]
    lvl = sum(y[:m]) / m
    tr = (sum(y[m:2 * m]) - sum(y[:m])) / (m * m) if len(y) >= 2 * m else 0.0
    fitted = []
    for t in range(len(y)):
        s = season[t % m]
        f = lvl + tr + s
        fitted.append(f if t >= m else y[t])
        new_l = a * (y[t] - s) + (1 - a) * (lvl + tr)
        tr = b * (new_l - lvl) + (1 - b) * tr
        season[t % m] = g * (y[t] - new_l) + (1 - g) * s
        lvl = new_l
    n = len(y)
    def fc(h):
        return [lvl + k * tr + season[(n + k - 1) % m] for k in range(1, h + 1)]
    return fitted, fc


def _fit(y):
    """Grid-search the best model for series y; returns (method, fc_fn, sigma)."""
    best = None
    if len(y) >= 24:
        for a in (.1, .2, .3, .5):
            for b in (.01, .05, .1):
                for g in (.1, .2, .3):
                    fitted, fc = _holt_winters(y, a, b, g)
                    sse = sum((y[t] - fitted[t]) ** 2 for t in range(12, len(y)))
                    if best is None or sse < best[0]:
                        best = (sse, "Holt-Winters seasonal (12-month)", fc, len(y) - 12)
    else:
        for a in (.1, .2, .3, .5, .7):
            for b in (.05, .1, .2):
                fitted, fc = _holt_damped(y, a, b)
                sse = sum((y[t] - fitted[t]) ** 2 for t in range(1, len(y)))
                if best is None or sse < best[0]:
                    best = (sse, "Holt damped trend", fc, len(y) - 1)
    sse, method, fc, dof = best
    sigma = math.sqrt(sse / max(1, dof))
    return method, fc, sigma


@dataclass
class Forecast:
    ok: bool
    reason: str = ""
    method: str = ""
    history: list = field(default_factory=list)       # [{month, value}]
    points: list = field(default_factory=list)        # [{month, value, lo, hi}]
    accuracy_pct: float | None = None                 # 100 − WAPE on 6-month backtest
    metrics: dict = field(default_factory=dict)

    def to_dict(self):
        return self.__dict__


def forecast(points: list[tuple[str, float]], horizon: int = 6, integer: bool = True) -> Forecast:
    series = fill_months(points)
    if len(series) < 6:
        return Forecast(False, reason=f"Only {len(series)} month(s) of history — at least 6 are needed.",
                        history=[{"month": m, "value": v} for m, v in series])
    months = [m for m, _ in series]
    y = [v for _, v in series]
    method, fc, sigma = _fit(y)
    rnd = (lambda v: int(round(v))) if integer else (lambda v: round(v, 2))
    preds = fc(horizon)
    pts = []
    for k, v in enumerate(preds, start=1):
        band = Z80 * sigma * math.sqrt(k)
        pts.append({"month": month_add(months[-1], k), "value": rnd(max(0, v)),
                    "lo": rnd(max(0, v - band)), "hi": rnd(max(0, v + band))})

    # 6-month backtest
    acc = None
    if len(y) >= 18:
        _, fc_bt, _ = _fit(y[:-6])
        bt = [max(0, v) for v in fc_bt(6)]
        actual = y[-6:]
        denom = sum(abs(a) for a in actual)
        if denom > 0:
            wape = sum(abs(a - p) for a, p in zip(actual, bt)) / denom
            acc = round(max(0.0, 100 * (1 - wape)), 1)

    last6 = sum(y[-horizon:])
    next6 = sum(p["value"] for p in pts)
    same_last_year = None
    if len(y) >= 12:
        idx = {m: v for m, v in series}
        vals = [idx.get(month_add(p["month"], -12)) for p in pts]
        if all(v is not None for v in vals):
            same_last_year = sum(vals)
    low = min(pts, key=lambda p: p["value"])
    peak = max(pts, key=lambda p: p["value"])
    change_6 = round(100 * (next6 - last6) / last6, 1) if last6 else None
    yoy = round(100 * (next6 - same_last_year) / same_last_year, 1) if same_last_year else None
    metrics = {
        # Seasonal work (winter dip): the fair comparison is the same months last year;
        # fall back to the last 6 months only when a year of history is not available.
        "headline_change_pct": yoy if yoy is not None else change_6,
        "basis": "the same months last year" if yoy is not None else "the last 6 months",
        "last_month_in_data": months[-1],
        "last_6_total": rnd(last6),
        "next_6_total": rnd(next6),
        "change_pct": change_6,
        "same_months_last_year_total": rnd(same_last_year) if same_last_year is not None else None,
        "yoy_change_pct": yoy,
        "low_month": month_name(low["month"]),
        "peak_month": month_name(peak["month"]),
        "horizon": horizon,
    }
    return Forecast(True, method=method, history=[{"month": m, "value": rnd(v)} for m, v in series],
                    points=pts, accuracy_pct=acc, metrics=metrics)


def advice(fc: Forecast, spec: dict, fmt) -> list[str]:
    """Domain-pack advice rules → concrete, computed suggestions (officer decides)."""
    if not fc.ok:
        return []
    m = fc.metrics
    ch = m.get("headline_change_pct")
    rules = spec.get("advice", {})
    pct = lambda v: f"{v:.1f}"
    vals = {**{k: (fmt(v) if isinstance(v, (int, float)) else v) for k, v in m.items() if v is not None},
            "change_pct": pct(ch) if ch is not None else "—", "abs_change_pct": pct(abs(ch)) if ch is not None else "—",
            "series": spec.get("series", "this series")}
    out = []
    if ch is not None and ch <= -spec.get("threshold_pct", 10) and rules.get("decline"):
        out.append(rules["decline"].format(**vals))
    elif ch is not None and ch >= spec.get("threshold_pct", 10) and rules.get("rise"):
        out.append(rules["rise"].format(**vals))
    elif rules.get("stable"):
        out.append(rules["stable"].format(**vals))
    if rules.get("seasonal"):
        out.append(rules["seasonal"].format(**vals))
    if fc.accuracy_pct is not None and fc.accuracy_pct < 60:
        out.append(f"Treat this outlook with caution: backtested accuracy is {fc.accuracy_pct:.1f}%.")
    return out
