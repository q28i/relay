"""
Common Typed Provider Interface for Relay.

Defines explicit capability flags, typed validation/send results,
and the abstract MessagingProvider contract. Unsupported features
must return a typed unsupported state and never silently downgrade.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Set


class ProviderCapability(str, Enum):
    TEXT = "TEXT"
    IMAGE = "IMAGE"
    VIDEO = "VIDEO"
    DOCUMENT = "DOCUMENT"
    MEDIA_GROUP = "MEDIA_GROUP"
    CAPTION = "CAPTION"
    TEMPLATE = "TEMPLATE"
    BUSINESS_INITIATION = "BUSINESS_INITIATION"
    DELIVERY_WEBHOOK = "DELIVERY_WEBHOOK"
    PHONE_TARGET = "PHONE_TARGET"
    CHAT_ID_TARGET = "CHAT_ID_TARGET"


class ProviderOutcome(str, Enum):
    NOT_SENT = "NOT_SENT"
    SENT_OBSERVED = "SENT_OBSERVED"
    UNCERTAIN = "UNCERTAIN"
    DELIVERED = "DELIVERED"
    UNSUPPORTED = "UNSUPPORTED"
    FAILED = "FAILED"


class UnsupportedFeatureError(RuntimeError):
    """Raised when a provider is asked to perform an unsupported capability."""

    def __init__(self, provider_id: str, capability: str, message: str = ""):
        self.provider_id = provider_id
        self.capability = capability
        super().__init__(message or f"Provider '{provider_id}' does not support '{capability}'.")


@dataclass
class ValidationResult:
    valid: bool
    reason: str = ""
    code: str = "OK"
    details: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ProviderResult:
    outcome: ProviderOutcome
    provider_id: str
    message_id: Optional[str] = None
    error: Optional[str] = None
    error_code: Optional[str] = None
    retry_after: Optional[float] = None
    raw: Dict[str, Any] = field(default_factory=dict)


class MessagingProvider(ABC):
    """Typed provider abstraction for WhatsApp Web, Telegram Bot, and WhatsApp Cloud API."""

    @property
    @abstractmethod
    def provider_id(self) -> str:
        pass

    @abstractmethod
    def get_capabilities(self) -> Set[ProviderCapability]:
        pass

    def supports(self, cap: ProviderCapability) -> bool:
        return cap in self.get_capabilities()

    @abstractmethod
    def validate_recipient(self, contact: Dict[str, Any]) -> ValidationResult:
        pass

    @abstractmethod
    def validate_recipe(self, recipe_rules: List[Dict[str, Any]]) -> ValidationResult:
        pass

    def prepare(self, **kwargs) -> ValidationResult:
        return ValidationResult(valid=True)

    @abstractmethod
    def send_component(self, contact: Dict[str, Any], component: Dict[str, Any], **kwargs) -> ProviderResult:
        pass

    def send_group(self, contact: Dict[str, Any], components: List[Dict[str, Any]], **kwargs) -> ProviderResult:
        if not self.supports(ProviderCapability.MEDIA_GROUP):
            return ProviderResult(
                outcome=ProviderOutcome.UNSUPPORTED,
                provider_id=self.provider_id,
                error=f"Provider '{self.provider_id}' does not support MEDIA_GROUP.",
                error_code="UNSUPPORTED_CAPABILITY",
            )
        return ProviderResult(
            outcome=ProviderOutcome.UNSUPPORTED,
            provider_id=self.provider_id,
            error="send_group not implemented.",
            error_code="NOT_IMPLEMENTED",
        )

    def reconcile(self, attempt_record: Dict[str, Any]) -> ProviderResult:
        return ProviderResult(
            outcome=ProviderOutcome.UNCERTAIN,
            provider_id=self.provider_id,
            error="Reconciliation requires manual verification.",
        )

    def normalize_error(self, exc: Exception) -> Dict[str, Any]:
        return {
            "provider_id": self.provider_id,
            "error_type": type(exc).__name__,
            "message": str(exc),
        }
