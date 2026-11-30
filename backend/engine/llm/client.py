# backend/engine/llm/client.py
# Generalised from SAHAYAK-AI backend/agents/llm.py @ b109a34 (_chat_once).
# Change: keep_alive defaults to "5m" (NOT -1) because the host Ollama/GPU is
# shared with live SAHAYAK/Finance-Sahayak — IWAMIS must not pin VRAM.
from __future__ import annotations

import logging
import os
import re

import httpx

from engine.config import settings

log = logging.getLogger("iwamis.llm")
KEEP_ALIVE = os.getenv("LLM_KEEP_ALIVE", "5m")


async def chat(messages: list[dict], model: str | None = None, max_tokens: int = 400) -> str:
    model = model or settings.LLM_FAST_MODEL
    async with httpx.AsyncClient(timeout=settings.LLM_TIMEOUT_S) as client:
        r = await client.post(f"{settings.OLLAMA_BASE_URL}/api/chat", json={
            "model": model, "messages": messages, "stream": False, "keep_alive": KEEP_ALIVE,
            "options": {"temperature": 0, "num_predict": max_tokens, "num_ctx": settings.LLM_NUM_CTX,
                        "top_p": 0.9, "repeat_penalty": 1.1},
        })
        r.raise_for_status()
        return r.json()["message"]["content"].strip()


async def choose_template(question: str, options: list[tuple[str, str]]) -> str | None:
    """Ask the small model to pick ONE template id from a shortlist. The
    answer is validated against the shortlist; anything else → None."""
    listing = "\n".join(f"{tid}: {title}" for tid, title in options)
    msgs = [
        {"role": "system", "content": "You map an officer's question to exactly one analysis id from a list. "
                                      "Reply with the id only, or NONE if nothing fits."},
        {"role": "user", "content": f"Question: {question}\n\nAnalyses:\n{listing}\n\nId:"},
    ]
    try:
        out = await chat(msgs, max_tokens=20)
    except Exception as e:
        log.warning(f"choose_template failed: {e}")
        return None
    ids = {tid for tid, _ in options}
    for tok in re.findall(r"[a-z_]+\.[a-z_]+", out.lower()):
        if tok in ids:
            return tok
    return None


async def narrate(system_prompt: str, data: str, question: str) -> str:
    msgs = [{"role": "system", "content": system_prompt},
            {"role": "user", "content": f"COMPUTED DATA (ground truth):\n{data}\n\nOfficer question: {question}\n\n"
                                        "Answer using only the computed data above."}]
    return await chat(msgs)
