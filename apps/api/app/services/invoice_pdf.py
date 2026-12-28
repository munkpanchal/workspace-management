"""Renders an issued invoice to PDF from its stored snapshots and lines only.

Nothing here reads the live client or organization, so editing either later cannot change what
a re-render produces. The creation date is pinned to the issue time, which makes the bytes
reproducible: the same invoice always yields the same file and the same SHA-256.
"""

import base64
import hashlib
import os
from decimal import Decimal
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape
from weasyprint import HTML  # type: ignore[import-untyped]

from app.models.agency import Invoice, InvoiceLine

# fontTools stamps embedded font subsets with the current time unless this is set, which would
# give a re-render different bytes.
os.environ.setdefault("SOURCE_DATE_EPOCH", "0")

_env = Environment(
    loader=FileSystemLoader(Path(__file__).resolve().parent.parent / "templates"),
    autoescape=select_autoescape(["html"]),
)


def inr(paise: int) -> str:
    """12345678 -> '1,23,456.78' (Indian digit grouping)."""
    rupees, fraction = divmod(paise, 100)
    digits = str(rupees)
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        groups: list[str] = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        digits = ",".join([*groups, tail])
    return f"{digits}.{fraction:02d}"


def _qty(q: Decimal) -> str:
    text = format(q.normalize(), "f")
    return text


def _percent(bps: int) -> str:
    whole, frac = divmod(bps, 100)
    return f"{whole}%" if frac == 0 else f"{whole}.{frac:02d}%"


_NEUTRAL = "#1f2937"
_INK = "#1a1a1a"


def _luminance(hex_color: str) -> float:
    r, g, b = (int(hex_color[i : i + 2], 16) / 255 for i in (1, 3, 5))
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def brand_palette(color: str | None) -> dict[str, str]:
    """The brand colour for fills, plus whichever of ink or white reads better on top of it.

    Fills only: brand colour is never used for small text, because pale brands (yellow) fail on a
    light page. WCAG contrast of white vs ink on the fill picks the text colour.
    """
    fill = color if color and len(color) == 7 and color.startswith("#") else _NEUTRAL
    lum = _luminance(fill)
    contrast_white = 1.05 / (lum + 0.05)
    contrast_ink = (lum + 0.05) / (_luminance(_INK) + 0.05)
    return {"fill": fill, "on_fill": "#ffffff" if contrast_white >= contrast_ink else _INK}


def render_invoice_pdf(
    inv: Invoice, lines: list[InvoiceLine], logo: bytes | None = None, *, draft: bool = False
) -> bytes:
    if inv.org_snapshot is None or inv.client_snapshot is None or inv.number is None:
        raise ValueError("only an issued invoice can be rendered")
    assert inv.issued_at is not None and inv.issue_date and inv.due_date  # noqa: S101
    org: dict[str, Any] = inv.org_snapshot
    context = {
        "number": inv.number,
        "issued_at_iso": inv.issued_at.isoformat(),
        "issue_date": inv.issue_date.strftime("%d %b %Y"),
        "due_date": inv.due_date.strftime("%d %b %Y"),
        "place_of_supply": inv.place_of_supply_state_code,
        "reverse_charge": inv.reverse_charge,
        "tax_mode": inv.tax_mode,
        "draft": draft,
        "org": org,
        "brand": brand_palette(org.get("brand_color")),
        "logo_data_uri": (
            "data:image/png;base64," + base64.b64encode(logo).decode() if logo else None
        ),
        "client": inv.client_snapshot,
        "notes": inv.notes,
        "lines": [
            {
                "line_no": x.line_no,
                "description": x.description,
                "sac_code": x.sac_code,
                "quantity": _qty(x.quantity),
                "unit_price": inr(x.unit_price_paise),
                "taxable": inr(x.taxable_paise),
                "rate": _percent(x.gst_rate_bps),
            }
            for x in lines
        ],
        "totals": {
            "subtotal": inr(inv.subtotal_paise),
            "cgst": inr(inv.cgst_paise),
            "sgst": inr(inv.sgst_paise),
            "igst": inr(inv.igst_paise),
            "total": inr(inv.total_paise),
        },
    }
    html = _env.get_template("invoice.html").render(**context)
    return HTML(string=html).write_pdf()  # type: ignore[no-any-return]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
