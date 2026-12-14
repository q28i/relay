"""
WhatsApp Web Selenium Provider (whatsapp_web).

Wraps the existing frozen WhatsAppWebAdapter / WhatsAppEngine without
altering its media upload, caption insertion, or outcome semantics.
"""

import os
from typing import Any, Dict, List, Optional, Set

from backend.providers.base import (
    MessagingProvider,
    ProviderCapability,
    ProviderOutcome,
    ProviderResult,
    ValidationResult,
)


class WhatsAppWebProvider(MessagingProvider):
    """Adapter wrapping the existing Selenium WhatsApp Web engine."""

    def __init__(self, adapter=None):
        self._adapter = adapter

    @property
    def provider_id(self) -> str:
        return "whatsapp_web"

    def get_capabilities(self) -> Set[ProviderCapability]:
        return {
            ProviderCapability.TEXT,
            ProviderCapability.IMAGE,
            ProviderCapability.VIDEO,
            ProviderCapability.DOCUMENT,
            ProviderCapability.CAPTION,
            ProviderCapability.PHONE_TARGET,
        }

    def validate_recipient(self, contact: Dict[str, Any]) -> ValidationResult:
        if contact.get("is_suppressed") or contact.get("consent_status") == "opted_out":
            return ValidationResult(valid=False, reason="Contact is globally suppressed.", code="SUPPRESSED")
        phone = str(contact.get("phone") or "").strip()
        if not phone or len("".join(c for c in phone if c.isdigit())) < 7:
            return ValidationResult(valid=False, reason="Valid phone number required for WhatsApp Web.", code="INVALID_PHONE")
        return ValidationResult(valid=True)

    def validate_recipe(self, recipe_rules: List[Dict[str, Any]]) -> ValidationResult:
        return ValidationResult(valid=True)

    def send_component(self, contact: Dict[str, Any], component: Dict[str, Any], **kwargs) -> ProviderResult:
        if self._adapter is None:
            from backend.adapter import WhatsAppWebAdapter
            self._adapter = WhatsAppWebAdapter()

        phone = str(contact.get("phone") or "")
        comp_type = (component.get("type") or "text").lower()
        text = component.get("text") or component.get("caption") or ""
        file_path = component.get("file_path")

        if comp_type in ("image", "video", "document"):
            if not file_path or not os.path.isfile(file_path):
                return ProviderResult(
                    outcome=ProviderOutcome.NOT_SENT,
                    provider_id=self.provider_id,
                    error=f"Planned media file missing: {file_path}",
                    error_code="MISSING_PLANNED_ASSET",
                )
            msg_format = "image_with_caption" if text else "image_then_text"
            res = self._adapter.send_message(
                phone=phone,
                message=text,
                attachment_path=file_path,
                message_format=msg_format,
            )
        else:
            res = self._adapter.send_message(
                phone=phone,
                message=text,
                attachment_path=None,
                message_format="text_only",
            )

        raw_status = str(res.get("status") or "").upper()
        outcome_map = {
            "SENT": ProviderOutcome.SENT_OBSERVED,
            "SENT_OBSERVED": ProviderOutcome.SENT_OBSERVED,
            "DELIVERED": ProviderOutcome.DELIVERED,
            "UNCERTAIN": ProviderOutcome.UNCERTAIN,
            "NOT_SENT": ProviderOutcome.NOT_SENT,
            "FAILED": ProviderOutcome.FAILED,
        }
        outcome = outcome_map.get(raw_status, ProviderOutcome.UNCERTAIN)
        return ProviderResult(
            outcome=outcome,
            provider_id=self.provider_id,
            message_id=res.get("message_id"),
            error=res.get("error"),
            raw=res,
        )
