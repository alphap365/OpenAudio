[Home](../README.md) · [Install](../getting-started/installation.md) · [TUI](tui.md) · [CLI](cli.md) · [Config](configuration.md) · [FAQ](faq.md) · [Developers](../developer/architecture.md)

# Interactive TUI guide

*Five tabs, one keyboard-friendly interface.*

[Docs](../README.md) › User guide › **Interactive TUI guide**

---

Run without arguments to open the interactive dashboard:

```bash
uv run openaudio
```

## Tab shortcuts

<table width="100%" align="center">
<thead>
<tr>
<th align="center">Key</th>
<th align="center">Action</th>
</tr>
</thead>
<tbody>
<tr>
<td align="center"><kbd>1</kbd></td>
<td align="center">Download</td>
</tr>
<tr>
<td align="center"><kbd>2</kbd></td>
<td align="center">Search</td>
</tr>
<tr>
<td align="center"><kbd>3</kbd></td>
<td align="center">Stream</td>
</tr>
<tr>
<td align="center"><kbd>4</kbd></td>
<td align="center">Library</td>
</tr>
<tr>
<td align="center"><kbd>5</kbd></td>
<td align="center">Settings</td>
</tr>
<tr>
<td align="center"><kbd>Shift</kbd> + <kbd>Left</kbd> / <kbd>Shift</kbd> + <kbd>Right</kbd></td>
<td align="center">Previous / next queue track (anywhere)</td>
</tr>
<tr>
<td align="center"><kbd>Shift</kbd> + <kbd>Delete</kbd></td>
<td align="center">Delete selected playlist (Library → Playlists)</td>
</tr>
<tr>
<td align="center"><kbd>Ctrl</kbd> + <kbd>C</kbd></td>
<td align="center">Quit</td>
</tr>
</tbody>
</table>

## Download

Paste a Spotify, YouTube, YouTube Music, SoundCloud, or Bandcamp link — or type
a song name — and press **DOWNLOAD**. Tracks, albums, and playlists download
with embedded artwork, tags, and lyrics. Jobs run concurrently and can be
paused/resumed or cancelled from the tab controls.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/screenshots/download-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="../assets/screenshots/download-light.webp">
  <img width="90%" alt="OpenAudio Download tab" src="../assets/screenshots/download-dark.webp">
</picture>

## Search

Local library matches appear alongside online catalog results and are labeled
**LOCAL**. Select a result and press **STREAM** or **DOWNLOAD**. Streaming
from Search or Library replaces the queue with the visible list starting at
the selected row.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/screenshots/search-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="../assets/screenshots/search-light.webp">
  <img width="90%" alt="OpenAudio Search tab" src="../assets/screenshots/search-dark.webp">
</picture>

## Stream

Enter a query or supported track or playlist URL and press **PLAY**. The
transport button is a single dynamic control: **PLAY** when idle, **PAUSE**
while playing, **RESUME** while paused. The **STOP** button (labeled
**CANCEL** while a track is resolving) is hidden whenever nothing is playing
or loading.

Use the **QUEUE** panel for previous/next, shuffle, repeat, remove, and clear
controls. The panel sits beside Now Playing on wide terminals and toggles
between Now Playing and the queue on narrow terminals. Paste a playlist or
album URL to queue all of its tracks.

Playback shows the track's cover art centered above its title, artist, and
album details — rendered at full resolution on terminals with Sixel or
Kitty/iTerm graphics support, and as half-cell blocks on other terminals.
Click the timeline to seek, focus it and press the left/right arrow keys to
seek in five-second steps, or click any line in the lyric sheet to jump to
that line.

When **LYRICS** is enabled in Settings and synced lyrics are available, Stream
shows the previous, current, and next lines under the timeline; press
**SHOW FULL LYRICS** to expand the full lyric sheet, which keeps the current
line highlighted and in view as playback moves on. Non-Latin lyrics (Gurmukhi,
Devanagari, Arabic, Persian, Urdu, Hebrew, Cyrillic, Greek, Korean, Japanese,
Chinese, Thai, Tamil, Bengali, Telugu, and more) are shown in Latin letters by
default so they render in any terminal font; turn **ROMANIZE** off in Settings
to show the original script.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/screenshots/stream-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="../assets/screenshots/stream-light.webp">
  <img width="90%" alt="OpenAudio Stream tab with playback controls and queue" src="../assets/screenshots/stream-dark.webp">
</picture>

## Library

Use **SCAN** to index local music in the configured output directory. One
`.openaudio-library.sqlite3` database in the output folder stores tracks and
playlists; changing library entries or playlists never deletes audio files.

- **Songs** — play a track or queue the visible list, toggle favorites, add
  tracks to playlists, and run **FIX TAGS** to look up and fill missing tags.
- **Playlists** — **Liked Songs** (backed by favorites) plus custom playlists.
  Playlists collapse by default and expand with `+`/`-` or Enter, with play,
  queue, rename, delete, and remove-track actions. Search filters playlists
  by name, and new playlists are created via the name dialog.
- **Artists** — groups tracks by artist with track and album counts; play or
  queue an artist.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/screenshots/library-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="../assets/screenshots/library-light.webp">
  <img width="90%" alt="OpenAudio Library tab, Songs sub-tab" src="../assets/screenshots/library-dark.webp">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/screenshots/library-playlists-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="../assets/screenshots/library-playlists-light.webp">
  <img width="90%" alt="OpenAudio Library tab, Playlists sub-tab" src="../assets/screenshots/library-playlists-dark.webp">
</picture>

## Settings

Format, bitrate, lyrics, search catalog, output folder, library indexing,
playlist saving, and startup scanning — persisted between runs. See the
[configuration guide](configuration.md) for the underlying `config.json`.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/screenshots/settings-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="../assets/screenshots/settings-light.webp">
  <img width="90%" alt="OpenAudio Settings tab" src="../assets/screenshots/settings-dark.webp">
</picture>

---

**← Previous** [📱 Termux guide](../getting-started/termux.md) &nbsp;&nbsp;·&nbsp;&nbsp; **Next →** [⌨️ Command line guide](cli.md)

[🏠 Docs home](../README.md) · [OpenAudio](../../README.md) · [Report an issue](https://github.com/alphap365/openaudio/issues)
