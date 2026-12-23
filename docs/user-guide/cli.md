[Home](../README.md) · [Install](../getting-started/installation.md) · [TUI](tui.md) · [CLI](cli.md) · [Config](configuration.md) · [FAQ](faq.md) · [Developers](../developer/architecture.md)

# Command line guide

*Every download and stream, one command away.*

[Docs](../README.md) › User guide › **Command line guide**

---

Run without arguments to open the interactive dashboard:

```bash
uv run openaudio
```

Use a URL or query argument to download directly, or one of the flags below.

## Examples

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

## Streaming from the CLI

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

## CLI reference

<table width="100%" align="center">
<thead>
<tr>
<th align="center">Flag</th>
<th align="center">Short</th>
<th align="center">Description</th>
<th align="center">Default</th>
</tr>
</thead>
<tbody>
<tr>
<td align="center"><code>url_or_query</code></td>
<td align="center"></td>
<td align="center">Spotify/YouTube URL or song name</td>
<td align="center">Launches interactive app</td>
</tr>
<tr>
<td align="center"><code>--format</code></td>
<td align="center"><code>-f</code></td>
<td align="center">Audio format: <code>mp3</code>, <code>flac</code>, <code>opus</code>, <code>wav</code>, <code>m4a</code></td>
<td align="center"><code>mp3</code></td>
</tr>
<tr>
<td align="center"><code>--quality</code>, <code>--bitrate</code></td>
<td align="center"><code>-q</code></td>
<td align="center">Audio bitrate: <code>320k</code>, <code>256k</code>, <code>192k</code>, <code>128k</code>, <code>best</code></td>
<td align="center"><code>320k</code></td>
</tr>
<tr>
<td align="center"><code>--output</code></td>
<td align="center"><code>-o</code></td>
<td align="center">Destination folder for downloads</td>
<td align="center"><code>~/Music</code></td>
</tr>
<tr>
<td align="center"><code>--concurrency</code>, <code>--multi</code></td>
<td align="center"><code>-c</code></td>
<td align="center">Number of concurrent downloads (<code>1</code>–<code>5</code>)</td>
<td align="center"><code>3</code></td>
</tr>
<tr>
<td align="center"><code>--lrc</code></td>
<td align="center"></td>
<td align="center">Export synced <code>.lrc</code> lyrics file next to audio</td>
<td align="center"><code>false</code></td>
</tr>
<tr>
<td align="center"><code>--no-lyrics</code></td>
<td align="center"></td>
<td align="center">Skip fetching and embedding lyrics</td>
<td align="center">Lyrics enabled</td>
</tr>
<tr>
<td align="center"><code>--batch</code></td>
<td align="center"></td>
<td align="center">Path to text file with links/queries</td>
<td align="center"><code>none</code></td>
</tr>
<tr>
<td align="center"><code>--search</code></td>
<td align="center"></td>
<td align="center">Search query to download best match</td>
<td align="center"><code>none</code></td>
</tr>
<tr>
<td align="center"><code>--stream</code></td>
<td align="center"></td>
<td align="center">Play one track directly without downloading it (requires VLC/LibVLC)</td>
<td align="center"><code>false</code></td>
</tr>
<tr>
<td align="center"><code>--search-source</code></td>
<td align="center"></td>
<td align="center">Search catalog for typed queries: <code>auto</code>, <code>spotify</code>, <code>ytmusic</code></td>
<td align="center"><code>auto</code></td>
</tr>
<tr>
<td align="center"><code>--no-fill-metadata</code></td>
<td align="center"></td>
<td align="center">Do not fill missing album/year/cover from Spotify</td>
<td align="center">Metadata filling enabled</td>
</tr>
<tr>
<td align="center"><code>--cookie-file</code></td>
<td align="center"></td>
<td align="center">Netscape-format <code>cookies.txt</code> for yt-dlp authentication/age checks</td>
<td align="center"><code>none</code></td>
</tr>
<tr>
<td align="center"><code>--archive</code></td>
<td align="center"></td>
<td align="center">Text archive of downloaded tracks to skip on future runs</td>
<td align="center"><code>none</code></td>
</tr>
<tr>
<td align="center"><code>--m3u</code></td>
<td align="center"></td>
<td align="center">Write an <code>.m3u8</code> playlist beside multi-track downloads</td>
<td align="center"><code>false</code></td>
</tr>
<tr>
<td align="center"><code>--mobile</code>, <code>--simple</code></td>
<td align="center"></td>
<td align="center">Simple prompt menu for mobile Termux</td>
<td align="center">Auto-detected</td>
</tr>
<tr>
<td align="center"><code>--overwrite</code></td>
<td align="center"></td>
<td align="center">Force overwrite existing files</td>
<td align="center"><code>false</code></td>
</tr>
<tr>
<td align="center"><code>--interactive</code>, <code>--tui</code></td>
<td align="center"><code>-i</code></td>
<td align="center">Force full-screen TUI</td>
<td align="center"><code>false</code></td>
</tr>
<tr>
<td align="center"><code>--check</code>, <code>--diagnostics</code></td>
<td align="center"></td>
<td align="center">Check system dependencies and FFmpeg</td>
<td align="center"></td>
</tr>
<tr>
<td align="center"><code>--version</code></td>
<td align="center"><code>-v</code></td>
<td align="center">Print version</td>
<td align="center"></td>
</tr>
<tr>
<td align="center"><code>--help</code></td>
<td align="center"><code>-h</code></td>
<td align="center">Show CLI help</td>
<td align="center"></td>
</tr>
</tbody>
</table>

## Audio formats and bitrates

- **MP3**: Constant bitrate (`320k`, `256k`, `192k`, `128k`) with universal ID3v2.3 tags and embedded artwork.
- **FLAC**: Lossless compression with Vorbis metadata and embedded artwork.
- **OPUS**: High-efficiency VBR audio (`160k`, `128k`, `96k`) with Vorbis comments.
- **WAV**: Uncompressed 16-bit PCM audio.
- **M4A / AAC**: AAC encoding (`256k`, `320k`) with MP4 metadata.

---

**← Previous** [🖥️ Interactive TUI guide](tui.md) &nbsp;&nbsp;·&nbsp;&nbsp; **Next →** [⚙️ Configuration](configuration.md)

[🏠 Docs home](../README.md) · [OpenAudio](../../README.md) · [Report an issue](https://github.com/alphap365/openaudio/issues)
