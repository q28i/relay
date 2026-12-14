"""
Typed Messaging Provider Abstraction for Relay.
"""

from backend.providers.base import (
    ProviderCapability,
    ProviderOutcome,
    ProviderResult,
    ValidationResult,
    MessagingProvider,
    UnsupportedFeatureError,
)

__all__ = [
    "ProviderCapability",
    "ProviderOutcome",
    "ProviderResult",
    "ValidationResult",
    "MessagingProvider",
    "UnsupportedFeatureError",
]
