"""Annotated string types shared by the tenant schema modules."""

from __future__ import annotations

from typing import Annotated

from pydantic import StringConstraints

# A secret is only ever referenced by the *name* of an env var, never held here.
EnvName = Annotated[str, StringConstraints(pattern=r"^[A-Z][A-Z0-9_]*$")]
NonEmpty = Annotated[str, StringConstraints(min_length=1)]
