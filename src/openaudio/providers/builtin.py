"""Lazy registration of OpenAudio's built-in provider adapters."""

from __future__ import annotations

from openaudio.providers.registry import ProviderRegistry, default_registry


def register_builtin_providers(
    registry: ProviderRegistry | None = None,
    *,
    replace: bool = False,
) -> ProviderRegistry:
    """Register the built-in catalog and audio-source adapters.

    Adapter modules are imported lazily so importing pure provider protocols
    never pulls in yt-dlp, requests, or other network stacks.
    """

    target = default_registry if registry is None else registry

    from openaudio.providers.sources import ExternalSourceProvider
    from openaudio.providers.spotify import SpotifyProvider
    from openaudio.providers.youtube import YouTubeProvider
    from openaudio.providers.ytmusic import YTMusicProvider

    # YTMusic is checked before YouTube because music.youtube.com URLs are
    # handled by both extractors; the dedicated YTMusic catalog wins.
    catalogs = (
        SpotifyProvider(),
        YTMusicProvider(),
        YouTubeProvider(),
        ExternalSourceProvider(),
    )
    audio_sources = (YouTubeProvider(), YTMusicProvider(), ExternalSourceProvider())

    for provider in catalogs:
        if replace or target.catalog(provider.name) is None:
            target.register_catalog(provider, replace=replace)
    for source in audio_sources:
        if replace or target.audio_source(source.name) is None:
            target.register_audio_source(source, replace=replace)
    return target


def builtin_registry() -> ProviderRegistry:
    """Return a fresh registry populated with built-in providers."""

    return register_builtin_providers(ProviderRegistry())


__all__ = ["builtin_registry", "register_builtin_providers"]
