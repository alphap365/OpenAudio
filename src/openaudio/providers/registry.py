"""In-process registry of catalog and audio-source providers."""

from __future__ import annotations

from openaudio.providers.base import (
    AudioSource,
    CatalogProvider,
    RequestContext,
)


class ProviderRegistry:
    """Manage provider instances by name without loading plugins implicitly."""

    def __init__(self) -> None:
        self._catalogs: dict[str, CatalogProvider] = {}
        self._audio_sources: dict[str, AudioSource] = {}

    @staticmethod
    def _name(provider: object) -> str:
        name = str(getattr(provider, "name", "") or "").strip()
        if not name:
            raise ValueError("Providers must define a non-empty name")
        return name

    def register_catalog(
        self, provider: CatalogProvider, *, replace: bool = False
    ) -> CatalogProvider:
        name = self._name(provider)
        if name in self._catalogs and not replace:
            raise ValueError(f"Catalog provider already registered: {name}")
        self._catalogs[name] = provider
        return provider

    def register_audio_source(
        self, provider: AudioSource, *, replace: bool = False
    ) -> AudioSource:
        name = self._name(provider)
        if name in self._audio_sources and not replace:
            raise ValueError(f"Audio source already registered: {name}")
        self._audio_sources[name] = provider
        return provider

    def catalog(self, name: str) -> CatalogProvider | None:
        return self._catalogs.get(name)

    def audio_source(self, name: str) -> AudioSource | None:
        return self._audio_sources.get(name)

    def catalogs(self) -> tuple[CatalogProvider, ...]:
        return tuple(self._catalogs.values())

    def audio_sources(self) -> tuple[AudioSource, ...]:
        return tuple(self._audio_sources.values())

    def catalog_for_url(self, url: str) -> CatalogProvider | None:
        for provider in self._catalogs.values():
            try:
                handles = provider.can_handle_url(url)
            except Exception:
                continue
            if handles:
                return provider
        return None

    def unregister_catalog(self, name: str) -> bool:
        return self._catalogs.pop(name, None) is not None

    def unregister_audio_source(self, name: str) -> bool:
        return self._audio_sources.pop(name, None) is not None

    def clear(self) -> None:
        self._catalogs.clear()
        self._audio_sources.clear()

    def __len__(self) -> int:
        return len(self._catalogs) + len(self._audio_sources)


default_registry = ProviderRegistry()

__all__ = [
    "AudioSource",
    "CatalogProvider",
    "ProviderRegistry",
    "RequestContext",
    "default_registry",
]
