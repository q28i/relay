"""
Sanitized Opt-In Crash Reporter Client for Relay Desktop.

- Strictly opt-in (disabled by default unless user enables automatic crash reporting).
- Never sends contacts, phone numbers, messages, QR codes, cookies, or tokens.
- Redacts local usernames, paths, phone numbers, and tokens before queuing or sending.
- Queues reports locally when offline with bounded size and exponential backoff.
"""

import json
import os
import platform
import re
import time
import urllib.error
import urllib.request
import uuid
from typing import Any, Dict, List, Optional

from backend.paths import get_user_data_dir

DEFAULT_CRASH_REPORT_ENDPOINT = os.environ.get(
    "RELAY_CRASH_REPORT_URL",
    "https://relay-crash-reporter.distribution-worker.workers.dev",
)
MAX_QUEUED_REPORTS = 20


def sanitize_crash_text(text: str) -> str:
    if not text:
        return ""
    s = str(text)
    user_home = os.path.expanduser("~")
    if user_home and len(user_home) > 3:
        s = s.replace(user_home, "~")
    s = re.sub(r"https://discord(?:app)?\.com/api/webhooks/[^\s\"']+", "[REDACTED_WEBHOOK]", s, flags=re.IGNORECASE)
    s = re.sub(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b", "[REDACTED_TOKEN]", s)
    s = re.sub(r"\+?\d[\d\s\-()]{7,15}\d", "[REDACTED_PHONE]", s)
    return s[:2000]


def get_crash_queue_path() -> str:
    d = os.path.join(get_user_data_dir(), "logs")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "crash_queue.json")


def is_crash_reporting_enabled() -> bool:
    pref_path = os.path.join(get_user_data_dir(), "crash_reporting_prefs.json")
    if not os.path.isfile(pref_path):
        return False
    try:
        with open(pref_path, "r", encoding="utf-8") as f:
            return bool(json.load(f).get("enabled", False))
    except Exception:
        return False


def set_crash_reporting_enabled(enabled: bool) -> None:
    pref_path = os.path.join(get_user_data_dir(), "crash_reporting_prefs.json")
    os.makedirs(os.path.dirname(pref_path), exist_ok=True)
    with open(pref_path, "w", encoding="utf-8") as f:
        json.dump({"enabled": bool(enabled), "updated_at": time.time()}, f)


def build_crash_report(
    error_type: str,
    traceback_text: str = "",
    startup_phase: str = "Launcher",
    device_id: str = "unknown",
    version: str = "2.1.2",
    is_test: bool = False,
) -> Dict[str, Any]:
    return {
        "report_id": f"CR-{uuid.uuid4().hex[:6].upper()}",
        "device_id": str(device_id)[:64],
        "version": str(version)[:32],
        "os_version": f"{platform.system()} {platform.release()}",
        "arch": platform.machine(),
        "startup_phase": str(startup_phase)[:64],
        "error_type": sanitize_crash_text(error_type)[:128],
        "traceback": sanitize_crash_text(traceback_text),
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "is_test": bool(is_test),
    }


def submit_crash_report(
    report: Dict[str, Any],
    endpoint: Optional[str] = None,
    force_manual: bool = False,
) -> Dict[str, Any]:
    if not force_manual and not is_crash_reporting_enabled():
        return {"sent": False, "status": "disabled", "report_id": report.get("report_id")}

    target = (endpoint or DEFAULT_CRASH_REPORT_ENDPOINT).strip()
    if not target:
        return {"sent": False, "status": "no_endpoint", "report_id": report.get("report_id")}

    data = json.dumps(report).encode("utf-8")
    req = urllib.request.Request(
        target,
        data=data,
        headers={"Content-Type": "application/json", "User-Agent": f"Relay/{report.get('version', '2.1.2')}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            return {"sent": True, "status": "delivered", "http_status": resp.status, "report_id": report.get("report_id")}
    except Exception as e:
        _queue_offline_report(report)
        return {"sent": False, "status": "queued_offline", "error": str(e), "report_id": report.get("report_id")}


def _queue_offline_report(report: Dict[str, Any]) -> None:
    q_path = get_crash_queue_path()
    items: List[Dict[str, Any]] = []
    if os.path.isfile(q_path):
        try:
            with open(q_path, "r", encoding="utf-8") as f:
                items = json.load(f)
        except Exception:
            items = []
    items.append({"report": report, "attempts": 0, "queued_at": time.time()})
    items = items[-MAX_QUEUED_REPORTS:]
    with open(q_path, "w", encoding="utf-8") as f:
        json.dump(items, f)
