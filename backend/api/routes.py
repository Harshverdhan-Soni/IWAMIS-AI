# backend/api/routes.py
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from api.deps import current_user, require_flag, to_principal
from api.state import entities, pack
from engine.audit import get_audit_logs, log_action
from engine.auth.rbac import AccessDenied, Principal, allowed_modules, check_module
from engine.auth.security import create_token, hash_password, throttle, verify_password
from engine.config import settings
from engine.db import StateSession
from engine.models import AppUser
from engine.orchestrator import answer, compute_forecast, run_template, scope_label

router = APIRouter(prefix="/api")


# ── auth ────────────────────────────────────────────────────────────
class LoginReq(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=200)


def _user_payload(p: Principal) -> dict:
    return {"username": p.username, "full_name": p.full_name, "role": p.role,
            "role_label": pack.roles[p.role].get("label", p.role), "scope_level": p.scope_level,
            "scope_ids": list(p.scope_ids),
            "modules": allowed_modules(pack.roles, pack.enabled_modules, p.role),
            "can_manage_users": bool(pack.roles[p.role].get("can_manage_users")),
            "can_view_audit": bool(pack.roles[p.role].get("can_view_audit"))}


@router.post("/auth/login")
async def login(req: LoginReq):
    uname = req.username.strip().lower()
    if throttle.locked(uname):
        raise HTTPException(429, "Too many failed attempts. Try again later.")
    async with StateSession() as s:
        u = (await s.execute(select(AppUser).where(AppUser.username == uname))).scalar_one_or_none()
        if not u or not u.active or not verify_password(req.password, u.password_hash):
            throttle.fail(uname)
            await log_action(uname, "", "Login failed", "Login", "Denied")
            raise HTTPException(401, "Invalid username or password")
        u.last_login_at = datetime.utcnow()
        await s.commit()
    throttle.reset(uname)
    p = to_principal(u)
    await log_action(p.username, p.role, "Login", "Login", "Completed")
    return {"token": create_token(p.username, p.role), "user": _user_payload(p)}


@router.get("/me")
async def me(p: Principal = Depends(current_user)):
    return _user_payload(p)


# ── domain metadata ─────────────────────────────────────────────────
@router.get("/domain")
async def domain_info():
    d = pack.domain
    return {"name": d["name"], "long_name": d.get("long_name"), "theme": d.get("theme", {}),
            "data_as_of": d.get("data_as_of"), "data_mode": settings.DATA_MODE,
            "show_data_notice": settings.SHOW_DATA_NOTICE,
            "home_suggestions": d.get("home_suggestions", []),
            "modules": [{**{k: m.get(k) for k in ("id", "name", "menu_label", "phase", "enabled", "summary", "icon")}, "no": m.get("code")}
                        for m in pack.modules]}


@router.get("/glossary")
async def glossary(p: Principal = Depends(current_user)):
    return pack.glossary.get("terms", {})


# ── modules / dashboard ─────────────────────────────────────────────
def _tpl_meta(t):
    return {"id": t.id, "title": t.title, "shape": t.shape, "kpi": t.kpi, "labels": t.labels,
            "chart": t.chart, "featured": t.featured,
            "forecast": {"series": t.forecast.get("series", t.title)} if t.forecast else None}


@router.get("/modules")
async def modules(p: Principal = Depends(current_user)):
    ids = allowed_modules(pack.roles, pack.enabled_modules, p.role)
    return [{**{k: m.get(k) for k in ("id", "name", "menu_label", "summary", "icon")}, "no": m.get("code"),
             "suggestions": m.get("suggestions", []),
             "templates": [_tpl_meta(t) for t in pack.templates_for(m["id"])]}
            for m in pack.enabled_modules if m["id"] in ids]


@router.get("/modules/{module_id}/kpis")
async def module_kpis(module_id: str, p: Principal = Depends(current_user)):
    try:
        check_module(pack.roles, pack.enabled_modules, p, module_id)
    except AccessDenied as e:
        await log_action(p.username, p.role, f"KPI denied: {module_id}", "Denied", "Denied", module_id)
        raise HTTPException(403, str(e))
    out = []
    for t in pack.templates_for(module_id):
        if not t.kpi:
            continue
        try:
            rows = await run_template(pack, t, p, {})
            out.append({**_tpl_meta(t), "values": rows[0] if rows else {}, "error": None})
        except AccessDenied as e:
            out.append({**_tpl_meta(t), "values": {}, "error": str(e)})
        except Exception as e:
            out.append({**_tpl_meta(t), "values": {}, "error": "Data unavailable"})
    await log_action(p.username, p.role, f"Dashboard: {module_id}", "Query", "Completed", module_id)
    return {"module": module_id, "scope": scope_label(p, {}), "kpis": out}


class RunReq(BaseModel):
    params: dict = {}


@router.post("/templates/{template_id}/run")
async def run(template_id: str, req: RunReq, p: Principal = Depends(current_user)):
    t = pack.templates.get(template_id)
    if not t:
        raise HTTPException(404, "Unknown analysis")
    try:
        rows = await run_template(pack, t, p, req.params)
    except AccessDenied as e:
        await log_action(p.username, p.role, f"Run denied: {template_id}", "Denied", "Denied", t.module, template_id)
        raise HTTPException(403, str(e))
    await log_action(p.username, p.role, f"Run: {t.title}", "Query", "Completed", t.module, template_id)
    return {"template": template_id, "title": t.title, "shape": t.shape, "labels": t.labels,
            "chart": t.chart, "rows": rows, "scope": scope_label(p, {})}


@router.get("/templates/{template_id}/forecast")
async def forecast_route(template_id: str, p: Principal = Depends(current_user)):
    t = pack.templates.get(template_id)
    if not t or not t.forecast:
        raise HTTPException(404, "No forecast for this analysis")
    try:
        f = await compute_forecast(pack, t, p)
    except AccessDenied as e:
        await log_action(p.username, p.role, f"Forecast denied: {template_id}", "Denied", "Denied", t.module, template_id)
        raise HTTPException(403, str(e))
    await log_action(p.username, p.role, f"Forecast: {t.title}", "Query", "Completed", t.module, template_id)
    return f


# ── chat ────────────────────────────────────────────────────────────
class ChatReq(BaseModel):
    message: str = Field(min_length=1, max_length=500)
    module: Optional[str] = None


@router.post("/chat")
async def chat(req: ChatReq, p: Principal = Depends(current_user)):
    try:
        res = await answer(pack, entities, p, req.message, req.module)
    except Exception as e:
        await log_action(p.username, p.role, "Chat error", "Chat", "Error", req.module or "", query=req.message)
        raise HTTPException(500, "Could not answer — please retry")
    v = (res.get("verification") or {}).get("status", "n/a")
    await log_action(p.username, p.role, f"Chat: {req.message[:80]}", "Chat",
                     "Denied" if res["mode"] == "denied" else "Completed",
                     res.get("module") or req.module or "", res.get("template") or "", v, req.message)
    return res


class ExportLog(BaseModel):
    what: str = Field(max_length=20)            # csv | png | svg | chat
    name: str = Field(default="", max_length=200)
    template: Optional[str] = Field(default=None, max_length=80)
    source: Optional[str] = Field(default=None, max_length=20)
    count: Optional[int] = None


@router.post("/audit/export")
async def audit_export(req: ExportLog, p: Principal = Depends(current_user)):
    """Record a client-side download (data the user already sees). Best effort."""
    t = pack.templates.get(req.template or "")
    await log_action(p.username, p.role, f"Download {req.what.upper()}: {req.name}"[:300], "Export", "Completed",
                     t.module if t else (req.source or ""), req.template or "", "n/a", req.name)
    return {"ok": True}


# ── admin ───────────────────────────────────────────────────────────
@router.get("/audit")
async def audit(limit: int = 50, offset: int = 0, user: Optional[str] = None,
                p: Principal = Depends(require_flag("can_view_audit"))):
    return await get_audit_logs(min(limit, 200), offset, user)


class NewUser(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[a-z0-9._-]+$")
    full_name: str = ""
    password: str = Field(min_length=10, max_length=200)
    role: str
    scope_ids: list[int] = []


@router.post("/admin/users")
async def create_user(req: NewUser, p: Principal = Depends(require_flag("can_manage_users"))):
    if req.role not in pack.roles:
        raise HTTPException(400, "Unknown role")
    level = pack.roles[req.role]["scope_level"]
    if level == "divisions" and not req.scope_ids:
        raise HTTPException(400, "This role needs at least one division id in scope_ids")
    async with StateSession() as s:
        if (await s.execute(select(AppUser).where(AppUser.username == req.username))).scalar_one_or_none():
            raise HTTPException(409, "Username exists")
        s.add(AppUser(username=req.username, full_name=req.full_name, password_hash=hash_password(req.password),
                      role=req.role, scope_level=level, scope_ids=",".join(map(str, req.scope_ids))))
        await s.commit()
    await log_action(p.username, p.role, f"Created user {req.username} ({req.role})", "Admin", "Completed")
    return {"ok": True}
