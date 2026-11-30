# backend/engine/audit.py
# Adapted from SAHAYAK-AI backend/audit.py @ b109a34: best-effort writes —
# a state-DB outage must never break the request being recorded.
import logging

from sqlalchemy import func, select

from engine.db import StateSession
from engine.models import AuditLog

_log = logging.getLogger("iwamis.audit")


async def log_action(username: str, role: str, action: str, action_type: str, outcome: str,
                     module: str = "", template_id: str = "", verification: str = "n/a",
                     query: str = "") -> None:
    try:
        async with StateSession() as s:
            s.add(AuditLog(username=username or "unknown", role=role or "", action=action[:1000],
                           action_type=action_type, outcome=outcome, module=module,
                           template_id=template_id, verification=verification,
                           query=(query or "")[:300]))
            await s.commit()
    except Exception as e:  # pragma: no cover
        _log.warning(f"audit write failed: {e}")


async def get_audit_logs(limit: int = 50, offset: int = 0, username: str | None = None) -> dict:
    try:
        async with StateSession() as s:
            q = select(AuditLog)
            c = select(func.count()).select_from(AuditLog)
            if username:
                q, c = q.where(AuditLog.username == username), c.where(AuditLog.username == username)
            total = (await s.execute(c)).scalar() or 0
            rows = (await s.execute(q.order_by(AuditLog.id.desc()).limit(limit).offset(offset))).scalars().all()
        return {"total": total, "logs": [{
            "ts": r.created_at.isoformat(timespec="seconds") if r.created_at else "",
            "user": r.username, "role": r.role, "action": r.action, "type": r.action_type,
            "outcome": r.outcome, "module": r.module, "template": r.template_id,
            "verification": r.verification, "query": r.query} for r in rows]}
    except Exception as e:  # pragma: no cover
        _log.warning(f"audit read failed: {e}")
        return {"total": 0, "logs": []}
