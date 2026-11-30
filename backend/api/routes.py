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
from engine.sqlbuild import clean_params
from engine import trace as wtrace
from api.state import entities as _entities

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
            "chart": t.chart, "featured": t.featured, "filters": sorted(t.filters),
            "forecast": {"series": t.forecast.get("series", t.title)} if t.forecast else None}


@router.get("/modules")
async def modules(p: Principal = Depends(current_user)):
    ids = allowed_modules(pack.roles, pack.enabled_modules, p.role)
    return [{**{k: m.get(k) for k in ("id", "name", "menu_label", "summary", "icon")}, "no": m.get("code"),
             "suggestions": m.get("suggestions", []),
             "templates": [_tpl_meta(t) for t in pack.templates_for(m["id"])]}
            for m in pack.enabled_modules if m["id"] in ids]


COMMON_FILTERS = ("division", "district", "fy", "asset_type")


def _filter_args(division=None, district=None, fy=None, asset_type=None) -> dict:
    return clean_params({"division": division, "district": district, "fy": fy, "asset_type": asset_type})


def _filter_labels(params: dict) -> dict:
    """Human labels of the active filters (for the scope line)."""
    out = {}
    for k in ("division", "district"):
        if k in params:
            name = next((n for i, n, _ in _entities.values.get(k, []) if i == params[k]), str(params[k]))
            out[k] = name
    if "fy" in params:
        out["FY"] = params["fy"]
    if "asset_type" in params:
        out["asset"] = params["asset_type"].capitalize() + "s"
    return out


def _not_applied(t, params: dict) -> list:
    return [k for k in params if k in COMMON_FILTERS and k not in t.filters]


@router.get("/filters")
async def filter_options(p: Principal = Depends(current_user)):
    """Options for the common filter bar (division list honours the user's scope)."""
    from datetime import date
    divs = [(i, n) for i, n, _ in entities.values.get("division", [])]
    if p.scope_level != "state":
        divs = [d for d in divs if d[0] in p.scope_ids]
    today = date.today()
    start = today.year if today.month >= 4 else today.year - 1
    fys = [f"{y}-{str(y + 1)[-2:]}" for y in range(start, start - 6, -1)]
    return {"division": [{"id": i, "name": n} for i, n in sorted(divs, key=lambda x: x[1])],
            "district": [{"id": i, "name": n} for i, n, _ in sorted(entities.values.get("district", []), key=lambda x: x[1])],
            "fy": fys, "current_fy": fys[0],
            "asset_type": [{"id": "road", "name": "Roads"}, {"id": "bridge", "name": "Bridges"}, {"id": "building", "name": "Buildings"}]}


@router.get("/modules/{module_id}/kpis")
async def module_kpis(module_id: str, division: Optional[int] = None, district: Optional[int] = None,
                      fy: Optional[str] = None, asset_type: Optional[str] = None,
                      p: Principal = Depends(current_user)):
    params = _filter_args(division, district, fy, asset_type)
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
            rows = await run_template(pack, t, p, params)
            out.append({**_tpl_meta(t), "values": rows[0] if rows else {}, "error": None, "not_applied": _not_applied(t, params)})
        except AccessDenied as e:
            out.append({**_tpl_meta(t), "values": {}, "error": str(e)})
        except Exception as e:
            out.append({**_tpl_meta(t), "values": {}, "error": "Data unavailable"})
    await log_action(p.username, p.role, f"Dashboard: {module_id}", "Query", "Completed", module_id)
    return {"module": module_id, "scope": scope_label(p, _filter_labels(params)), "kpis": out}


class RunReq(BaseModel):
    params: dict = {}


@router.post("/templates/{template_id}/run")
async def run(template_id: str, req: RunReq, p: Principal = Depends(current_user)):
    t = pack.templates.get(template_id)
    if not t:
        raise HTTPException(404, "Unknown analysis")
    try:
        params = clean_params(req.params)
        rows = await run_template(pack, t, p, params)
    except AccessDenied as e:
        await log_action(p.username, p.role, f"Run denied: {template_id}", "Denied", "Denied", t.module, template_id)
        raise HTTPException(403, str(e))
    await log_action(p.username, p.role, f"Run: {t.title}", "Query", "Completed", t.module, template_id)
    return {"template": template_id, "title": t.title, "shape": t.shape, "labels": t.labels,
            "chart": t.chart, "rows": rows, "scope": scope_label(p, _filter_labels({k: v for k, v in params.items() if k in t.filters})),
            "not_applied": _not_applied(t, params)}


@router.get("/templates/{template_id}/forecast")
async def forecast_route(template_id: str, division: Optional[int] = None, district: Optional[int] = None,
                         asset_type: Optional[str] = None, p: Principal = Depends(current_user)):
    t = pack.templates.get(template_id)
    if not t or not t.forecast:
        raise HTTPException(404, "No forecast for this analysis")
    try:
        # forecasts need full monthly history, so the financial-year filter is never applied here
        params = {k: v for k, v in _filter_args(division, district, None, asset_type).items() if k in t.filters}
        f = await compute_forecast(pack, t, p, params)
        if params:
            f["scope"] = scope_label(p, _filter_labels(params))
    except AccessDenied as e:
        await log_action(p.username, p.role, f"Forecast denied: {template_id}", "Denied", "Denied", t.module, template_id)
        raise HTTPException(403, str(e))
    await log_action(p.username, p.role, f"Forecast: {t.title}", "Query", "Completed", t.module, template_id)
    return f


# ── home: headline strip, sidebar badges, budget ───────────────────
async def _badges(p: Principal, cache: dict) -> dict:
    mods = set(allowed_modules(pack.roles, pack.enabled_modules, p.role))
    out = {}
    for mod, items in (pack.domain.get("badges") or {}).items():
        if mod not in mods:
            continue
        total, hints = 0, []
        for b in items:
            t = pack.templates[b["template"]]
            fields = b.get("fields") or (t.chart or {}).get("parts", [])[:-1]
            try:
                row = await _cached(t, p, cache)
            except Exception:
                continue
            n = sum(int(row.get(f) or 0) for f in fields)
            total += n
            hints.append(b.get("hint") or f"{t.title}: {n} awaiting action")
        out[mod] = {"count": total, "hint": "; ".join(hints)}
    return out


async def _cached(t, p: Principal, cache: dict) -> dict:
    if t.id not in cache:
        rows = await run_template(pack, t, p, {})
        cache[t.id] = rows[0] if rows else {}
    return cache[t.id]


@router.get("/home")
async def home(p: Principal = Depends(current_user)):
    cache: dict = {}
    mods = set(allowed_modules(pack.roles, pack.enabled_modules, p.role))
    badges = await _badges(p, cache)
    tiles = []
    for h in pack.domain.get("headline") or []:
        if h.get("kind") == "pending_total":
            if badges:
                tiles.append({**h, "value": sum(b["count"] for b in badges.values()),
                              "hint": "Items awaiting action across your modules (see the counts in the menu)"})
            continue
        if h["module"] not in mods:
            continue
        try:
            row = await _cached(pack.templates[h["template"]], p, cache)
        except Exception:
            continue
        tiles.append({**h, "value": row.get(h["field"])})
    budget = None
    bt = pack.templates.get("billing.budget_vs_expenditure")
    if bt and bt.module in mods:
        try:
            rows = await run_template(pack, bt, p, {})
            budget = {"template": bt.id, "title": bt.title, "rows": rows, "labels": bt.labels, "chart": bt.chart,
                      "scope": scope_label(p, {})}
        except AccessDenied:
            budget = None
    await log_action(p.username, p.role, "Home dashboard", "Query", "Completed")
    return {"headline": tiles, "badges": badges, "budget": budget, "scope": scope_label(p, {}),
            "trace_available": wtrace.available(pack, p), "map_available": bool(_map_layers(p))}


# ── GIS map ─────────────────────────────────────────────────────────
def _map_layers(p: Principal) -> list:
    mods = set(allowed_modules(pack.roles, pack.enabled_modules, p.role))
    out = []
    for lay in (pack.domain.get("map") or {}).get("layers", []):
        t = pack.templates[lay["template"]]
        if t.module in mods:
            m = pack.module(t.module) or {}
            out.append({**lay, "module": t.module, "module_name": m.get("menu_label") or m.get("name"),
                        "filters": sorted(t.filters), "labels": t.labels, "chart": t.chart})
    return out


@router.get("/map")
async def map_config(p: Principal = Depends(current_user)):
    cfg = pack.domain.get("map") or {}
    return {"tile_url": cfg.get("tile_url", ""), "attribution": cfg.get("attribution", ""),
            "center": cfg.get("center", [33.6, 75.0]), "zoom": cfg.get("zoom", 7), "layers": _map_layers(p),
            "scope": scope_label(p, {})}


# ── Work Trace ──────────────────────────────────────────────────────
@router.get("/trace/search")
async def trace_search(q: str = "", p: Principal = Depends(current_user)):
    q = q.strip()[:80]
    try:
        pid = int(q) if q.isdigit() else None
        rows = await wtrace.search(pack, p, "" if pid else q, project=pid, limit=15)
    except AccessDenied as e:
        raise HTTPException(403, str(e))
    await log_action(p.username, p.role, f"Work Trace search: {q}"[:300], "Query", "Completed", query=q)
    return {"q": q, "rows": rows}


@router.get("/trace/{project_id}")
async def trace_work(project_id: int, p: Principal = Depends(current_user)):
    try:
        tr = await wtrace.full(pack, p, project_id)
    except AccessDenied as e:
        await log_action(p.username, p.role, f"Work Trace denied: {project_id}", "Denied", "Denied")
        raise HTTPException(403, str(e))
    if not tr:
        raise HTTPException(404, "No such work within your scope")
    await log_action(p.username, p.role, f"Work Trace: {project_id}", "Query", "Completed", "", "work_trace")
    return tr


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
    what: str = Field(max_length=20)            # xlsx | csv | png | svg | chat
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
