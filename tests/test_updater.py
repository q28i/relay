"""
Unit tests for updater.py (semver parsing, update checking, manifest building).
"""

import os
import pytest
from updater import Updater


def test_parse_semver():
    assert Updater.parse_semver("1.2.0") == (1, 2, 0)
    assert Updater.parse_semver("v1.2.1") == (1, 2, 1)
    assert Updater.parse_semver("V2.0.0") == (2, 0, 0)
    assert Updater.parse_semver("1.0") == (1, 0, 0)
    assert Updater.parse_semver("1") == (1, 0, 0)
    assert Updater.parse_semver("invalid") == (0, 0, 0)


def test_semver_precedence():
    v100 = Updater.parse_semver("1.0.0")
    v110 = Updater.parse_semver("1.1.0")
    v120 = Updater.parse_semver("1.2.0")
    v121 = Updater.parse_semver("1.2.1")
    v200 = Updater.parse_semver("2.0.0")

    assert v110 > v100
    assert v120 > v110
    assert v121 > v120
    assert v200 > v121
    assert not (v120 > v120)


def test_get_current_version():
    ver = Updater.get_current_version()
    assert isinstance(ver, str)
    assert len(ver.split(".")) >= 2


def test_get_manifest_url_default():
    url = Updater.get_manifest_url()
    assert "https://raw.githubusercontent.com/" in url
    assert "version.json" in url


def test_load_update_config():
    cfg = Updater.load_update_config()
    assert "github_repo" in cfg
    assert "branch" in cfg
    assert "auto_check_on_startup" in cfg



def test_updater_service_status_contract(tmp_path):
    from backend.updater_service import RelayUpdaterService
    svc = RelayUpdaterService()
    st = svc.get_status()
    assert st["status"] == "idle"
    assert st["error"] is None

    svc._is_downloading = True
    assert svc.get_status()["status"] == "downloading"
    svc._is_downloading = False

    svc._download_error = "network error"
    st_err = svc.get_status()
    assert st_err["status"] == "failed"
    assert st_err["error"] == "network error"
    svc._download_error = None

    fake_installer = tmp_path / "Relay-Setup.exe"
    fake_installer.write_bytes(b"dummy")
    svc._downloaded_installer = str(fake_installer)
    assert svc.get_status()["status"] == "ready"


def test_trigger_update_installer_rejects_checksum_mismatch(tmp_path, monkeypatch):
    from backend.database import DatabaseManager
    test_db = DatabaseManager(str(tmp_path / "test.db"))
    with test_db.get_connection() as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS campaign_jobs (id TEXT PRIMARY KEY, name TEXT, status TEXT)")
    monkeypatch.setattr("backend.database.db", test_db)
    monkeypatch.setattr("backend.job_queue.job_worker.get_active_job", lambda: None)
    from backend.updater_service import RelayUpdaterService
    svc = RelayUpdaterService()
    fake_installer = tmp_path / "Relay-Setup.exe"
    fake_installer.write_bytes(b"tampered-bytes")
    svc._downloaded_installer = str(fake_installer)
    svc._downloaded_sha256 = "0" * 64

    ok, msg = svc.trigger_update_installer(silent=True)
    assert ok is False
    assert "checksum" in msg.lower()
    assert svc.is_maintenance_locked() is False


def test_verify_release_manifest_ed25519():
    import json
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives import serialization
    from backend.updater_service import RelayUpdaterService

    priv = Ed25519PrivateKey.generate()
    pub_hex = priv.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    ).hex()

    manifest = json.dumps({
        "version": "3.0.0-beta.2",
        "asset_name": "RelayStudio-Setup-v3.0.0-beta.2-Windows-x64.exe",
        "sha256": "abc123",
    }).encode("utf-8")
    sig_hex = priv.sign(manifest).hex()

    assert RelayUpdaterService.verify_release_manifest(
        manifest, sig_hex, "3.0.0-beta.2", "RelayStudio-Setup-v3.0.0-beta.2-Windows-x64.exe", "abc123", pub_hex
    ) is True
    # Tampered version or hash must be rejected
    assert RelayUpdaterService.verify_release_manifest(
        manifest, sig_hex, "3.0.0-beta.3", "RelayStudio-Setup-v3.0.0-beta.2-Windows-x64.exe", "abc123", pub_hex
    ) is False
    assert RelayUpdaterService.verify_release_manifest(
        manifest, sig_hex, "3.0.0-beta.2", "RelayStudio-Setup-v3.0.0-beta.2-Windows-x64.exe", "deadbeef", pub_hex
    ) is False
