"""Money and GST arithmetic. Pure functions, integer paise out, Decimal inside, never float."""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from app.domain.tax_ids import VALID_STATE_CODES


def round_paise(value: Decimal) -> int:
    """Round half up to whole paise. Amounts here are never negative."""
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def line_taxable(quantity: Decimal, unit_price_paise: int) -> int:
    return round_paise(quantity * unit_price_paise)


@dataclass(frozen=True, slots=True)
class Gst:
    cgst_paise: int = 0
    sgst_paise: int = 0
    igst_paise: int = 0

    @property
    def total_paise(self) -> int:
        return self.cgst_paise + self.sgst_paise + self.igst_paise


def gst_split(taxable_paise: int, rate_bps: int, *, intra: bool) -> Gst:
    """Intra-state: CGST = SGST = round(taxable x rate / 20000). Inter-state: IGST on the full rate.

    CGST is rounded once and SGST copies it, so the two halves always match.
    """
    if intra:
        half = round_paise(Decimal(taxable_paise) * rate_bps / 20000)
        return Gst(cgst_paise=half, sgst_paise=half)
    return Gst(igst_paise=round_paise(Decimal(taxable_paise) * rate_bps / 10000))


def is_intra_state(org_state_code: str, place_of_supply: str) -> bool:
    return org_state_code == place_of_supply


@dataclass(frozen=True, slots=True)
class LineAmounts:
    taxable_paise: int
    gst: Gst


def line_amounts(
    quantity: Decimal, unit_price_paise: int, rate_bps: int, *, intra: bool
) -> LineAmounts:
    taxable = line_taxable(quantity, unit_price_paise)
    return LineAmounts(taxable, gst_split(taxable, rate_bps, intra=intra))


@dataclass(frozen=True, slots=True)
class Totals:
    subtotal_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int

    @property
    def total_paise(self) -> int:
        return self.subtotal_paise + self.cgst_paise + self.sgst_paise + self.igst_paise


def sum_lines(lines: list[LineAmounts]) -> Totals:
    """Invoice totals are plain sums over lines. There is no invoice-level round-off."""
    return Totals(
        subtotal_paise=sum(x.taxable_paise for x in lines),
        cgst_paise=sum(x.gst.cgst_paise for x in lines),
        sgst_paise=sum(x.gst.sgst_paise for x in lines),
        igst_paise=sum(x.gst.igst_paise for x in lines),
    )


def valid_place_of_supply(code: str) -> bool:
    return code in VALID_STATE_CODES
