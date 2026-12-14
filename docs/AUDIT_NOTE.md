# Relay Repository Audit Note

**Date**: 2026-12-14  
**Branch**: `cloud`  
**Commit**: `04c75f7` (`feat(cloud): optimize Relay for 24/7 private cloud hosting, Tailscale Serve, and mobile phone access`)  
**Actual Test Baseline**: `python -m pytest tests/` &rarr; **283 passed, 1 warning in 127.84s**

---

## 1. Existing Updater Implementation
- **Core**: `backend/updater_service.py` (511 lines) + `backend/routers/updater.py` + legacy `updater.py` (uses `update_config.json` / `version.json` pointing to `ainttyug/whatsapp-bulk-messenger` v1.2.0).
- **Current Capabilities**: Queries `q28i/relay` GitHub Releases API, parses SemVer 2.0.0, filters `stable`/`beta`/`dev` channels, verifies `SHA256SUMS.txt` integrity, checks `job_worker.get_active_job()` and SQLite queue before launching Inno Setup installer.
- **Gaps**:
  - No cryptographic signature verification on release manifests (SHA-256 alone only proves integrity if checksum source is trusted).
  - No periodic background check (e.g. 6-hour interval) with ETag/rate-limit backoff.
  - No formal maintenance/drain lock preventing new campaign starts while an update is staged/installing.

## 2. Existing Contact / Media / Template / Campaign Schema
- **Tables in `backend/database.py`**:
  - `contact_groups`, `contacts`, `suppression_list`
  - `media_assets` (supports `file_path`, `mime_type`, `file_size`, `original_filename`, etc.)
  - `templates`, `template_media_assets`, `template_text_variations`, `template_contacts`, `message_variants`
  - `campaigns`, `jobs`, `campaign_queue_items`, `job_results`, `audit_logs`
  - `content_collections`, `collection_items`, `collection_pairs`, `content_sets`, `content_set_items`
  - `browser_profile_preferences`
- **Gaps**:
  - `contacts` lacks first-class `consent_status`, `consent_source`, `consent_timestamp`, `suppression_reason`, `provider_eligibility`, `last_validation_status`, `telegram_chat_id`, `email`, `custom_fields`, `tags`.
  - No `content_recipes` or `campaign_recipient_plans` tables for deterministic seeded multi-component recipes.

## 3. Existing Selenium Dispatch Flow
- `whatsapp_engine.py` + `backend/job_queue.py` + `backend/adapter.py` (`WhatsAppWebAdapter`).
- Sequential dispatch with `NOT_SENT`, `SENT_OBSERVED`, `UNCERTAIN`, `DELIVERED` outcome model.
- Explicitly selects Photos & Videos input (rejecting sticker input), verifies caption insertion, and aborts without text-only fallback if required media fails.
- **Constraint**: Frozen core internals; must be wrapped, not rewritten.

## 4. Existing Cloud Differences
- `Dockerfile.cloud`, `compose.coolify.yml`, `.env.cloud.example`, `backend/auth_middleware.py`, `backend/routers/auth.py`, `backend/whatsapp_pairing.py`, `backend/routers/pairing.py`.
- Loopback-bound `127.0.0.1:8000:8000`, `/data` persistent volume, Tailscale Serve HTTPS + `Tailscale-User-Login` auth, single-phone 8-char pairing code.

## 5. Highest-Risk Files
- `whatsapp_engine.py` (frozen Selenium media/caption/send logic)
- `backend/job_queue.py` (sequential worker & state machine)
- `backend/database.py` (SQLite WAL persistence & migrations)
- `backend/updater_service.py` (update safety & process handover)

## 6. Performance Assumptions Needing Measurement
- CSV/XLSX parsing, contact normalization, deduplication, deterministic recipe-plan generation, SQLite batch reads/writes, and media hashing at 100 / 1,000 / 10,000 contacts have not yet been benchmarked. No Rust/PyO3 code should be introduced until profiling proves a CPU-bound bottleneck.
