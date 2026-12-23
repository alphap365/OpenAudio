[Home](../README.md) · [Install](../getting-started/installation.md) · [TUI](tui.md) · [CLI](cli.md) · [Config](configuration.md) · [FAQ](faq.md) · [Developers](../developer/architecture.md)

# Frequently asked questions

*Quick answers. Click a question to open it.*

[Docs](../README.md) › User guide › **Frequently asked questions**

---

<details>
<summary><b>Which Python version do I need?</b></summary>
<br>

Python 3.10 or newer. The package launcher checks this for you during
`openaudio setup`, and `openaudio doctor` re-checks any time. If you're
installing manually, point the launcher at a specific interpreter with
`OPEN_AUDIO_PYTHON` (see the [package launcher guide](../developer/package.md)).

</details>

<details>
<summary><b>What's the difference between the Bun/npm, PyPI, and source installs?</b></summary>
<br>

They all run the same app — only the installer differs:

- **Bun/npm** (`@alphap365/openaudio`) is a small Node launcher. `openaudio setup`
  verifies Python 3.10+ and FFmpeg, then installs `pyopenaudio` for you
  (via `uv tool`, with a pip fallback) and forwards every command.
- **PyPI** (`pyopenaudio`) is the Python package itself, for `uv pip` / `pip` users.
- **Source checkout** runs from a clone with `uv run`, and the setup scripts
  also resolve system dependencies (FFmpeg, VLC) for your platform.

</details>

<details>
<summary><b>It says FFmpeg or VLC is missing — how do I fix that?</b></summary>
<br>

Run `openaudio doctor` (package launcher) or `openaudio --check` to see exactly what's
missing. The source setup scripts install both for your platform; manually,
the [Requirements](../getting-started/installation.md#requirements) section lists the FFmpeg install command
for each OS. If LibVLC lives outside the system library paths, set
`PYTHON_VLC_LIB_PATH` (and `PYTHON_VLC_MODULE_PATH` for plugins) before
starting OpenAudio. Missing VLC only disables streaming — downloads keep working.

</details>

<details>
<summary><b>Why does the cover art look blocky in my terminal?</b></summary>
<br>

Cover art is rendered at full pixel resolution on terminals that support the
Sixel or Kitty/iTerm graphics protocols (recent Windows Terminal, Kitty,
WezTerm, foot, iTerm2, …). On terminals without graphics support it falls
back to colored half-cell blocks — the same information-theoretical limit
every text renderer hits there. If yours looks blocky, either switch to a
graphics-capable terminal or just squint aesthetically.

</details>

<details>
<summary><b>Lyrics aren't showing (or aren't synced) — what gives?</b></summary>
<br>

Make sure **LYRICS** is enabled in Settings (`fetch_lyrics` in config). If a
track only has unsynced lyrics, Stream shows a notice instead of an
empty sheet. Use `--lrc` to also save synced lyrics as a `.lrc` file next to
the audio, and `--no-lyrics` to skip lyrics entirely. Non-Latin scripts are
romanized by default so they render in any terminal font — turn **ROMANIZE**
off to see the original script.

</details>

<details>
<summary><b>Can I stream playlists or albums?</b></summary>
<br>

In the Stream tab, paste a supported playlist or album URL to queue its tracks
and play through them in order; queueing also works when streaming from
Search or Library. The `--stream` CLI option remains single-track only.
Playlists and albums can also be downloaded from the Download tab or command
line.

</details>

<details>
<summary><b>Does it work on Android / Termux?</b></summary>
<br>

Yes! Install FFmpeg with `pkg install ffmpeg`, follow the
[Termux guide](../getting-started/termux.md) for storage permissions, and use
`openaudio --mobile` on narrow screens (it's auto-detected). One caveat:
streaming needs a compatible LibVLC library and audio plugin, whose
availability depends on your Termux repository and device — downloads work
regardless.

</details>

<details>
<summary><b>Where do downloads and settings go?</b></summary>
<br>

Downloads land in `~/Music` by default — change it with `-o`/`--output` or
`output_dir` in the config. Settings persist to
`~/.config/openaudio/config.json` (Linux/Android) or
`%USERPROFILE%\.config\openaudio\config.json` (Windows). See
[Configuration](configuration.md) for details.

</details>

<details>
<summary><b>Search found the wrong song, or metadata looks off</b></summary>
<br>

Typed searches use the catalog selected by `search_source` (`auto`,
`spotify`, `ytmusic`) — switch it in Settings or with `--search-source`.
Pasted links always resolve against their own service, and audio always
comes from YouTube. If filled-in metadata (album/year/cover) looks wrong,
toggle `fill_missing_metadata` off or pass `--no-fill-metadata` to keep
exactly what the source provided.

</details>

---

**← Previous** [⚙️ Configuration](configuration.md) &nbsp;&nbsp;·&nbsp;&nbsp; **Next →** [🏗️ Architecture](../developer/architecture.md)

[🏠 Docs home](../README.md) · [OpenAudio](../../README.md) · [Report an issue](https://github.com/alphap365/openaudio/issues)
