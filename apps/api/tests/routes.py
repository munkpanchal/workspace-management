"""One registry of tenant routes, shared by the cross-tenant and RBAC suites.

A route missing here fails test_registry_covers_every_tenant_route, so new tenant
endpoints cannot ship without isolation and permission coverage.
"""

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from tests.conftest import unique_email
from tests.world import COST_BODY, RETAINER, unique_code

Ids = dict[str, str]
ID_KEYS = (
    "member_id",
    "client_id",
    "contact_id",
    "project_id",
    "cost_id",
    "invoice_id",
    "issued_invoice_id",
    "payment_id",
    "allocation_id",
    "retainer_id",
    "period_start",  # a date, not a resource: never swapped for a foreign one
)
P = "/api/v1/orgs/{org_id}"


@dataclass(frozen=True)
class Route:
    method: str
    path: str  # OpenAPI template
    permission: str | None  # None: any active member
    body: Callable[[Ids], dict[str, Any]] | None = None
    # True when the body names another resource (e.g. client_id): a foreign id must be a 422.
    body_refs_foreign: bool = False
    is_list: bool = False

    @property
    def params(self) -> list[str]:
        return [p for p in ID_KEYS if p != "period_start" and "{" + p + "}" in self.path]

    @property
    def destroys(self) -> str | None:
        """The last path parameter, when the route deletes what it acts on."""
        return self.params[-1] if self.method == "delete" and self.params else None


def _project_body(ids: Ids) -> dict[str, Any]:
    return {
        "client_id": ids["client_id"],
        "code": unique_code(),
        "name": "P",
        "billing_type": "fixed",
    }


ROUTES: tuple[Route, ...] = (
    Route("get", f"{P}/members", "member:manage", is_list=True),
    Route("patch", f"{P}/members/{{member_id}}", "member:manage", body=lambda i: {}),
    Route(
        "post",
        f"{P}/invitations",
        "member:manage",
        body=lambda i: {"email": unique_email("inv"), "role": "viewer"},
    ),
    Route("get", f"{P}/settings", None),
    Route("put", f"{P}/settings", "org:manage", body=lambda i: {"name": "Renamed"}),
    # No JSON body: an allowed role gets 415 (not an image), which is still "not forbidden".
    Route(
        "post", f"{P}/settings/invoice-preview", "org:manage", body=lambda i: {"name": "Renamed"}
    ),
    Route("put", f"{P}/settings/logo", "org:manage"),
    Route("delete", f"{P}/settings/logo", "org:manage"),
    Route("get", f"{P}/clients", "client:read", is_list=True),
    Route("post", f"{P}/clients", "client:write", body=lambda i: {"name": f"C {uuid.uuid4().hex}"}),
    Route("get", f"{P}/clients/{{client_id}}", "client:read"),
    Route(
        "patch",
        f"{P}/clients/{{client_id}}",
        "client:write",
        body=lambda i: {"legal_name": "X Ltd"},
    ),
    Route("delete", f"{P}/clients/{{client_id}}", "client:write"),
    Route("post", f"{P}/clients/{{client_id}}/archive", "client:write"),
    Route("post", f"{P}/clients/{{client_id}}/unarchive", "client:write"),
    Route("get", f"{P}/clients/{{client_id}}/contacts", "client:read"),
    Route(
        "post",
        f"{P}/clients/{{client_id}}/contacts",
        "client:write",
        body=lambda i: {"name": "Pat"},
    ),
    Route(
        "patch",
        f"{P}/clients/{{client_id}}/contacts/{{contact_id}}",
        "client:write",
        body=lambda i: {"phone": "99999"},
    ),
    Route("delete", f"{P}/clients/{{client_id}}/contacts/{{contact_id}}", "client:write"),
    Route("get", f"{P}/projects", "project:read", is_list=True),
    Route("post", f"{P}/projects", "project:write", body=_project_body, body_refs_foreign=True),
    Route("get", f"{P}/projects/{{project_id}}", "project:read"),
    Route(
        "patch", f"{P}/projects/{{project_id}}", "project:write", body=lambda i: {"name": "Renamed"}
    ),
    Route("delete", f"{P}/projects/{{project_id}}", "project:write"),
    Route("get", f"{P}/projects/{{project_id}}/costs", "cost:read"),
    Route(
        "post", f"{P}/projects/{{project_id}}/costs", "cost:write", body=lambda i: dict(COST_BODY)
    ),
    Route(
        "patch",
        f"{P}/projects/{{project_id}}/costs/{{cost_id}}",
        "cost:write",
        body=lambda i: {"description": "d"},
    ),
    Route("delete", f"{P}/projects/{{project_id}}/costs/{{cost_id}}", "cost:write"),
    Route("get", f"{P}/invoices", "invoice:read", is_list=True),
    Route(
        "post",
        f"{P}/invoices",
        "invoice:write",
        body=lambda i: {"client_id": i["client_id"], "place_of_supply_state_code": "27"},
        body_refs_foreign=True,
    ),
    Route("get", f"{P}/invoices/{{invoice_id}}", "invoice:read"),
    Route("patch", f"{P}/invoices/{{invoice_id}}", "invoice:write", body=lambda i: {"notes": "n"}),
    Route("delete", f"{P}/invoices/{{invoice_id}}", "invoice:write"),
    Route("post", f"{P}/invoices/{{invoice_id}}/issue", "invoice:issue"),
    Route(
        "post",
        f"{P}/invoices/{{invoice_id}}/void",
        "invoice:void",
        body=lambda i: {"reason": "entered twice"},
    ),
    Route(
        "post",
        f"{P}/invoices/{{invoice_id}}/send",
        "invoice:issue",
        body=lambda i: {"to": ["billing@example.com"]},
    ),
    Route("get", f"{P}/invoices/{{invoice_id}}/preview", "invoice:read"),
    Route("get", f"{P}/invoices/{{invoice_id}}/pdf", "invoice:read"),
    Route("get", f"{P}/invoices/{{invoice_id}}/credit-notes", "invoice:read"),
    Route(
        "post",
        f"{P}/invoices/{{invoice_id}}/credit-notes",
        "invoice:issue",
        body=lambda i: {"taxable_paise": 100, "gst_rate_bps": 1800, "reason": "Discount"},
    ),
    Route("get", f"{P}/payments", "payment:read", is_list=True),
    Route(
        "post",
        f"{P}/payments",
        "payment:write",
        body=lambda i: {
            "client_id": i["client_id"],
            "received_on": "2026-04-10",
            "method": "upi",
            "amount_paise": 1000,
        },
        body_refs_foreign=True,
    ),
    Route("get", f"{P}/payments/{{payment_id}}", "payment:read"),
    Route("delete", f"{P}/payments/{{payment_id}}", "payment:write"),
    Route(
        "post",
        f"{P}/payments/{{payment_id}}/allocations",
        "payment:write",
        body=lambda i: {"invoice_id": i["issued_invoice_id"], "cash_paise": 10},
    ),
    Route("delete", f"{P}/payments/{{payment_id}}/allocations/{{allocation_id}}", "payment:write"),
    Route("get", f"{P}/clients/{{client_id}}/summary", "payment:read"),
    Route("get", f"{P}/reports/aging", "report:read"),
    Route("get", f"{P}/reports/revenue", "report:read", is_list=True),
    Route("get", f"{P}/reports/margin", "margin:read", is_list=True),
    Route("get", f"{P}/reports/retainers", "report:read", is_list=True),
    Route("get", f"{P}/exports/invoices.csv", "export", is_list=True),
    Route("get", f"{P}/exports/payments.csv", "export", is_list=True),
    Route("get", f"{P}/exports/clients.csv", "export", is_list=True),
    Route("get", f"{P}/audit-log", "audit:read", is_list=True),
    Route("get", f"{P}/retainers", "retainer:read", is_list=True),
    Route(
        "post",
        f"{P}/retainers",
        "retainer:write",
        body=lambda i: {"client_id": i["client_id"], **RETAINER},
        body_refs_foreign=True,
    ),
    Route("get", f"{P}/retainers/missed", "retainer:read", is_list=True),
    Route("get", f"{P}/retainers/{{retainer_id}}", "retainer:read"),
    Route(
        "patch", f"{P}/retainers/{{retainer_id}}", "retainer:write", body=lambda i: {"title": "T"}
    ),
    Route("delete", f"{P}/retainers/{{retainer_id}}", "retainer:write"),
    Route("post", f"{P}/retainers/{{retainer_id}}/pause", "retainer:write"),
    Route("post", f"{P}/retainers/{{retainer_id}}/resume", "retainer:write"),
    Route("post", f"{P}/retainers/{{retainer_id}}/end", "retainer:write"),
    Route("get", f"{P}/retainers/{{retainer_id}}/periods", "retainer:read"),
    Route("post", f"{P}/retainers/{{retainer_id}}/periods/{{period_start}}/bill", "retainer:write"),
    Route("post", f"{P}/retainers/{{retainer_id}}/periods/{{period_start}}/skip", "retainer:write"),
    Route("delete", f"{P}/retainers/{{retainer_id}}/periods/{{period_start}}", "retainer:write"),
)
