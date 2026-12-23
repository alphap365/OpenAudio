<a name="top"></a>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/brand/banner-dark.webp" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/brand/banner-light.webp" />
    <img alt="OpenAudio" src="docs/assets/brand/banner-dark.webp" width="100%" />
  </picture>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/brand/logo-mark-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/brand/logo-mark-light.svg" />
    <img src="docs/assets/brand/logo-mark-dark.svg" width="26" height="26" align="absmiddle" alt="" />
  </picture>
  <strong>OpenAudio</strong> is a free, open-source music downloader and player for your terminal — search, stream, download, and organize your library. No account needed.
</p>

<p align="center">
  <a href="https://pypi.org/project/pyopenaudio/">
    <img src="https://img.shields.io/pypi/v/pyopenaudio?style=flat-square&labelColor=161B22&color=38BDF8&logo=pypi&logoColor=white" alt="PyPI version" />
  </a>
  <a href="https://www.npmjs.com/package/@alphap365/openaudio">
    <img src="https://img.shields.io/npm/v/@alphap365/openaudio?style=flat-square&labelColor=161B22&color=38BDF8&logo=npm&logoColor=white" alt="npm version" />
  </a>
  <img src="https://img.shields.io/badge/python-3.10%2B-38BDF8?style=flat-square&labelColor=161B22&logo=python&logoColor=white" alt="Python 3.10+" />
  <a href="https://github.com/alphap365/openaudio/actions/workflows/ci.yml">
    <img src="https://img.shields.io/github/actions/workflow/status/alphap365/openaudio/ci.yml?label=CI&style=flat-square&labelColor=161B22&color=38BDF8" alt="CI status" />
  </a>
  <a href="https://pypi.org/project/pyopenaudio/">
    <img src="https://img.shields.io/pypi/dm/pyopenaudio?style=flat-square&labelColor=161B22&color=38BDF8" alt="PyPI downloads" />
  </a>
  <a href="LICENSE">
    <img src="https://img.shields.io/github/license/alphap365/openaudio?style=flat-square&labelColor=161B22&color=22C55E" alt="MIT License" />
  </a>
  <a href="docs/README.md">
    <img src="https://img.shields.io/badge/Docs-Reference-38BDF8?style=flat-square&labelColor=161B22&logo=readthedocs&logoColor=white" alt="Documentation" />
  </a>
</p>

<table align="center">
<thead>
<tr>
<th align="center" colspan="4">Available On</th>
</tr>
</thead>
<tbody>
<tr>
<td align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/platforms/windows-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/platforms/windows-light.svg" /><img src="docs/assets/platforms/windows-dark.svg" alt="Available on Windows" width="158" height="56" /></picture></td>
<td align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/platforms/linux-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/platforms/linux-light.svg" /><img src="docs/assets/platforms/linux-dark.svg" alt="Available on Linux" width="140" height="56" /></picture></td>
<td align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/platforms/macos-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/platforms/macos-light.svg" /><img src="docs/assets/platforms/macos-dark.svg" alt="Available on macOS" width="148" height="56" /></picture></td>
<td align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/platforms/android-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/platforms/android-light.svg" /><img src="docs/assets/platforms/android-dark.svg" alt="Available on Android and Termux" width="230" height="56" /></picture></td>
</tr>
</tbody>
</table>

<p align="center">
  <a href="#quick-start"><b>Quick start</b></a> &nbsp;·&nbsp;
  <a href="#features"><b>Features</b></a> &nbsp;·&nbsp;
  <a href="#sources"><b>Sources</b></a> &nbsp;·&nbsp;
  <a href="#screenshots"><b>Screenshots</b></a> &nbsp;·&nbsp;
  <a href="#documentation"><b>Documentation</b></a> &nbsp;·&nbsp;
  <a href="#architecture"><b>Architecture</b></a> &nbsp;·&nbsp;
  <a href="#development"><b>Development</b></a>
</p>

<p align="center">
  <img src="docs/assets/demo/full-tour.gif" alt="Animated tour of the OpenAudio Download, Search, Stream, Library, and Settings tabs" width="880" />
</p>

<p align="center">
  <sub><b>Five tabs, one terminal:</b> Download · Search · Stream · Library · Settings — jump anywhere with <kbd>1</kbd>–<kbd>5</kbd>, quit with <kbd>Ctrl</kbd>+<kbd>C</kbd></sub>
</p>

> [!NOTE]
> OpenAudio is based on and is a copy of the [radiantfalcon/OpenTunes](https://github.com/radiantfalcon/OpenTunes) codebase, updated and maintained for use as OpenAudio.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/brand/divider-dark.webp" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/brand/divider-light.webp" />
    <img alt="" src="docs/assets/brand/divider-dark.webp" width="100%" />
  </picture>
</p>

<a name="quick-start"></a>

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/download-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/download-light.svg" /><img src="docs/assets/icons/download-dark.svg" width="32" height="32" align="absmiddle" alt="" /></picture> Quick start

<p align="center">
  <strong>All you need is Python 3.10+ and FFmpeg.</strong><br />
  <sub>FFmpeg converts and tags audio; VLC/LibVLC is only required for streaming.</sub>
</p>

<table width="100%" align="center">
<thead>
<tr>
<th align="center">Bun launcher <sub>(recommended)</sub></th>
<th align="center">PyPI with uv</th>
</tr>
</thead>
<tbody>
<tr>
<td align="center"><code>bun add --global @alphap365/openaudio</code><br /><code>openaudio setup</code><br /><code>openaudio</code></td>
<td align="center"><code>uv tool install pyopenaudio</code><br /><code>openaudio</code></td>
</tr>
</tbody>
</table>

<p align="center">
  <sub>Using npm? <code>npm install --global @alphap365/openaudio</code> works with Node.js 18+. From a checkout, see the <a href="docs/getting-started/installation.md">Installation guide</a> and the <a href="docs/getting-started/termux.md">Termux guide</a>.</sub>
</p>

```bash
openaudio                                  # open the five-tab TUI
openaudio "https://open.spotify.com/..."   # download a track, album, or playlist
openaudio --stream "Artist - Song"         # stream without saving
openaudio --batch urls.txt                 # batch-download links or queries
```

<p align="center">
  <kbd>1</kbd> Download &nbsp;·&nbsp; <kbd>2</kbd> Search &nbsp;·&nbsp; <kbd>3</kbd> Stream &nbsp;·&nbsp; <kbd>4</kbd> Library &nbsp;·&nbsp; <kbd>5</kbd> Settings
</p>

> [!TIP]
> New here? Start with the [Interactive TUI guide](docs/user-guide/tui.md), browse every flag in the [Command line guide](docs/user-guide/cli.md), and tune your setup in [Configuration](docs/user-guide/configuration.md).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/brand/divider-dark.webp" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/brand/divider-light.webp" />
    <img alt="" src="docs/assets/brand/divider-dark.webp" width="100%" />
  </picture>
</p>

<a name="features"></a>

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/music-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/music-light.svg" /><img src="docs/assets/icons/music-dark.svg" width="32" height="32" align="absmiddle" alt="" /></picture> Features

<table width="100%" align="center">
<thead>
<tr>
<th align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/search-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/search-light.svg" /><img src="docs/assets/icons/search-dark.svg" width="28" height="28" alt="" /></picture><br /><strong>Unified search</strong><br /><sub>Local and online results in one labeled list — stream or download any hit.</sub></th>
<th align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/download-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/download-light.svg" /><img src="docs/assets/icons/download-dark.svg" width="28" height="28" alt="" /></picture><br /><strong>Download anything</strong><br /><sub>Tracks, albums, and playlists in MP3, FLAC, Opus, WAV, or M4A with tags, artwork, and concurrent jobs.</sub></th>
<th align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/play-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/play-light.svg" /><img src="docs/assets/icons/play-dark.svg" width="28" height="28" alt="" /></picture><br /><strong>Stream &amp; queue</strong><br /><sub>Dynamic PLAY/PAUSE/RESUME, STOP, cover art, seek bar, shuffle/repeat, and a full queue.</sub></th>
<th align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/disc-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/disc-light.svg" /><img src="docs/assets/icons/disc-dark.svg" width="28" height="28" alt="" /></picture><br /><strong>Local library</strong><br /><sub>Songs, Playlists, and Artists with favorites, playlist tools, and metadata repair in SQLite.</sub></th>
</tr>
</thead>
<tbody>
<tr>
<td align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/mic-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/mic-light.svg" /><img src="docs/assets/icons/mic-dark.svg" width="28" height="28" alt="" /></picture><br /><strong>Synced lyrics</strong><br /><sub>A following lyric sheet, click-to-seek lines, <code>.lrc</code> export, and romanization for non-Latin scripts.</sub></td>
<td align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/music-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/music-light.svg" /><img src="docs/assets/icons/music-dark.svg" width="28" height="28" alt="" /></picture><br /><strong>Metadata enrichment</strong><br /><sub>Spotify fills blank album, year, cover, and ISRC without overwriting source data.</sub></td>
<td align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/list-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/list-light.svg" /><img src="docs/assets/icons/list-dark.svg" width="28" height="28" alt="" /></picture><br /><strong>Workflow extras</strong><br /><sub>Batch downloads, yt-dlp cookie files, persistent archive, <code>.m3u8</code> export, and tileable settings.</sub></td>
<td align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/smartphone-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/smartphone-light.svg" /><img src="docs/assets/icons/smartphone-dark.svg" width="28" height="28" alt="" /></picture><br /><strong>Mobile ready</strong><br /><sub>Compact mobile mode for narrow terminals and Termux; settings persist between runs.</sub></td>
</tr>
</tbody>
</table>

<p align="center">
  <sub><b>Formats</b> MP3 · FLAC · Opus · WAV · M4A &nbsp;·&nbsp; <b>Platforms</b> Windows · Linux · macOS · Android/Termux &nbsp;·&nbsp; <b>Interfaces</b> TUI · CLI · Mobile</sub>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/brand/divider-dark.webp" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/brand/divider-light.webp" />
    <img alt="" src="docs/assets/brand/divider-dark.webp" width="100%" />
  </picture>
</p>

<a name="sources"></a>

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/list-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/list-light.svg" /><img src="docs/assets/icons/list-dark.svg" width="32" height="32" align="absmiddle" alt="" /></picture> Supported sources

<table width="100%" align="center">
<thead>
<tr>
<th align="center">Service</th>
<th align="center">Search</th>
<th align="center">Stream</th>
<th align="center">Download</th>
<th align="center">Metadata</th>
</tr>
</thead>
<tbody>
<tr>
<td align="center"><strong>Spotify</strong></td>
<td align="center">✓</td>
<td align="center">✓</td>
<td align="center">✓</td>
<td align="center">✓</td>
</tr>
<tr>
<td align="center"><strong>YouTube Music</strong></td>
<td align="center">✓</td>
<td align="center">✓</td>
<td align="center">✓</td>
<td align="center">✓</td>
</tr>
<tr>
<td align="center"><strong>YouTube</strong></td>
<td align="center">—</td>
<td align="center">✓</td>
<td align="center">✓</td>
<td align="center">—</td>
</tr>
<tr>
<td align="center"><strong>SoundCloud</strong></td>
<td align="center">—</td>
<td align="center">✓</td>
<td align="center">✓</td>
<td align="center">✓</td>
</tr>
<tr>
<td align="center"><strong>Bandcamp</strong></td>
<td align="center">—</td>
<td align="center">✓</td>
<td align="center">✓</td>
<td align="center">✓</td>
</tr>
</tbody>
</table>

<p align="center">
  <sub>Spotify and YouTube Music provide search and rich metadata; every audio file is fetched through yt-dlp. Explicit YouTube, SoundCloud, and Bandcamp links resolve directly.</sub>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/brand/divider-dark.webp" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/brand/divider-light.webp" />
    <img alt="" src="docs/assets/brand/divider-dark.webp" width="100%" />
  </picture>
</p>

<a name="screenshots"></a>

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/play-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/play-light.svg" /><img src="docs/assets/icons/play-dark.svg" width="32" height="32" align="absmiddle" alt="" /></picture> Screenshot tour

<p align="center">
  <sub>Captioned cards from the live TUI — every tab is covered in the <a href="docs/user-guide/tui.md">Interactive TUI guide</a>.</sub>
</p>

<p align="center">
  <img src="docs/assets/cards/download.webp" alt="Download tab: paste a link and keep the song" width="49%" />
  <img src="docs/assets/cards/search.webp" alt="Search tab: local and online results in one list" width="49%" />
</p>

<p align="center">
  <img src="docs/assets/cards/stream.webp" alt="Stream tab: cover art, synced lyrics, seek bar, and playback queue" width="49%" />
  <img src="docs/assets/cards/library.webp" alt="Library tab: Songs, Playlists, and Artists" width="49%" />
</p>

<p align="center">
  <img src="docs/assets/cards/library-playlists.webp" alt="Library playlists view" width="49%" />
  <img src="docs/assets/cards/settings.webp" alt="Settings tab: persistent configuration" width="49%" />
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/brand/divider-dark.webp" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/brand/divider-light.webp" />
    <img alt="" src="docs/assets/brand/divider-dark.webp" width="100%" />
  </picture>
</p>

<a name="documentation"></a>

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/layout-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/layout-light.svg" /><img src="docs/assets/icons/layout-dark.svg" width="32" height="32" align="absmiddle" alt="" /></picture> Documentation

<p align="center">
  <a href="docs/README.md"><strong>Documentation home</strong></a> — the full guide map, navigation, and architecture overview.<br />
  <sub>Every guide is listed below and linked from the <a href="docs/README.md">docs index</a>.</sub>
</p>

### <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/download-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/download-light.svg" /><img src="docs/assets/icons/download-dark.svg" width="22" height="22" align="absmiddle" alt="" /></picture> Getting started

<table width="100%" align="center">
<thead>
<tr>
<th align="center"></th>
<th align="center">Guide</th>
<th align="center">What you'll find</th>
</tr>
</thead>
<tbody>
<tr>
<td align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/layout-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/layout-light.svg" /><img src="docs/assets/icons/layout-dark.svg" width="20" height="20" alt="" /></picture></td>
<td align="center"><a href="docs/README.md"><strong>Documentation home</strong></a></td>
<td align="center">The map of every guide, with quick paths for new users and developers.</td>
</tr>
<tr>
<td align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/download-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/download-light.svg" /><img src="docs/assets/icons/download-dark.svg" width="20" height="20" alt="" /></picture></td>
<td align="center"><a href="docs/getting-started/installation.md"><strong>Installation</strong></a></td>
<td align="center">Three routes from zero to music: Bun/npm launcher, uv/PyPI, and source checkout.</td>
</tr>
<tr>
<td align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/smartphone-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/smartphone-light.svg" /><img src="docs/assets/icons/smartphone-dark.svg" width="20" height="20" alt="" /></picture></td>
<td align="center"><a href="docs/getting-started/termux.md"><strong>Termux guide</strong></a></td>
<td align="center">Install on Android, share music storage, and troubleshoot LibVLC playback.</td>
</tr>
</tbody>
</table>

### <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/layout-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/layout-light.svg" /><img src="docs/assets/icons/layout-dark.svg" width="22" height="22" align="absmiddle" alt="" /></picture> User guide

<table width="100%" align="center">
<thead>
<tr>
<th align="center"></th>
<th align="center">Guide</th>
<th align="center">What you'll find</th>
</tr>
</thead>
<tbody>
<tr>
<td align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/layout-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/layout-light.svg" /><img src="docs/assets/icons/layout-dark.svg" width="20" height="20" alt="" /></picture></td>
<td align="center"><a href="docs/user-guide/tui.md"><strong>Interactive TUI guide</strong></a></td>
<td align="center">Every tab, keyboard shortcut, playback and queue control, lyrics, and library workflow.</td>
</tr>
<tr>
<td align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/terminal-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/terminal-light.svg" /><img src="docs/assets/icons/terminal-dark.svg" width="20" height="20" alt="" /></picture></td>
<td align="center"><a href="docs/user-guide/cli.md"><strong>Command line guide</strong></a></td>
<td align="center">Flags, examples, streaming from the shell, formats, bitrates, and batch runs.</td>
</tr>
<tr>
<td align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/sliders-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/sliders-light.svg" /><img src="docs/assets/icons/sliders-dark.svg" width="20" height="20" alt="" /></picture></td>
<td align="center"><a href="docs/user-guide/configuration.md"><strong>Configuration</strong></a></td>
<td align="center">Settings file locations, every option, defaults, and persistent preferences.</td>
</tr>
<tr>
<td align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/help-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/help-light.svg" /><img src="docs/assets/icons/help-dark.svg" width="20" height="20" alt="" /></picture></td>
<td align="center"><a href="docs/user-guide/faq.md"><strong>Frequently asked questions</strong></a></td>
<td align="center">Quick answers about requirements, downloads, streaming, metadata, and troubleshooting.</td>
</tr>
</tbody>
</table>

### <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/code-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/code-light.svg" /><img src="docs/assets/icons/code-dark.svg" width="22" height="22" align="absmiddle" alt="" /></picture> Developer

<table width="100%" align="center">
<thead>
<tr>
<th align="center"></th>
<th align="center">Guide</th>
<th align="center">What you'll find</th>
</tr>
</thead>
<tbody>
<tr>
<td align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/layers-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/layers-light.svg" /><img src="docs/assets/icons/layers-dark.svg" width="20" height="20" alt="" /></picture></td>
<td align="center"><a href="docs/developer/architecture.md"><strong>Architecture</strong></a></td>
<td align="center">How a query becomes tagged audio, from resolution and matching to streaming and storage.</td>
</tr>
<tr>
<td align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/grid-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/grid-light.svg" /><img src="docs/assets/icons/grid-dark.svg" width="20" height="20" alt="" /></picture></td>
<td align="center"><a href="docs/developer/components.md"><strong>Components</strong></a></td>
<td align="center">Module-by-module map of the core, UI, and utility layers.</td>
</tr>
<tr>
<td align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/code-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/code-light.svg" /><img src="docs/assets/icons/code-dark.svg" width="20" height="20" alt="" /></picture></td>
<td align="center"><a href="docs/developer/python-api.md"><strong>Python API</strong></a></td>
<td align="center">Use the pipeline, models, and helper classes directly in your own scripts.</td>
</tr>
<tr>
<td align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/package-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/package-light.svg" /><img src="docs/assets/icons/package-dark.svg" width="20" height="20" alt="" /></picture></td>
<td align="center"><a href="docs/developer/package.md"><strong>Bun and npm package launcher</strong></a></td>
<td align="center">Install, update, and inspect the launcher, plus flags and publishing notes.</td>
</tr>
<tr>
<td align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/file-code-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/file-code-light.svg" /><img src="docs/assets/icons/file-code-dark.svg" width="20" height="20" alt="" /></picture></td>
<td align="center"><a href="docs/developer/scripts.md"><strong>Repository script usage</strong></a></td>
<td align="center">Setup and run wrappers for Linux, macOS, Termux, and Windows PowerShell.</td>
</tr>
<tr>
<td align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/wrench-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/wrench-light.svg" /><img src="docs/assets/icons/wrench-dark.svg" width="20" height="20" alt="" /></picture></td>
<td align="center"><a href="docs/developer/system-dependencies.md"><strong>System dependencies</strong></a></td>
<td align="center">Native packages, FFmpeg/VLC setup, and platform-specific install commands.</td>
</tr>
</tbody>
</table>

### <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/heart-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/heart-light.svg" /><img src="docs/assets/icons/heart-dark.svg" width="22" height="22" align="absmiddle" alt="" /></picture> Project & community

<table width="100%" align="center">
<thead>
<tr>
<th align="center"></th>
<th align="center">Guide</th>
<th align="center">What you'll find</th>
</tr>
</thead>
<tbody>
<tr>
<td align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/newspaper-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/newspaper-light.svg" /><img src="docs/assets/icons/newspaper-dark.svg" width="20" height="20" alt="" /></picture></td>
<td align="center"><a href="docs/CHANGELOG.md"><strong>Changelog</strong></a></td>
<td align="center">Every release and Unreleased change, grouped by Added, Changed, and Fixed.</td>
</tr>
<tr>
<td align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/grid-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/grid-light.svg" /><img src="docs/assets/icons/grid-dark.svg" width="20" height="20" alt="" /></picture></td>
<td align="center"><a href="docs/assets/PALETTE.md"><strong>Asset palette &amp; inventory</strong></a></td>
<td align="center">Design tokens, screenshot notes, and the complete generated-imagery inventory.</td>
</tr>
<tr>
<td align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/heart-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/heart-light.svg" /><img src="docs/assets/icons/heart-dark.svg" width="20" height="20" alt="" /></picture></td>
<td align="center"><a href="CONTRIBUTING.md"><strong>Contributing</strong></a></td>
<td align="center">Development setup, checks, pull request guidance, and repository conventions.</td>
</tr>
<tr>
<td align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/shield-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/shield-light.svg" /><img src="docs/assets/icons/shield-dark.svg" width="20" height="20" alt="" /></picture></td>
<td align="center"><a href="SECURITY.md"><strong>Security policy</strong></a></td>
<td align="center">How to report vulnerabilities and what is in scope.</td>
</tr>
<tr>
<td align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/list-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/list-light.svg" /><img src="docs/assets/icons/list-dark.svg" width="20" height="20" alt="" /></picture></td>
<td align="center"><a href="LICENSE"><strong>License</strong></a></td>
<td align="center">MIT License — free to use, modify, and share.</td>
</tr>
</tbody>
</table>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/brand/divider-dark.webp" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/brand/divider-light.webp" />
    <img alt="" src="docs/assets/brand/divider-dark.webp" width="100%" />
  </picture>
</p>

<a name="architecture"></a>

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/layers-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/layers-light.svg" /><img src="docs/assets/icons/layers-dark.svg" width="32" height="32" align="absmiddle" alt="" /></picture> Architecture

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/diagrams/architecture-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/diagrams/architecture-light.svg" />
    <img alt="OpenAudio architecture: input, resolve, match and enrich, then download, stream, and library" src="docs/assets/diagrams/architecture-dark.svg" width="88%" />
  </picture>
</p>

<table width="100%" align="center">
<thead>
<tr>
<th align="center">Stage</th>
<th align="center">What happens</th>
</tr>
</thead>
<tbody>
<tr>
<td align="center"><strong>Resolve</strong></td>
<td align="center">Spotify, YouTube, YouTube Music, SoundCloud, and Bandcamp links or plain queries become <code>TrackMetadata</code>.</td>
</tr>
<tr>
<td align="center"><strong>Match &amp; enrich</strong></td>
<td align="center">Authoritative sources are preferred, candidates are ranked, and Spotify fills blank metadata without overwriting source values.</td>
</tr>
<tr>
<td align="center"><strong>Download</strong></td>
<td align="center">yt-dlp and FFmpeg produce tagged MP3, FLAC, Opus, WAV, or M4A files with retries, fallback candidates, artwork, lyrics, and optional <code>.m3u8</code>.</td>
</tr>
<tr>
<td align="center"><strong>Stream &amp; library</strong></td>
<td align="center">VLC plays ranked candidates with queue and lyric controls; SQLite indexes local tracks, playlists, favorites, and artists.</td>
</tr>
</tbody>
</table>

<p align="center">
  <sub>Go deeper: <a href="docs/developer/architecture.md"><b>Architecture</b></a> &nbsp;·&nbsp; <a href="docs/developer/components.md"><b>Components</b></a> &nbsp;·&nbsp; <a href="docs/developer/python-api.md"><b>Python API</b></a></sub>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/brand/divider-dark.webp" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/brand/divider-light.webp" />
    <img alt="" src="docs/assets/brand/divider-dark.webp" width="100%" />
  </picture>
</p>

<a name="development"></a>

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/terminal-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/terminal-light.svg" /><img src="docs/assets/icons/terminal-dark.svg" width="32" height="32" align="absmiddle" alt="" /></picture> Development

<p align="center">
  <sub>Run from a checkout with <a href="docs/developer/scripts.md">repository scripts</a> or <code>uv</code>.</sub>
</p>

```bash
uv sync --group dev                   # Python dev environment
bun install                           # launcher workspace (Bun + Node.js)
uv run pytest                         # Python test suite
uv run ruff check src tests           # lint
uv run ty check                       # type check
bun run test:launcher:bun             # launcher tests (Bun)
bun run test:launcher:node            # launcher tests (Node.js)
```

> [!NOTE]
> Screenshots, icons, cards, diagrams, and brand assets regenerate from seeded real track metadata and cached cover art with `scripts/capture_assets.py`; see the [asset palette & inventory](docs/assets/PALETTE.md). Read [Contributing](CONTRIBUTING.md) before opening a PR and check [system dependencies](docs/developer/system-dependencies.md) on a new platform.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/brand/divider-dark.webp" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/brand/divider-light.webp" />
    <img alt="" src="docs/assets/brand/divider-dark.webp" width="100%" />
  </picture>
</p>

<a name="credits"></a>

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/icons/heart-dark.svg" /><source media="(prefers-color-scheme: light)" srcset="docs/assets/icons/heart-light.svg" /><img src="docs/assets/icons/heart-dark.svg" width="32" height="32" align="absmiddle" alt="" /></picture> License & credits

<p align="center">
  <strong>OpenAudio</strong> is free and open source under the <a href="LICENSE"><strong>MIT License</strong></a>.<br />
  <sub>Built on <a href="https://github.com/radiantfalcon/OpenTunes">OpenTunes</a> by radiantfalcon. Made for everyone who still wants to own their music.</sub>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/brand/logo-mark-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/brand/logo-mark-light.svg" />
    <img alt="OpenAudio logo" src="docs/assets/brand/logo-mark-dark.svg" width="64" />
  </picture>
</p>

<p align="center">
  <a href="https://github.com/alphap365/openaudio/graphs/contributors"><img src="https://contrib.rocks/image?repo=alphap365/openaudio" alt="OpenAudio contributors" /></a>
</p>

<p align="center">
  <a href="https://github.com/alphap365/openaudio/issues"><b>Report an issue</b></a> &nbsp;·&nbsp;
  <a href="https://github.com/alphap365/openaudio/releases"><b>Releases</b></a> &nbsp;·&nbsp;
  <a href="#top"><b>Back to top ↑</b></a>
</p>
