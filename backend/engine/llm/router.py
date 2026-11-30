"""
Copied from SAHAYAK-AI backend/agents/llm_router.py @ b109a34 (unchanged logic).
IWAMIS defaults: small models (LLM_FAST_MODEL / LLM_HEAVY_MODEL set in .env).

llm_router.py  —  SAHAYAK-AI Priority 5b (Tier-2)

Two independent latency levers, both pure-stdlib and safe to drop in beside
policy_agent.py:

1. ResponseCache
   A TTL + LRU cache of grounded answers, keyed on
       (corpus signature, search mode, document scope, normalised query).
   LLM calls run at temperature 0 (deterministic), so an identical
   (query, mode, scope) over the same corpus produces the same answer — it is
   therefore safe to serve from cache. The corpus signature is supplied by the
   caller (derived from the loaded document set), so adding or removing a
   document changes the signature and transparently invalidates stale entries.
   The cache is in-memory and process-local; it is empty after every restart.

2. choose_model() — two-tier router
   A cheap, deterministic classifier (no extra LLM call) that sends simple
   single-fact lookups to a fast small model and reserves the 70B for genuine
   reasoning. needs_escalation() lets the caller retry a weak fast-model answer
   on the heavy model, bounding any quality loss.

Environment configuration (all optional):
    LLM_HEAVY_MODEL      default "llama3.3:70b"
    LLM_FAST_MODEL       default "llama3.1:8b"
    LLM_ROUTING_ENABLED  default "1"   ("0" -> always use the heavy model)
    LLM_CACHE_ENABLED    default "1"   ("0" -> disable the response cache)
    LLM_CACHE_TTL        default "900" (seconds)
    LLM_CACHE_MAX        default "256" (entries)
"""
import os
import re
import time
import hashlib
import threading
from collections import OrderedDict

HEAVY_MODEL = os.getenv("LLM_HEAVY_MODEL", "llama3.1:8b")
FAST_MODEL = os.getenv("LLM_FAST_MODEL", "llama3.2:3b")
ROUTING_ENABLED = os.getenv("LLM_ROUTING_ENABLED", "1") == "1"
CACHE_ENABLED = os.getenv("LLM_CACHE_ENABLED", "1") == "1"
CACHE_TTL = int(os.getenv("LLM_CACHE_TTL", "900"))
CACHE_MAX = int(os.getenv("LLM_CACHE_MAX", "256"))


# ── Response cache ───────────────────────────────────────────────────────────
class ResponseCache:
    def __init__(self, ttl=CACHE_TTL, maxsize=CACHE_MAX):
        self.ttl = ttl
        self.maxsize = maxsize
        self._store = OrderedDict()          # key -> (expiry_ts, value)
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    @staticmethod
    def _norm(query):
        return re.sub(r"\s+", " ", (query or "").strip().lower())

    def _key(self, query, mode, scope, corpus_sig):
        scope_sig = ",".join(sorted(scope)) if scope else "ALL"
        raw = f"{corpus_sig}|{mode}|{scope_sig}|{self._norm(query)}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def get(self, query, mode, scope, corpus_sig):
        if not CACHE_ENABLED:
            return None
        key = self._key(query, mode, scope, corpus_sig)
        now = time.time()
        with self._lock:
            item = self._store.get(key)
            if not item:
                self.misses += 1
                return None
            expiry, value = item
            if expiry < now:
                del self._store[key]
                self.misses += 1
                return None
            self._store.move_to_end(key)
            self.hits += 1
            return value

    def put(self, query, mode, scope, corpus_sig, value):
        if not CACHE_ENABLED:
            return
        key = self._key(query, mode, scope, corpus_sig)
        with self._lock:
            self._store[key] = (time.time() + self.ttl, value)
            self._store.move_to_end(key)
            while len(self._store) > self.maxsize:
                self._store.popitem(last=False)

    def clear(self):
        with self._lock:
            self._store.clear()

    def stats(self):
        total = self.hits + self.misses
        return {
            "enabled": CACHE_ENABLED,
            "hits": self.hits,
            "misses": self.misses,
            "hit_rate": round(self.hits / total, 3) if total else 0.0,
            "size": len(self._store),
            "ttl": self.ttl,
            "maxsize": self.maxsize,
        }


response_cache = ResponseCache()


# ── Two-tier model router ────────────────────────────────────────────────────
# Words that signal genuine reasoning / multi-step work -> heavy (70B) model.
_HEAVY_PATTERNS = re.compile(
    r"\b(compare|comparison|differ|difference|versus|vs\.?|why|explain|"
    r"calculat|comput|eligib|implicat|analy|assess|scenario|reconcile|"
    r"step[- ]by[- ]step|break ?down|draft|summar|justif|impact|"
    r"pros? and cons?|entitlement|how much|how many)\b",
    re.IGNORECASE,
)


def choose_model(query, num_sources=0):
    """
    Return (model_name, tier_label). Deterministic, no LLM call.

    Fast model when the query is a short single-fact lookup; heavy model when it
    shows reasoning intent, is long, or spans many documents.
    """
    if not ROUTING_ENABLED:
        return HEAVY_MODEL, "heavy"
    q = (query or "").strip()
    words = len(q.split())
    if _HEAVY_PATTERNS.search(q):
        return HEAVY_MODEL, "heavy"
    if words > 25:
        return HEAVY_MODEL, "heavy"
    if num_sources >= 4:
        return HEAVY_MODEL, "heavy"
    return FAST_MODEL, "fast"


# Phrase the grounding system prompt tells the model to emit when the answer
# isn't in the retrieved context. Kept in sync with policy_agent's system prompt.
NOT_FOUND_SENTINEL = "was not found in the retrieved sections"


def needs_escalation(answer):
    """
    True when a fast-model answer looks low-confidence and should be retried on
    the heavy model: empty, too short, an error string, or the 'not found'
    sentinel.
    """
    if not answer:
        return True
    a = answer.strip()
    if len(a) < 40:
        return True
    low = a.lower()
    if NOT_FOUND_SENTINEL in low:
        return True
    if low.startswith(("llm error", "ollama offline")):
        return True
    return False


# ── Tiny self-test (run:  python llm_router.py) ──────────────────────────────
if __name__ == "__main__":
    assert choose_model("What is the HRA rate?", 1)[1] == "fast"
    assert choose_model("Compare CL and EL entitlement", 2)[1] == "heavy"
    assert choose_model("x " * 30, 1)[1] == "heavy"
    assert choose_model("Define TA", 5)[1] == "heavy"          # many sources
    assert needs_escalation("") is True
    assert needs_escalation("This was not found in the retrieved sections.") is True
    assert needs_escalation("Rule 172(1) states the ceiling is Rs. 25,000 per month.") is False
    c = ResponseCache(ttl=100, maxsize=2)
    c.put("q", "hybrid", None, "sig1", {"answer": "A"})
    assert c.get("q", "hybrid", None, "sig1")["answer"] == "A"
    assert c.get("q", "hybrid", None, "sig2") is None          # corpus changed
    print("llm_router self-test: OK")
