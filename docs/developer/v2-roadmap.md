[Home](../README.md) · [Install](../getting-started/installation.md) · [TUI](../user-guide/tui.md) · [CLI](../user-guide/cli.md) · [Config](../user-guide/configuration.md) · [FAQ](../user-guide/faq.md) · [Developers](architecture.md)

# Version 2 roadmap

*Structural, faster, modern, advanced.*

[Docs](../README.md) › Developer › **Version 2 roadmap**

---

This document is the working plan for the next generation of OpenAudio. It is
written against the `1.1.6` codebase and is intentionally concrete: every
workstream references the modules that exist today and defines an exit criterion
so the work can be tracked without ambiguity.

The plan is **executed incrementally from `1.1.7` onward**, not held back for a
separate major release. The release train is
**`1.1.7` → `1.1.8` → `1.1.9` → `1.2.0` → `2.0.0`** (with `1.2.x` maintenance
patches after the final 1.x feature release):

| Release | Role |
| --- | --- |
| **1.1.7** | First execution release, additive. Phase 0 guardrails plus the first half of Phase 1: benchmarks/ADRs/test harness, report-only modern checks, lazy imports, config schema with TOML opt-in, error taxonomy, logging. |
| **1.1.8** | Additive patch, second half of Phase 1: new package skeleton (`domain`, `config`, `infrastructure`, `providers/base`, `app`), provider protocols, `httpx` client + cache, cancellation token/JobQueue primitives, `openaudio.api`, `core.*` shims, legacy reads intact. |
| **1.1.9** | Additive patch, Phase 2: core extraction into the new layout, async network + bounded parallel resolution, disk/artwork/stream caches, candidate prefetch, library repository + WAL/FTS5/incremental scan; migration code ships opt-in with backups; speed targets met. |
| **1.2.0** | Final feature release of the 1.x series (expected). Phases 3–4: app service + typed events, TUI controllers/screens, CLI subcommands + `--json`, dependency consolidation, advanced Must-haves; config/DB/path migrations become canonical (backed up); shims warn. |
| **2.0.0** | Breaking cutover. Phase 5 removes deprecated shims, sets Python ≥3.11, flips the extras layout and TOML-only/platform paths, finalizes the plugin API, and ships deferred Should-haves. |

> **Status:** `1.1.9` is implemented on `main` (Phase 2 core extraction,
> speed, and library foundations complete). The next release is `1.2.0`
> (final 1.x feature release). Work lands on `main` in short-lived branches; see
> [Release and branching strategy](#release-and-branching-strategy).

## Contents

- [Where 1.1.6 stands](#where-116-stands)
- [Goals and non-goals](#goals-and-non-goals)
- [Target architecture](#target-architecture)
- [Workstream A — structural](#workstream-a--structural)
- [Workstream B — speed](#workstream-b--speed)
- [Workstream C — modern](#workstream-c--modern)
- [Workstream D — advanced](#workstream-d--advanced)
- [Compatibility and migration](#compatibility-and-migration)
- [Delivery plan](#delivery-plan)
- [Quality gates and metrics](#quality-gates-and-metrics)
- [Release and branching strategy](#release-and-branching-strategy)
- [Risks and mitigations](#risks-and-mitigations)
- [Decisions needed before Phase 1](#decisions-needed-before-phase-1)

## Where 1.1.6 stands

Measured from the repository at `1.1.6`:

| Area | Current state |
| --- | --- |
| Size | 39 Python files under `src/openaudio` (~12k LOC), 37 test files (~6.8k LOC) |
| Python | `requires-python = ">=3.10"`, CI matrix 3.10–3.14 |
| Dependencies | 14 runtime dependencies, including two Spotify stacks (`spotipy` + `spotipyfree`), `requests`, Textual/Pillow/`textual-image`, `python-vlc` |
| Entry points | `main.py` is a single argparse module doing parsing **and** mode selection for CLI, mobile, Textual, stream, and batch |
| UI | `ui/tui` is a full-screen app built from large mixins: `app.py` (~1k lines), `stream.py` (~940), `library.py` (~770), `download.py` (~480), plus a 1k-line stylesheet |
| Core | `core/` is a flat package: pipeline, downloader, tagger, lyrics, archive, m3u, sequencer, library, streaming, 5 catalog/source modules |
| Catalog stack | `spotify.py` alone is ~1k lines with embed scraping, oEmbed, SpotipyFree, and optional Spotipy API paths; `ytmusic.py` and `youtube.py` follow their own conventions |
| Config | JSON at `$XDG_CONFIG_HOME/openaudio/config.json` (or `~/.config/...`) on every OS; ad-hoc coercion helpers in `config.py` |
| Storage | SQLite library written directly inside `core/library.py`; download archive is a text file; search cache is an in-process `OrderedDict` |
| Concurrency | `threading` + `ThreadPoolExecutor` in the CLI, Textual workers in the TUI; yt-dlp calls are blocking; 1–5 concurrent downloads |
| Typing | `ty` runs with `import-not-found` ignored; 14/39 modules use `from __future__ import annotations`; legacy `List`/`Optional`/`Tuple` typing |
| Lint/format | Ruff selects only `E4`, `E7`, `E9`, `F`; no formatter gate, no coverage threshold, no benchmarks |
| Packaging | `setuptools` backend; Bun/npm launcher in `.bun/`; version synchronized across 6 files by `bump.py` |
| Import weight | `openaudio/__init__.py` eagerly imports `main`, `ui.cli`, `ui.tui` (Textual, Pillow, `textual-image`), so even `--help`/`--version` pays UI import cost |
| Baseline test run | 307 tests pass locally (`pytest`, ~107 s) |

The code is healthy and well tested, but it has reached the point where the flat
layout, synchronous I/O model, duplicated provider logic, and oversized UI
mixins are the main drag on new features and on performance.

## Goals and non-goals

### Goals

1. **Structural** — split the monolith into explicit layers (domain, providers,
   download, library, playback, application services, adapters/UI) with a stable,
   documented API and compatibility shims for 1.x imports.
2. **Fast** — cut startup latency, remove UI-thread blocking, cache network work
   on disk, parallelize metadata resolution, and make library scans incremental;
   prove each claim with benchmarks committed to the repository.
3. **Modern** — Python 3.11+ baseline, TOML config with validated schema,
   platform-native directories, async-capable HTTP layer, current Textual APIs,
   strict lint/format/type gates, cross-platform CI, modern packaging and release
   supply chain.
4. **Advanced** — a real provider plugin protocol, a persistent job queue,
   playlist sync, loudness normalization, desktop media integration, smart
   playlists/search, and optional acoustic fingerprint verification.
5. **Compatible where it matters** — no silent data loss for config or library;
   existing commands and flags keep working (with deprecation warnings where
   renamed); rollback path to 1.x stays documented and tested.

### Non-goals for this plan

- Video downloading, DRM bypass, or anything changing the legal posture of the
  project.
- A web or mobile-native client. The TUI, mobile prompt UI, and CLI remain the
  interfaces.
- Telemetry or accounts. Diagnostics stay local and opt-in to export.
- Rewriting FFmpeg/tagging from scratch. `mutagen` and `ffmpeg` stay the engines;
  we only make them faster to invoke and easier to test behind interfaces.

## Target architecture

```mermaid
flowchart TB
    subgraph UI["Adapters (presentation)"]
        CLI["cli/ · subcommands · --json · Rich"]
        TUI["ui/tui · screens · controllers · widgets"]
        MOB["ui/mobile"]
    end

    APP["app/ — application services, typed events, jobs, cancellation"]

    subgraph DOM["Domain (pure, typed, no I/O)"]
        MOD["domain/models · errors · matching · naming"]
        CFG["config/schema · migration"]
    end

    subgraph SVC["Services"]
        PROV["providers/ — registry + Spotify/YTMusic/YouTube/External"]
        DL["download/ — pipeline · downloader · tagger · lyrics · sequencer"]
        LIB["library/ — repository · migrations · scanner · FTS"]
        PLAY["playback/ — engine · queue · vlc backend"]
        INFRA["infrastructure/ — httpx client · cache · paths · logging"]
    end

    CLI --> APP
    TUI --> APP
    MOB --> APP
    APP --> DOM
    APP --> PROV
    APP --> DL
    APP --> LIB
    APP --> PLAY
    PROV --> INFRA
    DL --> INFRA
    LIB --> INFRA
    PLAY --> INFRA
```

### Target package layout

```text
src/openaudio/
  __init__.py            # thin; lazy public re-exports only (no UI imports)
  __main__.py
  api.py                 # documented, stable import surface (types + service)
  cli/                   # argument parsing, subcommands, JSON/quiet output
  app/                   # AudioAppService facade, events, JobQueue, cancellation
  domain/                # models, errors, matching, naming (pure logic)
  config/                # schema, paths, TOML loader, v1 migration
  providers/             # provider protocol + registry + adapters per source
  download/              # pipeline, downloader, tagger, lyrics, sequencer, archive, m3u
  library/               # SQLite repository, schema migrations, scanner, playlists, FTS5
  playback/              # VLC backend behind PlaybackEngine protocol, queue, lyrics timeline
  infrastructure/        # http client, cache, logging, atomic writes, platform paths
  ui/
    cli/                 # Rich progress, mobile prompt UI
    tui/                 # app shell, screens/, controllers/, widgets/, styles/
  utils/
  core/                  # 1.x compatibility shims (re-export + DeprecationWarning)
```

Purity rule: `domain/`, `config/schema.py`, and the pure parts of `download/`
(naming, matching) and `library/` (repository interface) must not import
Textual, Rich, VLC, yt-dlp, or `requests`/`httpx` at module scope. This is
enforced with an import-linter style test so the architecture does not rot.

## Workstream A — structural

### A1. Layered package split and public API

- Move pure models and validation out of `core/models.py` into `domain/`
  (frozen or slotted dataclasses; `DownloadOptions` splits into `Settings` +
  `DownloadRequest`).
- Split `core/pipeline.py` into:
  - input resolution (URL detection → provider dispatch),
  - catalog search,
  - track processing (enrich → match → download → lyrics → tag → archive).
- Introduce `providers/base.py` with two protocols:

  ```python
  class CatalogProvider(Protocol):
      name: str
      def can_handle_url(self, url: str) -> bool: ...
      async def resolve_url(self, url: str, ctx: RequestContext) -> PlaylistInfo: ...
      async def search(self, query: str, limit: int, ctx: RequestContext) -> PlaylistInfo: ...

  class AudioSource(Protocol):
      name: str
      async def find_candidates(self, track: TrackMetadata, ctx: RequestContext) -> list[Candidate]: ...
  ```

- Register providers in a registry (built-ins registered in code; third-party
  entry points under the `openaudio.providers` group, loaded only on explicit
  opt-in in 1.2.0 until the plugin API is finalized in 2.0.0).
- Keep `openaudio.core.*` modules as thin re-export shims through 1.x (silent
  in 1.1.x, emitting `DeprecationWarning` from 1.2.0); remove them in `2.0.0`
  (see [Compatibility](#compatibility-and-migration)).
- Document `openaudio.api` (models, service, provider base classes) as the only
  supported Python surface; root-level helpers are legacy aliases.

### A2. Application layer and event model

- `app/service.py` exposes use-cases: `resolve_input`, `search`, `download`,
  `download_many`, `stream`, `scan_library`, `update_settings`.
- Replace callback plumbing (`progress_callback` closures threaded through
  pipeline/downloader/tagger) with a typed event stream:

  ```python
  @dataclass(frozen=True, slots=True)
  class TrackProgress(Event):
      job_id: str
      track_id: int
      status: TrackStatus
      percent: float | None = None
      speed: str | None = None
      eta: str | None = None
      error: OpenAudioError | None = None
  ```

- Jobs own a `CancellationToken` (cancel + pause events in one object). The
  current `DownloadOptions.cancel_event` / `pause_event` pair is replaced;
  options carry no synchronization primitives.
- UI adapters subscribe to events and translate them to widgets/Rich output.
  All progress reporting, including live search, goes through the same bus.
- `JobQueue` owns concurrency (bounded semaphore), retry policy, and job state;
  the CLI, mobile UI, and TUI all use it instead of each inventing its own
  `ThreadPoolExecutor`.

### A3. TUI decomposition

Break the mixin pattern into a screen/controller design that can be tested
without composing the whole app:

| Today | Target |
| --- | --- |
| `tui/app.py` (~1k lines): shell, bindings, tab dispatch, settings load, playback glue | `tui/app.py` composition + `tui/controllers/{download,search,stream,library,settings}.py` holding non-visual state and event handling |
| `tui/stream.py` (~940 lines): VLC session, queue, lyrics timer, cover art, focus handling | `playback/` engine + `StreamController`; widgets stay in `tui/widgets/` |
| `tui/library.py` (~770 lines): SQLite queries mixed with table rendering | `library/repository.py` + `FTS query` API; `LibraryController` formats rows; scan runs as a job |
| `tui/styles.py` (~1k lines) | split per screen with shared tokens in `tui/styles/tokens.py`; keep the generated palette workflow |

- Move `PlaybackQueue` (`ui/tui/queue.py`) into `playback/queue.py` — it is
  already pure and UI-independent.
- Split `ui/cli.py` (~330 lines, download orchestration + VLC streaming +
  diagnostics + Rich prompts) into `cli/commands/{download,stream,doctor}.py`
  and `ui/cli/render.py`.
- Every TUI controller gets unit tests with fake services; keep Textual pilot
  tests for layout and keybindings.

### A4. Library and configuration data

- **Config**: new `config/schema.py` (validated settings model), TOML file at
  platform paths (below), atomic write (temp + replace), explicit
  `config_version = 2`, precedence: CLI flags > environment (`OPENAUDIO_*`) >
  project/local config if supported > user config > defaults. Import/export
  round-trips and masked secrets in diagnostics.
- **Paths** via `platformdirs`: config (Windows `%APPDATA%`, macOS
  `~/Library/Application Support`, Linux `$XDG_CONFIG_HOME`), data/library DB,
  cache (artwork, HTTP, search), logs. Legacy `~/.config/openaudio/config.json`
  and existing library DB paths are detected and migrated on first run after a
  backup; `XDG_CONFIG_HOME`/`XDG_DATA_HOME` remain honored on all platforms.
- **Library**: move SQLite into `library/repository.py`; add `PRAGMA
  user_version` migrations in `library/schema.py`, WAL mode, `foreign_keys=ON`,
  a single reusable connection per thread, and FTS5 virtual tables for title /
  artist / album (with fallback query when FTS is unavailable). Incremental scan
  compares `(mtime, size)` to skip unchanged files; scanning runs off the UI
  thread and reports progress events.
- **Archive**: migrate the text archive to a SQLite table (or keep a single
  store in the library DB) with a one-time importer and continue accepting
  `--archive <txt>` paths; legacy text files remain readable.

## Workstream B — speed

All targets are initial hypotheses to be validated in Phase 0; Phase 0 commits
a benchmark harness and records the 1.1.6 baselines before any optimization
starts. No micro-optimization lands without a before/after benchmark.

| Metric | How measured | Target for 2.0 |
| --- | --- | --- |
| Startup (`openaudio --version`, `--help`) | median of 20 fresh processes | ≤ 150 ms |
| TUI cold start to first frame | Textual pilot / event timestamp | ≤ 500 ms |
| Search (cache hit, live search tab) | benchmark fixture | ≤ 50 ms |
| Metadata resolve for 50-track playlist | recorded providers, local HTTP mock | ≥ 40% faster than baseline (bounded parallelism + detail cache) |
| Download overhead per track | mock yt-dlp timing with real FFmpeg on a short fixture | eliminate redundant conversion/copy passes; no regression > 5% |
| 10k-track library rescan (no changes) | generated library fixture | ≤ 2 s (incremental scan) |
| TUI event dispatch under download + playback | instrumented pilot test | p95 ≤ 16 ms, no single blocking callback > 50 ms |
| Idle TUI memory | tracemalloc / RSS script | no regression vs baseline; target ≥ 20% lower cover/lyrics churn |

### B1. Startup and import cost

- Make `openaudio/__init__.py` lazy (`__getattr__`) and stop importing
  `ui.tui`, `ui.cli`, `main`, and Pillow/Textual unless needed.
- Move Textual/Pillow imports inside TUI entry points; `main.py` imports the
  TUI app only when entering interactive mode.
- Optional extras (below) keep streaming-only dependencies out of the process.

### B2. Async-capable network layer and caching

- Replace `requests` with a single `httpx` client layer in
  `infrastructure/http.py`: connection pooling, timeouts, retries with jitter
  for idempotent requests, per-host concurrency limits, User-Agent, and cookie
  handling.
- `infrastructure/cache.py`: tiered cache — small in-memory LRU + on-disk
  SQLite/keyed JSON cache with TTLs for search, track details, lyrics, and
  artwork URLs; content-addressed artwork blobs under the cache dir. Cache keys
  include provider and credential mode. Single-flight (request coalescing) so
  two tabs never fetch the same cover twice.
- Provider adapters expose async methods; blocking yt-dlp calls run in worker
  threads behind the same interface (each call gets its own `YoutubeDL`
  instance). Textual and `app/service.py` share one `asyncio` event loop;
  the CLI calls `asyncio.run(...)`. Fall back to a loop bridge in synchronous
  public APIs.
- Populate playlist/album details in parallel with a bounded semaphore instead
  of sequential detail fetches in `spotify.py`.
- Add `yt-dlp` direct-URL resolution cache keyed by video id with expiry and
  invalidate-on-failure; reuse it for stream prefetch.

### B3. Download pipeline

- Resolve candidates for the next track while the current one is downloading
  (bounded prefetch queue) instead of serializing resolve → download per track.
- Keep existing wins (concurrent fragments, FLAC level 5, shared YTMusic
  client); expose fragment concurrency and per-host limit in settings.
- Short-circuit conversion when the selected stream codec already matches the
  requested container/codec (e.g. opus→opus with copy, m4a→m4a where valid);
  only invoke FFmpeg when tagging/remuxing is actually needed.
- Stream mode: prefetch the next queue entry's direct URL, artwork, and lyrics
  as soon as the current track starts; open VLC media with options that reduce
  start latency; keep a bounded artwork memory cache.
- Batch mode: reuse the single `JobQueue` and emit one structured summary
  instead of sequential CLI calls each constructing UIs and reloading config.

### B4. Library and UI responsiveness

- FTS5-backed search and indexed favorites/playlists; avoid loading all rows to
  compute artist aggregates (SQL `GROUP BY` + counts, cached per revision).
- Debounce search input, drop stale live-search results (already partly done),
  and batch progress events (coalesce to ~10 Hz per job before rendering).
- Throttle Textual repaints for seek-bar updates; precompute lyric timestamps as
  a sorted list with binary search instead of linear scans.
- Add a benchmark script (`scripts/benchmarks.py` or `tests/benchmarks/` with
  `pytest-benchmark`) covering startup, matching, library scan, tag round-trip,
  and event coalescing; run non-gating in CI with published numbers on PRs.

## Workstream C — modern

### C1. Python and language baseline

- Raise `requires-python` to `>=3.11` **in 2.0.0** (3.10 reaches end-of-life in
  October 2026); 1.1.7–1.2.0 keep Python 3.10 support. Test 3.11–3.14 in CI
  from 1.1.7 onward, with a 3.10 compatibility job until 2.0.0. Revisit 3.12 as
  the floor in 2.1 when 3.11 approaches EOL.
- Adopt modern typing everywhere: `X | None`, `list[...]`, `dict[...]`,
  `tuple[...]`, `collections.abc` imports; remove `typing.List/Optional/Tuple`.
- Use `match` for provider dispatch/status handling where it improves clarity;
  use `dataclass(slots=True, frozen=True)` for domain values and events.
- Add `from __future__ import annotations` only where forward refs require it
  (3.11+ already supports most syntax); enable strict `ty` and remove
  `import-not-found = "ignore"` from `[tool.ty.rules]`.
- Validate config and provider payloads with typed schemas. Recommendation:
  Pydantic v2 (`pydantic-settings` optional) for `config/` and parsing of
  untrusted provider JSON; pure domain models stay as stdlib dataclasses.

### C2. Tooling and CI

- Ruff: enable `E`, `F`, `I`, `UP`, `B`, `SIM`, `C4`, `PTH`, `PERF`, `RUF`,
  `ASYNC`, and `S` (with targeted ignores for tests and CLI input); adopt
  `ruff format` as the formatter; add pre-commit hooks (ruff check/format, ty
  on changed files).
- Coverage: `pytest-cov` with a gate, e.g. 85% line coverage for core/app/
  library/playback and an overall floor; publish missing-line summary locally.
- CI matrix: add `windows-latest` and `macos-latest` jobs (at least Python 3.12
  and 3.13) in addition to Ubuntu; keep launcher tests on Node/Bun; add wheel/
  sdist build + install smoke test on each OS.
- Add dependency hygiene: Dependabot/Renovate for GitHub Actions, `uv.lock`,
  and `.bun`; a weekly automated `yt-dlp` bump PR; `pip-audit` in CI; keep
  `uv.lock` committed and use `uv sync --frozen` in CI.
- Packaging: move build backend to `hatchling` (or keep setuptools if
  preferred, but drop the unused `cibuildwheel` dev dependency for a pure
  Python package), verify PyPI trusted publishing and add npm provenance where
  supported, and generate an SBOM/attestation on release.
- Optional extras and dependency consolidation:

  ```toml
  [project.optional-dependencies]
  tui = ["textual>=...", "textual-image>=...", "pillow>=..."]
  stream = ["python-vlc>=..."]
  all = ["pyopenaudio[tui,stream]"]  # via launcher install
  ```

  Land in 2.0.0 (the extras layout is an install-surface change). Make the
  launcher install `[all]` by default so end-user behavior is unchanged.
  Collapse the dual Spotify stacks (`spotipy` + `spotipyfree`) to one path
  plus the existing credential-free embed/oEmbed path and replace `requests`
  with `httpx` in 1.2.0 once tests confirm nothing imports them directly. Keep
  `yt-dlp`, `mutagen`, `rich`, `rapidfuzz`, `anyascii`, and `ytmusicapi` as
  core.

### C3. CLI, config, and UX modernization

- Add subcommands while preserving the positional/flag forms: (land in
  **1.2.0**, additive) `openaudio download`, `search`, `stream`,
  `library {scan,list,playlists}`, `config {show,get,set,migrate}`, `doctor`,
  `tui`, `batch`. Keep reserved words (`setup`, `update`, `uninstall`,
  `doctor`, `help`) working as today.
- Add machine-readable output: `--json` for search/list/doctor/download
  summaries, `--quiet`/`--no-progress`, deterministic exit codes mapped from the
  error taxonomy, and `NO_COLOR`/`FORCE_COLOR` respect.
- Config moves to TOML (`config.toml`, versioned schema) with `openaudio config
  migrate` and automatic one-time migration (backup first). Settings tab keeps
  editing all supported keys and writes atomically.
- Replace `argparse` mode-selection branching in `main.py` with a small command
  table mapping parsed options to `app` use-cases; keep zero new CLI-framework
  dependency unless argparse becomes a real constraint.
- Logging: stdlib `logging` configuration with Rich/plain/JSON formatters,
  `--verbose`/`-vv`, rotating log file under the platform log dir, secret
  redaction (Spotify secrets, cookie paths, tokens). `openaudio doctor --bundle`
  writes a redacted diagnostics archive.
- Error presentation: one `OpenAudioError` hierarchy (`code`, `message`,
  `hint`, `retryable`) rendered consistently by Rich, mobile, and JSON output;
  actionable hints replace bare exception strings.

### C4. Documentation and release hygiene

- Keep the existing docs design; update [architecture](architecture.md) and
  [components](components.md) after Phase 2 with the new layout, and add an
  `docs/developer/plugin-api.md` once the provider protocol is public.
- Add ADRs under `docs/developer/adr/` for: layered architecture, async I/O +
  JobQueue, config v2/TOML, library schema migrations, dependency extras,
  provider plugin policy.
- Update `docs/CHANGELOG.md` and migration guide; keep `bump.py` as the single
  version bumper (it already validates pyproject, `__init__`, `.bun/package.json`,
  `bun.lock`, `uv.lock`, npm workflow, and changelog).

## Workstream D — advanced

Prioritized so 1.1.7–1.1.9 ship the structural/speed foundation first; items
marked **2.x** are stretch goals that move to 2.0 or a later 2.x release if
Phases 1–3 run long.

### D1. Extensibility

- Public provider plugin entry points (`openaudio.providers`) with an opt-in
  loading rule, versioned protocol, and contract tests; built-in providers are
  ordinary implementations of the same protocol.
- Lyrics backends behind a `LyricsProvider` protocol (built-in fetcher + local
  `.lrc`/embedded tags; additional backends via plugin entry points in a later
  2.x release).
- Optional acoustic fingerprint verification using `fpcalc`/Chromaprint when
  installed: verify candidate match before download/stream when confidence is
  borderline; skip gracefully when unavailable.

### D2. Download and library power features

- **Persistent job queue**: store queued/active/completed jobs in SQLite so an
  interrupted session can resume; `openaudio queue list/retry/clear`; TUI queue
  resumes on next launch; per-job logs; history view.
- **Playlist sync**: record remote playlist snapshots and download only new
  tracks (`openaudio sync <url>` and Library action); removals reported, not
  auto-deleted by default; integrates with the archive.
- **Smart matching v2**: extract scoring into pure `domain/matching.py`,
  configurable thresholds, ISRC/duration/album evidence, explanation strings in
  diagnostics for why a candidate won.
- **Loudness**: optional ReplayGain/R128 analysis (`ffmpeg ebur128/loudnorm`)
  to write tags and a `loudness_normalize` setting; no default change to audio
  quality.
- **Library v2**: full-text search, ratings, play counts and last-played,
  listening history, smart playlists (rule-based, stored as queries), duplicate
  grouping by metadata/fingerprint, missing-file recovery, tag repair jobs.
- **Archive v2**: queryable SQLite archive with import from legacy text files and
  `archive export/import` commands.

### D3. Playback and desktop integration

- Playback engine abstraction over VLC (`PlaybackEngine` protocol) with a fake
  engine for tests and a path to alternative backends later.
- Gapless queue transitions (preload next media), fade-in/out and crossfade
  options, playback speed and 10-band equalizer (LibVLC audio filters where
  available), audio output device selection.
- Desktop integration behind optional extras in **2.x** (after the extras
  layout lands in 2.0.0): MPRIS2 (Linux/DBus), media keys, Windows SMTC, macOS
  Now Playing; desktop notifications on download completion.
- Sleep timer and "stop after current track" in **2.x**.

### D4. Quality engineering

- Test doubles for every external boundary: fake catalog providers, fake HTTP
  transport (`respx` or `httpx.MockTransport`), fake `ydl`/downloader, fake VLC
  backend, temporary SQLite fixtures. Contract tests assert each provider
  satisfies the protocol.
- Golden-file tests for tags across mp3/flac/opus/m4a/wav with fixture audio;
  property-based tests (Hypothesis) for filename sanitization, naming
  templates, LRC parsing, URL parsing, and config coercion.
- TUI tests: maintain deterministic Textual pilot tests per screen with fake
  services; add a smoke test that composes every tab and tears down cleanly.
- Optional fault-injection tests for cancellation at every pipeline stage
  (already strong; extend to retries/backoff and queue resume).

## Compatibility and migration

The plan rolls out over five releases (`1.1.7 → 1.1.8 → 1.1.9 → 1.2.0 → 2.0.0`),
so every surface has a defined state in each one. **1.1.7–1.1.9 are additive
patch releases** — no removals, no forced migration (1.1.9 ships migration code
opt-in only), Python 3.10 still supported. **1.2.0 may migrate stored data**
(one-way, backed up) while keeping old command forms and imports working through
shims; **2.0.0 removes the shims and flips the breaking defaults.**

| Surface | 1.1.6 (today) | 1.1.7–1.1.9 (additive patches) | 1.2.0 (final 1.x feature release) | 2.0.0 |
| --- | --- | --- | --- | --- |
| CLI positional/flag usage | Supported | Unchanged (internals move behind shims) | Unchanged; subcommands, `--json`, quiet, exit codes added | New forms canonical; deprecated aliases warn then follow removal policy |
| Reserved words (`setup`, `update`, ...) | Launcher guidance | Unchanged | Unchanged | Unchanged |
| Config file | JSON in config dir | JSON remains canonical/read/written; TOML supported opt-in from 1.1.7 (no forced switch) | TOML canonical; JSON auto-migrated once with backup; `openaudio config migrate`; JSON still readable with warning | TOML only; legacy JSON import dropped after 2.0 |
| Env vars | None | `OPENAUDIO_*` overrides added in 1.1.7; CLI > env > file > defaults | Same | Same |
| Library DB | SQLite (current schema) | Current schema canonical; v2 schema + migration code ships in 1.1.9 but runs only with backup/opt-in | Transactional migration to v2 schema; backup before migrate; WAL + FTS5; downgrade not supported after writes | v2 schema only; v1 migration still supported for upgrader fixtures |
| Archive file | Text file | Text file canonical; SQLite store/import available opt-in in 1.1.9 | Imported to SQLite store; `--archive path.txt` accepted (read legacy, write new store) | SQLite store canonical; legacy text import retained for upgrades |
| Python imports | `openaudio.*` incl. `openaudio.core.*` | 1.1.8 adds `openaudio.api`; `core.*` shims kept silent through 1.1.x | `openaudio.api` canonical; `core.*` shims emit `DeprecationWarning`; root helpers remain aliases | `core.*` shims removed; `openaudio.api` + documented root aliases only |
| Python version | ≥ 3.10 | ≥ 3.10 | ≥ 3.10 | ≥ 3.11 (breaking; documented) |
| Extras/install | Single install | Single install | Single install (dependency consolidation only) | Core + optional `[tui]`, `[stream]`; launcher installs `[all]` so default UX is unchanged |
| Library DB location | Current path | Legacy path honored | Migrated to platform data dir (copy + backup; legacy path read if new one absent) | Platform data dir only |

Migration safety rules: every migration is idempotent, copies/backs up before
modifying, is exercised by fixture tests from real 1.1.6 config/database
samples, and is surfaced by `openaudio doctor` (detect legacy data, dry-run
report, then migrate). 1.2.0 is the final feature release of the 1.x series;
after it ships, a `v1` maintenance branch receives critical/security fixes
(1.2.x patches) for at least 6 months after 2.0 GA.

## Delivery plan

Sequencing: foundations → core parity + speed → adapters/UI → advanced features
→ hardening and 2.0 cutover. Advanced features do not start until Phase 2 exit
criteria pass. Estimates assume one full-time maintainer; a second contributor
can parallelize Workstream C tooling/CI and D features after Phase 1.

| Phase | Release | Duration (est.) | Scope | Exit criteria |
| --- | --- | --- | --- | --- |
| **0 — Baseline & guardrails** | 1.1.7 | 2 weeks | Record 1.1.6 performance baselines and benchmarks; coverage baseline; add ADRs and plugin/architecture stubs; create fake provider/downloader/VLC test harness; add `ruff format`, broader lint, strict-ty plan in report-only mode; write migration fixtures (config + library DB) | Benchmarks run and numbers recorded; CI green with report-only strict checks; architecture decision ADRs merged; v1 parity behavior captured in tests |
| **1 — Foundations** | 1.1.7–1.1.8 | 3–4 weeks | **1.1.7:** lazy imports/startup cleanup, error taxonomy, logging, config schema + TOML opt-in + platformdirs with legacy read. **1.1.8:** new package skeleton (`domain`, `config`, `infrastructure`, `providers/base`, `app`) added alongside existing modules; provider protocols; `httpx` client + cache; cancellation token + job queue primitives; compatibility shims for all old imports | All existing tests pass unmodified in behavior; `openaudio --help/--version` lazy-import fast from 1.1.7; 1.1.6 config/library fixtures read and round-trip without forcing migration through 1.1.8; no UI imports at package import; both releases published with 3.10 still supported and additive |
| **2 — Core split, speed, library v2** | 1.1.9 | 4–6 weeks | Move/refactor pipeline, downloader, tagger, lyrics, sequencer, archive, m3u into `download/`; provider adapters extracted; async network + bounded parallel detail fetches; disk cache + artwork cache; candidate prefetch; library repository + transactional migrations + WAL + FTS5 + incremental scan; stream URL cache; TOML/DB/platform-path migration code (opt-in, backed up; canonical switch deferred to 1.2.0); startup fixes | Feature-parity test suite green; benchmarks meet or approach targets (startup ≤150 ms, 50-track resolve ≥40% faster, no-change 10k rescan ≤2 s); migration tests pass with opt-in/backup and no forced switch; coverage/lint/format gates enforced; 1.1.9 published additively |
| **3 — App layer, UI/CLI refactor, modern tooling** | 1.2.0 | 4–5 weeks | `AudioAppService` + typed events + JobQueue across CLI/mobile/TUI; split TUI mixins into controllers/screens and `cli/` subcommands; `--json`, quiet, exit codes; dependency consolidation (one Spotify stack, `httpx`, Pydantic); config/DB/platform-path migrations become canonical with backups and old-read warnings; cross-platform CI, audit; docs/ADR updates. Extras/dependency-extra layout is staged for 2.0.0 only | TUI controller tests pass without full app where possible; CLI compatibility suite green; Windows/macOS CI green; wheel/sdist smoke; no TUI event dispatch p95 >16 ms; launcher install tests pass; 1.x config/import shims warn but work; canonical migration rules verified |
| **4 — Advanced features** | 1.2.0 | 4–6 weeks | Must-haves (all non-breaking): doctor cache observability, playlist sync, persistent job queue, smart matching extraction, library ratings/history/smart playlists, provider plugin API (experimental/opt-in), ReplayGain option, lyrics/source backend seam. Should-haves deferred if schedule slips: gapless/crossfade/equalizer, desktop media integration, fingerprint verification, extra lyrics backends | Each 1.2.0 feature has contract/unit tests and docs; plugin API example provider works opt-in; cancellation/resume covered; no regressions in parity suite; no new hard dependency on optional extras |
| **5 — Hardening, 2.0 cutover, GA** | 2.0.0 | 3 weeks | Finalize 1.2.0 first as final 1.x feature release; then on `main`: remove `core.*` shims, raise Python floor to ≥3.11, switch to TOML-only/platform paths, introduce extras (`core` + `[tui]`/`[stream]`, launcher `[all]`), finalize plugin API and any deferred Should-haves; `2.0.0a1` → `b1` → `rc1`; migration rehearsals from both 1.1.6 and 1.2.0; performance regression comparison; security audit; release notes + upgrade guide; publish via PyPI trusted publishing and npm `next` then `latest` | 1.2.0 shipped and tagged as final 1.x feature release (with `v1` maintenance branch cut); beta feedback triaged; all gates below green; upgrade guide published for 1.1.x → 1.2.0 and 1.2.0 → 2.0.0; rollback instructions verified; `2.0.0` tagged and both registries published |

Total: roughly 5–6 months of solo effort, delivered as
**`1.1.7 → 1.1.8 → 1.1.9 → 1.2.0 → 2.0.0`**. The 1.x segment (Phases 0–4) is
the larger share of user-visible value; 2.0.0 is a deliberately small,
well-rehearsed breaking cutover. Patch releases `1.1.8` and `1.1.9` exist so the
work ships in reviewable stages instead of one large jump (consistent with the
repo's recent feature-rich 1.1.x releases). Each 1.1.x release must stand on its
own; if a stage runs long, delay that release instead of merging unfinished work
into the next one, and move Phase 4 Should-haves (and optionally Must-haves that
require a breaking surface) to a 2.x release rather than delaying 1.2.0
indefinitely or cutting a quality gate.

### Phase 0/1 first tasks (completed in 1.1.7)

1. Create `docs/developer/adr/0001-layered-architecture.md` and
   `0002-async-io-and-job-queue.md`; commit them with this roadmap.
2. Add the fake-boundary test harness (fake catalog provider, fake downloader,
   fake VLC engine) in `tests/fakes/`.
3. Add `pyproject.toml` tooling updates in report-only mode (formatter check,
   expanded ruff rules, coverage config) and a baseline benchmark script.
4. Introduce `config/schema.py` + `config/migrate.py` with tests against a
   copied 1.1.6 config JSON fixture.
5. Make `openaudio/__init__.py` lazy and add an import-time regression test
   (`openaudio --version` must not import `textual`, `vlc`, `PIL`).

## Quality gates and metrics

A release is blocked unless all applicable gates are true. For **1.1.7, 1.1.8,
and 1.1.9**, the gate is the full test suite (including Python 3.10), the
compatibility suite, and "no behavioral regressions". Formatter, broader lint,
and coverage checks run in report-only mode in 1.1.7–1.1.8 and become blocking
from **1.1.9**; strict `ty` becomes blocking for **1.2.0**. The full checklist
below applies to the 1.2.0 and 2.0.0 release candidates (with applicable items
applied to 1.1.9):

- [ ] Full test suite green on Linux, Windows, macOS; Python 3.11–3.14 in CI,
      plus a Python 3.10 compatibility job through 1.2.0; launcher tests green
      on Node 18/24 and Bun.
- [ ] `ruff check` + `ruff format --check` clean with the expanded rule set;
      `ty check` clean with strict rules enabled.
- [ ] Coverage ≥ 85% for `domain`, `config`, `providers`, `download`, `library`,
      `playback`, `app`; overall floor agreed in Phase 0.
- [ ] Benchmarks within targets and no regression > 10% on any tracked metric
      versus 1.1.6 baseline without an accepted note in the PR.
- [ ] Parity suite passes against a 1.1.6 behavior snapshot: CLI flags,
      reserved words, batch, mobile mode, TUI tab flows (pilot tests), config
      migration, library migration, archive import.
- [ ] No known critical/major bugs open; cancellation and teardown teardown
      suite green (extend existing worker/teardown tests to async jobs).
- [ ] Migration backup/restore verified with fixture data; `doctor --bundle`
      redacts secrets (test-enforced).
- [ ] Docs updated: architecture/components, CLI reference, configuration,
      Python API, plugin API/ADR, changelog, and the relevant upgrade guide
      (1.1.x → 1.2.0, then 1.2.0 → 2.0.0), plus refreshed screenshots for
      changed UI.
- [ ] Supply chain: `pip-audit` clean or documented, lockfile frozen, release
      artifacts built in CI with attestations, version files consistent via
      `bump.py` validation.

Progress is reviewed at each phase boundary against these gates; scope moves to
a later release rather than skipping a gate.

## Release and branching strategy

- **Ship incrementally on `main` in the existing 1.x line**: `1.1.7` → `1.1.8`
  → `1.1.9` → `1.2.0` → `2.0.0`. No long-lived `v2` branch; use short-lived
  feature branches and keep `main` shippable after every merge. Each release
  must be independently usable and remain additive through 1.1.9.
- **1.1.7** is the first plan release: Phase 0 guardrails plus the first half of
  Phase 1 (benchmarks, ADRs, test harness, report-only modern checks, lazy
  imports, config schema/TOML opt-in, error taxonomy/logging). No forced
  config/library migration, no removed imports or flags, Python 3.10 supported.
- **1.1.8** completes Phase 1: package skeleton, provider protocols, `httpx`
  client + cache, cancellation/JobQueue primitives, `openaudio.api`, and silent
  `core.*` shims. Still additive; legacy config/DB/files remain canonical.
- **1.1.9** completes Phase 2: core extraction, speed targets, cache/prefetch,
  library v2, and opt-in/backed-up migration code. Still additive and 3.10
  compatible; no forced data migration. Coverage/lint/format gates turn blocking.
- **1.2.0** is the final feature release of the 1.x series (expected). It
  completes Phases 3–4 non-breaking work: app service/typed events, TUI
  controllers, CLI subcommands + `--json`, dependency consolidation, advanced
  features, canonical backed-up migrations (config/TOML, DB v2, platform paths),
  and deprecation warnings through the shims. Ship a `1.2.0rcN` if scope
  warrants; mark it clearly as the final 1.x feature line and document how to
  stay on 1.2.x.
- After `1.2.0` ships, cut a `v1` maintenance branch for critical/security fixes
  (`1.2.x` patches) for at least 6 months after 2.0 GA; no new features on 1.x.
- **2.0.0** is the breaking cutover built on top of 1.2.0's code: remove
  `core.*` shims, set `requires-python = ">=3.11"`, flip config/DB paths and
  formats to the final defaults, introduce the extras layout (`core` +
  `[tui]`/`[stream]`, launcher `[all]`), stabilize the plugin API, and ship any
  deferred Should-haves.
- Cut 2.0 pre-releases as `2.0.0aN` / `bN` / `rcN` using `bump.py` (it already
  accepts semver prereleases) and publish them to PyPI (pre-release flag) and
  npm under the `next` dist-tag. The launcher resolves the installed Python
  version, so no launcher breaking change is required beyond installing `[all]`
  extras.
- Release notes follow the existing Keep a Changelog sections in
  `docs/CHANGELOG.md`, with separate **Upgrade notes (1.1.x → 1.2.0)** and
  **Upgrade notes (1.2.0 → 2.0.0)** blocks. `bump.py` runs as
  `1.1.6 → 1.1.7 → 1.1.8 → 1.1.9 → 1.2.0 → 2.0.0`.
- Yank 2.0.0 only for data-loss or security regressions, with a fixed patch
  sequence and migration guidance; users can pin `1.2.x` maintenance releases
  in the meantime.

## Risks and mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Upstream YouTube/yt-dlp and Spotify extraction churn | Breaks core flows | Keep provider adapters thin and isolated; weekly automated `yt-dlp` bump PR; network smoke tests non-blocking in CI; provider fallback chains preserved |
| Async refactor causes subtle cancellation/threading bugs | Hangs, corrupted outputs, UI freezes | Incremental migration behind adapters; fake-boundary tests; cancellation matrix tests; keep blocking yt-dlp/FFmpeg calls off the event loop in worker threads; benchmark event-loop latency |
| Config/library migration data loss | Trust damage | Backup-before-migrate, idempotent migrations, fixture-based migration tests, dry-run diagnostics, 1.2.0 keeps JSON/legacy reads, 2.0 keeps v1 migration paths for upgraders |
| Scope creep from advanced features delays 1.2.0 or rushes 2.0 | Slip or rushed quality | Must/Should split; Phase 3 review decides what lands in 1.2.0 vs 2.x; gates are non-negotiable; advanced work only after core parity |
| Breaking changes sneak into 1.x while the new architecture is adopted | Users broken before 2.0 | Explicit release-mode rule (1.1.7–1.1.9 additive, 1.2.0 shimmed migration, 2.0.0 breaking); compatibility suite runs per release; 2.0.0's breaking surface kept small and listed in the upgrade guide |
| Dependency changes (extras, httpx, one Spotify stack, Pydantic) break installs | Support load | Extras layout deferred to 2.0.0; launcher installs `[all]`; test wheel install on all OSes and clean uv/pip environments; document extras; keep graceful errors when optional modules are missing |
| Windows/macOS-specific VLC/path/DB issues | Platform regressions | Add OS matrix early (Phase 0–1); platform-specific tests for paths/config; manual QA checklist on each OS before GA |
| Solo-maintainer bandwidth | Burnout/project stalls | Phase-sized deliverables; report-only gates first; reuse existing strengths (already-good test suite, docs system, launcher); defer non-essential polish |

## Decisions needed before Phase 1

These choices are small enough to decide in a short design review and are
recorded as ADRs in Phase 0:

1. **Python floor:** recommend `>=3.11` starting in **2.0.0** (drop 3.10, EOL
   2026-10); 1.1.7–1.2.0 keep 3.10 support. Alternative: raise the floor in
   1.2.0 (breaking minor) or pick 3.12 if dropping 3.11 support is acceptable.
2. **Validation library:** recommend Pydantic v2 for config/provider payloads
   versus adding no new dependencies and hand-rolling validators.
3. **Concurrency model:** recommend asyncio/`httpx` for I/O with blocking work
   in threads, versus keeping threads-only and adding the cache/parallelism
   there.
4. **Config format:** recommend TOML (`config.toml`) with automatic migration
   from JSON; alternative is keeping JSON and only adding schema/migrations.
5. **Optional extras:** recommend `core` + `[tui]` + `[stream]`, with the
   launcher installing `[all]`; alternative is keeping everything in default
   dependencies and only consolidating the Spotify stacks.
6. **2.0 vs later 2.x cut line:** recommend landing all non-breaking Must-haves
   (queue persistence, playlist sync, smart matching extraction, library
   ratings/history, ReplayGain, experimental plugin opt-in) in **1.2.0**, and
   putting the breaking surface plus desktop media integration, fingerprinting,
   equalizer, and any deferred Should-haves in **2.0.0 or a later 2.x release**
   if Phases 1–3 run long.

---

**← Previous** [🏗️ Architecture](architecture.md) &nbsp;&nbsp;·&nbsp;&nbsp; **Next →** [🧩 Components](components.md)

[🏠 Docs home](../README.md) · [OpenAudio](../../README.md) · [Report an issue](https://github.com/alphap365/openaudio/issues)
