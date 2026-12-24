[Home](../README.md) · [Install](../getting-started/installation.md) · [TUI](tui.md) · [CLI](cli.md) · [Config](configuration.md) · [FAQ](faq.md) · [Developers](../developer/architecture.md)

# Configuration

*Set it once; it stays that way.*

[Docs](../README.md) › User guide › **Configuration**

---

Settings persist across runs and are saved at:

- **Linux / Android**: `~/.config/openaudio/config.json`
- **Windows**: `%USERPROFILE%\.config\openaudio\config.json`

The legacy `config.json` location remains canonical through the 1.1.x line.
TOML is available as an opt-in format from 1.1.7: set
`OPENAUDIO_CONFIG_FORMAT=toml`, point `OPENAUDIO_CONFIG_FILE` at a `.toml`
file, or place `config.toml` beside a missing `config.json`. The optional
`OPENAUDIO_CONFIG_DIR` variable overrides the configuration directory.

Example `config.json`:

```json
{
  "format": "mp3",
  "bitrate": "320k",
  "output_dir": "~/Music",
  "sequential_naming": true,
  "naming_template": "{title}",
  "fetch_lyrics": true,
  "romanize_lyrics": true,
  "save_lrc": false,
  "embed_cover": true,
  "overwrite": false,
  "fill_missing_metadata": true,
  "auto_index_downloads": true,
  "auto_save_playlists": true,
  "scan_library_on_start": false,
  "search_source": "auto",
  "cookie_file": "",
  "archive_file": "",
  "save_m3u": false,
  "max_retries": 3,
  "rate_limit_delay": 1.2,
  "mobile_mode": false,
  "concurrent_downloads": 3,
  "spotify_client_id": "",
  "spotify_client_secret": ""
}
```

`search_source` controls where typed searches look for songs: `auto`, `spotify`, or `ytmusic`. Pasted links always use their own service, and audio always comes from YouTube. With `fill_missing_metadata` enabled, Spotify fills blank album, release year, cover art and, when available, ISRC.

`cookie_file` points to a Netscape-format `cookies.txt` file used by yt-dlp for YouTube and YT Music metadata, downloads, search fallback, and streaming. `archive_file` points to a UTF-8 text file that records downloaded tracks, so later runs skip entries already in the archive even if filenames or templates change. `save_m3u` writes an `.m3u8` playlist next to multi-track downloads (also exposed as **SAVE M3U** in the Settings tab and `--m3u` on the CLI).

`romanize_lyrics` controls whether non-Latin lyrics are shown in readable Latin script; turn it off to keep the original script. `concurrent_downloads` sets the number of parallel download workers (`1`–`5`). `sequential_naming` prefixes filenames with a sequence number, while `naming_template` controls the filename pattern.

The library settings keep the local SQLite index in sync: `auto_index_downloads` indexes completed downloads, `auto_save_playlists` saves downloaded playlists, and `scan_library_on_start` rescans the output folder when the TUI launches. `mobile_mode` enables the compact interface, and the optional `spotify_client_id` / `spotify_client_secret` fields let Spotify URL lookups use your own Spotify app credentials.

### Environment overrides

Every setting can be overridden for one run with an `OPENAUDIO_*` environment
variable named after the setting in upper case, such as
`OPENAUDIO_FORMAT=flac`, `OPENAUDIO_OUTPUT_DIR=~/Music`, or
`OPENAUDIO_FETCH_LYRICS=0`. Precedence is command-line flags, then
environment variables, then the saved config file, then defaults. Path and
logging helpers use `OPENAUDIO_CONFIG_DIR`, `OPENAUDIO_CONFIG_FILE`,
`OPENAUDIO_DATA_DIR`, `OPENAUDIO_CACHE_DIR`, `OPENAUDIO_LOG_DIR`,
`OPENAUDIO_LOG_LEVEL`, and `OPENAUDIO_LOG_FILE`.

The equivalent TOML file stores the same keys below a schema marker:

```toml
config_version = 1
format = "flac"
output_dir = "~/Music"
fetch_lyrics = true
concurrent_downloads = 2
```

Before writing a new config, OpenAudio keeps the previous parseable file as a
backup (`config.bak` for JSON, `config.toml.bak` for TOML). Invalid primary
files fall back to that backup; changing formats is opt-in and never forced.

Custom `naming_template` values support `{title}`, `{artist}`, `{album_artist}`, `{album}`, `{year}`, `{index}`, `{index_padded}`, `{track_number}`, `{track_number_padded}`, `{total_tracks}`, `{disc_number}`, `{genre}`, `{isrc}`, and `{duration}` in seconds, with optional format specs such as `{track_number:02d}`.

You can also change these settings interactively through the Settings tab (`[5]`)
in the desktop app. The mobile Settings menu covers the basic format, output,
lyrics, and concurrency options.

---

**← Previous** [⌨️ Command line guide](cli.md) &nbsp;&nbsp;·&nbsp;&nbsp; **Next →** [💬 Frequently asked questions](faq.md)

[🏠 Docs home](../README.md) · [OpenAudio](../../README.md) · [Report an issue](https://github.com/alphap365/openaudio/issues)
