"""AC-018-41: the e2e test carries the marker and skips naming the missing credential."""

from __future__ import annotations

import pytest

from tests.e2e import test_s018_admin_users as e2e
from tests.e2e.harness import CALENDAR_KEY_SECONDARY, CALENDLY_EVENT, RECIPIENT
from tests.e2e.support import missing_reason, require_env


def test_ac_018_41_e2e_is_marked_and_names_missing_credentials() -> None:
    marks = [e2e.pytestmark.name]

    assert marks == ["e2e"]
    reason = missing_reason([CALENDAR_KEY_SECONDARY, CALENDLY_EVENT, RECIPIENT])
    assert CALENDAR_KEY_SECONDARY in reason and CALENDLY_EVENT in reason


def test_ac_018_41_require_env_skips_without_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("E2E_REQUIRED", raising=False)
    monkeypatch.delenv(CALENDAR_KEY_SECONDARY, raising=False)

    with pytest.raises(pytest.skip.Exception, match=CALENDAR_KEY_SECONDARY):
        require_env(CALENDAR_KEY_SECONDARY)
