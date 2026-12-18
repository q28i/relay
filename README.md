# Relay Studio

**Local-first WhatsApp automation and campaign workspace for Windows.**

Relay Studio pairs a Python/FastAPI backend, SQLite persistence, and a modular workspace UI with a strictly isolated, Relay-owned Chromium session so teams can manage contacts, templates, media assets, content recipes, and consent-based campaigns without developer tools.

---

## Key Capabilities

- **Three-Method Unified WhatsApp Connection** (one isolated persistent browser profile):
  1. **Scan QR (Recommended)** — Live QR code rendered directly inside Relay Studio with strict `https://web.whatsapp.com` origin validation and `no-store` headers.
  2. **Link with Phone Number** — Country-code selector, phone validation, and 8-character pairing code generation.
  3. **Open WhatsApp Web** — Restores and focuses Relay's PID-verified browser window for manual login.
- **Command Center & `Ctrl+K` Command Palette**: Live WhatsApp readiness, audience/template/campaign counts, and keyboard-driven workspace switching.
- **Audience & Consent Management**: Searchable contacts, groups, tags, CSV/XLSX import with validation, and opt-out / suppression enforcement.
- **Message Studio, Asset Library & Content Designer**: Reusable templates with variables, text variants, media pools, and deterministic seeded recipient plans.
- **Safe Dispatch Center**: Sequential recipient execution distinguishing `NOT_SENT`, `SENT_OBSERVED`, `UNCERTAIN`, and `DELIVERED`—never auto-retrying uncertain deliveries or silently dropping required media.
- **Windows Desktop Lifecycle & Verified Updates**: Single-instance mutex, system tray (`Open Relay Studio`, `Open WhatsApp`, `Check for Updates`, `Open Logs`, `Exit`), coordinated graceful shutdown, SHA-256 + Ed25519 manifest verification, and automatic `sqlite3.backup()` pre-migration snapshots.

---

## Architecture

```mermaid
flowchart LR
  UI["Relay Studio Dashboard (ES Modules + CSS Tokens)"] -->|"HTTP / WS (Host & Origin Checked)"| API["FastAPI Backend"]
  API --> DB["SQLite (PRAGMA user_version + Backup)"]
  API --> Auth["Pairing & ConnectionMonitor"]
  API --> Queue["Sequential JobWorker"]
  Auth -->|"Loopback WebDriver (PID-Verified)"| Chrome["Isolated Relay Browser Profile"]
  Queue --> Chrome
  API --> Updater["RelayUpdaterService (SHA-256 + Ed25519)"]
```

---

## Installation & Storage Isolation

- **Preview Installer**: `RelayStudio-Setup-v3.0.0-beta.2-Windows-x64.exe` installs per-user into `%LOCALAPPDATA%\Programs\Relay Studio Preview` with `RelayStudio.exe`.
- **Isolated User Data**: Stored in `%LOCALAPPDATA%\RelayStudioPreview` (overrideable via `RELAY_USER_DATA_DIR`), keeping Relay Classic (`%LOCALAPPDATA%\Relay`) completely untouched.

---

## Security & Privacy

- **Zero Personal Cookie Copying**: Dedicated Relay-owned Chromium profile using native Chromium credential protection.
- **Local API Hardening**: Strict `Host` allowlist (DNS-rebinding protection) and `Origin` scheme + port validation on state-changing requests.
- **Sanitized Diagnostics**: Opt-in crash reports and diagnostic exports automatically redact cookies, QR codes, pairing codes, phone numbers, and tokens.

---

## Development

```powershell
pip install -r requirements.txt
python -m pytest tests/
python relay_launcher.py
```
