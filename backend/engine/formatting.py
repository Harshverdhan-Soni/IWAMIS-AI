# backend/engine/formatting.py
# Formats computed rows (the ground truth) for the UI, for the narration
# prompt, and as the deterministic fallback answer. All numbers shown to the
# user originate here — never from the model.
from __future__ import annotations

from engine.domain import Template


def indian(n, decimals: int | None = None) -> str:
    if n is None:
        return "—"
    if isinstance(n, bool):
        return "yes" if n else "no"
    if not isinstance(n, (int, float)):
        return str(n)
    neg = n < 0
    n = abs(n)
    if decimals is None:
        decimals = 0 if float(n).is_integer() else 2
    whole, _, frac = f"{n:.{decimals}f}".partition(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        whole = ",".join(groups + [tail])
    return ("-" if neg else "") + whole + (f".{frac}" if frac else "")


def fmt(v) -> str:
    return indian(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else ("—" if v is None else str(v))


def data_block(t: Template, rows: list[dict], scope_label: str, max_rows: int = 15) -> str:
    head = f"RESULT: {t.title}\nSCOPE: {scope_label}\n"
    if not rows:
        return head + "(no matching records)"
    if t.shape == "scalar":
        r = rows[0]
        return head + "\n".join(f"- {t.labels.get(k, k)}: {fmt(v)}" for k, v in r.items())
    cols = list(rows[0].keys())
    lines = [" | ".join(cols)] + [" | ".join(fmt(r[c]) for c in cols) for r in rows[:max_rows]]
    more = f"\n({len(rows) - max_rows} more rows not shown)" if len(rows) > max_rows else ""
    return head + f"ROWS: {len(rows)}\n" + "\n".join(lines) + more


def deterministic_answer(t: Template, rows: list[dict], scope_label: str) -> str:
    if not rows:
        return f"No matching records were found for “{t.title}” ({scope_label})."
    if t.shape == "scalar" and t.answer:
        vals = {k: fmt(v) for k, v in rows[0].items()}
        try:
            return t.answer.format(**vals) + f" (Scope: {scope_label}.)"
        except KeyError:
            pass
    if t.shape == "scalar":
        return "; ".join(f"{t.labels.get(k, k)}: {fmt(v)}" for k, v in rows[0].items()) + f" (Scope: {scope_label}.)"
    cols = list(rows[0].keys())
    show = [c for c in cols if not c.endswith("_id")][:3] or cols[:3]
    bullets = "\n".join("- " + ", ".join(f"{fmt(r[c])}" for c in show) for r in rows[:5])
    return f"{t.title} — {len(rows)} row(s) ({scope_label}). Top entries:\n{bullets}"
