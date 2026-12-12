<img width="828" height="294" alt="openaudio" src="docs/assets/banner.webp" />

> **Notice:** OpenAudio is based on and is a copy of the [radiantfalcon/OpenTunes](https://github.com/radiantfalcon/OpenTunes) codebase, updated and maintained for use as OpenAudio.

Open-source music aggregator for Spotify, YouTube, and YouTube Music. Search, download songs, albums, and playlists with embedded cover art and lyrics, or stream individual tracks with VLC/LibVLC. Available for Linux, Windows, macOS, and Android (Termux).

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg?logo=python&logoColor=white)](https://www.python.org/)
[![License](https://img.shields.io/github/license/alphap365/openaudio)](LICENSE)
[![GitHub stars](https://img.shields.io/github/stars/alphap365/openaudio?style=social)](https://github.com/alphap365/openaudio/stargazers)
[![Last commit](https://img.shields.io/github/last-commit/alphap365/openaudio)](https://github.com/alphap365/openaudio/commits/main)
[![PyPI](https://img.shields.io/pypi/v/pyopenaudio.svg?label=PyPI)](https://pypi.org/project/pyopenaudio/)
[![npm](https://img.shields.io/npm/v/@alphap365/openaudio.svg?label=npm)](https://www.npmjs.com/package/@alphap365/openaudio)
[![CI](https://github.com/alphap365/OpenAudio/actions/workflows/ci.yml/badge.svg)](https://github.com/alphap365/OpenAudio/actions/workflows/ci.yml)
[![Docs](https://img.shields.io/badge/Docs-Reference-8A63D2)](docs/README.md)
---

### Documentation

- [Python API](docs/python-api.md)
- [npm launcher](docs/npm.md)
- [Termux guide](docs/termux.md)
- [Architecture](docs/architecture.md)
- [Components](docs/components.md)
- [Repository script usage](docs/scripts.md)
- [System dependencies](docs/system-dependencies.md)
- [Changelog](docs/CHANGELOG.md)
- [Contributing](CONTRIBUTING.md)
- [Security policy](SECURITY.md)

---

### Screenshots

The full-screen interface has four tabs. Expand a section to view its screenshot
and scroll through the gallery.

<details>
<summary>Download tab</summary>
<br />
<img src="docs/assets/Download.png" alt="OpenAudio Download tab" width="100%" />
</details>

<details>
<summary>Search &amp; Discover tab</summary>
<br />
<img src="docs/assets/Search.png" alt="OpenAudio Search and Discover tab" width="100%" />
</details>

<details>
<summary>Stream tab</summary>
<br />
<img src="docs/assets/Stream.png" alt="OpenAudio Stream tab with playback controls and timeline" width="100%" />
</details>

<details>
<summary>Settings tab</summary>
<br />
<img src="docs/assets/Settings.png" alt="OpenAudio Settings tab" width="100%" />
</details>

---

### Installation

OpenAudio requires Python 3.10 or newer and FFmpeg. For a source checkout, the
platform setup scripts resolve required system dependencies before installing
Python packages:

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) if it is
not already available, then clone the project and run the matching setup:

```bash
git clone https://github.com/alphap365/openaudio.git
cd OpenAudio
bash scripts/setup.sh
uv run openaudio
```

On Windows, run `.\scripts\setup.bat` instead of `bash scripts/setup.sh`.
For direct PyPI installation, install FFmpeg separately:

```bash
uv pip install pyopenaudio
uv run openaudio
```
`uv sync` creates and manages the project environment. Prefix project commands
with `uv run`; this works on Linux, macOS, and PowerShell.

#### npm launcher

With Node.js 18 or newer, the npm launcher can install and run the Python app
for you. It checks for Python 3.10+ and FFmpeg, installs `pyopenaudio` on
request, and forwards every command to the CLI:

```bash
npm install --global @alphap365/openaudio
openaudio setup
openaudio
```

Run `openaudio doctor` to inspect the detected environment. See the
[npm launcher guide](docs/npm.md) for prerequisites, launcher commands, and
publishing details.

#### Android (Termux)
See the [Termux guide](docs/termux.md) for installation, storage permissions, and mobile mode.

### Repository scripts

From a checkout, use `bash scripts/setup.sh` followed by `bash scripts/run.sh --help` on Linux, macOS, or Termux. On Windows, use `.\scripts\setup.bat` followed by `.\scripts\openaudio.bat --help`.

See the [script usage guide](docs/scripts.md) for the launcher and installer details.

---

### How to Use

#### 1. Interactive Mode
Run without arguments to open the interactive dashboard:
```bash
uv run openaudio
```
Key shortcuts inside the app:
- `1` : Download tab
- `2` : Live Search & Discover tab (searches live as you type)
- `3` : Stream tab (single-track playback; click the timeline or focus it and use arrow keys to seek)
- `4` : Settings tab (formats, bitrates, lyrics, search catalog, output path)
- `Ctrl + C` : Quit

In **Search & Discover**, select a result and press **STREAM** to play it
without re-entering the track. In the **Stream** tab, enter a query or track
URL and press **PLAY**; use **PAUSE** and **STOP** as needed. Click the
timeline to seek, or focus it and press the left/right arrow keys to seek in
five-second steps. When **LYRICS** is enabled in Settings and synced lyrics are
available, the Stream tab shows the previous, current, and next lines under the
timeline; press **SHOW FULL LYRICS** to expand the full lyric sheet, which keeps
the current line highlighted and in view as playback moves on. Non-Latin lyrics
(Gurmukhi, Devanagari, Arabic, Persian, Urdu, Hebrew, Cyrillic, Greek, Korean,
Japanese, Chinese, Thai, Tamil, Bengali, Telugu, and more) are shown in Latin
letters by default so they render in any terminal font; turn **ROMANIZE** off in
Settings to show the original script.

#### 2. Command Line Examples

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
*(urls.txt can have one Spotify link, YouTube link, or song query per line)*

Save synced lyrics as a separate `.lrc` file:
```bash
uv run openaudio "https://open.spotify.com/track/4cOdK2wGLETKBW3PvgPWqT" --lrc
```

Run in simple mobile mode (recommended on narrow terminals / Termux):
```bash
uv run openaudio --mobile
```

Check system environment and FFmpeg installation:
```bash
uv run openaudio --check
```

---

### CLI Reference

| Flag | Short | Description | Default |
|---|---|---|---|
| `url_or_query` | | Spotify/YouTube URL or song name | Launches interactive app |
| `--format` | `-f` | Audio format: `mp3`, `flac`, `opus`, `wav`, `m4a` | `mp3` |
| `--quality` | `-q` | Audio bitrate: `320k`, `256k`, `192k`, `128k`, `best` | `320k` |
| `--output` | `-o` | Destination folder for downloads | `~/Music` |
| `--lrc` | | Export synced `.lrc` lyrics file next to audio | `false` |
| `--no-lyrics` | | Skip fetching and embedding lyrics | `false` |
| `--batch` | | Path to text file with links/queries | `none` |
| `--search` | | Search query to download best match | `none` |
| `--stream` | | Play one track directly without downloading it (requires VLC/LibVLC) | `false` |
| `--search-source` | | Search catalog for typed queries: `auto`, `spotify`, `ytmusic` | `auto` |
| `--no-fill-metadata` | | Do not fill missing album/year/cover from Spotify | `false` |
| `--mobile` | | Simple prompt menu for mobile Termux | Auto-detected |
| `--overwrite` | | Force overwrite existing files | `false` |
| `--interactive`| `-i` | Force full-screen TUI | `false` |
| `--check` | | Check system dependencies and FFmpeg | |
| `--version` | `-v` | Print version | |

---

### Audio Formats & Bitrates

- **MP3**: Constant bitrate (`320k`, `256k`, `192k`, `128k`) with universal ID3v2.3 tags and embedded artwork.
- **FLAC**: Lossless compression with Vorbis metadata and embedded artwork.
- **OPUS**: High-efficiency VBR audio (`160k`, `128k`, `96k`) with Vorbis comments.
- **WAV**: Uncompressed 16-bit PCM audio.
- **M4A / AAC**: AAC encoding (`256k`, `320k`) with MP4 metadata.

---

### Configuration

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
  "search_source": "auto"
}
```

`search_source` controls where typed searches look for songs: `auto`, `spotify`, or `ytmusic`. Pasted links always use their own service, and audio always comes from YouTube. With `fill_missing_metadata` enabled, Spotify fills blank album, release year, cover art and, when available, ISRC.

You can also change these settings interactively through the Settings tab (`[4]`)
in the desktop app. The mobile Settings menu covers the basic format, output,
lyrics, and concurrency options.

---

### Requirements

- **Python**: 3.10 or newer
- **FFmpeg**: Required for audio conversion and metadata embedding
- **VLC/LibVLC**: Required for the Stream tab and `--stream`; source setup installs VLC for your platform.

See the [system dependency guide](docs/system-dependencies.md) for package-specific
native dependencies, automatic setup behavior, and platform-specific commands.

Stream one track without saving it:
```bash
uv run openaudio --stream "Queen Bohemian Rhapsody"
```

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

Installing FFmpeg:
- **Ubuntu / Debian**: `sudo apt install ffmpeg`
- **Arch Linux**: `sudo pacman -S ffmpeg`
- **macOS**: `brew install ffmpeg`
- **Android (Termux)**: `pkg install ffmpeg`
- **Windows**: `winget install Gyan.FFmpeg`

---

### Development

Install the development dependencies with [uv](https://docs.astral.sh/uv/):
```bash
uv sync --group dev
```

Run the test suite with:
```bash
uv run pytest
```

---

### License

MIT

---

### Contributors

Contributors are updated automatically:

[![Contributors](https://contrib.rocks/image?repo=alphap365/openaudio)](https://github.com/alphap365/openaudio/graphs/contributors)
