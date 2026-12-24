[Home](../README.md) · [Install](../getting-started/installation.md) · [TUI](../user-guide/tui.md) · [CLI](../user-guide/cli.md) · [Config](../user-guide/configuration.md) · [FAQ](../user-guide/faq.md) · [Developers](architecture.md)

# Architecture

*How a query becomes a tagged audio file.*

[Docs](../README.md) › Developer › **Architecture**

---

OpenAudio is a Python package under `src/openaudio`. The command-line entry point is declared in `pyproject.toml` and delegates to `openaudio:main`.

## Request flow

```mermaid
flowchart LR
    A([🔗 URL or query]) --> B[Resolve metadata]
    B --> C[Enrich]
    C --> D[Match on YouTube]
    D --> E{Mode}
    E -->|Download| F[Convert, tag, lyrics] --> G([💾 Audio file])
    E -->|Stream| H[VLC session + queue] --> I([🎧 Playback])
```

1. **Entry point and mode selection** — `main.py` parses CLI arguments and selects diagnostics, single-track streaming, the full-screen Textual interface, the compact mobile interface, a batch, a search, or a direct download.
2. **Metadata resolution** — `core/pipeline.py` routes Spotify URLs to `SpotifyExtractor`, YouTube URLs to `YouTubeExtractor`, SoundCloud and Bandcamp URLs to `ExternalSourceResolver` (`core/sources.py`), and plain queries to the catalog selected by `search_source`. The result is represented by `PlaylistInfo` and `TrackMetadata`.
3. **Metadata enrichment** — `MetadataEnricher` fills blank album, release year, cover art, artist, and duration fields from Spotify when `fill_missing_metadata` is enabled. It never overwrites metadata supplied by the source.
4. **Candidate matching** — `AudioMatcher` prefers authoritative YouTube URLs and canonical YTMusic recordings, then ranks additional YouTube candidates against the track metadata. Authoritative URLs skip discovery entirely, high-confidence catalog matches skip the yt-dlp fallback, and only low-confidence matches pay for the full fallback search.
5. **Download and output path** — `Sequencer` chooses a destination path, and `AudioDownloader` uses yt-dlp to retrieve and convert the audio with retries and fallback candidates. Audio always comes from YouTube, even when metadata came from Spotify. An optional `archive_file` skips previously downloaded tracks, and `cookie_file` is forwarded to yt-dlp when configured. Multi-track UI downloads can also write an `.m3u8` playlist in the destination folder.
6. **Streaming path** — `AudioStreamer` ranks YouTube audio candidates, resolves a playable direct URL with yt-dlp, and opens a `VLCStreamSession` through python-vlc. The CLI plays one track to completion; the Stream tab retains the session for pause, stop, and seek controls and drives a `PlaybackQueue` (`ui/tui/queue.py`) with previous/next, shuffle, repeat, and automatic advancement on track end. Playing from Library or Search replaces the queue with the visible list starting at the selected row, while separate queue actions append entries; failed entries are skipped where possible. When lyrics are enabled, it also retrieves synced lyrics and follows the current line in a compact preview and an expandable full sheet (clicking a sheet line seeks to its timestamp). Cover art is fetched in a worker thread and rendered through textual-image - Sixel or the terminal graphics protocol where supported, half-cell blocks otherwise - with a gradient placeholder when no cover is available.
7. **Lyrics and tags** — `LyricsFetcher` retrieves lyrics in parallel with the audio download and can save synced lyrics as an `.lrc` file. The same LRC parser drives the Stream tab lyric timer, and `romanize_text` converts non-Latin lyrics to readable Latin when the ROMANIZE setting is on: dedicated converters handle Gurmukhi, Devanagari, Hangul, Arabic/Persian/Urdu, and Hebrew, while `anyascii` covers Cyrillic, Greek, Thai, Chinese, Japanese kanji/kana, and the remaining Indic scripts. `AudioTagger` embeds metadata, artwork, and available lyrics in the output.
8. **Progress and presentation** — `DownloadProgress` events are passed to the CLI, mobile, or Textual UI through callbacks. Live-search results can also be sent directly to the Stream tab.

## Catalog selection

Plain-text searches use the `search_source` setting:

- `auto` tries YTMusic, then Spotify, then yt-dlp.
- `spotify` tries Spotify, then yt-dlp.
- `ytmusic` tries YTMusic, then yt-dlp.

Explicit Spotify and YouTube URLs are never rerouted. `DownloadPipeline.search_tracks` uses the same selection logic for the live-search table, while `DownloadPipeline.resolve_input` returns the best single match for a query.

## Supporting services

- `openaudio.api` is the documented public import surface for models, error
  taxonomy, provider protocols, application primitives, caches, and HTTP client.
- `domain/models.py` holds the track, playlist, download-option, progress, and
  candidate models; `domain/errors.py` holds the typed error taxonomy.
- `providers/` defines the `CatalogProvider` and `AudioSource` protocols,
  `RequestContext`, and an explicit in-process `ProviderRegistry`.
- `app/` provides cooperative cancellation (`CancellationToken`), typed events,
  and the bounded-concurrency `JobQueue` used by new application-layer code.
- `infrastructure/http.py` and `infrastructure/cache.py` provide the async
  `httpx` client and the memory/disk/tiered caches with artwork blobs.
- `ui/tui/queue.py` provides the pure playback queue model used by the Stream tab.
- `core/library.py` stores the SQLite library, favorites, playlists (including the virtual Liked Songs view), and artist aggregations.
- `core/config.py` loads and saves user settings and builds `DownloadOptions`.
- `core/models.py` is a silent compatibility shim re-exporting `domain/models.py`; the remaining `core/*` modules stay canonical through 1.1.x.
- `core/spotify.py` provides the shared, thread-safe, throttled Spotify catalog used by search and enrichment.
- `core/sources.py` resolves SoundCloud and Bandcamp metadata for direct links.
- `core/batch.py` reads batch input files of URLs and queries.
- `core/ytmusic.py` provides YTMusic search and canonical recording/source lookup.
- `core/enrichment.py` fills metadata gaps without replacing existing values.
- `core/streaming.py` resolves direct YouTube audio URLs and manages VLC playback sessions.
- `utils/formatting.py` handles filenames and display values.
- `utils/system.py` provides platform, storage, network, terminal-size, and FFmpeg helpers.

The UI consumes the same pipeline and models as the CLI; source resolution and track processing remain in the core modules.

## Packaging and launchers

The Python CLI is exposed as the `openaudio` console script declared in
`pyproject.toml`, and as `python -m openaudio` through
`src/openaudio/__main__.py`. The Bun/npm package in `.bun/` is a launcher, not a
second implementation: it resolves an installed Python app, can install it with
`openaudio setup`, and forwards arguments to `python -m openaudio` or the
console script. The
[package launcher guide](package.md) documents resolution order and publishing.

---

**← Previous** [💬 Frequently asked questions](../user-guide/faq.md) &nbsp;&nbsp;·&nbsp;&nbsp; **Next →** [🧩 Components](components.md)

[🏠 Docs home](../README.md) · [OpenAudio](../../README.md) · [Report an issue](https://github.com/alphap365/openaudio/issues)
