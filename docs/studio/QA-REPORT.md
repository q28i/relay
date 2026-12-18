# Relay Studio — Independent QA & Verification Report

**Branch**: `next/relay-studio` (`3.0.0-beta.2` @ `8e9964d`)
**Classic Baseline Preserved**: `main` @ `e842106`, tag `relay-classic-baseline`, branch `legacy/relay-classic`

## Verification Matrix

| Area | Classification | Evidence |
|---|---|---|
| Full pytest regression + Studio tests | **UNIT_VERIFIED** / **INTEGRATION_VERIFIED** | Studio CI run `50255391171` (`test` job green in 4m42s) & local `pytest` |
| Preview App Isolation (`RelayStudio.exe` / `%LOCALAPPDATA%\RelayStudioPreview`) | **PACKAGED_VERIFIED** | Distinct Inno Setup `AppId`, `RelayStudioPreviewMutex`, port `8010`, Classic `%LOCALAPPDATA%\Relay` untouched |
| Packaged `v3.0.0-beta.1` Windows Install & Startup | **PACKAGED_VERIFIED** | CI artifact `50254274560` (`RelayStudio-Setup-v3.0.0-beta.1-Windows-x64.exe`, SHA-256 verified) installed & `/api/health` returned `3.0.0-beta.1` |
| Installed-Version Upgrade (`v3.0.0-beta.1` -> `v3.0.0-beta.2`) | **INSTALLED_UPGRADE_VERIFIED** | Seeded contact `"Studio Upgrade QA"` in `beta.1`, upgraded via `RelayStudio-Setup-v3.0.0-beta.2-Windows-x64.exe` (`50255391171`), `/api/health` returned `3.0.0-beta.2` with `total_contacts: 1` preserved |
| Local API `Host`/`Origin`/Port CSRF & DNS-rebinding checks | **INTEGRATION_VERIFIED** | `test_studio_security_and_migrations.py` (`403` on untrusted Host, cross-origin POST, port-mismatched Origin) |
| `SemVer.get_channel()` prerelease isolation | **UNIT_VERIFIED** | `3.0.0-preview.1` -> `dev`, `3.0.0-beta.1` -> `beta`, `3.0.0` -> `stable` |
| SQLite `PRAGMA user_version` + `sqlite3.backup()` | **UNIT_VERIFIED** | Migrates v1 -> v2, creates `studio_preferences` + `.db.bak` snapshot |
| Command Center, Support Center, Sidebar Collapse | **BROWSER_VERIFIED** | Verified at `http://127.0.0.1:8099/` by Independent Browser QA (`0` console errors, `0` HTTP 4xx/5xx) |
| Ed25519 Signed Manifests in CI | **IMPLEMENTED** (verification helper) / **PLANNED** (CI signing secret) | Requires GitHub Actions signing key secret configuration before `v3.0.0` |
| Windows System Tray (`pystray`) & Full `app.js` View Extraction | **PLANNED** | `core/api.js`, `core/errors.js`, `studio-shell.js` modularized; remaining `app.js` views & tray icon pending |
