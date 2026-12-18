import os
import sqlite3
from fastapi.testclient import TestClient


def test_semver_unknown_prerelease_never_leaks_to_stable():
    from backend.updater_service import SemVer
    assert SemVer.parse("3.0.0-preview.1").get_channel() == "dev"
    assert SemVer.parse("3.0.0-alpha.1").get_channel() == "dev"
    assert SemVer.parse("3.0.0-beta.1").get_channel() == "beta"
    assert SemVer.parse("3.0.0-rc.1").get_channel() == "beta"
    assert SemVer.parse("3.0.0").get_channel() == "stable"


def test_auth_middleware_blocks_dns_rebinding_and_cross_origin_csrf():
    from backend.app import app
    client = TestClient(app)

    # Untrusted Host header (DNS rebinding)
    res_host = client.get("/api/health", headers={"Host": "evil.example.com:8000"})
    assert res_host.status_code == 403

    # Cross-origin mutating request (CSRF)
    res_csrf = client.post(
        "/api/updates/check",
        json={"channel": "stable"},
        headers={"Host": "127.0.0.1:8000", "Origin": "https://attacker.example"},
    )
    assert res_csrf.status_code == 403


def test_database_versioned_migration_and_backup_snapshot(tmp_path):
    from backend.database import DatabaseManager
    db_file = tmp_path / "studio_test.db"

    # Seed a v1-style database
    conn = sqlite3.connect(str(db_file))
    conn.execute("PRAGMA user_version = 1")
    conn.commit()
    conn.close()

    mgr = DatabaseManager(str(db_file))
    with mgr.get_connection() as c:
        ver = c.execute("PRAGMA user_version").fetchone()[0]
        assert ver == 2
        tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        assert "studio_preferences" in tables

    backups_dir = tmp_path / "backups"
    assert backups_dir.is_dir()
    bak_files = list(backups_dir.glob("*.db.bak"))
    assert len(bak_files) >= 1


def test_auth_middleware_rejects_port_mismatched_origin():
    from backend.app import app
    client = TestClient(app)
    res = client.post(
        "/api/updates/check",
        json={"channel": "stable"},
        headers={"Host": "127.0.0.1:8010", "Origin": "http://127.0.0.1:9999"},
    )
    assert res.status_code == 403


def test_updater_rejects_untrusted_download_url():
    from backend.updater_service import RelayUpdaterService
    svc = RelayUpdaterService()
    ok, msg = svc.download_installer(download_url="https://evil.example.com/Relay-Setup.exe")
    assert ok is False
    assert "untrusted" in msg.lower()


def test_connect_whatsapp_preserves_healthy_session(monkeypatch):
    from backend.app import app
    from unittest.mock import MagicMock
    client = TestClient(app)
    fake_driver = MagicMock()
    monkeypatch.setattr("backend.connection_monitor.connection_monitor.get_driver", lambda: fake_driver)
    monkeypatch.setattr("backend.whatsapp_pairing.whatsapp_pairing.is_driver_logged_in", lambda d: True)
    monkeypatch.setattr("backend.connection_monitor.connection_monitor.get_live_status", lambda: {"state": "CONNECTED"})

    res = client.post("/api/whatsapp/connect", json={})
    assert res.status_code == 200
    data = res.json()
    assert data["stage"] == "connected"
    assert data["status"] == "already_connected"


def test_qr_endpoint_verifies_whatsapp_origin_and_reports_launch_failure(monkeypatch):
    from backend.app import app
    from backend.connection_monitor import ConnectionState
    from unittest.mock import MagicMock
    client = TestClient(app)

    # 1. Launch failure surfaces sanitized stage='failed'
    monkeypatch.setattr(
        "backend.connection_monitor.connection_monitor.get_live_status",
        lambda: {"state": ConnectionState.LAUNCH_FAILED, "safe_error_reason": "Chrome binary not found"},
    )
    res_fail = client.get("/api/whatsapp/qr")
    assert res_fail.status_code == 200
    assert res_fail.json()["stage"] == "failed"
    assert "Chrome binary not found" in res_fail.json()["error"]

    # 2. Non-WhatsApp origin never extracts QR
    fake_driver = MagicMock()
    fake_driver.current_url = "https://evil.example.com/"
    monkeypatch.setattr("backend.connection_monitor.connection_monitor.get_live_status", lambda: {"state": "OPENING"})
    monkeypatch.setattr("backend.connection_monitor.connection_monitor.get_driver", lambda: fake_driver)
    monkeypatch.setattr("backend.whatsapp_pairing.whatsapp_pairing.is_driver_logged_in", lambda d: False)
    res_origin = client.get("/api/whatsapp/qr")
    assert res_origin.status_code == 200
    assert res_origin.json()["available"] is False
    assert res_origin.json()["stage"] == "opening_whatsapp"


def test_connect_whatsapp_endpoint_uses_valid_browser_and_state_attributes(monkeypatch):
    from backend.app import app
    from backend.connection_monitor import ConnectionState
    client = TestClient(app)

    monkeypatch.setattr("backend.connection_monitor.connection_monitor.get_driver", lambda: None)
    monkeypatch.setattr(
        "backend.connection_monitor.connection_monitor.start_monitoring",
        lambda **kwargs: {"state": ConnectionState.STARTING_BROWSER, "current_activity": "Starting browser..."},
    )
    res_conn = client.post("/api/whatsapp/connect", json={})
    assert res_conn.status_code == 200
    assert res_conn.json()["stage"] == "starting_browser"

    monkeypatch.setattr(
        "backend.connection_monitor.connection_monitor.get_live_status",
        lambda: {"state": ConnectionState.STARTING_BROWSER},
    )
    res_qr = client.get("/api/whatsapp/qr")
    assert res_qr.status_code == 200
    assert res_qr.json()["stage"] == "starting_browser"


def test_qr_strict_origin_and_no_store_headers(monkeypatch):
    from backend.app import app
    from backend.routers.pairing import _is_valid_whatsapp_origin
    assert _is_valid_whatsapp_origin("https://web.whatsapp.com/") is True
    assert _is_valid_whatsapp_origin("http://web.whatsapp.com/") is False
    assert _is_valid_whatsapp_origin("https://web.whatsapp.com.evil.com/") is False
    assert _is_valid_whatsapp_origin("https://evil.com/?https://web.whatsapp.com") is False

    client = TestClient(app)
    monkeypatch.setattr("backend.connection_monitor.connection_monitor.get_live_status", lambda: {"state": "browser_closed"})
    monkeypatch.setattr("backend.connection_monitor.connection_monitor.get_driver", lambda: None)
    res = client.get("/api/whatsapp/qr")
    assert res.status_code == 200
    assert "no-store" in res.headers.get("cache-control", "").lower()
    assert res.headers.get("pragma", "").lower() == "no-cache"


def test_open_browser_endpoint_reuses_isolated_session(monkeypatch):
    from backend.app import app
    from unittest.mock import MagicMock
    client = TestClient(app)
    fake_driver = MagicMock()
    fake_driver.current_url = "https://web.whatsapp.com/"
    monkeypatch.setattr("backend.connection_monitor.connection_monitor.get_driver", lambda: fake_driver)
    monkeypatch.setattr("backend.whatsapp_pairing.whatsapp_pairing.is_driver_logged_in", lambda d: False)
    monkeypatch.setattr("backend.connection_monitor.connection_monitor.get_live_status", lambda: {"state": "waiting_for_qr"})
    monkeypatch.setattr(
        "backend.routers.pairing._bring_browser_window_to_foreground",
        lambda d: {"restored": True, "foreground_activated": True},
    )

    res = client.post("/api/whatsapp/open-browser", json={})
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert data["stage"] == "awaiting_manual_login"
    assert data["window_visible"] is True
