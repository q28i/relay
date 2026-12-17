# Relay Studio — Independent QA & Verification Report

**Branch**: `next/relay-studio` (`3.0.0-beta.1`)
**Classic Baseline Preserved**: `main` @ `e842106`, tag `relay-classic-baseline`, branch `legacy/relay-classic`

## Verification Matrix

| Area | Classification | Evidence |
|---|---|---|
| Full pytest regression + Studio tests | **UNIT_VERIFIED** / **INTEGRATION_VERIFIED** | `python -m pytest tests/` -> **298 passed, 0 failed** (including `test_studio_security_and_migrations.py`) |
| `SemVer.get_channel()` prerelease isolation | **UNIT_VERIFIED** | `3.0.0-preview.1` -> `dev`, `3.0.0-beta.1` -> `beta`, `3.0.0` -> `stable` |
| DNS rebinding & cross-origin CSRF protection | **INTEGRATION_VERIFIED** | `AuthMiddleware` rejects untrusted `Host` and cross-origin `POST` with HTTP `403` |
| SQLite `PRAGMA user_version` + `sqlite3.backup()` | **UNIT_VERIFIED** | Migrates v1 -> v2, creates `studio_preferences` + `.db.bak` snapshot |
| Command Center, Support Center, Sidebar Collapse | **BROWSER_VERIFIED** | Verified at `http://127.0.0.1:8099/` by Independent Browser QA (`0` console errors, `0` HTTP 4xx/5xx) |
| Responsive layout (`1280x800`, `390x844`) | **BROWSER_VERIFIED** (with CSS wrap fix applied post-check) | `1280x800` 0 overflow; mobile `#tab-contacts` flex-wrap & `#tab-settings` 1-col grid fix applied |
| Packaged Windows Installer (`v3.0.0-beta.1`) | **PLANNED** / **BLOCKED_ON_PROMOTION** | Requires PyInstaller + Inno Setup build & clean-VM install verification |
| Genuine Installed-Version Upgrade Test | **PLANNED** / **BLOCKED_ON_PROMOTION** | Requires two packaged builds (`v3.0.0-beta.1` -> `v3.0.0-beta.2`) upgrade verification before `v3.0.0` promotion |
