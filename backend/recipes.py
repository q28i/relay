"""
Randomized Content Recipes & Deterministic Recipient Planning Engine.

Supports:
- Reusable text variant pools with strict placeholder validation.
- Ordered component rules (image, video, document, text) with exact or min/max counts.
- Deterministic seeded selection based on (campaign_seed, recipient_id, recipe_version).
- Recipe & provider capability validation before campaign launch.
- True dry-run planning without sending.
"""

import hashlib
import random
import re
from typing import Any, Dict, List, Optional, Set, Tuple

from backend.providers.base import MessagingProvider, ProviderCapability, ValidationResult

ALLOWED_CONTACT_FIELDS = {
    "name",
    "phone",
    "email",
    "group_name",
    "customer_tier",
    "language",
    "telegram_chat_id",
}

_PLACEHOLDER_RE = re.compile(r"\{([a-zA-Z0-9_]+)\}")


def extract_placeholders(text: str) -> Set[str]:
    if not text:
        return set()
    return set(_PLACEHOLDER_RE.findall(text))


def validate_placeholders(text: str, custom_field_keys: Optional[Set[str]] = None) -> Tuple[bool, List[str]]:
    """
    Validates that all {placeholder} tokens in text refer to explicit known contact fields.
    Unknown placeholders fail validation and never silently disappear.
    """
    allowed = set(ALLOWED_CONTACT_FIELDS)
    if custom_field_keys:
        allowed.update(custom_field_keys)
    found = extract_placeholders(text)
    unknown = sorted(p for p in found if p not in allowed)
    return (len(unknown) == 0, unknown)


def render_placeholders(text: str, contact: Dict[str, Any]) -> str:
    """Safely substitutes known contact fields without eval or arbitrary scripting."""
    if not text:
        return ""
    custom = contact.get("custom_fields") or {}
    if isinstance(custom, str):
        import json
        try:
            custom = json.loads(custom)
        except Exception:
            custom = {}

    def _replace(match: re.Match) -> str:
        key = match.group(1)
        if key in contact and contact[key] is not None:
            return str(contact[key])
        if key in custom and custom[key] is not None:
            return str(custom[key])
        raise ValueError(f"Unknown or missing placeholder value for '{{{key}}}'")

    return _PLACEHOLDER_RE.sub(_replace, text)


def _deterministic_rng(campaign_seed: Any, recipient_key: str, recipe_version: int, rule_index: int) -> random.Random:
    raw = f"{campaign_seed}:{recipient_key}:{recipe_version}:{rule_index}".encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()
    return random.Random(int(digest[:16], 16))


def validate_recipe_against_pools(
    rules: List[Dict[str, Any]],
    media_pools: Dict[str, List[Dict[str, Any]]],
    text_pools: Dict[str, List[Dict[str, Any]]],
    provider: Optional[MessagingProvider] = None,
    custom_field_keys: Optional[Set[str]] = None,
) -> ValidationResult:
    """
    Validates a recipe before campaign launch:
    - Non-empty rules
    - Pool existence and sufficient distinct items for min_count/exact count
    - Valid placeholders in all text variants
    - Provider capability compatibility
    """
    if not rules:
        return ValidationResult(valid=False, reason="Recipe must contain at least one component rule.", code="EMPTY_RECIPE")

    for idx, rule in enumerate(rules):
        comp_type = (rule.get("type") or "").lower()
        min_c = int(rule.get("min_count", rule.get("count", 1)))
        max_c = int(rule.get("max_count", rule.get("count", min_c)))
        required = bool(rule.get("required", min_c > 0))
        source_type = rule.get("source_type", "pool")

        if min_c < 0 or max_c < min_c:
            return ValidationResult(valid=False, reason=f"Rule {idx + 1}: invalid min/max counts ({min_c}, {max_c}).", code="INVALID_COUNTS")

        if provider is not None:
            cap_map = {
                "image": ProviderCapability.IMAGE,
                "video": ProviderCapability.VIDEO,
                "document": ProviderCapability.DOCUMENT,
                "text": ProviderCapability.TEXT,
            }
            req_cap = cap_map.get(comp_type)
            if req_cap and not provider.supports(req_cap):
                return ValidationResult(
                    valid=False,
                    reason=f"Provider '{provider.provider_id}' does not support component type '{comp_type}'.",
                    code="UNSUPPORTED_COMPONENT",
                )

        if comp_type == "text":
            if source_type == "fixed":
                fixed_text = rule.get("fixed_text", "")
                if required and not fixed_text.strip():
                    return ValidationResult(valid=False, reason=f"Rule {idx + 1}: fixed text is empty.", code="EMPTY_TEXT")
                ok, unknown = validate_placeholders(fixed_text, custom_field_keys)
                if not ok:
                    return ValidationResult(valid=False, reason=f"Rule {idx + 1}: unknown placeholders {unknown}.", code="UNKNOWN_PLACEHOLDER")
            else:
                pool_name = rule.get("pool_name", "")
                variants = text_pools.get(pool_name, [])
                if required and len(variants) == 0:
                    return ValidationResult(valid=False, reason=f"Rule {idx + 1}: text pool '{pool_name}' is empty.", code="EMPTY_POOL")
                if rule.get("distinct", True) and len(variants) < min_c:
                    return ValidationResult(
                        valid=False,
                        reason=f"Rule {idx + 1}: text pool '{pool_name}' has {len(variants)} items, needs at least {min_c}.",
                        code="INSUFFICIENT_POOL",
                    )
                for v in variants:
                    ok, unknown = validate_placeholders(v.get("content", ""), custom_field_keys)
                    if not ok:
                        return ValidationResult(valid=False, reason=f"Rule {idx + 1}: unknown placeholders {unknown} in pool '{pool_name}'.", code="UNKNOWN_PLACEHOLDER")

        elif comp_type in ("image", "video", "document"):
            if source_type == "fixed":
                if required and not rule.get("asset_id"):
                    return ValidationResult(valid=False, reason=f"Rule {idx + 1}: fixed {comp_type} asset_id is missing.", code="MISSING_ASSET")
            else:
                pool_name = rule.get("pool_name", "")
                assets = [a for a in media_pools.get(pool_name, []) if (a.get("media_type") or "image").lower() == comp_type]
                if required and len(assets) == 0:
                    return ValidationResult(valid=False, reason=f"Rule {idx + 1}: {comp_type} pool '{pool_name}' is empty.", code="EMPTY_POOL")
                if rule.get("distinct", True) and len(assets) < min_c:
                    return ValidationResult(
                        valid=False,
                        reason=f"Rule {idx + 1}: {comp_type} pool '{pool_name}' has {len(assets)} items, needs at least {min_c}.",
                        code="INSUFFICIENT_POOL",
                    )
        else:
            return ValidationResult(valid=False, reason=f"Rule {idx + 1}: unknown component type '{comp_type}'.", code="UNKNOWN_COMPONENT")

    if provider is not None:
        prov_res = provider.validate_recipe(rules)
        if not prov_res.valid:
            return prov_res

    return ValidationResult(valid=True)


def generate_recipient_plan(
    campaign_seed: Any,
    recipe_version: int,
    rules: List[Dict[str, Any]],
    contact: Dict[str, Any],
    media_pools: Dict[str, List[Dict[str, Any]]],
    text_pools: Dict[str, List[Dict[str, Any]]],
) -> List[Dict[str, Any]]:
    """
    Deterministically selects and orders components for a single recipient.
    Same (campaign_seed, recipient_key, recipe_version) always produces the exact same plan.
    """
    recipient_key = str(contact.get("phone") or contact.get("telegram_chat_id") or contact.get("id") or "")
    ordered_rules = sorted(enumerate(rules), key=lambda x: x[1].get("order", x[0]))
    planned_components: List[Dict[str, Any]] = []

    for rule_idx, rule in ordered_rules:
        rng = _deterministic_rng(campaign_seed, recipient_key, recipe_version, rule_idx)
        comp_type = (rule.get("type") or "").lower()
        min_c = int(rule.get("min_count", rule.get("count", 1)))
        max_c = int(rule.get("max_count", rule.get("count", min_c)))
        count = min_c if min_c == max_c else rng.randint(min_c, max_c)
        if count == 0:
            continue

        source_type = rule.get("source_type", "pool")
        if comp_type == "text":
            if source_type == "fixed":
                rendered = render_placeholders(rule.get("fixed_text", ""), contact)
                planned_components.append({
                    "type": "text",
                    "order": len(planned_components),
                    "variant_id": None,
                    "text": rendered,
                })
            else:
                variants = list(text_pools.get(rule.get("pool_name", ""), []))
                chosen = rng.sample(variants, min(count, len(variants))) if rule.get("distinct", True) else [rng.choice(variants) for _ in range(count)]
                for v in chosen:
                    planned_components.append({
                        "type": "text",
                        "order": len(planned_components),
                        "variant_id": v.get("id"),
                        "text": render_placeholders(v.get("content", ""), contact),
                    })
        else:
            if source_type == "fixed":
                planned_components.append({
                    "type": comp_type,
                    "order": len(planned_components),
                    "media_asset_id": rule.get("asset_id"),
                    "caption": render_placeholders(rule.get("fixed_caption", ""), contact) if rule.get("fixed_caption") else "",
                })
            else:
                pool_name = rule.get("pool_name", "")
                assets = [a for a in media_pools.get(pool_name, []) if (a.get("media_type") or "image").lower() == comp_type]
                chosen = rng.sample(assets, min(count, len(assets))) if rule.get("distinct", True) else [rng.choice(assets) for _ in range(count)]
                caption_pool_name = rule.get("caption_pool_name", "")
                cap_variants = text_pools.get(caption_pool_name, []) if caption_pool_name else []
                for a in chosen:
                    cap = ""
                    if cap_variants:
                        cap_v = rng.choice(cap_variants)
                        cap = render_placeholders(cap_v.get("content", ""), contact)
                    planned_components.append({
                        "type": comp_type,
                        "order": len(planned_components),
                        "media_asset_id": a.get("id"),
                        "file_path": a.get("file_path"),
                        "caption": cap,
                    })

    return planned_components


def execute_recipient_plan(
    plan_id: int,
    contact: Dict[str, Any],
    components: List[Dict[str, Any]],
    provider: MessagingProvider,
    db_instance: Any = None,
) -> Dict[str, Any]:
    """
    Executes a persisted recipient plan component-by-component.
    - Skips components already marked SENT_OBSERVED or DELIVERED (no duplicate sends).
    - Never auto-retries UNCERTAIN; stops and persists UNCERTAIN immediately.
    - Stops on NOT_SENT / FAILED without sending subsequent components.
    """
    from backend.providers.base import ProviderOutcome

    val = provider.validate_recipient(contact)
    if not val.valid:
        if db_instance is not None:
            db_instance.update_recipient_plan_components(plan_id, components, "NOT_SENT")
        return {"overall_status": "NOT_SENT", "error": val.reason, "components": components}

    overall_status = "SENT"
    for comp in components:
        prev_status = str(comp.get("status") or "").upper()
        if prev_status in ("SENT_OBSERVED", "DELIVERED"):
            continue
        if prev_status == "UNCERTAIN":
            overall_status = "UNCERTAIN"
            break

        res = provider.send_component(contact, comp)
        comp["status"] = res.outcome.value
        if res.message_id:
            comp["message_id"] = res.message_id
        if res.error:
            comp["error"] = res.error

        if res.outcome == ProviderOutcome.UNCERTAIN:
            overall_status = "UNCERTAIN"
            if db_instance is not None:
                db_instance.update_recipient_plan_components(plan_id, components, overall_status)
            return {"overall_status": overall_status, "components": components}

        if res.outcome in (ProviderOutcome.NOT_SENT, ProviderOutcome.FAILED, ProviderOutcome.UNSUPPORTED):
            has_sent = any(str(c.get("status") or "").upper() in ("SENT_OBSERVED", "DELIVERED") for c in components)
            overall_status = "PARTIAL" if has_sent else res.outcome.value
            if db_instance is not None:
                db_instance.update_recipient_plan_components(plan_id, components, overall_status)
            return {"overall_status": overall_status, "error": res.error, "components": components}

    if db_instance is not None:
        db_instance.update_recipient_plan_components(plan_id, components, overall_status)
    return {"overall_status": overall_status, "components": components}
