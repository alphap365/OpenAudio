<p align="center">
  <img width="828" height="294" alt="openaudio" src="docs/assets/banner.webp" />
</p>

<h1 align="center">🎵 OpenAudio</h1>

<p align="center">
  <strong>Search, download, and stream music — all from your terminal.</strong><br/>
  Spotify · YouTube · YouTube Music — with synced lyrics, cover art, and rich metadata. 🎧
</p>

<p align="center">
  <a href="https://www.npmjs.com/package/@alphap365/openaudio"><img src="https://img.shields.io/npm/v/@alphap365/openaudio.svg?label=npm" alt="npm version" /></a>
  <a href="https://pypi.org/project/pyopenaudio/"><img src="https://img.shields.io/pypi/v/pyopenaudio.svg?label=PyPI" alt="PyPI version" /></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/python-3.10%2B-blue.svg?logo=python&logoColor=white" alt="Python 3.10+" /></a>
  <a href="https://pypi.org/project/pyopenaudio/"><img src="https://img.shields.io/pypi/dm/pyopenaudio?label=PyPI%20downloads" alt="PyPI downloads" /></a>
</p>

<p align="center">
  <a href="https://github.com/alphap365/OpenAudio/actions/workflows/ci.yml"><img src="https://github.com/alphap365/OpenAudio/actions/workflows/ci.yml/badge.svg" alt="CI status" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/alphap365/openaudio" alt="License" /></a>
  <a href="https://github.com/alphap365/openaudio/stargazers"><img src="https://img.shields.io/github/stars/alphap365/openaudio?style=social" alt="GitHub stars" /></a>
  <a href="https://github.com/alphap365/openaudio/commits/main"><img src="https://img.shields.io/github/last-commit/alphap365/openaudio" alt="Last commit" /></a>
  <a href="https://github.com/alphap365/openaudio/issues"><img src="https://img.shields.io/github/issues/alphap365/openaudio?label=open%20issues" alt="Open issues" /></a>
  <a href="https://github.com/alphap365/openaudio/pulls"><img src="https://img.shields.io/github/issues-pr/alphap365/openaudio?label=open%20PRs" alt="Open pull requests" /></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Windows-supported-0078D6?logo=windows&logoColor=white" alt="Windows supported" />
  <img src="https://img.shields.io/badge/Linux-supported-FCC624?logo=linux&logoColor=black" alt="Linux supported" />
  <img src="https://img.shields.io/badge/macOS-supported-999999?logo=apple&logoColor=white" alt="macOS supported" />
  <img src="https://img.shields.io/badge/Android%20(Termux)-supported-3DDC84?logo=android&logoColor=black" alt="Android Termux supported" />
  <a href="docs/README.md"><img src="https://img.shields.io/badge/Docs-Reference-8A63D2" alt="Documentation" /></a>
</p>

> 🙏 **Notice:** OpenAudio is based on and is a copy of the [radiantfalcon/OpenTunes](https://github.com/radiantfalcon/OpenTunes) codebase, updated and maintained for use as OpenAudio.

Open-source music aggregator for Spotify, YouTube, YouTube Music, SoundCloud, and Bandcamp. Search, download songs, albums, and playlists with embedded cover art and lyrics, or stream individual tracks with VLC/LibVLC. Available for Linux, Windows, macOS, and Android (Termux). 🐧🍎🪟📱

---

## 📑 Table of Contents

- [✨ Features](#-features)
- [🖼️ Screenshots](#-screenshots)
- [🚀 Installation](#-installation)
- [🎮 Usage](#-usage)
- [⌨️ CLI Reference](#-cli-reference)
- [🎧 Audio Formats and Bitrates](#-audio-formats-and-bitrates)
- [⚙️ Configuration](#-configuration)
- [📋 Requirements](#-requirements)
- [❓ FAQ](#-faq)
- [📚 Documentation](#-documentation)
- [🧑‍💻 Development](#-development)
- [📄 License](#-license)
- [💖 Contributors](#-contributors)

---

## ✨ Features

- 🔎 **Unified Search** — search your local library and Spotify/YouTube Music catalogs together; local matches are labeled, and online results can be streamed or downloaded directly.
- ⬇️ **Download anything** — tracks, albums, and playlists from Spotify, YouTube, YouTube Music, SoundCloud, and Bandcamp in MP3, FLAC, Opus, WAV, or M4A with embedded artwork and tags.
- 🎵 **Stream tab** — play local or online tracks with cover art, a clickable seek bar, synced lyrics, and a serial playback queue with previous/next, shuffle, repeat, remove, and clear controls. Queue a visible Library or Search list, or paste a playlist/album URL to queue its tracks. Local tracks use embedded cover art when available.
- 🎼 **Local music library** — scan and play local files, search tags, favorite tracks, and manage playlists and artists from **Songs**, **Playlists**, and **Artists** sub-tabs. Liked Songs is a virtual playlist backed by favorites, and custom playlists collapse by default with `+`/`-` toggles. One `.openaudio-library.sqlite3` database in the output folder stores the library and playlists.
- 🏷️ **Metadata repair** — look up missing tags online and fill only empty fields, preserving existing tags and artwork.
- ⏯️ **Download controls** — run concurrent downloads, follow active/queued counts, pause/resume the queue, or cancel queued and active downloads.
- 🎤 **Synced lyrics** — a previous/current/next preview plus an expandable full sheet that follows playback; export `.lrc` files, and transliterate non-Latin lyrics to Latin letters with **ROMANIZE**.
- 🏷️ **Metadata enrichment** — Spotify fills blank album, year, cover art, artist, duration, and ISRC — never overwriting what your source provided (toggleable).
- 🗂️ **Download workflow extras** — pass a yt-dlp cookie file, keep a persistent archive to skip already-downloaded tracks, and export multi-track downloads as `.m3u8` playlists.
- 📦 **Batch downloads** — feed a UTF-8 text file of links/queries, pick an output folder, control overwrites and concurrency.
- 📱 **Mobile mode** — a compact prompt-based interface for narrow terminals and Termux.
- 🧭 **Bun/npm package launcher** — `openaudio setup` verifies Python/FFmpeg and installs the app for you; `openaudio doctor` reports what's missing, with platform-specific fixes.
- ⚙️ **Persistent settings** — format, bitrate, lyrics, catalog, output path, library indexing, playlist saving, and startup scanning saved between runs.

---

## 🖼️ Screenshots

The full-screen interface has five tabs. Expand a section to view its screenshot
and scroll through the gallery.

<details>
<summary>⬇️ Download tab</summary>
<br />
<img src="docs/assets/download.png" alt="OpenAudio Download tab" width="100%" />
</details>

<details>
<summary>🔎 Search tab</summary>
<br />
<img src="docs/assets/search.png" alt="OpenAudio Search tab" width="100%" />
</details>

<details>
<summary>▶️ Stream tab</summary>
<br />
<img src="docs/assets/stream.png" alt="OpenAudio Stream tab with playback controls and timeline" width="100%" />
</details>

<details>
<summary>🎼 Library tab</summary>
<br />
<img src="docs/assets/library.png" alt="OpenAudio Library tab with local tracks and playlist controls" width="100%" />
</details>

<details>
<summary>⚙️ Settings tab</summary>
<br />
<img src="docs/assets/settings.png" alt="OpenAudio Settings tab" width="100%" />
</details>

---

## 🚀 Installation

OpenAudio requires Python 3.10 or newer and FFmpeg. Pick whichever route
fits your setup 👇

### 📦 Option 1: Bun/npm package launcher (easiest)

We suggest downloading and installing [Bun](https://bun.sh/) (see the
[installation guide](https://bun.sh/docs/installation)), then using it to
install the launcher:

```bash
bun add --global @alphap365/openaudio
openaudio setup
openaudio
```

With Node.js 18 or newer, you can use npm instead:

```bash
npm install --global @alphap365/openaudio
openaudio setup
openaudio
```

The launcher checks for Python 3.10+ and FFmpeg, installs `pyopenaudio` on
request, and forwards every command to the CLI. Manage the Python app with
`openaudio setup`, `openaudio update`, and `openaudio uninstall`; run
`openaudio doctor` to inspect the detected environment. See the
[package launcher guide](docs/package.md) for Bun installation, prerequisites,
all CLI flags, and publishing details.

### 🐍 Option 2: PyPI with uv

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) if it is
not already available:

```bash
uv pip install pyopenaudio
uv run openaudio
```

Install FFmpeg separately (see [Requirements](#-requirements) below).
`uv sync` creates and manages the project environment. Prefix project commands
with `uv run`; this works on Linux, macOS, and PowerShell.

### 🛠️ Option 3: Source checkout

For a source checkout, the platform setup scripts resolve required system
dependencies before installing Python packages:

```bash
git clone https://github.com/alphap365/openaudio.git
cd OpenAudio
bash scripts/setup.sh
uv run openaudio
```

On Windows, run `.\scripts\setup.bat` instead of `bash scripts/setup.sh`.

From a checkout, use `bash scripts/setup.sh` followed by `bash scripts/run.sh --help` on Linux, macOS, or Termux. On Windows, use `.\scripts\setup.bat` followed by `.\scripts\openaudio.bat --help`.

See the [script usage guide](docs/scripts.md) for the launcher and installer details.

### 📱 Android (Termux)

See the [Termux guide](docs/termux.md) for installation, storage permissions, and mobile mode.

---

## 🎮 Usage

### 🖥️ Interactive Mode

Run without arguments to open the interactive dashboard:

```bash
uv run openaudio
```

Key shortcuts inside the app:

| Key | Action |
|---|---|
| `1` | ⬇️ Download |
| `2` | 🔎 Search |
| `3` | ▶️ Stream |
| `4` | 🎼 Library |
| `5` | ⚙️ Settings |
| `Ctrl + C` | 🚪 Quit |

In **Search**, local library matches appear alongside online results and are
labeled **LOCAL**. Select a result and press **STREAM** or **DOWNLOAD**.
Streaming from Search or Library replaces the queue with the visible list
starting at the selected row. In **Stream**, enter a query or supported track
or playlist URL and press **PLAY**; use **PAUSE** and **STOP** as needed. Use
the **QUEUE** panel for previous/next, shuffle, repeat, remove, and clear
controls, or press `Shift + Left` / `Shift + Right` anywhere to change tracks.
The panel sits beside Now Playing on wide terminals and toggles between Now
Playing and the queue on narrow terminals. Playback shows the track's cover art centered
above its title, artist, and album details -
rendered at full resolution on terminals with Sixel or Kitty/iTerm graphics
support, and as half-cell blocks on other terminals. Click the timeline to
seek, focus it and press the left/right arrow keys to seek in five-second
steps, or click any line in the lyric sheet to jump to that line. When
**LYRICS** is enabled in Settings and synced lyrics are available, Stream shows
the previous, current, and next lines under the timeline; press
**SHOW FULL LYRICS** to expand the full lyric sheet, which keeps
the current line highlighted and in view as playback moves on. Non-Latin lyrics
(Gurmukhi, Devanagari, Arabic, Persian, Urdu, Hebrew, Cyrillic, Greek, Korean,
Japanese, Chinese, Thai, Tamil, Bengali, Telugu, and more) are shown in Latin
letters by default so they render in any terminal font; turn **ROMANIZE** off in
Settings to show the original script.

In **Library**, use **SCAN** to index local music in the configured
output directory. The **Songs** sub-tab plays a track or queues the visible
list, toggles favorites, adds tracks to playlists, and runs **FIX TAGS** to look
up and fill missing tags. The **Playlists** sub-tab contains **Liked Songs**
(backed by favorites) plus custom playlists; playlists collapse by default and
expand with `+`/`-` or Enter, with play, queue, rename, delete, and remove-track
actions. The **Artists** sub-tab groups tracks by artist with track and album
counts and can play or queue an artist. The database is kept in the output
folder and never deletes audio files when
library entries or playlists are changed. **Download** supports concurrent
jobs with **PAUSE/RESUME** and **CANCEL** controls.

### ⌨️ Command Line Examples

Download a Spotify playlist:

```bash
uv run openaudio "https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M"
```

Download a Spotify album in lossless FLAC:

```bash
uv run openaudio "https://open.spotify.com/album/4m2880jivSbbyEGAKfITCa" -f flac
```

Download a YouTube / YouTube Music playlist in Opus:

```bash
uv run openaudio "https://music.youtube.com/playlist?list=PL..." -f opus -q 160k
```

Search and download a song directly by name:

```bash
uv run openaudio --search "Queen Bohemian Rhapsody"
```

Download to a custom folder:

```bash
uv run openaudio "https://open.spotify.com/track/4cOdK2wGLETKBW3PvgPWqT" -o ~/Music/Rock
```

Batch download from a text file:

```bash
uv run openaudio --batch urls.txt
```

*(urls.txt can have one Spotify, YouTube, SoundCloud, or Bandcamp link, or song query per line)*

Save synced lyrics as a separate `.lrc` file:

```bash
uv run openaudio "https://open.spotify.com/track/4cOdK2wGLETKBW3PvgPWqT" --lrc
```

Stream one track without saving it:

```bash
uv run openaudio --stream "Queen Bohemian Rhapsody"
```

Run in simple mobile mode (recommended on narrow terminals / Termux):

```bash
uv run openaudio --mobile
```

Check system environment and FFmpeg installation:

```bash
uv run openaudio --check
```

### 🎧 Streaming from the CLI

The `--stream` option accepts a single-track Spotify, YouTube, or YouTube Music
URL. Playlist and album URLs are not supported for streaming. OpenAudio uses
the `python-vlc` binding plus the native LibVLC runtime; installing the VLC
desktop application provides the required runtime on Windows and macOS. Source
setup installs VLC using your platform's package manager. On Termux, playback
requires a compatible LibVLC shared library and audio output plugin; availability
depends on the Termux repository and device.
If LibVLC is installed outside the system library paths, set
`PYTHON_VLC_LIB_PATH` to its shared-library file and, if needed,
`PYTHON_VLC_MODULE_PATH` to its plugins directory before starting OpenAudio.
If LibVLC cannot be loaded, OpenAudio reports an error and normal download
features remain available.

---

## ⌨️ CLI Reference

| Flag | Short | Description | Default |
|---|---|---|---|
| `url_or_query` | | Spotify/YouTube URL or song name | Launches interactive app |
| `--format` | `-f` | Audio format: `mp3`, `flac`, `opus`, `wav`, `m4a` | `mp3` |
| `--quality`, `--bitrate` | `-q` | Audio bitrate: `320k`, `256k`, `192k`, `128k`, `best` | `320k` |
| `--output` | `-o` | Destination folder for downloads | `~/Music` |
| `--concurrency`, `--multi` | `-c` | Number of concurrent downloads (`1`–`5`) | `3` |
| `--lrc` | | Export synced `.lrc` lyrics file next to audio | `false` |
| `--no-lyrics` | | Skip fetching and embedding lyrics | Lyrics enabled |
| `--batch` | | Path to text file with links/queries | `none` |
| `--search` | | Search query to download best match | `none` |
| `--stream` | | Play one track directly without downloading it (requires VLC/LibVLC) | `false` |
| `--search-source` | | Search catalog for typed queries: `auto`, `spotify`, `ytmusic` | `auto` |
| `--no-fill-metadata` | | Do not fill missing album/year/cover from Spotify | Metadata filling enabled |
| `--cookie-file` | | Netscape-format `cookies.txt` for yt-dlp authentication/age checks | `none` |
| `--archive` | | Text archive of downloaded tracks to skip on future runs | `none` |
| `--m3u` | | Write an `.m3u8` playlist beside multi-track downloads | `false` |
| `--mobile`, `--simple` | | Simple prompt menu for mobile Termux | Auto-detected |
| `--overwrite` | | Force overwrite existing files | `false` |
| `--interactive`, `--tui` | `-i` | Force full-screen TUI | `false` |
| `--check`, `--diagnostics` | | Check system dependencies and FFmpeg | |
| `--version` | `-v` | Print version | |
| `--help` | `-h` | Show CLI help | |

---

## 🎧 Audio Formats and Bitrates

- **MP3**: Constant bitrate (`320k`, `256k`, `192k`, `128k`) with universal ID3v2.3 tags and embedded artwork. 🎶
- **FLAC**: Lossless compression with Vorbis metadata and embedded artwork. 💿
- **OPUS**: High-efficiency VBR audio (`160k`, `128k`, `96k`) with Vorbis comments. ✨
- **WAV**: Uncompressed 16-bit PCM audio. 🎛️
- **M4A / AAC**: AAC encoding (`256k`, `320k`) with MP4 metadata. 🍎

---

## ⚙️ Configuration

Settings persist across runs and are saved at:

- **Linux / Android**: `~/.config/openaudio/config.json`
- **Windows**: `%USERPROFILE%\.config\openaudio\config.json`

Example `config.json`:

```json
{
  "format": "mp3",
  "bitrate": "320k",
  "output_dir": "~/Music",
  "fetch_lyrics": true,
  "save_lrc": false,
  "embed_cover": true,
  "overwrite": false,
  "max_retries": 3,
  "rate_limit_delay": 1.2,
  "fill_missing_metadata": true,
  "search_source": "auto",
  "cookie_file": "",
  "archive_file": "",
  "save_m3u": false
}
```

`search_source` controls where typed searches look for songs: `auto`, `spotify`, or `ytmusic`. Pasted links always use their own service, and audio always comes from YouTube. With `fill_missing_metadata` enabled, Spotify fills blank album, release year, cover art and, when available, ISRC.

`cookie_file` points to a Netscape-format `cookies.txt` file used by yt-dlp for YouTube and YT Music metadata, downloads, search fallback, and streaming. `archive_file` points to a UTF-8 text file that records downloaded tracks, so later runs skip entries already in the archive even if filenames or templates change. `save_m3u` writes an `.m3u8` playlist next to multi-track downloads (also exposed as **SAVE M3U** in the Settings tab and `--m3u` on the CLI).

Custom `naming_template` values support `{title}`, `{artist}`, `{album_artist}`, `{album}`, `{year}`, `{index}`, `{index_padded}`, `{track_number}`, `{track_number_padded}`, `{total_tracks}`, `{disc_number}`, `{genre}`, `{isrc}`, and `{duration}` in seconds, with optional format specs such as `{track_number:02d}`.

You can also change these settings interactively through the Settings tab (`[5]`)
in the desktop app. The mobile Settings menu covers the basic format, output,
lyrics, and concurrency options.

---

## 📋 Requirements

- 🐍 **Python**: 3.10 or newer
- 🎬 **FFmpeg**: Required for audio conversion and metadata embedding
- 🎵 **VLC/LibVLC**: Required for the Stream tab and `--stream`; source setup installs VLC for your platform.

See the [system dependency guide](docs/system-dependencies.md) for package-specific
native dependencies, automatic setup behavior, and platform-specific commands.

Installing FFmpeg:

- **Ubuntu / Debian**: `sudo apt install ffmpeg`
- **Arch Linux**: `sudo pacman -S ffmpeg`
- **macOS**: `brew install ffmpeg`
- **Android (Termux)**: `pkg install ffmpeg`
- **Windows**: `winget install Gyan.FFmpeg`

---

## ❓ FAQ

<details>
<summary>🐍 Which Python version do I need?</summary>

Python 3.10 or newer. The package launcher checks this for you during
`openaudio setup`, and `openaudio doctor` re-checks any time. If you're
installing manually, point the launcher at a specific interpreter with
`OPEN_AUDIO_PYTHON` (see the [package launcher guide](docs/package.md)).

</details>

<details>
<summary>📦 What's the difference between the Bun/npm, PyPI, and source installs?</summary>

They all run the same app — only the installer differs:

- **Bun/npm** (`@alphap365/openaudio`) is a small Node launcher. `openaudio setup`
  verifies Python 3.10+ and FFmpeg, then installs `pyopenaudio` for you
  (via `uv tool`, with a pip fallback) and forwards every command.
- **PyPI** (`pyopenaudio`) is the Python package itself, for `uv pip` / `pip` users.
- **Source checkout** runs from a clone with `uv run`, and the setup scripts
  also resolve system dependencies (FFmpeg, VLC) for your platform.

</details>

<details>
<summary>🔧 It says FFmpeg or VLC is missing — how do I fix that?</summary>

Run `openaudio doctor` (package launcher) or `openaudio --check` to see exactly what's
missing. The source setup scripts install both for your platform; manually,
the [Requirements](#-requirements) section lists the FFmpeg install command
for each OS. If LibVLC lives outside the system library paths, set
`PYTHON_VLC_LIB_PATH` (and `PYTHON_VLC_MODULE_PATH` for plugins) before
starting OpenAudio. Missing VLC only disables streaming — downloads keep working.

</details>

<details>
<summary>🖼️ Why does the cover art look blocky in my terminal?</summary>

Cover art is rendered at full pixel resolution on terminals that support the
Sixel or Kitty/iTerm graphics protocols (recent Windows Terminal, Kitty,
WezTerm, foot, iTerm2, …). On terminals without graphics support it falls
back to colored half-cell blocks — the same information-theoretical limit
every text renderer hits there. If yours looks blocky, either switch to a
graphics-capable terminal or just squint aesthetically. 🫣

</details>

<details>
<summary>🎤 Lyrics aren't showing (or aren't synced) — what gives?</summary>

Make sure **LYRICS** is enabled in Settings (`fetch_lyrics` in config). If a
track only has unsynced lyrics, Stream shows a notice instead of an
empty sheet. Use `--lrc` to also save synced lyrics as a `.lrc` file next to
the audio, and `--no-lyrics` to skip lyrics entirely. Non-Latin scripts are
romanized by default so they render in any terminal font — turn **ROMANIZE**
off to see the original script.

</details>

<details>
<summary>🎧 Can I stream playlists or albums?</summary>

In the Stream tab, paste a supported playlist or album URL to queue its tracks
and play through them in order; queueing also works when streaming from
Search or Library. The `--stream` CLI option remains single-track only.
Playlists and albums can also be downloaded from the Download tab or command
line.

</details>

<details>
<summary>📱 Does it work on Android / Termux?</summary>

Yes! Install FFmpeg with `pkg install ffmpeg`, follow the
[Termux guide](docs/termux.md) for storage permissions, and use
`openaudio --mobile` on narrow screens (it's auto-detected). One caveat:
streaming needs a compatible LibVLC library and audio plugin, whose
availability depends on your Termux repository and device — downloads work
regardless.

</details>

<details>
<summary>💾 Where do downloads and settings go?</summary>

Downloads land in `~/Music` by default — change it with `-o`/`--output` or
`output_dir` in the config. Settings persist to
`~/.config/openaudio/config.json` (Linux/Android) or
`%USERPROFILE%\.config\openaudio\config.json` (Windows). See
[Configuration](#-configuration) above.

</details>

<details>
<summary>🔍 Search found the wrong song, or metadata looks off</summary>

Typed searches use the catalog selected by `search_source` (`auto`,
`spotify`, `ytmusic`) — switch it in Settings or with `--search-source`.
Pasted links always resolve against their own service, and audio always
comes from YouTube. If filled-in metadata (album/year/cover) looks wrong,
toggle `fill_missing_metadata` off or pass `--no-fill-metadata` to keep
exactly what the source provided.

</details>

---

## 📚 Documentation

- [Python API](docs/python-api.md) 🐍
- [Bun and npm package launcher](docs/package.md) 📦
- [Termux guide](docs/termux.md) 📱
- [Architecture](docs/architecture.md) 🏗️
- [Components](docs/components.md) 🧩
- [Repository script usage](docs/scripts.md) 🛠️
- [System dependencies](docs/system-dependencies.md) 🔩
- [Changelog](docs/CHANGELOG.md) 📝
- [Contributing](CONTRIBUTING.md) 🤝
- [Security policy](SECURITY.md) 🔒

---

## 🧑‍💻 Development

Install the Python development dependencies with [uv](https://docs.astral.sh/uv/):

```bash
uv sync --group dev
```

Install [Bun](https://bun.sh/) and Node.js 18 or newer to work on the launcher.
Install the workspace from the repository root:

```bash
bun install
```

The root `package.json` registers `.bun/` as a workspace, `bunfig.toml` points
the test runner there, and `bun.lock` tracks the workspace.

Run the checks:

```bash
uv run pytest                        # 🧪 test suite
uv run ruff check src tests          # 🧹 lint
uv run ty check                      # 🔍 type check
bun run test:launcher:bun            # 📦 launcher tests with Bun
bun run test:launcher:node           # 📦 verify Node.js compatibility
bun run pack:launcher                # 📦 create an npm tarball in dist-npm/
```

---

## 📄 License

MIT

---

## 💖 Contributors

Contributors are updated automatically:

[![Contributors](https://contrib.rocks/image?repo=alphap365/openaudio)](https://github.com/alphap365/openaudio/graphs/contributors)
