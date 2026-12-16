# Components

This page maps the source package to its primary responsibilities. Paths are relative to `src/openaudio`.

| Component | Responsibility |
|---|---|
| `main.py` | CLI argument parsing, quality normalization, and application-mode selection |
| `core/config.py` | Configuration persistence and creation of `DownloadOptions` |
| `core/models.py` | `TrackMetadata`, `PlaylistInfo`, `DownloadOptions`, `DownloadProgress`, and `TrackStatus` |
| `core/pipeline.py` | Resolve inputs, dispatch catalog searches, enrich metadata, and process tracks end to end |
| `core/spotify.py` | Spotify URL parsing, credential-free catalog search, and playlist, album, artist, and track metadata extraction |
| `core/ytmusic.py` | YTMusic search, canonical recording resolution, and song/source lookup |
| `core/youtube.py` | YouTube URL parsing and video or playlist metadata extraction |
| `core/matcher.py` | Find and rank YouTube audio candidates, preferring canonical YTMusic results |
| `core/enrichment.py` | Fill missing album, year, cover, artist, and duration metadata from Spotify without overwriting values |
| `core/downloader.py` | Download and convert audio with yt-dlp |
| `core/archive.py` | Persistent text archive of downloaded tracks used to skip repeats |
| `core/m3u.py` | Write extended `.m3u8` playlists for multi-track downloads |
| `core/ytdlp_utils.py` | Shared yt-dlp option helpers such as cookie-file handling |
| `core/streaming.py` | Resolve playable audio URLs and manage python-vlc/LibVLC playback sessions |
| `core/lyrics.py` | Fetch lyrics and write synced `.lrc` files |
| `core/tagger.py` | Write audio metadata, artwork, and lyrics for supported formats |
| `core/sequencer.py` | Build output folders and filenames |
| `ui/cli.py` | Terminal diagnostics, download orchestration, and single-track CLI streaming |
| `ui/mobile.py` | Compact prompt-based interface for narrow terminals and Termux |
| `ui/progress.py` | Shared download status and progress presentation |
| `ui/tui/` | Full-screen Textual application package: `app.py` shell and tab dispatch, one mixin module per tab (`download.py`, `search.py`, `stream.py`, `settings.py`), plus shared `widgets.py`, `styles.py`, and `artwork.py` (cover fetching/decoding; rendered via textual-image) |
| `utils/formatting.py` | Filename sanitization and display formatting |
| `utils/system.py` | Platform detection, FFmpeg checks, network checks, and default music-directory selection |

## Main data objects

- `PlaylistInfo` groups the source metadata and tracks for a single input.
- `TrackMetadata` carries identifying information used for matching, download, and tagging.
- `DownloadOptions` contains output format, quality, folder, lyrics, metadata-fill, concurrency, archive, M3U export, and yt-dlp cookie settings.
- `DownloadProgress` reports a track's current status and output path to the UI.

The package-root functions are listed in the [Python API guide](python-api.md).
