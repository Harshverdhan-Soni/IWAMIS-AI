# backend/cli.py — create users from the server shell (no default passwords).
#   docker compose -p iwamis exec iwamis-backend python cli.py create-user admin --role admin
import argparse
import asyncio
import getpass

from sqlalchemy import select

from api.state import pack
from engine.auth.security import hash_password
from engine.db import StateSession, create_state_tables
from engine.models import AppUser


async def create_user(a):
    if a.role not in pack.roles:
        raise SystemExit(f"Unknown role. Choose: {', '.join(pack.roles)}")
    level = pack.roles[a.role]["scope_level"]
    ids = [int(x) for x in (a.divisions or "").split(",") if x.strip()]
    if level == "divisions" and not ids:
        raise SystemExit("This role is division-scoped: pass --divisions 12,14")
    pw = getpass.getpass("Password (min 10 chars): ")
    if pw != getpass.getpass("Repeat: "):
        raise SystemExit("Passwords differ")
    await create_state_tables()
    async with StateSession() as s:
        if (await s.execute(select(AppUser).where(AppUser.username == a.username))).scalar_one_or_none():
            raise SystemExit("Username exists")
        s.add(AppUser(username=a.username.lower(), full_name=a.name or "", password_hash=hash_password(pw),
                      role=a.role, scope_level=level, scope_ids=",".join(map(str, ids))))
        await s.commit()
    print(f"Created {a.username} ({a.role}, scope={level} {ids or ''})")


async def check_data(a):
    """Run every analysis on the source DB (read-only) and report: OK + rows, or the error.
    Figure integrity: nothing is shown until every analysis runs on the real data."""
    import csv, time
    from datetime import datetime
    from engine.auth.rbac import Principal
    from engine.config import settings
    from engine.db import run_select
    from engine.sqlbuild import render
    if settings.DATA_MODE == "demo":
        raise SystemExit("DATA_MODE=demo — set DATA_MODE=dump first (check-data needs the source database).")
    p = Principal("check", "admin", "state")
    rows, fails = [], 0
    for t in sorted(pack.templates.values(), key=lambda x: x.id):
        params = {"project": 0} if t.group and t.group != "search" else ({"q1": "road"} if t.group == "search" else {})
        sql, b = render(t, p, params)
        t0 = time.time()
        try:
            out = await run_select(sql, b)
            import json as _json
            _json.dumps(out, allow_nan=False, default=str)      # what the browser receives must be valid JSON
            note = ""
            if t.shape == "scalar" and out:
                note = "; ".join(f"{k}={v}" for k, v in out[0].items())[:200]
            rows.append([t.id, t.module, "OK", len(out), round(time.time() - t0, 2), note])
        except Exception as e:
            fails += 1
            rows.append([t.id, t.module, "FAIL", 0, round(time.time() - t0, 2), str(e).splitlines()[0][:300]])
        print(f"{rows[-1][2]:4} {t.id:45} rows={rows[-1][3]:<5} {rows[-1][5][:110]}")
    # unit probe: amounts stored in lakh or rupees?
    try:
        u = await run_select("SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY approve_amount) AS median_aa, "
                             "max(approve_amount) AS max_aa FROM jkpwd.project WHERE approve_amount > 0", {})
        print(f"\nAA amount median={u[0]['median_aa']} max={u[0]['max_aa']}  "
              "(median in the tens/hundreds → stored in lakh; in lakhs/crores of digits → stored in rupees)")
    except Exception as e:
        print(f"unit probe failed: {e}")
    path = f"/app/data/check_data_{datetime.now():%Y%m%d_%H%M}.csv"
    with open(path, "w", newline="") as f:
        csv.writer(f).writerows([["template", "module", "status", "rows", "seconds", "detail"]] + rows)
    print(f"\n{len(rows) - fails} OK, {fails} FAILED — report: {path} (on the server: IWAMIS-AI/data/)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("create-user")
    c.add_argument("username")
    c.add_argument("--role", required=True)
    c.add_argument("--name")
    c.add_argument("--divisions", help="comma-separated division ids for division-scoped roles")
    sub.add_parser("check-data", help="run every analysis on the source DB and report")
    a = ap.parse_args()
    asyncio.run(create_user(a) if a.cmd == "create-user" else check_data(a))
