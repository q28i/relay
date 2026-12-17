<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/readme/relay-hero-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/readme/relay-hero-light.svg">
    <img alt="Relay — Local Messaging Dispatcher" src="docs/assets/readme/relay-hero-light.svg" width="100%">
  </picture>
</p>

<p align="center">
  <img alt="Connect. Compose. Deliver." src="docs/assets/readme/relay-animation.svg" width="100%">
</p>

<p align="center">
  <a href="https://github.com/q28i/relay/releases/latest"><img src="https://img.shields.io/github/v/release/q28i/relay?style=flat-square&color=0d9488" alt="Latest Release"></a>
  <a href="https://github.com/q28i/relay/actions/workflows/release.yml"><img src="https://img.shields.io/github/actions/workflow/status/q28i/relay/release.yml?style=flat-square" alt="CI Status"></a>
  <img src="https://img.shields.io/badge/platform-Windows%2010%2F11%20x64-0f172a?style=flat-square" alt="Windows x64">
  <img src="https://img.shields.io/badge/python-3.11%2B-3776ab?style=flat-square" alt="Python 3.11+">
  <a href="https://github.com/q28i/relay/releases"><img src="https://img.shields.io/github/downloads/q28i/relay/total?style=flat-square" alt="Downloads"></a>
</p>

<p align="center">
  <a href="https://github.com/q28i/relay/releases/latest"><strong>Download Relay for Windows (x64)</strong></a>
</p>

---

## Quick Start (Windows Installer)

1. **Download** `Relay-Setup-vX.Y.Z-Windows-x64.exe` from [GitHub Releases](https://github.com/q28i/relay/releases/latest).
2. **Install** — per-user installation into `%LOCALAPPDATA%\Programs\Relay` (no admin or Python required).
3. **Open** Relay from the Start Menu or Desktop shortcut.
4. **Connect** WhatsApp via the in-dashboard QR code or persistent browser profile.

---

## Source Setup (One-Click)

If you downloaded the source ZIP or cloned the repository on Windows:

```powershell
# Double-click or run:
Start-Relay.bat
```

`Start-Relay.bat` automatically detects Python 3.10+, creates `.venv`, installs `requirements.txt`, runs `pip check` and an import smoke test, and launches Relay.

---

## Verified Capabilities

- **Local Messaging Workspace**: FastAPI + SQLite (WAL) + lightweight vanilla HTML/CSS/JS dashboard.
- **Contact Management**: Manual entry, CSV/XLSX import with column mapping, duplicate detection, audience groups, consent tracking, and global suppression.
- **Content & Mixed-Media Recipes**: Reusable text variant pools, media collections (images, videos, PDFs/documents), and deterministic seeded recipient plans persisted before dispatch.
- **WhatsApp Web Automation**: Dedicated persistent browser profile, Photos & Videos upload routing (never sticker input), caption verification, sequential dispatch, and `UNCERTAIN` non-retry protection.
- **Automatic Updates**: GitHub Releases integration with SemVer channel filtering, SHA-256 checksums, Ed25519 manifest signature verification, and race-safe maintenance locking.
- **Optional Opt-In Crash Reporting**: Sanitized diagnostics via Cloudflare Worker (`relay-crash-reporter`) with local offline queue.

---

## Architecture

```mermaid
flowchart LR
    UI["Local Dashboard (SPA)"] --> API["FastAPI (127.0.0.1:8000)"]
    API --> DB["SQLite (WAL) + Queue"]
    DB --> Worker["Sequential Job Worker"]
    Worker --> WA["WhatsApp Web (Selenium)"]
    API -. "Updates" .-> GH["GitHub Releases"]
    API -. "Opt-In Diagnostics" .-> CF["Cloudflare Worker"]
```

---

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [User Guide](docs/USER_GUIDE.md)
- [WhatsApp Media Pipeline](docs/WHATSAPP_MEDIA_PIPELINE.md)
- [Dispatch Engine](docs/DISPATCH_ENGINE.md)
- [Content Recipes](docs/CONTENT_RECIPES.md)
- [Providers](docs/PROVIDERS.md)
- [Updating](docs/UPDATING.md) &amp; [Releasing](docs/RELEASING.md)
- [Security](docs/SECURITY.md) &amp; [Troubleshooting](docs/TROUBLESHOOTING.md)
