"""Provider protocols and registry for catalog and audio sources."""

from openaudio.providers.base import (
    AudioSource,
    CatalogProvider,
    RequestContext,
)
from openaudio.providers.registry import ProviderRegistry, default_registry

__all__ = [
    "AudioSource",
    "CatalogProvider",
    "ProviderRegistry",
    "RequestContext",
    "default_registry",
]
