<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/brand/banner-dark.webp" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/brand/banner-light.webp" />
    <img alt="OpenAudio — Search. Download. Stream — from your terminal." src="docs/assets/brand/banner-dark.webp" width="100%" />
  </picture>
</p>

<p align="center">
  <strong>Search, download, and stream music — all from your terminal.</strong><br />
  <sub>Spotify · YouTube · YouTube Music · SoundCloud · Bandcamp — with synced lyrics, cover art, and rich metadata.</sub>
</p>

<p align="center">
  <a href="#features"><b>Features</b></a> ·
  <a href="#screenshots"><b>Screenshots</b></a> ·
  <a href="#quick-start"><b>Quick start</b></a> ·
  <a href="#documentation"><b>Documentation</b></a> ·
  <a href="#development"><b>Development</b></a>
</p>

<p align="center">
  <a href="https://www.npmjs.com/package/@alphap365/openaudio"><img src="https://img.shields.io/npm/v/@alphap365/openaudio.svg?style=flat-square&labelColor=111111&color=0284C7&logo=npm&logoColor=white" alt="npm version" /></a>
  <a href="https://pypi.org/project/pyopenaudio/"><img src="https://img.shields.io/pypi/v/pyopenaudio.svg?style=flat-square&labelColor=111111&color=0284C7&logo=pypi&logoColor=white" alt="PyPI version" /></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/python-3.10%2B-blue.svg?style=flat-square&labelColor=111111&color=0284C7&logo=python&logoColor=white" alt="Python 3.10+" /></a>
  <a href="https://pypi.org/project/pyopenaudio/"><img src="https://img.shields.io/pypi/dm/pyopenaudio?style=flat-square&labelColor=111111&color=16A34A" alt="PyPI downloads" /></a>
  <a href="https://github.com/alphap365/OpenAudio/actions/workflows/ci.yml"><img src="https://github.com/alphap365/OpenAudio/actions/workflows/ci.yml/badge.svg?style=flat-square&labelColor=111111" alt="CI status" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/alphap365/openaudio?style=flat-square&labelColor=111111&color=16A34A" alt="License" /></a>
  <a href="https://github.com/alphap365/openaudio/stargazers"><img src="https://img.shields.io/github/stars/alphap365/openaudio?style=flat-square&labelColor=111111" alt="GitHub stars" /></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Windows-supported-0078D6?style=flat-square&logo=windows&logoColor=white" alt="Windows supported" />
  <img src="https://img.shields.io/badge/Linux-supported-FCC624?style=flat-square&logo=linux&logoColor=black" alt="Linux supported" />
  <img src="https://img.shields.io/badge/macOS-supported-999999?style=flat-square&logo=apple&logoColor=white" alt="macOS supported" />
  <img src="https://img.shields.io/badge/Android%20(Termux)-supported-3DDC84?style=flat-square&logo=android&logoColor=black" alt="Android Termux supported" />
  <a href="docs/README.md"><img src="https://img.shields.io/badge/Docs-Reference-8A63D2?style=flat-square&labelColor=111111" alt="Documentation" /></a>
</p>

> [!NOTE]
> OpenAudio is based on and is a copy of the [radiantfalcon/OpenTunes](https://github.com/radiantfalcon/OpenTunes) codebase, updated and maintained for use as OpenAudio.

<p align="center">
  <img src="docs/assets/demo/tour.gif" alt="Animated tour of the OpenAudio tabs: Download, Search, Stream, Library, Settings" width="820" />
</p>

| Sources | Formats | Platforms | Interfaces |
|:---:|:---:|:---:|:---:|
| Spotify · YouTube · YT Music · SoundCloud · Bandcamp | MP3 · FLAC · Opus · WAV · M4A | Windows · Linux · macOS · Termux | Full-screen TUI · CLI · Mobile |

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/brand/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/brand/divider-light.svg" />
    <img alt="" src="docs/assets/brand/divider-dark.svg" width="720" />
  </picture>
</p>

## Features

| | Feature | Details |
|---|---|---|
| <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/search-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/search-light.svg" /><img alt="" src="docs/assets/icons/search-dark.svg" width="24" /></picture> | **Unified Search** | Local library and Spotify/YouTube Music catalogs in one list; local matches are labeled, online results stream or download directly. |
| <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/download-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/download-light.svg" /><img alt="" src="docs/assets/icons/download-dark.svg" width="24" /></picture> | **Download anything** | Tracks, albums, and playlists in MP3, FLAC, Opus, WAV, or M4A with embedded artwork and tags, concurrent jobs, and pause/resume/cancel controls. |
| <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/play-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/play-light.svg" /><img alt="" src="docs/assets/icons/play-dark.svg" width="24" /></picture> | **Stream tab** | One dynamic PLAY/PAUSE/RESUME button, a STOP button that hides when idle, cover art, clickable seek bar, and a full queue (prev/next, shuffle, repeat). Paste a playlist URL to queue it all. |
| <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/disc-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/disc-light.svg" /><img alt="" src="docs/assets/icons/disc-dark.svg" width="24" /></picture> | **Local library** | Scan and play local files; Songs, Playlists, and Artists sub-tabs with favorites, playlist search, and metadata repair. Stored in one SQLite database in your output folder. |
| <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/mic-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/mic-light.svg" /><img alt="" src="docs/assets/icons/mic-dark.svg" width="24" /></picture> | **Synced lyrics** | Previous/current/next preview plus an expandable full sheet that follows playback; export `.lrc` files and transliterate non-Latin lyrics with ROMANIZE. |
| <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/music-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/music-light.svg" /><img alt="" src="docs/assets/icons/music-dark.svg" width="24" /></picture> | **Enrichment & repair** | Spotify fills blank album, year, cover, and ISRC without overwriting source data; FIX TAGS repairs missing local tags the same way. |
| <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/list-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/list-light.svg" /><img alt="" src="docs/assets/icons/list-dark.svg" width="24" /></picture> | **Workflow extras** | Batch downloads from a text file, yt-dlp cookie file, persistent download archive, `.m3u8` export, mobile mode for narrow terminals, and persistent settings. |

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/brand/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/brand/divider-light.svg" />
    <img alt="" src="docs/assets/brand/divider-dark.svg" width="720" />
  </picture>
</p>

## Screenshots

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/screenshots/download-dark.webp" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/screenshots/download-light.webp" />
    <img alt="OpenAudio Download tab" src="docs/assets/screenshots/download-dark.webp" width="49%" />
  </picture>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/screenshots/search-dark.webp" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/screenshots/search-light.webp" />
    <img alt="OpenAudio Search tab" src="docs/assets/screenshots/search-dark.webp" width="49%" />
  </picture>
</p>

<p align="center"><sub><b>Download</b> playlists with one paste · <b>Search</b> local + online catalogs together</sub></p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/screenshots/stream-dark.webp" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/screenshots/stream-light.webp" />
    <img alt="OpenAudio Stream tab with playback controls, cover art, lyrics, and queue" src="docs/assets/screenshots/stream-dark.webp" width="100%" />
  </picture>
</p>

<p align="center"><sub><b>Stream</b> — cover art, synced lyrics, seek bar, and the playback queue side by side</sub></p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/screenshots/library-dark.webp" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/screenshots/library-light.webp" />
    <img alt="OpenAudio Library tab" src="docs/assets/screenshots/library-dark.webp" width="49%" />
  </picture>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/screenshots/settings-dark.webp" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/screenshots/settings-light.webp" />
    <img alt="OpenAudio Settings tab" src="docs/assets/screenshots/settings-dark.webp" width="49%" />
  </picture>
</p>

<p align="center"><sub><b>Library</b> — songs, playlists, and artists, indexed locally · <b>Settings</b> that persist between runs</sub></p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/brand/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/brand/divider-light.svg" />
    <img alt="" src="docs/assets/brand/divider-dark.svg" width="720" />
  </picture>
</p>

## Quick start

Requires Python 3.10+ and FFmpeg. Pick your route:

| **Bun launcher (recommended)** | **PyPI with uv** |
|---|---|
| <code>bun add --global @alphap365/openaudio</code><br /><code>openaudio setup</code><br /><code>openaudio</code> | <code>uv pip install pyopenaudio</code><br /><code>uv run openaudio</code> |

> [!TIP]
> No Bun? Node.js 18+ works with `npm install --global @alphap365/openaudio` instead. For a source checkout or Termux, see [Installation](docs/getting-started/installation.md) and the [Termux guide](docs/getting-started/termux.md).

Running with no arguments opens the interactive five-tab interface
(Download · Search · Stream · Library · Settings — jump with
<kbd>1</kbd>–<kbd>5</kbd>, quit with <kbd>Ctrl</kbd>+<kbd>C</kbd>).
Next steps: [TUI guide](docs/user-guide/tui.md) ·
[CLI guide](docs/user-guide/cli.md) · [Configuration](docs/user-guide/configuration.md)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/brand/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/brand/divider-light.svg" />
    <img alt="" src="docs/assets/brand/divider-dark.svg" width="720" />
  </picture>
</p>

## Documentation

| | Area | Guides |
|---|---|---|
| <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/download-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/download-light.svg" /><img alt="" src="docs/assets/icons/download-dark.svg" width="24" /></picture> | **Getting started** | [Installation](docs/getting-started/installation.md) · [Termux guide](docs/getting-started/termux.md) |
| <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/disc-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/disc-light.svg" /><img alt="" src="docs/assets/icons/disc-dark.svg" width="24" /></picture> | **User guide** | [Interactive TUI](docs/user-guide/tui.md) · [Command line](docs/user-guide/cli.md) · [Configuration](docs/user-guide/configuration.md) · [FAQ](docs/user-guide/faq.md) |
| <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/sliders-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/sliders-light.svg" /><img alt="" src="docs/assets/icons/sliders-dark.svg" width="24" /></picture> | **Developer** | [Architecture](docs/developer/architecture.md) · [Components](docs/developer/components.md) · [Python API](docs/developer/python-api.md) · [Package launcher](docs/developer/package.md) · [Scripts](docs/developer/scripts.md) · [System dependencies](docs/developer/system-dependencies.md) |
| <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/list-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/list-light.svg" /><img alt="" src="docs/assets/icons/list-dark.svg" width="24" /></picture> | **Project** | [Changelog](docs/CHANGELOG.md) · [Asset palette](docs/assets/PALETTE.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) |

<p align="center"><sub>Full index: <a href="docs/README.md">docs/README.md</a></sub></p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/brand/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/brand/divider-light.svg" />
    <img alt="" src="docs/assets/brand/divider-dark.svg" width="720" />
  </picture>
</p>

## Development

```bash
uv sync --group dev   # Python dev dependencies
bun install           # launcher workspace (Bun + Node.js 18+)
uv run pytest                        # test suite
uv run ruff check src tests          # lint
uv run ty check                      # type check
bun run test:launcher:bun            # launcher tests
bun run test:launcher:node           # launcher Node.js compatibility
```

> [!NOTE]
> Documentation screenshots and brand assets regenerate with
> `scripts/capture_assets.py`. See [Contributing](CONTRIBUTING.md) for details.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/brand/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/brand/divider-light.svg" />
    <img alt="" src="docs/assets/brand/divider-dark.svg" width="720" />
  </picture>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/brand/logo-mark-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/brand/logo-mark-light.svg" />
    <img alt="OpenAudio logo" src="docs/assets/brand/logo-mark-dark.svg" width="64" />
  </picture>
</p>

<p align="center">
  <b>OpenAudio</b> · MIT License<br />
  <sub>Search · Download · Stream — from your terminal.</sub>
</p>

## License

MIT

## Contributors

<p align="center">
  <a href="https://github.com/alphap365/openaudio/graphs/contributors"><img src="https://contrib.rocks/image?repo=alphap365/openaudio" alt="OpenAudio contributors" /></a>
</p>
