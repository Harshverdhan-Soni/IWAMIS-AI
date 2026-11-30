# backend/engine/verification.py
# Copied from SAHAYAK-AI backend/agents/verification.py @ b109a34 (AF-11).
# IWAMIS changes: id-prefix exclusions and source label are configurable
# (set by the domain pack) instead of hard-coded 'nhm' / 'iHRMS'.
# ──────────────────────────────────────────────────────────────────────────
#  AF-11 — Numerical Verification & Provenance  (Priority 5)
#
#  Principle: figures are computed in CODE (the agent's db_context, which is
#  built directly from SQL against iHRMS). The LLM may *narrate* those figures
#  but must never invent, round, total, or re-derive a number. This module is
#  the guard that enforces it: it extracts every number the model reported and
#  checks each one against the computed ground truth, flagging anything it
#  cannot verify so an officer is never shown an unverified figure as fact.
#
#  Pure module — no DB, no I/O — so it is fully unit-testable.
# ──────────────────────────────────────────────────────────────────────────
import re

# Set by the domain loader at startup (domain.yaml -> verification.*)
ID_PREFIXES = ('nhm',)
SOURCE_LABEL = 'source'
from dataclasses import dataclass, field
from typing import List

# ── number patterns ───────────────────────────────────────────────────────
_CURRENCY = re.compile(r'(?:₹|Rs\.?\s?|INR\s?)\s?([\d,]+(?:\.\d+)?)', re.IGNORECASE)
_PERCENT  = re.compile(r'(\d+(?:\.\d+)?)\s?%')
_INDIAN   = re.compile(r'(?<![\d.,])(\d{1,2}(?:,\d{2})+,\d{3}(?:\.\d+)?)')  # 10,98,400 (lakh)
_GROUPED  = re.compile(r'(?<![\d.,])(\d{1,3}(?:,\d{3})+(?:\.\d+)?)')        # 12,568 (western)
_PLAINBIG = re.compile(r'(?<![\d.,])(\d{3,})(?![\d.,])')                    # 3+ digit plain run
# IWAMIS: amounts are in lakh, so small decimals (e.g. "538.42 lakh") are facts too
_DECIMAL  = re.compile(r'(?<![\d.,])(\d{1,3}(?:,\d{2,3})*\.\d+)(?![\d])')        # 538.42 / 1,234.5


def _norm(tok: str) -> float:
    return float(tok.replace(',', ''))


def extract_numbers(text: str) -> set:
    """Return the set of normalized numeric VALUES that read as reported facts
    (currency amounts, percentages, counts). Deliberately excludes things that
    merely *look* numeric but are not facts to verify:
      - 4-digit years (1900–2099)
      - digit runs that are part of an employee id (preceded by 'nhm')
    Small inline integers (1–2 digits, e.g. '3 days') are ignored as noise."""
    if not text:
        return set()
    vals = set()
    for m in _CURRENCY.finditer(text):
        vals.add(_norm(m.group(1)))
    for m in _PERCENT.finditer(text):
        vals.add(_norm(m.group(1)))
    for m in _INDIAN.finditer(text):
        vals.add(_norm(m.group(1)))
    for m in _GROUPED.finditer(text):
        vals.add(_norm(m.group(1)))
    for m in _DECIMAL.finditer(text):
        vals.add(_norm(m.group(1)))
    for m in _PLAINBIG.finditer(text):
        start = m.start(1)
        prefix = text[max(0, start - 4):start].lower()
        if any(px in prefix for px in ID_PREFIXES):
            continue  # part of a record id, not a reported figure
        raw = m.group(1)
        if len(raw) == 4 and raw.isdigit() and 1900 <= int(raw) <= 2099:
            continue  # looks like a year
        vals.add(_norm(raw))
    return vals


def _matches(value: float, truth: set, tol: float) -> bool:
    """A reported value is grounded if it equals (within tolerance) any figure
    in the computed ground truth. Tolerance absorbs rounding (49,613.00 vs
    49,613) but NOT model arithmetic (a sum/avg the agent did not compute)."""
    for t in truth:
        if abs(value - t) <= tol:
            return True
    return False


@dataclass
class VerificationResult:
    status: str                       # "verified" | "flagged" | "no_figures"
    verified: List[float] = field(default_factory=list)
    unverified: List[float] = field(default_factory=list)
    checked: int = 0
    note: str = ""

    def to_dict(self) -> dict:
        return {
            "status": self.status,
            "verified": self.verified,
            "unverified": self.unverified,
            "checked": self.checked,
            "note": self.note,
        }


def verify_answer(answer: str, db_context: str, tolerance: float = 1.0) -> VerificationResult:
    """Check every reported figure in `answer` against the computed `db_context`.

    Returns a VerificationResult:
      - status 'verified'   : every figure in the answer is grounded in the data
      - status 'flagged'    : one or more figures are NOT in the source data
      - status 'no_figures' : the answer reported no checkable figures
    """
    truth = extract_numbers(db_context)
    reported = extract_numbers(answer)

    if not reported:
        return VerificationResult(status="no_figures", checked=0,
                                  note="No numeric figures to verify in this answer.")

    verified, unverified = [], []
    for n in sorted(reported):
        (verified if _matches(n, truth, tolerance) else unverified).append(n)

    if unverified:
        shown = ", ".join(_fmt(x) for x in unverified)
        return VerificationResult(
            status="flagged", verified=verified, unverified=unverified,
            checked=len(reported),
            note=(f"{len(unverified)} figure(s) could not be matched to the {SOURCE_LABEL} "
                  f"source data and may be unreliable: {shown}. Confirm against the "
                  f"record before acting."),
        )
    return VerificationResult(
        status="verified", verified=verified, unverified=[], checked=len(reported),
        note=f"All {len(verified)} figure(s) verified against {SOURCE_LABEL} data.",
    )


def _fmt(x: float) -> str:
    return str(int(x)) if float(x).is_integer() else str(x)
