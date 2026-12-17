# Relay Studio — Engineering Task Board

| ID | Owner | Branch | Status | Verification | Notes |
|---|---|---|---|---|---|
| T0.1 | Principal Architect | `main` / `legacy/relay-classic` | DONE | `git tag` + `git push` | `relay-classic-baseline` @ `e842106` |
| T0.2 | Principal Architect | `next/relay-studio` | DONE | Council + ADRs | `COUNCIL-DECISIONS.md`, `SKILL-MATRIX.md` |
| T1.1 | Backend & Data | `next/relay-studio` | IN_PROGRESS | Unit tests | `PRAGMA user_version` + `sqlite3.backup()` |
| T1.2 | Security Engineer | `next/relay-studio` | IN_PROGRESS | Security tests | `Host`/`Origin` check + `SemVer` channel fix |
| T2.1 | Design Systems & Frontend | `next/relay-studio` | PENDING | Browser QA | `tokens.css` (Light/Dark/System) + Studio shell |
| T2.2 | Frontend Engineer | `next/relay-studio` | PENDING | Browser QA | Modular ES modules + all 11 Studio views |
| T3.1 | Release Engineer | `next/relay-studio` | PENDING | Packaged + Upgrade | Tray/lifecycle, Ed25519 updater, Inno Setup |
| T4.1 | Independent QA | `studio/testing` | PENDING | QA Report | Full pytest, Playwright/Browser QA, upgrade test |
