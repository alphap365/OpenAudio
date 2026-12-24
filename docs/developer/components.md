[Home](../README.md) · [Install](../getting-started/installation.md) · [TUI](../user-guide/tui.md) · [CLI](../user-guide/cli.md) · [Config](../user-guide/configuration.md) · [FAQ](../user-guide/faq.md) · [Developers](architecture.md)

# Components

*The module map.*

[Docs](../README.md) › Developer › **Components**

---

This page maps the source package to its primary responsibilities. Paths are relative to `src/openaudio`.

<table width="100%" align="center">
<thead>
<tr>
<th align="center">Component</th>
<th align="center">Responsibility</th>
</tr>
</thead>
<tbody>
<tr>
<td align="center"><code>api.py</code></td>
<td align="center">Documented stable public import surface for models, errors, provider protocols, application primitives, caches, and HTTP client</td>
</tr>
<tr>
<td align="center"><code>main.py</code></td>
<td align="center">CLI argument parsing, quality normalization, and application-mode selection</td>
</tr>
<tr>
<td align="center"><code>core/config.py</code></td>
<td align="center">Legacy-compatible configuration persistence and creation of <code>DownloadOptions</code> (delegates schema and TOML handling)</td>
</tr>
<tr>
<td align="center"><code>domain/errors.py</code></td>
<td align="center">Typed error taxonomy shared by core, application, and UI layers</td>
</tr>
<tr>
<td align="center"><code>domain/models.py</code></td>
<td align="center">Pure track, playlist, download-option, progress, and candidate models plus album/year normalization rules</td>
</tr>
<tr>
<td align="center"><code>providers/base.py</code></td>
<td align="center"><code>CatalogProvider</code> and <code>AudioSource</code> protocols plus the per-request <code>RequestContext</code></td>
</tr>
<tr>
<td align="center"><code>providers/registry.py</code></td>
<td align="center">Explicit in-process provider registry and <code>default_registry</code></td>
</tr>
<tr>
<td align="center"><code>config/schema.py</code></td>
<td align="center">Configuration defaults, coercion, validation, environment overrides, and JSON/TOML codecs</td>
</tr>
<tr>
<td align="center"><code>config/paths.py</code></td>
<td align="center">Legacy and platform-aware config, data, cache, and log directories with environment overrides</td>
</tr>
<tr>
<td align="center"><code>config/migrate.py</code></td>
<td align="center">Atomic backed-up config writes plus opt-in JSON-to-TOML, platform config-path, and library-location migrations with dry-run reports</td>
</tr>
<tr>
<td align="center"><code>app/cancellation.py</code></td>
<td align="center">Cooperative <code>CancellationToken</code> with cancel, pause, resume, and sync/async waits</td>
</tr>
<tr>
<td align="center"><code>app/events.py</code></td>
<td align="center">Typed <code>Event</code>, <code>JobEvent</code>, <code>TrackProgress</code>, and <code>JobState</code> definitions</td>
</tr>
<tr>
<td align="center"><code>app/jobs.py</code></td>
<td align="center">Bounded-concurrency async/sync <code>JobQueue</code> with retries, cancellation, and event emission</td>
</tr>
<tr>
<td align="center"><code>infrastructure/logging.py</code></td>
<td align="center">Log level resolution, rotating file output, and secret redaction</td>
</tr>
<tr>
<td align="center"><code>infrastructure/cache.py</code></td>
<td align="center">LRU/TTL memory cache, SQLite disk cache, content-addressed artwork blobs, and async single-flight tiered cache</td>
</tr>
<tr>
<td align="center"><code>infrastructure/http.py</code></td>
<td align="center">Async <code>httpx</code> client with pooling, timeouts, per-host limits, cookie handling, and jittered retries</td>
</tr>
<tr>
<td align="center"><code>core/batch.py</code></td>
<td align="center">Read batch input files of links and song queries</td>
</tr>
<tr>
<td align="center"><code>core/models.py</code></td>
<td align="center">Silent compatibility shim re-exporting <code>domain/models.py</code></td>
</tr>
<tr>
<td align="center"><code>providers/cache.py</code></td>
<td align="center">Shared tiered provider cache helpers, cache keys, dataclass serialization, artwork cache, and async worker bridge</td>
</tr>
<tr>
<td align="center"><code>providers/builtin.py</code></td>
<td align="center">Lazy built-in catalog and audio-source registration helpers</td>
</tr>
<tr>
<td align="center"><code>providers/spotify.py</code></td>
<td align="center">Spotify URL parsing, credential-free catalog search, cached/async track and playlist metadata extraction, and bounded parallel detail lookups</td>
</tr>
<tr>
<td align="center"><code>providers/ytmusic.py</code></td>
<td align="center">YTMusic search, cached async lookup, canonical recording resolution, and song/source lookup</td>
</tr>
<tr>
<td align="center"><code>providers/youtube.py</code></td>
<td align="center">YouTube URL parsing, cached async metadata extraction, search, and candidate discovery</td>
</tr>
<tr>
<td align="center"><code>providers/sources.py</code></td>
<td align="center">SoundCloud and Bandcamp metadata resolution and candidate discovery through yt-dlp</td>
</tr>
<tr>
<td align="center"><code>download/pipeline.py</code></td>
<td align="center">Resolve inputs, dispatch catalog searches, enrich metadata, and process tracks end to end with optional candidate prefetch</td>
</tr>
<tr>
<td align="center"><code>download/prefetch.py</code></td>
<td align="center">Bounded queue/worker prefetching of upcoming audio candidate URLs with cancellation and pause support</td>
</tr>
<tr>
<td align="center"><code>download/downloader.py</code></td>
<td align="center">Download and convert audio with yt-dlp, including retries and fallback candidates</td>
</tr>
<tr>
<td align="center"><code>download/archive.py</code></td>
<td align="center">Canonical text download archive plus opt-in SQLite archive and legacy import/backup helper</td>
</tr>
<tr>
<td align="center"><code>download/m3u.py</code></td>
<td align="center">Write extended <code>.m3u8</code> playlists for multi-track downloads</td>
</tr>
<tr>
<td align="center"><code>download/lyrics.py</code></td>
<td align="center">Fetch cached lyrics and write synced <code>.lrc</code> files</td>
</tr>
<tr>
<td align="center"><code>download/tagger.py</code></td>
<td align="center">Write audio metadata, artwork, and lyrics for supported formats</td>
</tr>
<tr>
<td align="center"><code>download/sequencer.py</code></td>
<td align="center">Build output folders and filenames from naming templates</td>
</tr>
<tr>
<td align="center"><code>library/schema.py</code>, <code>scanner.py</code></td>
<td align="center">Library schema v1/v2 DDL, FTS5 helpers, scan metadata extraction, and incremental file signatures</td>
</tr>
<tr>
<td align="center"><code>library/repository.py</code></td>
<td align="center">SQLite library indexing, favorites, playlists, artist aggregations, FTS5-aware search, and metadata repair</td>
</tr>
<tr>
<td align="center"><code>library/migrations.py</code></td>
<td align="center">Opt-in backed-up transactional v1-to-v2 migration with dry-run, restore, and rollback helpers</td>
</tr>
<tr>
<td align="center"><code>core/matcher.py</code></td>
<td align="center">Find and rank YouTube audio candidates, preferring canonical YTMusic results</td>
</tr>
<tr>
<td align="center"><code>core/enrichment.py</code></td>
<td align="center">Fill missing album, year, cover, artist, and duration metadata from Spotify without overwriting values</td>
</tr>
<tr>
<td align="center"><code>core/ytdlp_utils.py</code></td>
<td align="center">Shared yt-dlp option helpers such as cookie-file handling</td>
</tr>
<tr>
<td align="center"><code>core/streaming.py</code></td>
<td align="center">Resolve cached playable audio URLs and manage python-vlc/LibVLC playback sessions</td>
</tr>
<tr>
<td align="center"><code>core/romanize.py</code></td>
<td align="center">Convert non-Latin lyrics to readable Latin script</td>
</tr>
<tr>
<td align="center"><code>core/archive.py</code>, <code>core/downloader.py</code>, <code>core/lyrics.py</code>, <code>core/m3u.py</code>, <code>core/pipeline.py</code>, <code>core/sequencer.py</code>, <code>core/tagger.py</code></td>
<td align="center">Silent 1.x compatibility shims aliasing the corresponding <code>download/</code> modules</td>
</tr>
<tr>
<td align="center"><code>core/library.py</code></td>
<td align="center">Silent 1.x compatibility shim aliasing <code>library/repository.py</code></td>
</tr>
<tr>
<td align="center"><code>core/sources.py</code>, <code>core/spotify.py</code>, <code>core/youtube.py</code>, <code>core/ytmusic.py</code></td>
<td align="center">Silent 1.x compatibility shims aliasing the corresponding <code>providers/</code> modules</td>
</tr>
<tr>
<td align="center"><code>ui/cli.py</code></td>
<td align="center">Terminal diagnostics, download orchestration, and single-track CLI streaming</td>
</tr>
<tr>
<td align="center"><code>ui/mobile.py</code></td>
<td align="center">Compact prompt-based interface for narrow terminals and Termux</td>
</tr>
<tr>
<td align="center"><code>ui/progress.py</code></td>
<td align="center">Shared download status and progress presentation</td>
</tr>
<tr>
<td align="center"><code>ui/tui/</code></td>
<td align="center">Full-screen Textual application package: <code>app.py</code> shell and tab dispatch, one mixin module per tab (<code>download.py</code>, <code>search.py</code>, <code>stream.py</code>, <code>library.py</code>, <code>settings.py</code>), plus <code>queue.py</code> (the pure playback queue model) and shared <code>widgets.py</code>, <code>styles.py</code>, and <code>artwork.py</code> (cover fetching/decoding; rendered via textual-image)</td>
</tr>
<tr>
<td align="center"><code>utils/formatting.py</code></td>
<td align="center">Filename sanitization and display formatting</td>
</tr>
<tr>
<td align="center"><code>utils/system.py</code></td>
<td align="center">Platform detection, FFmpeg checks, network checks, and default music-directory selection</td>
</tr>
</tbody>
</table>

## Main data objects

- `PlaylistInfo` groups the source metadata and tracks for a single input.
- `TrackMetadata` carries identifying information used for matching, download, and tagging.
- `DownloadOptions` contains output format, quality, folder, lyrics, metadata-fill, concurrency, archive, M3U export, and yt-dlp cookie settings.
- `DownloadProgress` reports a track's current status and output path to the UI.

The package-root functions are listed in the [Python API guide](python-api.md).

---

**← Previous** [🏗️ Architecture](architecture.md) &nbsp;&nbsp;·&nbsp;&nbsp; **Next →** [🐍 Python API](python-api.md)

[🏠 Docs home](../README.md) · [OpenAudio](../../README.md) · [Report an issue](https://github.com/alphap365/openaudio/issues)
