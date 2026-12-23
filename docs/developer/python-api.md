[Home](../README.md) · [Install](../getting-started/installation.md) · [TUI](../user-guide/tui.md) · [CLI](../user-guide/cli.md) · [Config](../user-guide/configuration.md) · [FAQ](../user-guide/faq.md) · [Developers](architecture.md)

# Python API

*Embed OpenAudio in your own code.*

[Docs](../README.md) › Developer › **Python API**

---

OpenAudio supports Python 3.10 and newer. From a checkout, sync the project environment with uv:

```bash
uv sync
```

Run Python code in that environment with `uv run python your_script.py`.

## Package-level functions

The package root re-exports its public functions and lists them in `openaudio.__all__`.

```python
from openaudio import (
    __version__,
    get_download_options,
    sanitize_filename,
)

print(__version__)
options = get_download_options({"output_dir": "~/Music"})
filename = sanitize_filename("Artist / Track")
```

The exports are grouped by purpose:

- **Application and CLI:** `main`, `parse_args`, `normalize_quality`, `execute_download`, `run_diagnostics`, `run_interactive_tui`
- **Configuration:** `load_config`, `save_config`, `get_download_options`
- **Formatting:** `sanitize_filename`, `clean_artist_name`, `format_duration`, `format_bytes`, `pad_number`
- **Platform and environment:** `is_termux`, `get_platform_name`, `is_ffmpeg_available`, `get_ffmpeg_path`, `get_ffmpeg_install_instructions`, `get_default_music_dir`, `check_internet_connection`, `is_narrow_screen`

For example, `main()` runs the same command-line application as the `openaudio` executable. It may terminate the process with `SystemExit`, as normal command-line entry points do.

## Download pipeline

Lower-level download models and orchestration are available from their modules:

```python
from openaudio import get_download_options
from openaudio.core.pipeline import DownloadPipeline

playlist = DownloadPipeline.resolve_input(
    "https://www.youtube.com/watch?v=VIDEO_ID"
)
options = get_download_options({"output_dir": "~/Music"})

for index, track in enumerate(playlist.tracks, start=1):
    DownloadPipeline.process_track(
        track,
        options,
        folder_name=playlist.title,
        total_tracks=len(playlist.tracks),
        index=index,
    )
```

`resolve_input` accepts Spotify, YouTube, SoundCloud, and Bandcamp URLs, as well as a search query. Pass `search_source="auto" | "spotify" | "ytmusic"` to choose the catalog used for typed queries; explicit URLs are never rerouted. Pass `cookie_file=...` (or set `cookie_file` in config / `--cookie-file`) to authenticate yt-dlp requests. `process_track` returns the destination `Path`, fills blank album/year/cover metadata from Spotify when enabled, skips tracks already in `archive_file`, and can report progress through its optional callback. Set `DownloadOptions.fill_missing_metadata=False` (or pass `--no-fill-metadata`) to keep the discovery source's metadata untouched. For model types such as `DownloadOptions`, `TrackMetadata`, and `PlaylistInfo`, import from `openaudio.core.models`.

Use `DownloadPipeline.search_tracks(query, search_source=..., limit=...)` when you need several catalog results instead of the single best match. It follows the same source order and returns a `PlaylistInfo` whose tracks can be downloaded individually.

The CLI and lower-level modules share implementation details; importing these functions does not imply a stability guarantee beyond the current package API.

---

**← Previous** [🧩 Components](components.md) &nbsp;&nbsp;·&nbsp;&nbsp; **Next →** [🚀 Bun and npm package launcher](package.md)

[🏠 Docs home](../README.md) · [OpenAudio](../../README.md) · [Report an issue](https://github.com/alphap365/openaudio/issues)
