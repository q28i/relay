# Relay — Permanent Engineering & Release Rules (`AGENTS.md`)

1. **Skill-Driven Execution**: Use relevant installed skills from `C:\Users\Rift\.gemini\config\skills` according to the task.
2. **Evidence-First**: Never claim completion without execution evidence (command output, test counts, or green CI).
3. **Full CI Must Pass**: Never bypass failed tests or publish mismatched artifacts.
4. **Installer Compilation != Startup Verification**: Always verify that the installed `Relay.exe` actually starts and responds on `/api/health`.
5. **Single Authoritative Version**: `version.json`, `Relay-Setup.iss`, `backend/updater_service.py`, `backend/device_identity.py`, and the Git tag must always match.
6. **No Committed Credentials**: Never commit Discord webhooks, API tokens, or private signing keys.
7. **Preserve Local User Data**: Never overwrite `%LOCALAPPDATA%\Relay` or `/data` during updates.
8. **Preserve Dispatch Safety**: Never silently drop required media, fall back to text-only when media is required, or auto-retry `UNCERTAIN` sends.

## Standard Release Workflow

```powershell
# 1. Update version in version.json, Relay-Setup.iss, backend/updater_service.py, backend/device_identity.py
# 2. Run local verification
python -m pytest tests/

# 3. Commit & push main, wait for green CI
git add .
git commit -m "release: vX.Y.Z"
git push q28i main

# 4. Tag & push to trigger GitHub Actions release build + verification + publication
git tag vX.Y.Z
git push q28i vX.Y.Z
```
