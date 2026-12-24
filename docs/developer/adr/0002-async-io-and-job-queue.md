[Home](../../README.md) · [Install](../../getting-started/installation.md) · [TUI](../../user-guide/tui.md) · [CLI](../../user-guide/cli.md) · [Config](../../user-guide/configuration.md) · [FAQ](../../user-guide/faq.md) · [Developers](../architecture.md)

# ADR 0002: Async I/O and job queue

*Bound concurrency without blocking the UI, and cancel work safely.*

[Docs](../../README.md) › Developer › **ADR 0002**

---

## Status

Accepted for the 1.1.7 release train (2026-12-24). Primitives land in 1.1.8,
network paths move in 1.1.9, and UI/CLI integration completes in 1.2.0.

## Context

Metadata lookups and search fallbacks currently run synchronously or in
ad-hoc worker threads. The Textual UI manages cancellation with events and
private worker methods, while the CLI and mobile UI use separate blocking
loops. Adding bounded parallel detail fetches, retries, caching, and
cancellable queue entries is difficult when every caller owns its own
threading scheme.

Audio downloads still depend on blocking tools (`yt-dlp`, FFmpeg) and
playback depends on LibVLC callbacks. The design must not force those
blocking operations onto the event loop.

## Decision

Adopt an incremental async architecture:

- Use `asyncio` as the coordination model for network metadata, catalog
  search, caching, and job orchestration.
- Use `httpx` (async client with timeouts and connection limits) for new HTTP
  provider adapters. Existing synchronous extractors stay wrapped until their
  provider adapter replaces them.
- Run blocking `yt-dlp`, FFmpeg, tagging, and LibVLC work in worker threads or
  processes through bounded executors.
- Define a `CancellationToken` plus typed job/event objects. A job queue owns
  queued, running, cancelling, completed, failed, and skipped states, and
  reports progress through events instead of UI callbacks.
- Cancellation is cooperative and checked at stage boundaries and retry
  waits. Cleanup releases temporary files and sessions even when a job is
  cancelled.
- Bound concurrency globally and per provider, preserve candidate fallback
  order, and cache successful lookups with explicit invalidation.
- Keep synchronous entry points for existing callers; they bridge to the
  same service layer until 2.0.0.

Rollout order: primitives and protocols behind compatibility shims in 1.1.8;
async providers, cache, and prefetch in 1.1.9; shared queue in CLI/mobile/TUI
in 1.2.0. Every step stays additive through 1.1.x.

## Consequences

- The UI stays responsive and cancellation/resume behavior is consistent
  across frontends.
- Network-heavy metadata and search work can be parallelized within explicit
  limits.
- Tests use fake providers, fake downloaders, and fake VLC engines to cover
  retries, cancellation, and queue transitions deterministically.
- Two execution styles coexist during the transition, so bridges must be
  small, typed, and covered by parity tests.

---

**← Previous** [ADR 0001: Layered architecture](0001-layered-architecture.md) &nbsp;&nbsp;·&nbsp;&nbsp; **Next →** [🗺️ Version 2 roadmap](../v2-roadmap.md)

[🏠 Docs home](../../README.md) · [OpenAudio](../../../README.md) · [Report an issue](https://github.com/alphap365/openaudio/issues)
