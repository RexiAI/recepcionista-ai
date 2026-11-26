"""The one HTTP client both calendar adapters share (docs/RESILIENCE.md defaults).

5 s timeout per request, at most 3 attempts, exponential backoff with jitter, and
``Retry-After`` honoured on 429. It never raises to the caller: a request that
cannot be completed comes back as an ``Err``. Headers are never logged.
"""

from __future__ import annotations

import logging
import secrets
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

import httpx

from app.domain.result import Err, Ok

log = logging.getLogger(__name__)

TIMEOUT_SECONDS = 5.0
MAX_ATTEMPTS = 3
BASE_DELAY_SECONDS = 0.1
MAX_DELAY_SECONDS = 10.0
JITTER_SECONDS = 0.1
_RETRYABLE_STATUS = frozenset({429})


@dataclass(frozen=True)
class HttpFailure:
    """A request that failed after the retry budget; ``status`` is None for transport errors."""

    status: int | None
    body: str = ""


HttpResult = Ok[httpx.Response] | Err[HttpFailure]


def _random_jitter() -> float:
    return secrets.SystemRandom().uniform(0.0, JITTER_SECONDS)


def _is_retryable(response: httpx.Response) -> bool:
    return response.status_code >= 500 or response.status_code in _RETRYABLE_STATUS


def _retry_after(response: httpx.Response) -> float | None:
    raw = response.headers.get("Retry-After") if response.status_code == 429 else None
    if raw is None or not raw.strip().isdigit():
        return None
    return min(float(raw), MAX_DELAY_SECONDS)


class ResilientHttpClient:
    """Sends requests with timeout, bounded retries and backoff."""

    def __init__(
        self,
        transport: httpx.BaseTransport | None = None,
        *,
        sleep: Callable[[float], None] = time.sleep,
        jitter: Callable[[], float] | None = None,
    ) -> None:
        self._client = httpx.Client(transport=transport, timeout=TIMEOUT_SECONDS)
        self._sleep = sleep
        self._jitter = jitter or _random_jitter

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        params: Mapping[str, str] | None = None,
        json: Any = None,
    ) -> HttpResult:
        """The final response (any non-retryable status), or the last failure."""
        failure = HttpFailure(None)
        for attempt in range(1, MAX_ATTEMPTS + 1):
            outcome = self._attempt(method, url, headers, params, json)
            if isinstance(outcome, httpx.Response) and not _is_retryable(outcome):
                return Ok(outcome)
            failure = self._failure(outcome)
            log.warning(
                "calendar http %s %s attempt %d failed: %s", method, url, attempt, failure.status
            )
            if attempt < MAX_ATTEMPTS:
                self._sleep(self._delay(attempt + 1, outcome))
        return Err(failure)

    def _attempt(
        self,
        method: str,
        url: str,
        headers: Mapping[str, str] | None,
        params: Mapping[str, str] | None,
        json: Any,
    ) -> httpx.Response | httpx.HTTPError:
        try:
            return self._client.request(method, url, headers=headers, params=params, json=json)
        except httpx.HTTPError as error:
            return error

    @staticmethod
    def _failure(outcome: httpx.Response | httpx.HTTPError) -> HttpFailure:
        if isinstance(outcome, httpx.Response):
            return HttpFailure(outcome.status_code, outcome.text)
        return HttpFailure(None, type(outcome).__name__)

    def _delay(self, attempt: int, outcome: httpx.Response | httpx.HTTPError) -> float:
        """Seconds to wait before ``attempt`` (2 or 3)."""
        if isinstance(outcome, httpx.Response):
            asked = _retry_after(outcome)
            if asked is not None:
                return asked
        backoff = BASE_DELAY_SECONDS * (1 << (attempt - 2)) + self._jitter()
        return min(backoff, MAX_DELAY_SECONDS)
