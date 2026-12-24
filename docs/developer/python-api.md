[Home](../README.md) · [Install](../getting-started/installation.md) · [TUI](../user-guide/tui.md) · [CLI](../user-guide/cli.md) · [Config](../user-guide/configuration.md) · [FAQ](../user-guide/faq.md) · [Developers](architecture.md)

# Python API

*Embed OpenAudio in your own code.*

[Docs](../README.md) › Developer › **Python API**

---

OpenAudio supports Python 3.10 and newer. From a checkout, sync the project environment with uv:

```bash
uv sync
```

Run Python code in that environment with `uv run python your_script.py`.

## Stable API surface (`openaudio.api`)

New integrations should import from `openaudio.api`. It gathers the supported
building blocks and keeps the UI stack out of the import path:

- **Models and rules:** `TrackMetadata`, `PlaylistInfo`, `DownloadOptions`,
  `DownloadProgress`, `TrackStatus`, `Candidate`, `is_missing_album`,
  `normalize_release_year`.
- **Errors:** `OpenAudioError`, `InputError`, `ConfigurationError`,
  `ProviderError`, `NetworkError`, `MatchError`, `DownloadError`,
  `PlaybackError`, `LibraryError`, `OperationCancelled`.
- **Providers:** `CatalogProvider`, `AudioSource`, `RequestContext`,
  `ProviderRegistry`, `default_registry`.
- **Application primitives:** `CancellationToken`, `Event`, `JobEvent`,
  `JobState`, `TERMINAL_JOB_STATES`, `TrackProgress`, `Job`, `JobQueue`.
- **Infrastructure:** `HttpClient`, `HttpClientConfig`, cookie helpers,
  `MemoryCache`, `DiskCache`, `TieredCache`, and cache key helpers.

```python
import asyncio

from openaudio.api import JobQueue, RequestContext, TrackMetadata

async def main():
    async with JobQueue(max_concurrency=2) as queue:
        job = queue.submit(lambda: 42, name="answer")
        print(await job)

asyncio.run(main())
```

`HttpClient` is an async `httpx` wrapper with connection pooling, timeouts,
per-host concurrency limits, cookies, and retries with jitter for idempotent
requests. Request methods return an `httpx.Response`; convenience methods such
as `get_json` raise on HTTP errors.

```python
from openaudio.api import HttpClient

async def fetch():
    async with HttpClient(timeout=10.0, max_retries=2) as client:
        return await client.get_json("https://example.com/api")
```

`CatalogProvider` and `AudioSource` are runtime-checkable protocols for catalog
and audio-source adapters; register instances explicitly in a `ProviderRegistry`
and pass a `RequestContext` to provider calls. `CancellationToken` and
`JobQueue` provide cooperative cancellation, pause/resume, bounded concurrency,
retries, and typed `JobEvent` updates for new application-layer code.

The legacy `openaudio.core.*` modules remain available and import without
deprecation warnings throughout the 1.1.x line. The older package-root helpers
and pipeline described below are kept for compatibility; new code should prefer
`openaudio.api`.

## Package-level functions

The package root re-exports its public functions and lists them in `openaudio.__all__`.

```python
from openaudio import (
    __version__,
    get_download_options,
    sanitize_filename,
)

print(__version__)
options = get_download_options({"output_dir": "~/Music"})
filename = sanitize_filename("Artist / Track")
```

The exports are grouped by purpose:

- **Application and CLI:** `main`, `parse_args`, `normalize_quality`, `execute_download`, `run_diagnostics`, `run_interactive_tui`
- **Configuration:** `load_config`, `save_config`, `get_download_options`
- **Formatting:** `sanitize_filename`, `clean_artist_name`, `format_duration`, `format_bytes`, `pad_number`
- **Platform and environment:** `is_termux`, `get_platform_name`, `is_ffmpeg_available`, `get_ffmpeg_path`, `get_ffmpeg_install_instructions`, `get_default_music_dir`, `check_internet_connection`, `is_narrow_screen`

For example, `main()` runs the same command-line application as the `openaudio` executable. It may terminate the process with `SystemExit`, as normal command-line entry points do.

## Download pipeline

Lower-level download models and orchestration are available from their modules:

```python
from openaudio import get_download_options
from openaudio.core.pipeline import DownloadPipeline

playlist = DownloadPipeline.resolve_input(
    "https://www.youtube.com/watch?v=VIDEO_ID"
)
options = get_download_options({"output_dir": "~/Music"})

for index, track in enumerate(playlist.tracks, start=1):
    DownloadPipeline.process_track(
        track,
        options,
        folder_name=playlist.title,
        total_tracks=len(playlist.tracks),
        index=index,
    )
```

`resolve_input` accepts Spotify, YouTube, SoundCloud, and Bandcamp URLs, as well as a search query. Pass `search_source="auto" | "spotify" | "ytmusic"` to choose the catalog used for typed queries; explicit URLs are never rerouted. Pass `cookie_file=...` (or set `cookie_file` in config / `--cookie-file`) to authenticate yt-dlp requests. `process_track` returns the destination `Path`, fills blank album/year/cover metadata from Spotify when enabled, skips tracks already in `archive_file`, and can report progress through its optional callback. Set `DownloadOptions.fill_missing_metadata=False` (or pass `--no-fill-metadata`) to keep the discovery source's metadata untouched. For model types such as `DownloadOptions`, `TrackMetadata`, and `PlaylistInfo`, import from `openaudio.api` (or `openaudio.domain.models`). `openaudio.core.models` remains a silent compatibility shim in 1.1.x.

Use `DownloadPipeline.search_tracks(query, search_source=..., limit=...)` when you need several catalog results instead of the single best match. It follows the same source order and returns a `PlaylistInfo` whose tracks can be downloaded individually.

`DownloadOptions.prefetch_candidates=True` resolves upcoming track candidates in the background while the current track downloads; config-backed options enable it by default. An `archive_file` ending in `.sqlite`, `.sqlite3`, or `.db` uses the opt-in SQLite archive, while `.txt` and other paths keep the legacy text format; `openaudio.download.archive.migrate_text_archive_to_sqlite()` imports an existing text archive.

Library schema v1 remains the default and opening a database never migrates it automatically. Call `MusicLibrary.migrate(dry_run=True)` to preview or `MusicLibrary.migrate(backup=True)` (or `openaudio.library.migrations.migrate_to_v2(path)`) to enable schema v2 with FTS5 search. `openaudio.config.migrate.migrate_all(dry_run=True)` reports opt-in config and platform-path migrations; legacy files stay canonical and untouched unless a migration is explicitly run.

The CLI and lower-level modules share implementation details; importing these functions does not imply a stability guarantee beyond the current package API.

---

**← Previous** [🧩 Components](components.md) &nbsp;&nbsp;·&nbsp;&nbsp; **Next →** [🚀 Bun and npm package launcher](package.md)

[🏠 Docs home](../README.md) · [OpenAudio](../../README.md) · [Report an issue](https://github.com/alphap365/openaudio/issues)
