"""One registry of tenant routes, shared by the cross-tenant and RBAC suites.

A route missing here fails test_registry_covers_every_tenant_route, so new tenant
endpoints cannot ship without isolation and permission coverage.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from tests.conftest import unique_email


@dataclass(frozen=True)
class Route:
    method: str
    path: str  # OpenAPI template, e.g. /api/v1/orgs/{org_id}/members/{member_id}
    permission: str | None  # None: any active member
    body: Callable[[], dict[str, Any]] | None = None
    # Path parameters other than org_id, filled from the org under test.
    resource_params: tuple[str, ...] = ()
    is_list: bool = False


ROUTES: tuple[Route, ...] = (
    Route("get", "/api/v1/orgs/{org_id}/members", "member:manage", is_list=True),
    Route(
        "patch",
        "/api/v1/orgs/{org_id}/members/{member_id}",
        "member:manage",
        body=dict,
        resource_params=("member_id",),
    ),
    Route(
        "post",
        "/api/v1/orgs/{org_id}/invitations",
        "member:manage",
        body=lambda: {"email": unique_email("inv"), "role": "viewer"},
    ),
)
