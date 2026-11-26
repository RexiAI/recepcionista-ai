"""Phone validity per country, via libphonenumber."""

from __future__ import annotations

import phonenumbers


def is_valid_for_country(number: str, country: str) -> bool:
    """True when ``number`` parses as E.164 and is a valid number for ``country``."""
    try:
        parsed = phonenumbers.parse(number, None)
    except phonenumbers.NumberParseException:
        return False
    return phonenumbers.is_valid_number_for_region(parsed, country)
