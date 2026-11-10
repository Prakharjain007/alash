"""GST arithmetic in integer paise (ADR 0009). Pure functions, unit-tested.

- exclusive: line amount is before tax; tax = round_half_up(taxable * rate / 100)
- inclusive: line amount includes tax; taxable = round_half_up(gross * 100 / (100 + rate))
- none: no tax
Intra-state supply splits tax into CGST + SGST (CGST gets the extra paisa on odd totals is
avoided by giving SGST the remainder); inter-state supply is IGST.
"""

import re
from dataclasses import dataclass

from app.features.billing.models import TaxMode

STATES: dict[str, str] = {
    "01": "Jammu and Kashmir",
    "02": "Himachal Pradesh",
    "03": "Punjab",
    "04": "Chandigarh",
    "05": "Uttarakhand",
    "06": "Haryana",
    "07": "Delhi",
    "08": "Rajasthan",
    "09": "Uttar Pradesh",
    "10": "Bihar",
    "11": "Sikkim",
    "12": "Arunachal Pradesh",
    "13": "Nagaland",
    "14": "Manipur",
    "15": "Mizoram",
    "16": "Tripura",
    "17": "Meghalaya",
    "18": "Assam",
    "19": "West Bengal",
    "20": "Jharkhand",
    "21": "Odisha",
    "22": "Chhattisgarh",
    "23": "Madhya Pradesh",
    "24": "Gujarat",
    "26": "Dadra and Nagar Haveli and Daman and Diu",
    "27": "Maharashtra",
    "29": "Karnataka",
    "30": "Goa",
    "31": "Lakshadweep",
    "32": "Kerala",
    "33": "Tamil Nadu",
    "34": "Puducherry",
    "35": "Andaman and Nicobar Islands",
    "36": "Telangana",
    "37": "Andhra Pradesh",
    "38": "Ladakh",
}

GST_RATES = (0, 5, 12, 18, 28)
_GSTIN_RE = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")


def valid_gstin(gstin: str, state_code: str | None) -> bool:
    return bool(_GSTIN_RE.match(gstin)) and (state_code is None or gstin[:2] == state_code)


def _div_round_half_up(numerator: int, denominator: int) -> int:
    return (2 * numerator + denominator) // (2 * denominator)


@dataclass(frozen=True)
class LineAmounts:
    taxable_paise: int
    tax_paise: int


@dataclass(frozen=True)
class Totals:
    subtotal_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int
    total_paise: int


def line_amounts(quantity: int, unit_price_paise: int, rate: int, mode: TaxMode) -> LineAmounts:
    gross = quantity * unit_price_paise
    if mode == TaxMode.NONE or rate == 0:
        return LineAmounts(gross, 0)
    if mode == TaxMode.EXCLUSIVE:
        return LineAmounts(gross, _div_round_half_up(gross * rate, 100))
    taxable = _div_round_half_up(gross * 100, 100 + rate)
    return LineAmounts(taxable, gross - taxable)


def totals(lines: list[LineAmounts], *, intra_state: bool) -> Totals:
    subtotal = sum(line.taxable_paise for line in lines)
    tax = sum(line.tax_paise for line in lines)
    if intra_state:
        cgst = tax // 2
        sgst = tax - cgst
        igst = 0
    else:
        cgst = sgst = 0
        igst = tax
    return Totals(subtotal, cgst, sgst, igst, subtotal + tax)
