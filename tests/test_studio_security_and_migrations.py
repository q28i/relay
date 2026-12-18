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
