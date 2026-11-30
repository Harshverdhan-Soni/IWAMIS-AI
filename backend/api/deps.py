# backend/api/deps.py — auth dependencies
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select

from api.state import pack
from engine.auth.rbac import Principal, role_flag
from engine.auth.security import decode_token
from engine.db import StateSession
from engine.models import AppUser

bearer = HTTPBearer(auto_error=False)


def to_principal(u: AppUser) -> Principal:
    ids = tuple(int(x) for x in (u.scope_ids or "").split(",") if x.strip().isdigit())
    return Principal(username=u.username, role=u.role, scope_level=u.scope_level,
                     scope_ids=ids, full_name=u.full_name or "")


async def current_user(cred: HTTPAuthorizationCredentials = Depends(bearer)) -> Principal:
    if not cred:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
    try:
        claims = decode_token(cred.credentials)
    except Exception:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")
    async with StateSession() as s:
        u = (await s.execute(select(AppUser).where(AppUser.username == claims["sub"]))).scalar_one_or_none()
    if not u or not u.active or u.role not in pack.roles:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account inactive")
    return to_principal(u)   # role always re-read from DB, never trusted from the token


def require_flag(flag: str):
    async def _dep(p: Principal = Depends(current_user)) -> Principal:
        if not role_flag(pack.roles, p.role, flag):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Not permitted")
        return p
    return _dep
