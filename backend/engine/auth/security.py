# backend/engine/auth/security.py — password hashing, JWT, login lockout
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from engine.config import settings

ALGO = "HS256"


def hash_password(pw: str) -> str:
    if len(pw) < 10:
        raise ValueError("Password must be at least 10 characters")
    return bcrypt.hashpw(pw.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode()


def verify_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


def create_token(username: str, role: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": username, "role": role, "iat": now,
               "exp": now + timedelta(minutes=settings.JWT_TTL_MINUTES)}
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=ALGO)


def decode_token(token: str) -> dict:
    return jwt.decode(token, settings.JWT_SECRET, algorithms=[ALGO])


class LoginThrottle:
    """In-memory per-username lockout after repeated failures (process-local)."""

    def __init__(self, max_failures: int, lockout_minutes: int):
        self.max, self.window = max_failures, lockout_minutes * 60
        self._fails: dict[str, list[float]] = {}

    def locked(self, user: str) -> bool:
        now = time.time()
        recent = [t for t in self._fails.get(user, []) if now - t < self.window]
        self._fails[user] = recent
        return len(recent) >= self.max

    def fail(self, user: str) -> None:
        self._fails.setdefault(user, []).append(time.time())

    def reset(self, user: str) -> None:
        self._fails.pop(user, None)


throttle = LoginThrottle(settings.LOGIN_MAX_FAILURES, settings.LOGIN_LOCKOUT_MINUTES)
