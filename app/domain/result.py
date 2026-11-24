"""A minimal Result type for expected failures (docs/CODING_CONVENTIONS.md).

`Ok`/`Err` keep expected failures as return values instead of control flow. Each
port declares its own union alias (e.g. ``SmsResult = Ok[None] | Err[SmsError]``)
so callers must handle the error branch explicitly.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")
E = TypeVar("E")


@dataclass(frozen=True)
class Ok(Generic[T]):
    """A successful result carrying ``value``."""

    value: T


@dataclass(frozen=True)
class Err(Generic[E]):
    """A failed result carrying a typed ``error``."""

    error: E
