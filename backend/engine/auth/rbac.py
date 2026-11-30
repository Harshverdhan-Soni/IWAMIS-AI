# backend/engine/auth/rbac.py
# Role → module access and row scope. Fail-closed everywhere.
from __future__ import annotations

from dataclasses import dataclass, field


class AccessDenied(Exception):
    pass


@dataclass(frozen=True)
class Principal:
    username: str
    role: str
    scope_level: str                     # "state" | "divisions"
    scope_ids: tuple = field(default_factory=tuple)   # division ids when scope_level == divisions
    full_name: str = ""


def allowed_modules(roles: dict, enabled_modules: list, role: str) -> list[str]:
    r = roles.get(role)
    if not r:
        return []
    enabled = [m["id"] for m in enabled_modules]
    if r.get("modules") == "*":
        return enabled
    return [m for m in r.get("modules") or [] if m in enabled]


def check_module(roles: dict, enabled_modules: list, p: Principal, module_id: str) -> None:
    if module_id not in allowed_modules(roles, enabled_modules, p.role):
        raise AccessDenied(f"Role '{p.role}' has no access to module '{module_id}'")


def role_flag(roles: dict, role: str, flag: str) -> bool:
    return bool((roles.get(role) or {}).get(flag))


def scope_clause(template_scope: dict, p: Principal, column: str | None = None):
    """Return (sql_fragment, params) restricting rows to the principal's scope.

    - template level 'public'  → no restriction (department-wide aggregates)
    - principal 'state'        → no restriction
    - template 'division' + principal 'divisions' → column = ANY(:_scope_ids)
    - anything else            → AccessDenied (fail closed)
    """
    level = template_scope.get("level")
    if level == "public" or p.scope_level == "state":
        return "", {}
    if level == "state":
        raise AccessDenied("This analysis is available to state-level roles only")
    if level == "division" and p.scope_level == "divisions":
        if not p.scope_ids:
            raise AccessDenied("No divisions are assigned to your account")
        col = column or template_scope["column"]
        return f"AND {col} = ANY(:_scope_ids)", {"_scope_ids": list(p.scope_ids)}
    raise AccessDenied("Your data scope does not cover this analysis")
