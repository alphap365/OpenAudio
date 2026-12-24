[Home](README.md) · [Install](getting-started/installation.md) · [TUI](user-guide/tui.md) · [CLI](user-guide/cli.md) · [Config](user-guide/configuration.md) · [FAQ](user-guide/faq.md) · [Developers](developer/architecture.md)

# Changelog

*What changed, release by release.*

[Docs](README.md) › Project › **Changelog**

---

All notable changes to OpenAudio are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.1.9] - 2026-12-24

### Added

- New package layout for the download, catalog, and library layers:
  `download/` owns archive, downloader, lyrics, M3U, pipeline, prefetch,
  sequencer, and tagger modules; `providers/` owns the Spotify, YouTube,
  YouTube Music, and external-source adapters plus built-in registry and cache
  helpers; `library/` owns schema, scanner, repository, and migration code.
  Existing `openaudio.core.*` modules remain importable as silent compatibility
  shims.
- Async provider methods for URL resolution, search, and audio-source lookup,
  including bounded parallel Spotify track-detail lookups and a shared tiered
  memory/disk cache for search results, track details, artwork, and lyrics.
  Stream URL lookups reuse the cache per YouTube video ID and cookie mode and
  invalidate failed entries.
- Bounded candidate prefetch while a track is downloading. Set
  `DownloadOptions.prefetch_candidates=True` to enable it; config-backed
  downloads enable it by default.
- Opt-in SQLite download archives when `archive_file` ends in `.sqlite`,
  `.sqlite3`, or `.db`, with an idempotent importer and backup helper for
  legacy text archives. Text archives remain the default.
- Opt-in library schema v2 migration with backups, transactional updates,
  rollback/restore helpers, and FTS5 search triggers. Search falls back to
  substring matching when FTS5 is unavailable, and schema v1 remains the
  default.
- Opt-in config, platform config-path, and library-database location migration
  helpers with dry-run reports and backups. Legacy JSON config, legacy library
  locations, and existing files remain canonical and untouched by default.
- Expanded Ruff lint rules, Ruff formatting check, and a blocking branch
  coverage floor in CI; strict `ty` remains report-only until 1.2.0.

### Changed

- `openaudio.core.archive`, `downloader`, `lyrics`, `m3u`, `pipeline`,
  `sequencer`, `tagger`, `sources`, `spotify`, `youtube`, `ytmusic`, and
  `library` are silent aliases to the new package implementations, preserving
  existing imports and test monkeypatch points.
- Config writes and migration copies use atomic temporary-file replacement.
- Documentation now describes the new package layout, caches, prefetch,
  SQLite archive option, and opt-in migration helpers.

## [1.1.8] - 2026-12-24

### Added

- Layered package foundations: pure `domain` models and errors, provider
  protocols (`CatalogProvider`, `AudioSource`, `RequestContext`) with an
  in-process `ProviderRegistry`, application `CancellationToken`, typed events,
  and a bounded concurrency `JobQueue` with retries and cooperative cancellation.
- `openaudio.api` documented public import surface for models, errors, provider
  protocols, application primitives, caches, and the HTTP client.
- `infrastructure.http.HttpClient` built on `httpx` with connection pooling,
  timeouts, per-host concurrency limits, cookie loading and persistence, and
  jittered retries for idempotent or explicitly opted-in requests. `httpx` is
  now a runtime dependency.
- `infrastructure.cache` with an LRU/TTL memory cache, a SQLite-backed disk
  cache, content-addressed artwork blobs, and a tiered cache with async
  single-flight loading.
- Silent `openaudio.core.models` compatibility shim re-exporting
  `openaudio.domain.models`, including `Candidate`.

### Changed

- Legacy `core.*` modules remain canonical and importable without warnings in
  1.1.x; config format, library database schema, and on-disk files are
  unchanged.

## [1.1.7] - 2026-12-24

### Added

- Lazy package-root exports and a lazy CLI entry point. `import openaudio` and
  `openaudio --version`/`--help` no longer import Textual, VLC, or Pillow,
  while existing root-level names and the `openaudio.main` wrappers keep
  their behavior.
- Configuration schema and codecs in `config/schema.py` plus atomic, backed-up
  config writes and JSON-to-TOML conversion helpers in `config/migrate.py`.
  JSON remains canonical and written by default in 1.1.x; TOML support is
  opt-in through `OPENAUDIO_CONFIG_FORMAT=toml`, a `.toml`
  `OPENAUDIO_CONFIG_FILE`, or a sibling `config.toml` when no JSON config
  exists.
- Per-setting `OPENAUDIO_*` environment overrides with precedence
  CLI flags > environment > config file > defaults, alongside
  `platformdirs`-based config, data, cache, and log directory helpers in
  `config/paths.py` (legacy config paths stay canonical in 1.1.x).
- Typed error taxonomy in `domain/errors.py`; `core.library.LibraryError`
  now participates in it while remaining catchable as before.
- Infrastructure logging (`infrastructure/logging.py`) with level resolution,
  rotating file output, secret redaction, and opt-in `OPENAUDIO_LOG_LEVEL` /
  `OPENAUDIO_LOG_FILE` configuration that leaves default CLI output unchanged.
- Phase 0 guardrails: ADRs for the layered architecture and async I/O/job queue
  (`docs/developer/adr/`), fake catalog/downloader/VLC boundary fakes in
  `tests/fakes/`, real 1.1.6 config and library fixtures in `tests/fixtures/`,
  a reproducible `scripts/benchmarks.py` baseline harness, and report-only
  formatting, expanded-lint, strict-type, and coverage CI checks plus recorded
  1.1.6 baselines in `docs/developer/baselines-1.1.6.md`.

### Changed

- `core/config.py` delegates normalization to the shared schema and keeps
  exact-dict JSON writes and the 1.1.6 backup/recovery behavior, including
  `.bak` fallback and the local fallback file when the config directory is
  unwritable.
- Configuration writes are staged to a temporary file before replacing the
  target so a failed write cannot leave a truncated config behind.
- Added `platformdirs>=4.0` as a runtime dependency and moved `tomli>=2.0`
  (Python <3.11) from the development group to runtime dependencies.
- Documented TOML opt-in, environment overrides, backups, and path variables
  in the configuration guide.

## [1.1.6] - 2026-12-23

### Added

- Stream tab playback queue with previous/next (`«`/`»` buttons and global
  `Shift+Left`/`Shift+Right` bindings), shuffle, repeat modes (`off`/`all`/
  `one`), remove, clear, and automatic advancement through local and online
  tracks. Playlist/album URLs queue all resolved tracks, failed queue entries
  are skipped, and Library/Search playback replaces the queue with the visible
  list starting at the selected row. The queue is driven by a pure
  `PlaybackQueue` model in `ui/tui/queue.py`.
- Library sub-tabs for **Songs**, **Playlists**, and **Artists**. **Liked
  Songs** is a virtual playlist backed by track favorites, custom playlists
  collapse/expand with `+`/`-` and offer play, queue, rename, delete, and
  remove-track actions, and the **Artists** view aggregates tracks and albums
  with play/queue controls.
- Queue actions for Library songs, playlists, and artists, plus a
  `Shift+Delete` shortcut to delete the selected playlist from the Playlists
  sub-tab.
- Package launcher `update` / `--update` and `uninstall` / `--uninstall`
  commands. `update` reinstalls the latest `pyopenaudio` through uv, pipx, or
  pip; `uninstall` removes it from whichever of those manages the installation.
  The launcher also accepts long-form aliases (`--setup`, `--doctor`,
  `--update`, `--uninstall`) for its subcommands, and
  `setup --install-system-deps` accepts `-y` / `--yes`.
- Bun is now the suggested package manager for the launcher
  (`bun add --global`, `bunx`); npm remains fully supported. CI runs the
  launcher tests on Node.js 18 and 24 in addition to Bun, and the release
  workflow uses `npm pack` for the npm tarball.
- Root `package.json`, `bunfig.toml`, and `bun.lock` wire `.bun/` up as a Bun
  workspace with `test:launcher:bun`, `test:launcher:node`, and `pack:launcher`
  scripts.
- Documentation restructured into `docs/getting-started/`, `docs/user-guide/`,
  and `docs/developer/`, with a slimmed root README that showcases fresh
  light/dark themed screenshots, centered architecture diagrams, captioned
  screenshot cards, a full five-tab tour using real *After Hours* metadata and
  cover art, a centered hero banner, animated multi-ribbon wave dividers, and
  local dark/light platform badges for the **Available On** table. All imagery
  shares the TUI palette (see `docs/assets/PALETTE.md`) and regenerates with
  `scripts/capture_assets.py`.
- Regression coverage was split into focused core and TUI test modules and
  expanded for metadata/config coercion, download fallback and caching,
  cancellation, teardown, worker callbacks, and CLI cookie forwarding.

### Changed

- The Stream tab now shows Now Playing beside the Queue panel on wide
  terminals; narrow terminals toggle between Now Playing and the queue while
  preserving the existing compact layout.
- The launcher source moved from `npm/` to `.bun/`. `npm/package-lock.json`
  was removed; the version test now validates `.bun/package.json` and
  `bun.lock` against the Python package. `npm-publish.yml` validates against
  `.bun/package.json`.
- The PyPI publish workflow was renamed from `publish.yml` to
  `pypi-publish.yml` (workflow name: `Publish pypi`).
- The root `.gitignore` now ignores `node_modules/` instead of
  `npm/node_modules/`, and ignores `.cache` plus the local asset-capture
  script. Pytest and Ruff caches share the `.cache/` directory.
- Downloads enable concurrent fragment fetching, honor requested lossy
  bitrates, and use FLAC compression level 5 for faster encoding. YT Music
  searches are cached and reuse a shared client.
- The TUI highlights the active tab with the brand colour and renders the
  played portion of the seek bar with a sky-to-green gradient.

### Fixed

- The Python CLI now reserves the bare `setup`, `update`, `uninstall`,
  `doctor`, and `help` words instead of passing them to the search pipeline as
  song queries. Direct invocations handle `doctor` as diagnostics and `help` as
  CLI help, while `setup`, `update`, and `uninstall` print launcher guidance;
  use `--search` to download a song with one of those names.
- Documentation renamed `docs/npm.md` to `docs/developer/package.md` and now covers both
  Bun (suggested) and npm installation and development workflows. The CLI flag
  tables also document the existing `--bitrate`, `--multi`, `--simple`,
  `--tui`, and `--diagnostics` aliases.
- Boolean settings loaded from config now coerce string and `None` values
  safely, and release years reject non-ASCII digits.
- Library rescans refresh the missing state of external files; M3U labels
  strip control characters; MP4 ISRC atoms are encoded as bytes; malformed
  Spotify payloads are tolerated; metadata qualifier matching is stricter; and
  empty YouTube playlists are rejected.
- Download failures now classify candidate-fatal source errors so pointless
  retries and backoff are skipped, expand replacement fallback candidates with
  deduplication and attempt diagnostics after an authoritative source fails,
  and avoid finalizing files when cancellation arrives during download. Local
  file URIs and VLC cleanup are handled safely, and filename reservations from
  failed downloads are released for reuse.
- `--cookie-file` is forwarded into stream mode and the explicit cookie file
  is used for resolution and playback, falling back to config.
- TUI shutdown cancels active download and search work, guards worker-to-UI
  callbacks during teardown, swallows VLC close failures, closes stream
  sessions when UI dispatch is aborted, ignores stale live-search results,
  handles download cancellation cleanly, and schedules awaited lyric-widget
  cleanup.

## [1.1.5] - 2026-12-16

### Added

- `--cookie-file` / `cookie_file` support for yt-dlp: a Netscape-format
  cookies file is forwarded to YouTube metadata resolution, YT Music and yt-dlp
  search fallback, audio downloads, and streaming.
- Persistent download archive (`--archive` / `archive_file`): tracks recorded
  after a successful download are skipped on later runs regardless of filename
  or template changes, with skipped entries reported through normal progress.
- M3U8 playlist export (`--m3u` / `save_m3u`): multi-track downloads write an
  extended `.m3u8` playlist next to the audio files, also available as a
  **SAVE M3U** toggle in the Settings tab.
- Additional output filename-template variables: `{track_number_padded}`,
  `{total_tracks}`, `{disc_number}`, `{genre}`, `{isrc}`, and `{duration}`.
- pipx support for the npm launcher setup process, used after uv and before
  pip so OpenAudio can be installed across a wider range of environments.
- Local Stream playback now extracts embedded cover art from supported audio
  files and displays it with the responsive high-resolution artwork renderer.

### Changed

- The npm launcher setup now allows uv to fetch a managed Python interpreter
  instead of requiring Python to already be available on `PATH`. Explicit
  `--python` selections remain supported.
- Setup now detects outdated or broken existing OpenAudio installations and
  reinstalls them automatically; `--force` continues to reinstall regardless
  of the detected version.
- Library playlist controls are now collapsed behind **PLAYLISTS** until
  requested, keeping the track list clear while preserving create/add actions.
  Empty libraries and searches without matches also show distinct guidance.
- Active multi-track downloads now prioritize the progress monitor, keep
  pause/cancel controls visible, and summarize completed, active, and queued
  tracks without repeating the same counts.

### Fixed

- Cover art, lyrics, and local-file metadata resolution: embedded
  tags are now read correctly for every format (mutagen's EasyID3 is not a
  `dict`, which silently dropped album/genre/year/ISRC/track number).
  Local files resolve lyrics from sidecar `.lrc`/embedded USLT/SYLT tags
  first, then via the hidden ISRC recording identifier (MusicBrainz →
  canonical title/artist/duration → LRCLIB), with a title/artist/duration
  MusicBrainz search fallback. Cover art falls through embedded →
  sidecar → cover URL → Cover Art Archive (via ISRC/MusicBrainz) instead
  of giving up on the first failure. The tagger now writes ISRC
  (TSRC/vorbis `isrc`/MP4 custom atom) so downloaded files keep their
  hidden recording identity, and local playback opens files via a proper
  `file://` URI.
- uv tool installation now retries once after removing a broken partial
  install, and setup falls back to pipx or pip if uv cannot complete the
  installation.
- Console-script installations are now checked with `--version`, preventing
  broken or stale launcher targets from being reported as usable.

## [1.1.4] - 2026-12-12

### Added

- Centered album artwork in the Stream tab: the cover is fetched in a worker
  thread and rendered at full resolution via `textual-image` (Sixel or
  Kitty/iTerm graphics protocols where the terminal supports them, half-cell
  fallback otherwise), with a gradient placeholder while loading or when no
  cover is available. Title, artist, and album/year/source metadata now show
  as a stacked header under the artwork.
- Clicking a line in the expanded synced-lyrics sheet now seeks playback to
  that line's timestamp.
- An About section at the bottom of the Settings tab showing the version and
  the `© 2026 OpenAudio · MIT License` line, with GitHub, Report Issue, and
  Releases buttons that open in the browser.

### Changed

- Split the monolithic `ui/tui.py` module into a `ui/tui/` package
  (`app`, `download`, `search`, `stream`, `settings`, `widgets`, `styles`,
  `artwork`). Public names previously imported from `openaudio.ui.tui` are
  re-exported by the package for compatibility.

## [1.1.3] - 2026-12-12

### Added

- An npm launcher, `@alphap365/openaudio`, with `openaudio setup` and
  `openaudio doctor` commands. Setup verifies Python 3.10+, installs
  `pyopenaudio` with `uv tool install` (pip fallback), and reports missing
  FFmpeg/VLC with platform-specific instructions. The launcher then finds the
  app through an activated environment, `uv tool`/pipx and pip user script
  directories, or `OPEN_AUDIO_PYTHON`, and refuses to invoke its own npm shim.
- A `python -m openaudio` entry point alongside the `openaudio` console script.
- An npm publishing workflow using OIDC trusted publishing and npm provenance,
  with tag/version validation across `pyproject.toml`, `__init__.py`, and
  `npm/package.json`, plus automatic `latest`/`next` dist-tags.
- Synced lyrics in the Stream tab when lyrics are enabled: a three-line
  previous/current/next preview under the timeline and an expandable full lyric
  sheet that highlights and follows the current line. Plain but unsynchronized
  lyrics show a notice instead of an empty sheet.
- A **ROMANIZE** setting in **Settings → OPTIONS** that transliterates non-Latin
  lyrics into readable Latin letters, so songs such as "Ashke" stay legible in
  terminals without the matching fonts. It covers the scripts behind the most
  streamed music — Gurmukhi, Devanagari, Arabic/Persian/Urdu, Hebrew, Cyrillic,
  Greek, Korean, Japanese, Chinese, Thai, Tamil, Bengali, Telugu, Kannada,
  Malayalam, Gujarati, Sinhala, and more — while Latin text passes through
  unchanged. It is on by default and saves with the rest of the settings.
  Hand-written converters give cleaner Punjabi, Hindi, Korean, Arabic, and
  Hebrew output; `anyascii` fills in the long tail of scripts.

### Fixed

- The Stream tab keeps its bordered card intact on short terminals: the card now
  scrolls its own content instead of letting the pane cut the frame open when
  lyrics are shown or expanded. The expanded sheet is anchored to the
  "HIDE FULL LYRICS" toggle so long lyrics remain usable.
- Lyrics lookup now falls back to the lrclib search endpoint when the exact
  match endpoint rejects a track because of artist, album, or duration spelling
  differences. Results are scored by title/artist similarity and duration, and
  YouTube-style video titles are cleaned before searching.
- Stream and download resolution no longer crashes with yt-dlp's
  `new_player_ytcfg` error. The `web` client is no longer requested first, and
  `visionos`/`android_vr` clients are used as fallbacks for newer uploads where
  the older Android/web clients return no audio formats.

## [1.1.2] - 2026-12-07

### Added

- Single-track streaming from a search query or track URL with `--stream`, using
  yt-dlp to resolve audio and python-vlc/LibVLC for playback.
- A Stream tab in the full-screen TUI with play, pause, stop, elapsed-time
  progress, and seeking by clicking the timeline or using the left/right arrow
  keys.
- A Stream action for the selected live-search result, so a track can be played
  without entering its title or URL again.
- Cross-platform system dependency resolution in the setup scripts and a
  package-specific dependency guide for Windows, Linux, macOS, and
  Android/Termux.
- A collapsible screenshot gallery showing the Download, Search & Discover,
  Stream, and Settings tabs.

### Changed

- The full-screen TUI now has four tabs; numeric shortcuts are Download (`1`),
  Search & Discover (`2`), Stream (`3`), and Settings (`4`).
- `--interactive` forces the full-screen TUI even on Termux or narrow
  terminals; the compact mobile menu remains the automatic choice otherwise.
- The mobile menu no longer launches a download when Enter is pressed at the
  main prompt, exits cleanly on Ctrl+C at the main menu, and presents its
  current settings in a more readable layout.
- Search-result actions are centered below the results table, with compact
  buttons and a responsive table height.
- Setup scripts resolve required FFmpeg and platform-specific native
  dependencies before syncing the Python environment. VLC/LibVLC remains an
  optional system installation for streaming.

### Fixed

- yt-dlp stream extraction retries configured player-client profiles when a
  YouTube response reports that the requested format is unavailable.
- Windows LibVLC discovery now checks common VLC install locations and sets up
  the DLL/plugin paths before importing python-vlc.

## [1.1.1] - 2026-12-02

### Added

- Interactive filename-conflict choices: skip, create a numbered duplicate, or
  replace an existing file when overwrite is enabled. Concurrent downloads
  coordinate destination reservations to avoid writing to the same filename.
- Reusable TUI modal dialogs with configurable actions and support for
  presenting dialogs from background workers.

### Changed

- Default download filenames now use the clean track title only, without an
  artist or leading track number. Existing configurations using the previous
  built-in template migrate to the title-only default; custom templates remain
  unchanged.

### Fixed

- Audio metadata tagging and tag cleanup now handle MP3, FLAC, WAV, Opus, Ogg
  Vorbis, M4A, and AAC files using format-appropriate metadata.
- TUI search-table columns no longer overflow narrow terminals, tab buttons
  retain consistent height and spacing, and the status prefix appears only in
  the dynamic activity indicator.

## [1.1.0] - 2026-12-02

### Added

- **Search & Discovery setting** with `Auto`, `Spotify`, and `YTMusic` modes.
  `Auto` tries YTMusic, then Spotify, then yt-dlp; explicit modes only fall back
  to yt-dlp. Pasted links always keep their own service.
- **Metadata enrichment** that fills blank album, release year, cover art,
  artists, duration, and ISRC from Spotify without overwriting existing values.
  It can be disabled in Settings or with `--no-fill-metadata`.
- **Live search improvements**: a `SOURCE` column, catalog-aware results, and
  direct downloads of selected search rows.
- `--search-source` CLI flag and `search_source` / `fill_missing_metadata`
  configuration keys.
- Credential-free Spotify search and full-track lookups through `spotipyfree`,
  with a shared, thread-safe, throttled client and bounded caches.
- YTMusic resolver and matcher integration for canonical recording discovery,
  including thumbnails and duration fallbacks.
- **Live TUI activity indicators** with an animated spinner, current status,
  percentage, speed, ETA, batch counters, and a live-search status line. The
  completion line now keeps an explicit `DONE` status alongside the saved path.
- **Roomier TUI layout** with wider buttons, larger gaps between controls, and
  clearer progress and settings spacing.

### Changed

- Spotify extraction now uses `spotipyfree` first and the official Spotipy API
  only as an optional fallback.
- The download pipeline delegates search resolution to the selected catalog
  while keeping downloads parallel and keeping YouTube as the audio source.
- Single tracks chosen from a multi-result search are tagged as `1/1` rather
  than with results-list position tags such as `3/10`.
- **Downloads are much faster.** Tracks with an authoritative YouTube or
  YTMusic URL now skip catalog matching entirely, high-confidence catalog
  matches skip the yt-dlp fallback, fallback queries are deduplicated and
  limited to three results, and low-confidence matches still retain the full
  fallback path.
- Lyrics lookups now run in parallel with the audio download instead of adding
  their full network latency after the file is ready.
- The fixed post-download sleep was removed; concurrency now controls normal
  request pacing, and `rate_limit_delay` is only used as retry backoff after a
  failed attempt.

### Fixed

- Spotify placeholder release dates (`0000`) no longer produce bogus years.
- Placeholder album names such as `Single`, `Unknown Album`, and `N/A` are
  treated as missing metadata.
- YTMusic view counts, durations, thumbnails, and search limits are parsed
  correctly.
- Added the `websockets` runtime dependency required by `spotipyfree` so clean
  installs no longer fail.

## [1.0.0] - 2026-11-23

### Added

- First tagged OpenAudio 1.0.0 release of the Python application, a
  cross-platform music downloader and offline player for YouTube Music and
  Spotify.
- Interactive Textual TUI with Download, Live Search, and Settings tabs.
- Download support for tracks, playlists, albums, and artist pages.
- Audio conversion and tagging through FFmpeg and Mutagen, including cover art,
  lyrics, and `.lrc` export.
- Mobile/Termux mode with compact prompts and system diagnostics.
- Packaging metadata for PyPI and automated GitHub Actions CI/release
  workflows.

### Changed

- Rebuilt the project around a clean `uv` workflow and a `src/` package layout.
- Expanded documentation for architecture, components, contributing, security,
  installation scripts, and Termux.
- Removed the legacy Android app sources and launcher assets so the Python
  application is the primary target.

### Fixed

- Resolved Ruff lint failures and renamed an ambiguous local variable.

[Unreleased]: https://github.com/alphap365/openaudio/compare/v1.1.9...HEAD
[1.1.9]: https://github.com/alphap365/openaudio/compare/v1.1.8...v1.1.9
[1.1.8]: https://github.com/alphap365/openaudio/compare/v1.1.7...v1.1.8
[1.1.7]: https://github.com/alphap365/openaudio/compare/v1.1.6...v1.1.7
[1.1.6]: https://github.com/alphap365/openaudio/compare/v1.1.5...v1.1.6
[1.1.5]: https://github.com/alphap365/openaudio/compare/v1.1.4...v1.1.5
[1.1.4]: https://github.com/alphap365/openaudio/compare/v1.1.3...v1.1.4
[1.1.3]: https://github.com/alphap365/openaudio/compare/v1.1.2...v1.1.3
[1.1.2]: https://github.com/alphap365/openaudio/compare/v1.1.1...v1.1.2
[1.1.1]: https://github.com/alphap365/openaudio/compare/v1.1.0...v1.1.1
[1.1.0]: https://github.com/alphap365/openaudio/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/alphap365/openaudio/releases/tag/v1.0.0

---

[🏠 Docs home](README.md) · [OpenAudio](../README.md) · [Report an issue](https://github.com/alphap365/openaudio/issues)
