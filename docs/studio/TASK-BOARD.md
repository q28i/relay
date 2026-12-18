# Relay Studio — Engineering Task Board

| ID | Owner | Branch | Status | Verification | Notes |
|---|---|---|---|---|---|
| T0.1 | Principal Architect | `main` / `legacy/relay-classic` | DONE | `git tag` + `git push` | `relay-classic-baseline` @ `e842106` |
| T0.2 | Principal Architect | `next/relay-studio` | DONE | Council + ADRs | `COUNCIL-DECISIONS.md`, `SKILL-MATRIX.md` |
| T1.1 | Backend & Data | `next/relay-studio` | DONE | UNIT_VERIFIED | `PRAGMA user_version` + `sqlite3.backup()` |
| T1.2 | Security Engineer | `next/relay-studio` | DONE | INTEGRATION_VERIFIED | `Host`/`Origin`/Port CSRF check + `SemVer` channel fix |
| T2.1 | Design Systems & Frontend | `next/relay-studio` | DONE | BROWSER_VERIFIED | `studio-tokens.css` + collapsible Studio shell |
| T2.2 | Frontend Engineer | `next/relay-studio` | IN_PROGRESS | BROWSER_VERIFIED | `core/api.js`, `core/errors.js`, `studio-shell.js`; remaining `app.js` views pending |
| T3.1 | Release Engineer | `next/relay-studio` | DONE (Preview) | INSTALLED_UPGRADE_VERIFIED | Preview isolation + CI (`50255391171`) + `beta.1` -> `beta.2` upgrade verified |
| T3.2 | Desktop & Signing | `next/relay-studio` | PENDING | PLANNED | `pystray` tray + GitHub Actions Ed25519 signing secret |
| T4.1 | Independent QA | `studio/testing` | DONE (Phase 2) | PACKAGED_VERIFIED | `QA-REPORT.md` updated; `v3.0.0` promotion gated on T2.2 + T3.2 |
