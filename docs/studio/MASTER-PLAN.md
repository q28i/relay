# Relay Studio — Master Implementation Plan

**Baseline**: Relay Classic `v2.1.8` (`e842106`, tag `relay-classic-baseline`, branch `legacy/relay-classic`).
**Integration Branch**: `next/relay-studio` (Worktree: `../Relay-Studio`).
**QA Worktree**: `studio/testing` (Worktree: `../Relay-Studio-QA`).

## Milestones
- **M0 (Done)**: Preserve `main` / `legacy/relay-classic` / `cloud`, create `relay-classic-baseline` tag and `studio/*` branches + worktrees, inventory skills, convene Architecture Council.
- **M1–M2 (Design System & Shell)**: 3-layer CSS token system (`tokens.css` with Light, Dark, and System themes), collapsible sidebar workspace shell (Command Center, Audience, Message Studio, Asset Library, Content Designer, Campaign Studio, Dispatch Center, Activity & Reports, Connected Accounts, Control Panel, Support Center), modular ES module runtime (`core/api.js`, `core/store.js`, `core/toast.js`, `core/modal.js`).
- **M3 (Connection Engine & Security)**: Strict `Host`/`Origin` DNS-rebinding & CSRF middleware, isolated Relay-owned Chromium profile verification under `%LOCALAPPDATA%\Relay`, one-click QR onboarding in Connected Accounts, diagnostic redaction.
- **M4 (Data & Migrations)**: Transactional `PRAGMA user_version` migration runner with `sqlite3.Connection.backup()` pre-migration snapshots.
- **M5–M7 (Workspaces & Workflows)**: Unified Studio views preserving all backend APIs, consent/suppression checks, deterministic recipient plans, `NOT_SENT`/`SENT_OBSERVED`/`UNCERTAIN`/`DELIVERED` safety invariants, Control Panel, and Support Center.
- **M8 (Windows Lifecycle & Updater)**: Patch `SemVer.get_channel()` prerelease isolation, mandatory Ed25519 manifest signature + SHA-256 verification, graceful shutdown + tray/single-instance lifecycle, `v3.0.0-beta.1` isolated packaging.
- **M9 (Independent QA)**: Browser QA at 1920x1080, 1280x800, 390x844; security & migration tests; packaged Windows install + genuine installed-version upgrade test.
- **M10 (Promotion)**: Docs/README update, green GitHub Actions CI, QA signoff.
