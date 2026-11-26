"""Rendering money in the full precision of its currency (docs/CODING_CONVENTIONS.md)."""

from __future__ import annotations

from decimal import Decimal

# ISO 4217 minor-unit exponents that differ from the default of 2.
_EXPONENTS: dict[str, int] = {
    **dict.fromkeys(("BIF", "CLP", "DJF", "GNF", "ISK", "JPY", "KMF", "KRW", "PYG", "RWF"), 0),
    **dict.fromkeys(("UGX", "UYI", "VND", "VUV", "XAF", "XOF", "XPF"), 0),
    **dict.fromkeys(("BHD", "IQD", "JOD", "KWD", "LYD", "OMR", "TND"), 3),
}
DEFAULT_EXPONENT = 2


def format_minor_units(amount: int, currency: str) -> str:
    """``2550, 'EUR'`` → ``'25.50 EUR'``; never rounded."""
    exponent = _EXPONENTS.get(currency, DEFAULT_EXPONENT)
    value = Decimal(amount).scaleb(-exponent)
    return f"{value:.{exponent}f} {currency}"
