# Relay Studio — Architecture Council Decisions

Four-voice council convened (`Architect`, `Skeptic`, `Pragmatist`, `Critic`) before implementation.

## ADR-001: Modular Vanilla JS ES Modules + CSS Design Tokens (No Bundler/React/TS)
- **Context**: `backend/static/app.js` (9,600+ lines), `styles.css` (3,700+ lines), and `index.html` (3,000+ lines) are monolithic, but Python + PyInstaller + Inno Setup currently has zero Node build toolchain.
- **Options**: (A) React + TypeScript + Vite; (B) Modular native ES modules (`<script type="module">`) + 3-layer CSS tokens (`tokens.css`, `components.css`, `shell.css`) + strict `textContent`/escaping discipline.
- **Decision**: **Option B**. Zero build toolchain tax, keeps PyInstaller bundling simple, and eliminates monolithic coupling via clean ES module boundaries (`core/api.js`, `core/store.js`, `core/ui.js`, `views/*.js`).
- **Dissent/Mitigation (Critic)**: Without TS compiler checks, schema drift or `innerHTML` XSS is a risk. Mitigate with contract tests in pytest and banning unescaped `innerHTML` on user data.

## ADR-002: FastAPI + Local Browser Dashboard + Optional Windows System Tray
- **Context**: Relay already automates Chrome via Selenium and manages single-instance mutex + dynamic port + `/api/health` in `relay_launcher.py`.
- **Options**: (A) Electron/Tauri wrapper; (B) Retain FastAPI + browser dashboard + optional `pystray` Windows system tray for Open / Status / Quit.
- **Decision**: **Option B**. Avoids ~150 MB redundant Chromium (Electron) or Rust/WebView2 CI complexity (Tauri).

## ADR-003: Versioned SQLite Migrations (`PRAGMA user_version`) + `sqlite3.Connection.backup()`
- **Context**: `backend/database.py` (3,622 lines) uses ad-hoc `PRAGMA table_info` checks.
- **Options**: (A) Alembic/SQLAlchemy rewrite; (B) Transactional `PRAGMA user_version` migration runner with automatic `sqlite3.Connection.backup()` snapshot in `%LOCALAPPDATA%\Relay\backups\` before applying upgrades.
- **Decision**: **Option B**. Preserves all Classic contacts, consent/suppression lists, templates, recipes, media, and campaign history safely.

## ADR-004: Local API Security Hardening
- **Context**: `AuthMiddleware` currently trusts localhost requests without Host/Origin/CSRF verification, risking DNS rebinding or malicious-tab CSRF.
- **Decision**: Enforce `Host` header allowlist (`127.0.0.1`, `localhost`, `[::1]`) + `Origin`/`Referer` validation on state-mutating endpoints + per-boot CSPRNG local session token injected into served dashboard HTML/API requests when local auth is active, while keeping normal local dashboard UX seamless.

## ADR-005: Preview Release Isolation (`v3.0.0-beta.1` on `beta` channel)
- **Context**: `SemVer.get_channel()` in `backend/updater_service.py` previously mapped unknown prerelease tags (like `preview`) to `"stable"`, which would leak experimental builds to Classic users!
- **Decision**: Patch `SemVer.get_channel()` to default-deny unknown prerelease tags (map unknown prereleases to `"dev"`/`"beta"`, never `"stable"`), use `v3.0.0-beta.N` during Studio development, and promote to `v3.0.0` only after all QA gates pass.
