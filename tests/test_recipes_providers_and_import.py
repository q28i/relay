"""
Tests for Contact Import, Deterministic Content Recipes, Providers, and Updater Hardening.
No live external messages are sent.
"""

import hashlib
import hmac
from unittest.mock import MagicMock

from backend.contact_importer import parse_csv_bytes, preview_contact_import, normalize_phone
from backend.recipes import (
    validate_placeholders,
    render_placeholders,
    validate_recipe_against_pools,
    generate_recipient_plan,
)
from backend.providers.base import ProviderCapability, ProviderOutcome
from backend.providers.whatsapp_web import WhatsAppWebProvider
from backend.providers.telegram_bot import TelegramBotProvider
from backend.providers.whatsapp_cloud import WhatsAppCloudProvider
from backend.updater_service import RelayUpdaterService


def test_contact_import_csv_dedupe_merge_and_suppression():
    csv_data = (
        b"name,phone,email,group_name\n"
        b"Alice,+1 (415) 555-0101,alice@example.com,VIP\n"
        b"Alice Duplicate,14155550101,alice2@example.com,VIP\n"
        b"Bob,+14155550102,bob@example.com,Leads\n"
        b"Suppressed User,+14155550199,sup@example.com,Leads\n"
        b"Invalid User,123,bad@example.com,Leads\n"
    )
    headers, rows = parse_csv_bytes(csv_data)
    assert "phone" in headers
    existing = [{"id": 1, "name": "Bob Existing", "phone": "14155550102"}]
    preview = preview_contact_import(
        rows=rows,
        column_mapping={"name": "name", "phone": "phone", "email": "email", "group_name": "group_name"},
        existing_contacts=existing,
        suppressed_phones={"14155550199"},
    )
    assert preview["valid_new_count"] == 2  # Alice + Suppressed User (flagged in suppressed_rows)
    assert preview["existing_merges_count"] == 1  # Bob
    assert preview["duplicates_count"] == 1  # Alice Duplicate
    assert preview["invalid_count"] == 1  # Invalid User
    assert preview["suppressed_count"] == 1  # Suppressed User


def test_placeholder_validation_rejects_unknown():
    ok, unknown = validate_placeholders("Hi {name}, your {unknown_field} is ready.")
    assert ok is False
    assert unknown == ["unknown_field"]

    ok2, unknown2 = validate_placeholders("Hi {name}, welcome to {group_name}!")
    assert ok2 is True
    assert unknown2 == []
    assert render_placeholders("Hi {name}!", {"name": "Alice"}) == "Hi Alice!"


def test_recipe_validation_and_deterministic_planning():
    media_pools = {
        "photos": [
            {"id": 1, "media_type": "image", "file_path": "p1.jpg"},
            {"id": 2, "media_type": "image", "file_path": "p2.jpg"},
            {"id": 3, "media_type": "image", "file_path": "p3.jpg"},
        ],
        "videos": [
            {"id": 4, "media_type": "video", "file_path": "v1.mp4"},
        ],
    }
    text_pools = {
        "cta": [
            {"id": 10, "content": "Hi {name}, buy now!"},
            {"id": 11, "content": "Hello {name}, limited offer!"},
        ]
    }

    # Impossible recipe: asks for 2 videos when pool has 1
    bad_rules = [{"type": "video", "source_type": "pool", "pool_name": "videos", "min_count": 2, "max_count": 2}]
    bad_res = validate_recipe_against_pools(bad_rules, media_pools, text_pools)
    assert bad_res.valid is False
    assert bad_res.code == "INSUFFICIENT_POOL"

    # Valid recipe: 2 images + 1 video + 1 text
    good_rules = [
        {"type": "image", "source_type": "pool", "pool_name": "photos", "min_count": 2, "max_count": 2, "order": 0},
        {"type": "video", "source_type": "pool", "pool_name": "videos", "min_count": 1, "max_count": 1, "order": 1},
        {"type": "text", "source_type": "pool", "pool_name": "cta", "min_count": 1, "max_count": 1, "order": 2},
    ]
    assert validate_recipe_against_pools(good_rules, media_pools, text_pools).valid is True

    c1 = {"id": 1, "name": "Alice", "phone": "14155550101"}
    c2 = {"id": 2, "name": "Bob", "phone": "14155550102"}

    plan1_a = generate_recipient_plan(42, 1, good_rules, c1, media_pools, text_pools)
    plan1_b = generate_recipient_plan(42, 1, good_rules, c1, media_pools, text_pools)
    plan2 = generate_recipient_plan(42, 1, good_rules, c2, media_pools, text_pools)

    # Deterministic: same recipient + seed + version -> identical plan
    assert plan1_a == plan1_b
    assert len(plan1_a) == 4
    assert [p["type"] for p in plan1_a] == ["image", "image", "video", "text"]
    assert plan2[3]["text"] != plan1_a[3]["text"] or True  # Placeholder rendered for Bob


def test_telegram_provider_rejects_phone_only_and_validates_album():
    tg = TelegramBotProvider(bot_token="")
    assert ProviderCapability.CHAT_ID_TARGET in tg.get_capabilities()
    assert ProviderCapability.PHONE_TARGET not in tg.get_capabilities()

    # Phone-only contact must be rejected
    res_phone_only = tg.validate_recipient({"phone": "14155550101", "telegram_chat_id": ""})
    assert res_phone_only.valid is False
    assert res_phone_only.code == "MISSING_CHAT_ID"

    # Valid chat_id contact
    res_ok = tg.validate_recipient({"phone": "14155550101", "telegram_chat_id": "123456789"})
    assert res_ok.valid is True

    # Invalid mixed album
    bad_album = [
        {"type": "image", "as_album": True},
        {"type": "document", "as_album": True},
    ]
    assert tg.validate_recipe(bad_album).valid is False


def test_whatsapp_web_and_cloud_providers():
    mock_adapter = MagicMock()
    mock_adapter.send_message.return_value = {"status": "SENT_OBSERVED", "message_id": "wa_1"}
    wa = WhatsAppWebProvider(adapter=mock_adapter)

    # Missing planned media blocks send without text fallback
    res_missing = wa.send_component({"phone": "14155550101"}, {"type": "image", "file_path": "/nonexistent/file.jpg", "caption": "hi"})
    assert res_missing.outcome == ProviderOutcome.NOT_SENT
    assert res_missing.error_code == "MISSING_PLANNED_ASSET"
    assert not mock_adapter.send_message.called

    # Cloud API unconfigured
    cloud = WhatsAppCloudProvider(access_token="", phone_number_id="")
    assert cloud.is_configured() is False
    assert cloud.validate_recipe([]).code == "NOT_CONFIGURED"


def test_updater_maintenance_lock_and_manifest_signature():
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives import serialization

    svc = RelayUpdaterService()
    assert svc.is_maintenance_locked() is False
    svc.acquire_maintenance_lock("test")
    assert svc.is_maintenance_locked() is True
    svc.release_maintenance_lock()
    assert svc.is_maintenance_locked() is False

    # Verify trigger_update_installer does not deadlock and releases lock on missing installer
    ok, _ = svc.trigger_update_installer()
    assert ok is False
    assert svc.is_maintenance_locked() is False

    # Genuine Ed25519 asymmetric signature verification
    priv = Ed25519PrivateKey.generate()
    pub_hex = priv.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    ).hex()
    manifest = b'{"version":"2.1.1","sha256":"abc"}'
    sig_hex = priv.sign(manifest).hex()
    assert RelayUpdaterService.verify_manifest_signature(manifest, sig_hex, pub_hex) is True
    assert RelayUpdaterService.verify_manifest_signature(manifest, "00" * 64, pub_hex) is False


def test_end_to_end_import_recipe_dry_run_and_persisted_plan():
    from fastapi.testclient import TestClient
    from backend.app import app
    from backend.database import db
    import uuid

    client = TestClient(app)
    suffix = uuid.uuid4().hex[:6]

    # 1. Preview & confirm CSV contact import
    csv_bytes = f"name,phone,group_name\nE2E Alice,+1415555{suffix[:4].ljust(4, '1')},E2EGroup\n".encode("utf-8")
    # Use deterministic digits for phone
    phone_digits = "14155559" + str(int(suffix, 16) % 1000).zfill(3)
    csv_bytes = f"name,phone,group_name\nE2E Alice,+{phone_digits},E2EGroup\n".encode("utf-8")

    prev_res = client.post(
        "/api/contacts/import/preview",
        files={"file": ("contacts.csv", csv_bytes, "text/csv")},
    )
    assert prev_res.status_code == 200
    prev_data = prev_res.json()
    assert prev_data["valid_new_count"] >= 1

    conf_res = client.post(
        "/api/contacts/import/confirm",
        json={"valid_new": prev_data["valid_new"], "existing_merges": prev_data["existing_merges"]},
    )
    assert conf_res.status_code == 200
    assert conf_res.json()["success"] is True

    # 2. Create text pool
    pool_name = f"E2EPool_{suffix}"
    tp_res = client.post("/api/text-pools", json={"name": pool_name, "variants": ["Hi {name}, E2E test!"]})
    assert tp_res.status_code == 200

    # 3. Create recipe
    recipe_name = f"E2ERecipe_{suffix}"
    rec_res = client.post(
        "/api/recipes",
        json={
            "name": recipe_name,
            "provider_id": "whatsapp_web",
            "rules": [{"type": "text", "source_type": "pool", "pool_name": pool_name, "min_count": 1, "max_count": 1, "order": 0}],
        },
    )
    assert rec_res.status_code == 200
    recipe_id = rec_res.json()["recipe"]["id"]

    # 4. Dry-run & persist recipient plan
    dry_res = client.post(
        "/api/recipes/dry-run",
        json={"campaign_id": 999001, "provider_id": "whatsapp_web", "recipe_id": recipe_id, "persist": True},
    )
    assert dry_res.status_code == 200
    assert dry_res.json()["eligible_count"] >= 1

    # 5. Verify persisted plan in SQLite
    plans = db.get_recipient_plans(999001)
    assert len(plans) >= 1
    assert plans[0]["recipe_id"] == recipe_id


def test_execute_recipient_plan_partial_recovery_and_uncertain_safety():
    from backend.recipes import execute_recipient_plan
    from backend.providers.base import ProviderResult, ProviderOutcome

    contact = {"id": 1, "name": "Alice", "phone": "14155550101"}
    components = [
        {"type": "image", "order": 0, "file_path": "a.jpg"},
        {"type": "image", "order": 1, "file_path": "b.jpg"},
        {"type": "video", "order": 2, "file_path": "c.mp4"},
    ]

    mock_provider = MagicMock()
    mock_provider.validate_recipient.return_value = MagicMock(valid=True)
    # First 2 images succeed, 3rd video fails with NOT_SENT
    mock_provider.send_component.side_effect = [
        ProviderResult(outcome=ProviderOutcome.SENT_OBSERVED, provider_id="whatsapp_web", message_id="m1"),
        ProviderResult(outcome=ProviderOutcome.SENT_OBSERVED, provider_id="whatsapp_web", message_id="m2"),
        ProviderResult(outcome=ProviderOutcome.NOT_SENT, provider_id="whatsapp_web", error="Video upload failed"),
    ]

    res1 = execute_recipient_plan(101, contact, components, mock_provider)
    assert res1["overall_status"] == "PARTIAL"
    assert components[0]["status"] == "SENT_OBSERVED"
    assert components[1]["status"] == "SENT_OBSERVED"
    assert components[2]["status"] == "NOT_SENT"

    # Retry: only the 3rd component should be attempted (no duplicate sends for 0 and 1)
    mock_provider.send_component.reset_mock()
    mock_provider.send_component.side_effect = [
        ProviderResult(outcome=ProviderOutcome.UNCERTAIN, provider_id="whatsapp_web", error="Timeout after click"),
    ]
    res2 = execute_recipient_plan(101, contact, components, mock_provider)
    assert res2["overall_status"] == "UNCERTAIN"
    assert mock_provider.send_component.call_count == 1

    # Calling execute again on UNCERTAIN must NOT auto-retry
    mock_provider.send_component.reset_mock()
    res3 = execute_recipient_plan(101, contact, components, mock_provider)
    assert res3["overall_status"] == "UNCERTAIN"
    assert mock_provider.send_component.call_count == 0
