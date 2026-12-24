[Home](../../README.md) · [Install](../../getting-started/installation.md) · [TUI](../../user-guide/tui.md) · [CLI](../../user-guide/cli.md) · [Config](../../user-guide/configuration.md) · [FAQ](../../user-guide/faq.md) · [Developers](../architecture.md)

# ADR 0001: Layered architecture and compatibility shims

*Keep behavior stable while moving code behind smaller seams.*

[Docs](../../README.md) › Developer › **ADR 0001**

---

## Status

Accepted for the 1.1.7 release train (2026-12-24). Implementation continues
incrementally through 1.1.8, 1.1.9, 1.2.0, and 2.0.0.

## Context

OpenAudio grew quickly around `core/`, `ui/`, and `utils/`. Modules in
`core/` import network clients, tagging libraries, and playlist helpers
directly, while the package root imports the Textual UI, VLC bindings, and
image stack eagerly. That makes startup slow, couples pure rules to I/O, and
makes it hard to replace providers or test workflows without monkeypatching
deep implementation details.

The 1.x line must stay backwards compatible: existing imports, CLI flags,
config files, and library databases cannot break before 2.0.0.

## Decision

Organize new and refactored code into explicit layers with dependencies
pointing inward:

- **`domain/`** — pure models, error taxonomy, and value rules. It imports
  only the standard library.
- **`config/`** — configuration schema, coercion, platform-aware paths, and
  migration codecs. Modules in this package avoid UI and network imports.
- **`infrastructure/`** — logging, redaction, HTTP transport, caches, and
  other adapters around external systems.
- **`providers/`** — catalog and audio-source protocol definitions plus
  adapters. Provider calls return domain models and raise typed domain errors.
- **`download/`, `library/`, `playback/`** — focused services for acquisition,
  local persistence, and streaming once they move out of `core/`.
- **`app/`** — application services, typed events, and the job queue shared
  by the CLI, mobile UI, and Textual TUI.
- **`ui/`** — presentation only. UI code calls application services and does
  not reach into provider or downloader internals.

During 1.1.7–1.1.9 new packages land alongside existing modules. Old
`openaudio.core.*` imports remain working compatibility shims: silent in
1.1.x, warning in 1.2.0, and removed in 2.0.0. The package root keeps its
public names, but resolves them lazily so `import openaudio` and
`openaudio --version` never import the UI, VLC, or imaging stack.

Rules for the transition:

1. New code uses the layered packages and modern Python typing.
2. Domain and configuration modules are pure and directly unit-testable.
3. Secrets are redacted at logging boundaries; config values are normalized
   through one schema shared by file and environment sources.
4. Every storage or path migration is opt-in, idempotent, and backed up
   before writing.
5. No 1.x release removes an existing import, CLI form, or stored data path.

## Consequences

- Startup and import cost drop because presentation dependencies load on
  demand.
- Tests can substitute fake providers, downloaders, and VLC engines without
  patching module internals.
- The compatibility shims carry a documented removal deadline in 2.0.0.
- Contributors need to keep dependency direction clean; a small number of
  import-boundary tests guard the important rules.

---

**← Previous** [🗺️ Version 2 roadmap](../v2-roadmap.md) &nbsp;&nbsp;·&nbsp;&nbsp; **Next →** [ADR 0002: Async I/O and job queue](0002-async-io-and-job-queue.md)

[🏠 Docs home](../../README.md) · [OpenAudio](../../../README.md) · [Report an issue](https://github.com/alphap365/openaudio/issues)
