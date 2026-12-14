"""
Official WhatsApp Cloud API Provider (whatsapp_cloud).

Provides the typed capability interface, server-side configuration schema,
and recipient/template validation. Marks integration unavailable until
server-side credentials (WHATSAPP_CLOUD_ACCESS_TOKEN and
WHATSAPP_CLOUD_PHONE_NUMBER_ID) are configured.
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


class WhatsAppCloudProvider(MessagingProvider):
    """Official Meta WhatsApp Cloud API provider."""

    def __init__(
        self,
        access_token: Optional[str] = None,
        phone_number_id: Optional[str] = None,
    ):
        self._access_token = access_token if access_token is not None else os.environ.get("WHATSAPP_CLOUD_ACCESS_TOKEN", "")
        self._phone_number_id = phone_number_id if phone_number_id is not None else os.environ.get("WHATSAPP_CLOUD_PHONE_NUMBER_ID", "")

    @property
    def provider_id(self) -> str:
        return "whatsapp_cloud"

    def is_configured(self) -> bool:
        return bool(self._access_token and self._phone_number_id)

    def get_capabilities(self) -> Set[ProviderCapability]:
        return {
            ProviderCapability.TEXT,
            ProviderCapability.IMAGE,
            ProviderCapability.VIDEO,
            ProviderCapability.DOCUMENT,
            ProviderCapability.CAPTION,
            ProviderCapability.TEMPLATE,
            ProviderCapability.BUSINESS_INITIATION,
            ProviderCapability.DELIVERY_WEBHOOK,
            ProviderCapability.PHONE_TARGET,
        }

    def validate_recipient(self, contact: Dict[str, Any]) -> ValidationResult:
        if contact.get("is_suppressed") or contact.get("consent_status") == "opted_out":
            return ValidationResult(valid=False, reason="Contact is globally suppressed.", code="SUPPRESSED")
        phone = str(contact.get("phone") or "").strip()
        if not phone or len("".join(c for c in phone if c.isdigit())) < 7:
            return ValidationResult(valid=False, reason="Valid E.164 phone number required for WhatsApp Cloud API.", code="INVALID_PHONE")
        return ValidationResult(valid=True)

    def validate_recipe(self, recipe_rules: List[Dict[str, Any]]) -> ValidationResult:
        if not self.is_configured():
            return ValidationResult(
                valid=False,
                reason="WhatsApp Cloud API is not configured (missing WHATSAPP_CLOUD_ACCESS_TOKEN or WHATSAPP_CLOUD_PHONE_NUMBER_ID).",
                code="NOT_CONFIGURED",
            )
        return ValidationResult(valid=True)

    def send_component(self, contact: Dict[str, Any], component: Dict[str, Any], **kwargs) -> ProviderResult:
        if not self.is_configured():
            return ProviderResult(
                outcome=ProviderOutcome.NOT_SENT,
                provider_id=self.provider_id,
                error="WhatsApp Cloud API credentials are not configured.",
                error_code="NOT_CONFIGURED",
            )
        return ProviderResult(
            outcome=ProviderOutcome.UNSUPPORTED,
            provider_id=self.provider_id,
            error="Live Cloud API HTTP dispatch requires verified Meta Business webhook & template setup.",
            error_code="NOT_IMPLEMENTED",
        )
