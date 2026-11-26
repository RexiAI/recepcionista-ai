"""The E.164 phone-number shape shared by tenant config and voice payloads."""

from __future__ import annotations

E164_PATTERN = r"^\+[1-9]\d{1,14}$"
