"""
Tests for Sanitized Opt-In Crash Reporter Client.
"""

import json
import os
from unittest.mock import MagicMock, patch

from backend.crash_reporter import (
    sanitize_crash_text,
    is_crash_reporting_enabled,
    set_crash_reporting_enabled,
    build_crash_report,
    submit_crash_report,
)


def test_sanitize_crash_text_redacts_secrets_and_phones():
    raw = "Error for +1 415-555-0199 token ghp_1234567890abcdefghij1234567890 webhook https://discord.com/api/webhooks/123/abc"
    cleaned = sanitize_crash_text(raw)
    assert "415-555-0199" not in cleaned
    assert "ghp_" not in cleaned
    assert "discord.com/api/webhooks" not in cleaned
    assert "[REDACTED_PHONE]" in cleaned
    assert "[REDACTED_TOKEN]" in cleaned
    assert "[REDACTED_WEBHOOK]" in cleaned


def test_opt_in_and_offline_queue(tmp_path):
    with patch.dict(os.environ, {"RELAY_USER_DATA_DIR": str(tmp_path)}):
        assert is_crash_reporting_enabled() is False
        rep = build_crash_report("RuntimeError", "Traceback...", is_test=True)
        res_disabled = submit_crash_report(rep, endpoint="https://example.workers.dev")
        assert res_disabled["status"] == "disabled"

        set_crash_reporting_enabled(True)
        assert is_crash_reporting_enabled() is True

        with patch("urllib.request.urlopen", side_effect=OSError("Offline")):
            res_offline = submit_crash_report(rep, endpoint="https://example.workers.dev")
            assert res_offline["status"] == "queued_offline"
            q_file = tmp_path / "logs" / "crash_queue.json"
            assert q_file.exists()
            queued = json.loads(q_file.read_text(encoding="utf-8"))
            assert len(queued) == 1
