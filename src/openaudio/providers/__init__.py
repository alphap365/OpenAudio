"""Provider protocols and registry for catalog and audio sources."""

from openaudio.providers.base import (
    AudioSource,
    CatalogProvider,
    RequestContext,
)
from openaudio.providers.builtin import (
    builtin_registry,
    register_builtin_providers,
)
from openaudio.providers.registry import ProviderRegistry, default_registry

__all__ = [
    "AudioSource",
    "CatalogProvider",
    "ProviderRegistry",
    "RequestContext",
    "builtin_registry",
    "default_registry",
    "register_builtin_providers",
]
