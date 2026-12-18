from typing import Final

ROLES: Final = ("owner", "admin", "finance", "project_manager", "viewer")

_ALL = frozenset(ROLES)
_OA = frozenset({"owner", "admin"})
_OAF = frozenset({"owner", "admin", "finance"})
_OAP = frozenset({"owner", "admin", "project_manager"})
_WRITE_CLIENT = frozenset({"owner", "admin", "finance", "project_manager"})

# Permission -> roles that hold it. Mirrors the matrix in the spec.
PERMISSION_ROLES: Final[dict[str, frozenset[str]]] = {
    "org:manage": _OA,
    "member:manage": _OA,
    "client:read": _ALL,
    "project:read": _ALL,
    "retainer:read": _ALL,
    "invoice:read": _ALL,
    "client:write": _WRITE_CLIENT,
    "project:write": _OAP,
    "retainer:write": _OAF,
    "invoice:write": _OAF,
    "invoice:issue": _OAF,
    "invoice:void": _OAF,
    "payment:read": _OAF,
    "payment:write": _OAF,
    "cost:read": _OAF,
    "cost:write": _OAF,
    "margin:read": _OAF,
    "report:read": _OAF,
    "export": _OAF,
    "audit:read": _OA,
}


def has_permission(role: str, permission: str) -> bool:
    return role in PERMISSION_ROLES[permission]
