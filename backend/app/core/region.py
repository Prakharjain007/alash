"""Where a studio works: its country sets the currency, phone code, tax style and default time zone.

India is the default and the home market. The US is a pilot (docs/research/us-market-feasibility.md).
Money is still stored as integer minor units in the `*_paise` columns: paise for INR, cents for USD.
"""

from contextvars import ContextVar
from dataclasses import dataclass
from typing import Literal
from zoneinfo import available_timezones

Country = Literal["IN", "US"]
Currency = Literal["INR", "USD"]


@dataclass(frozen=True)
class Region:
    country: Country
    currency: Currency
    symbol: str
    # How PDFs print the currency. ReportLab's standard fonts have no ₹ glyph, so India prints "Rs.".
    pdf_prefix: str
    dial_code: str
    default_timezone: str
    # India: GST at the fixed slabs, split into CGST + SGST (same state) or IGST.
    # Elsewhere: one plain tax rate (up to 2 decimals), printed as "Tax".
    gst: bool


REGIONS: dict[str, Region] = {
    "IN": Region("IN", "INR", "₹", "Rs. ", "+91", "Asia/Kolkata", gst=True),
    "US": Region("US", "USD", "$", "$", "+1", "America/New_York", gst=False),
}

GST_RATES = (0, 5, 12, 18, 28)
MAX_TAX_RATE = 30


# The signed-in studio's country for this request, set when the studio is loaded (studio_context),
# so request-wide messages (such as validation errors) can show money in the studio's currency.
# Unknown (public routes, no studio yet) means India, the home market.
request_country: ContextVar[str | None] = ContextVar("request_country", default=None)


def region_of(country: str | None) -> Region:
    return REGIONS.get(country or "IN", REGIONS["IN"])


def valid_timezone(name: str) -> bool:
    return name in _timezones()


_TZ_CACHE: set[str] | None = None


def _timezones() -> set[str]:
    global _TZ_CACHE
    if _TZ_CACHE is None:
        _TZ_CACHE = available_timezones()
    return _TZ_CACHE


def group_digits(whole: int, country: str | None) -> str:
    """2,50,000 in India (lakh grouping); 250,000 elsewhere."""
    digits = str(whole)
    if region_of(country).country != "IN" or len(digits) <= 3:
        return f"{whole:,}"
    head, tail = digits[:-3], digits[-3:]
    groups: list[str] = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return ",".join([*groups, tail])


def format_money(minor: int, country: str | None, *, decimals: bool = True) -> str:
    """Integer minor units → "Rs. 2,50,000.00" (India, for PDFs) or "$2,500.00" (US)."""
    region = region_of(country)
    sign = "-" if minor < 0 else ""
    whole, frac = divmod(abs(minor), 100)
    text = f"{region.pdf_prefix}{group_digits(whole, country)}"
    return f"{sign}{text}.{frac:02d}" if decimals else f"{sign}{text}"


def format_rate(rate: float) -> str:
    """18.0 → "18", 8.5 → "8.5", 7.25 → "7.25"."""
    text = f"{rate:.2f}".rstrip("0").rstrip(".")
    return text or "0"
