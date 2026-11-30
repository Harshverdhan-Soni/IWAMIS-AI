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


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("create-user")
    c.add_argument("username")
    c.add_argument("--role", required=True)
    c.add_argument("--name")
    c.add_argument("--divisions", help="comma-separated division ids for division-scoped roles")
    a = ap.parse_args()
    asyncio.run(create_user(a))
