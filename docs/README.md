[Home](README.md) · [Install](getting-started/installation.md) · [TUI](user-guide/tui.md) · [CLI](user-guide/cli.md) · [Config](user-guide/configuration.md) · [FAQ](user-guide/faq.md) · [Developers](developer/architecture.md)

# OpenAudio documentation

*Everything you need to download, stream and build on OpenAudio.*

---

## Getting started

- [📦 Installation](getting-started/installation.md) — Three routes from zero to music.
- [📱 Termux guide](getting-started/termux.md) — OpenAudio in your pocket, on Android.

## User guide

- [🖥️ Interactive TUI guide](user-guide/tui.md) — Five tabs, one keyboard-friendly interface.
- [⌨️ Command line guide](user-guide/cli.md) — Every download and stream, one command away.
- [⚙️ Configuration](user-guide/configuration.md) — Set it once; it stays that way.
- [💬 Frequently asked questions](user-guide/faq.md) — Quick answers. Click a question to open it.

## Developer

- [🏗️ Architecture](developer/architecture.md) — How a query becomes a tagged audio file.
- [🗺️ Version 2 roadmap](developer/v2-roadmap.md) — Structural, faster, modern, and advanced plan for 2.0.
- [📐 ADR 0001: Layered architecture](developer/adr/0001-layered-architecture.md) — Package layers, dependency direction, and compatibility shims.
- [⚡ ADR 0002: Async I/O and job queue](developer/adr/0002-async-io-and-job-queue.md) — Concurrency, cancellation, caching, and queue design.
- [📊 1.1.6 baselines](developer/baselines-1.1.6.md) — Recorded startup, matching, scanning, and coverage numbers for regression tracking.
- [🧩 Components](developer/components.md) — The module map.
- [🐍 Python API](developer/python-api.md) — Embed OpenAudio in your own code.
- [🚀 Bun and npm package launcher](developer/package.md) — Install and run through Bun or npm.
- [📜 Repository script usage](developer/scripts.md) — Setup and run scripts for every platform.
- [🔧 System dependencies](developer/system-dependencies.md) — Native packages and automatic setup.

## Project

- [📰 Changelog](CHANGELOG.md) — What changed, release by release.
- [🎨 OpenAudio asset palette &amp; inventory](assets/PALETTE.md) — Design tokens and generated imagery.

> [!TIP]
> New here? Start with [Installation](getting-started/installation.md), then take the [TUI tour](user-guide/tui.md).

## How it fits together

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/diagrams/architecture-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/diagrams/architecture-light.svg">
  <img alt="OpenAudio architecture diagram" src="assets/diagrams/architecture-dark.svg">
</picture>

[README](../README.md) · [Contributing](../CONTRIBUTING.md) · [Security policy](../SECURITY.md)

<sub>Regenerate imagery with <code>scripts/capture_assets.py</code>.</sub>
