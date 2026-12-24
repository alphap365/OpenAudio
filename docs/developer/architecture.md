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
2. **Metadata resolution** - `download/pipeline.py` routes Spotify URLs to `SpotifyExtractor`, YouTube URLs to `YouTubeExtractor`, SoundCloud and Bandcamp URLs to `ExternalSourceResolver` (`providers/sources.py`), and plain queries to the catalog selected by `search_source`. Provider adapters also expose async `resolve_url`, `search`, and `find_candidates` methods with shared cached results. The result is represented by `PlaylistInfo` and `TrackMetadata`.
3. **Metadata enrichment** — `MetadataEnricher` fills blank album, release year, cover art, artist, and duration fields from Spotify when `fill_missing_metadata` is enabled. It never overwrites metadata supplied by the source.
4. **Candidate matching** — `AudioMatcher` prefers authoritative YouTube URLs and canonical YTMusic recordings, then ranks additional YouTube candidates against the track metadata. Authoritative URLs skip discovery entirely, high-confidence catalog matches skip the yt-dlp fallback, and only low-confidence matches pay for the full fallback search.
5. **Download and output path** - `Sequencer` chooses a destination path, and `AudioDownloader` uses yt-dlp to retrieve and convert the audio with retries and fallback candidates. Optional `CandidatePrefetcher` resolves upcoming candidates while the current track downloads. Audio always comes from YouTube, even when metadata came from Spotify. An optional `archive_file` skips previously downloaded tracks; `.txt` files use the legacy text archive, while `.sqlite`, `.sqlite3`, and `.db` paths opt in to the SQLite archive. `cookie_file` is forwarded to yt-dlp when configured. Multi-track UI downloads can also write an `.m3u8` playlist in the destination folder.
6. **Streaming path** - `AudioStreamer` ranks YouTube audio candidates, resolves a playable direct URL with yt-dlp (with cached stream URLs keyed by video ID and cookie mode), and opens a `VLCStreamSession` through python-vlc. The CLI plays one track to completion; the Stream tab retains the session for pause, stop, and seek controls and drives a `PlaybackQueue` (`ui/tui/queue.py`) with previous/next, shuffle, repeat, and automatic advancement on track end. Playing from Library or Search replaces the queue with the visible list starting at the selected row, while separate queue actions append entries; failed entries are skipped where possible. When lyrics are enabled, it also retrieves synced lyrics and follows the current line in a compact preview and an expandable full sheet (clicking a sheet line seeks to its timestamp). Cover art is fetched in a worker thread and rendered through textual-image - Sixel or the terminal graphics protocol where supported, half-cell blocks otherwise - with a gradient placeholder when no cover is available.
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
  `RequestContext`, the explicit in-process `ProviderRegistry`, lazy built-in
  registration, the shared provider cache helpers, and the Spotify, YouTube,
  YouTube Music, and external-source adapters.
- `download/` contains the pipeline, prefetch, downloader, archive, lyrics,
  tagger, sequencer, and M3U modules. `archive.py` keeps the text format
  canonical and offers an opt-in SQLite store selected by file suffix.
- `library/` contains the SQLite schema, scanner, repository, and opt-in
  migration helpers. Schema v1 remains the default; explicit migration to v2
  adds FTS5 search with a substring-search fallback.
- `app/` provides cooperative cancellation (`CancellationToken`), typed events,
  and the bounded-concurrency `JobQueue` used by new application-layer code.
- `infrastructure/http.py` and `infrastructure/cache.py` provide the async
  `httpx` client and the memory/disk/tiered caches with artwork blobs. Provider
  search, detail, artwork, lyrics, and stream URL entries share the platform
  cache directory.
- `ui/tui/queue.py` provides the pure playback queue model used by the Stream tab.
- `core/config.py` loads and saves user settings and builds `DownloadOptions`.
  `config/migrate.py` also provides opt-in, backed-up platform config and
  library-location migrations with dry-run reports.
- `core/models.py`, `core/pipeline.py`, `core/library.py`, `core/spotify.py`,
  `core/sources.py`, `core/ytmusic.py`, `core/youtube.py`,
  `core/downloader.py`, `core/archive.py`, `core/m3u.py`, `core/lyrics.py`,
  `core/tagger.py`, and `core/sequencer.py` are silent compatibility shims
  aliasing the new package modules through 1.1.x.
- `core/batch.py` reads batch input files of URLs and queries.
- `core/enrichment.py` fills metadata gaps without replacing existing values.
- `core/streaming.py` resolves direct YouTube audio URLs and manages VLC playback sessions.
- `utils/formatting.py` handles filenames and display values.
- `utils/system.py` provides platform, storage, network, terminal-size, and FFmpeg helpers.

The UI consumes the same pipeline and models as the CLI; source resolution and track processing live in the `download`, `providers`, and `library` packages.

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
