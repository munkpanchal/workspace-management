import pytest

from app.core.permissions import PERMISSION_ROLES, ROLES, has_permission

O, A, F, P, V = "owner", "admin", "finance", "project_manager", "viewer"

# Written out independently of permissions.py so a typo in either is caught.
EXPECTED: dict[str, set[str]] = {
    "org:manage": {O, A},
    "member:manage": {O, A},
    "client:read": {O, A, F, P, V},
    "project:read": {O, A, F, P, V},
    "retainer:read": {O, A, F, P, V},
    "invoice:read": {O, A, F, P, V},
    "client:write": {O, A, F, P},
    "project:write": {O, A, P},
    "retainer:write": {O, A, F},
    "invoice:write": {O, A, F},
    "invoice:issue": {O, A, F},
    "invoice:void": {O, A, F},
    "payment:read": {O, A, F},
    "payment:write": {O, A, F},
    "cost:read": {O, A, F},
    "cost:write": {O, A, F},
    "margin:read": {O, A, F},
    "report:read": {O, A, F},
    "export": {O, A, F},
    "audit:read": {O, A},
}


def test_every_permission_is_in_the_matrix() -> None:
    assert set(PERMISSION_ROLES) == set(EXPECTED)


@pytest.mark.parametrize("permission", sorted(EXPECTED))
@pytest.mark.parametrize("role", ROLES)
def test_matrix_cell(role: str, permission: str) -> None:
    assert has_permission(role, permission) is (role in EXPECTED[permission])
