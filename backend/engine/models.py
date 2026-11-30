# backend/engine/models.py — IWAMIS-AI state tables
# AuditLog adapted from SAHAYAK-AI models/sahayak_models.py @ b109a34
# (+ role, template_id, verification columns).
from sqlalchemy import Boolean, Column, DateTime, Index, Integer, String, Text, func

from engine.db import StateBase


class AppUser(StateBase):
    __tablename__ = "app_user"
    id            = Column(Integer, primary_key=True, autoincrement=True)
    username      = Column(String(64), unique=True, nullable=False)
    full_name     = Column(String(200), default="")
    password_hash = Column(String(200), nullable=False)
    role          = Column(String(32), nullable=False)
    scope_level   = Column(String(16), nullable=False)       # state | divisions
    scope_ids     = Column(Text, default="")                 # comma-separated division ids
    active        = Column(Boolean, default=True, nullable=False)
    created_at    = Column(DateTime, server_default=func.now())
    last_login_at = Column(DateTime)


class AuditLog(StateBase):
    __tablename__ = "audit_log"
    id           = Column(Integer, primary_key=True, autoincrement=True)
    created_at   = Column(DateTime, server_default=func.now())
    username     = Column(String(64))
    role         = Column(String(32))
    action       = Column(Text, nullable=False)
    action_type  = Column(String(50))     # Login | Query | Chat | Denied | Admin
    outcome      = Column(String(50))     # Completed | Denied | Error
    module       = Column(String(50))
    template_id  = Column(String(80))
    verification = Column(String(20))     # verified | flagged | no_figures | n/a
    query        = Column(String(300))

    __table_args__ = (Index("idx_audit_user_ts", "username", "created_at"),
                      Index("idx_audit_ts", "created_at"))
