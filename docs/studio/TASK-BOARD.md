# Relay Studio — Engineering Task Board

| ID | Owner | Branch | Status | Verification | Notes |
|---|---|---|---|---|---|
| T0.1 | Principal Architect | `main` / `legacy/relay-classic` | DONE | `git tag` + `git push` | `relay-classic-baseline` @ `e842106` |
| T0.2 | Principal Architect | `next/relay-studio` | DONE | Council + ADRs | `COUNCIL-DECISIONS.md`, `SKILL-MATRIX.md` |
| T1.1 | Backend & Data | `next/relay-studio` | DONE | UNIT_VERIFIED | `PRAGMA user_version` + `sqlite3.backup()` |
| T1.2 | Security Engineer | `next/relay-studio` | DONE | INTEGRATION_VERIFIED | `Host`/`Origin` check + `SemVer` channel fix |
| T2.1 | Design Systems & Frontend | `next/relay-studio` | DONE | BROWSER_VERIFIED | `tokens.css` (Light/Dark/System) + Studio shell |
| T2.2 | Frontend Engineer | `next/relay-studio` | DONE | BROWSER_VERIFIED | `studio-shell.js` + Command Center + Support Center |
| T3.1 | Release Engineer | `next/relay-studio` | IN_PROGRESS | UNIT_VERIFIED | `3.0.0-beta.1` isolated; packaged build & upgrade test pending |
| T4.1 | Independent QA | `studio/testing` | DONE (Phase 1) | 298/298 + Browser QA | See `QA-REPORT.md`; promotion gated on upgrade test |
