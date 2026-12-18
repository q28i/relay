# Relay Studio — Independent QA & Verification Report

**Branch**: `next/relay-studio` (`3.0.0-beta.2`)
**Classic Baseline Preserved**: `main` @ `e842106`, tag `relay-classic-baseline`, branch `legacy/relay-classic`

## Verification Matrix

| Area | Classification | Evidence |
|---|---|---|
| Full pytest regression + Studio tests | **UNIT_VERIFIED** / **INTEGRATION_VERIFIED** | `python -m pytest tests/` -> **306 passed, 0 failed** |
| No false `Login Confirmed` during QR scan | **BROWSER_VERIFIED** | `connection_monitor.py` no longer triggers `login_confirmed` on `<progress>`; verified live (`QR detected ✓`, `Login confirmed ○`) |
| 3-Method Unified Connect WhatsApp (`Scan QR`, `Phone Number`, `Open Browser`) | **BROWSER_VERIFIED** | Live browser QA verified `POST /api/whatsapp/connect` (`200 OK`), `#qr-pairing-img` (`238x238 px`), Phone tab clearing QR, and `POST /api/whatsapp/open-browser` (`200 OK`, `window_visible: true`, PID-verified) |
| Strict QR Origin & `no-store` Headers | **UNIT_VERIFIED** / **INTEGRATION_VERIFIED** | `https://web.whatsapp.com` parsed origin check + `Cache-Control: no-store` (`test_studio_security_and_migrations.py`) |
| Responsive Viewports (`1920x1080`, `1280x800`, `1024x768`, `800x900`, `650x900`, `390x844`) | **BROWSER_VERIFIED** | 0 horizontal page overflow and 0 `.sidebar-nav` horizontal scrollbar across all 6 viewports |
| Ed25519 Signed Release Manifest Verification | **UNIT_VERIFIED** (helper) / **BLOCKED_ON_USER_SECRET** (CI signing key) | `verify_release_manifest()` tested in `test_updater.py`; production signing requires private Ed25519 secret in GitHub Actions |
| Windows System Tray (`pystray`) & Coordinated `uvicorn.Server.should_exit` | **IMPLEMENTED** / **STATIC_VERIFIED** | Integrated in `relay_launcher.py` and `backend/app.py`; `pystray` + `pillow` bundled in `requirements.txt` & `relay.spec` |
| Preview App Isolation & `beta.1 -> beta.2` Upgrade | **PACKAGED_VERIFIED** / **INSTALLED_UPGRADE_VERIFIED** | Distinct `RelayStudio.exe` / `%LOCALAPPDATA%\RelayStudioPreview`, `beta.1` -> `beta.2` preserved contact |
| Genuine User WhatsApp Login & Production `v3.0.0` Promotion | **BLOCKED_ON_USER_ACTION** | Requires (1) user scanning live QR at `http://127.0.0.1:8010/` to verify real-account persistence and (2) GitHub Actions Ed25519 signing secret configuration before `v3.0.0` |
