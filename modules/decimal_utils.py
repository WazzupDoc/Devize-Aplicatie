"""
decimal_utils.py — Utility functions for Decimal-based financial calculations.
ALL financial values MUST use decimal.Decimal, NEVER float.
"""

from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from typing import Union
import pandas as pd


# Standard quantization for Romanian financial documents (2 decimal places)
TWO_PLACES = Decimal("0.01")

# VAT rates
VAT_19 = Decimal("0.19")
VAT_21 = Decimal("0.21")
VAT_RATES = {"19%": VAT_19, "21%": VAT_21}

ZERO = Decimal("0")
ONE_HUNDRED = Decimal("100")


def to_decimal(val: Union[str, int, float, Decimal, None]) -> Decimal:
    """Safely convert any value to Decimal. Returns Decimal('0') for invalid inputs."""
    if val is None:
        return ZERO
    if isinstance(val, Decimal):
        return val
    try:
        if isinstance(val, float):
            if pd.isna(val):
                return ZERO
            return Decimal(str(val))
        s = str(val).strip().replace(",", ".")
        if not s or s.lower() == "nan":
            return ZERO
        return Decimal(s)
    except (InvalidOperation, ValueError):
        return ZERO


def q(val: Decimal) -> Decimal:
    """Quantize a Decimal to 2 decimal places (standard financial rounding)."""
    return val.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def fmt_lei(val: Decimal) -> str:
    """Format a Decimal value as Romanian lei currency string."""
    v = q(val)
    if v >= Decimal("1000000"):
        return f"{v / Decimal('1000000'):.2f}M lei"
    if v >= Decimal("1000"):
        return f"{v / Decimal('1000'):.1f}K lei"
    return f"{v:,.2f} lei"


def fmt_lei_full(val: Decimal) -> str:
    """Format with full precision for audit reports."""
    return f"{q(val):,.2f} lei"


def pct(part: Decimal, whole: Decimal) -> Decimal:
    """Calculate percentage: (part / whole) * 100, safe against division by zero."""
    if whole == ZERO:
        return ZERO
    return q((part / whole) * ONE_HUNDRED)


def compute_vat(base: Decimal, rate: Decimal) -> Decimal:
    """Compute VAT amount from base value and rate."""
    return q(base * rate)


def compute_total_with_vat(base: Decimal, rate: Decimal) -> Decimal:
    """Compute total (base + VAT)."""
    return q(base + compute_vat(base, rate))


def decimal_col_to_series(series: pd.Series) -> pd.Series:
    """Convert a pandas Series to Decimal values using .map()."""
    return series.map(to_decimal)
