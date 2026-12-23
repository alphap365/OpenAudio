[Home](../README.md) · [Install](installation.md) · [TUI](../user-guide/tui.md) · [CLI](../user-guide/cli.md) · [Config](../user-guide/configuration.md) · [FAQ](../user-guide/faq.md) · [Developers](../developer/architecture.md)

# Installation

*Three routes from zero to music.*

[Docs](../README.md) › Getting started › **Installation**

---

OpenAudio requires Python 3.10 or newer and FFmpeg. Pick whichever route
fits your setup.

> [!IMPORTANT]
> FFmpeg is required. VLC is only needed for streaming.

## Requirements

- **Python**: 3.10 or newer
- **FFmpeg**: Required for audio conversion and metadata embedding
- **VLC/LibVLC**: Required for the Stream tab and `--stream`; source setup
  installs VLC for your platform.

See the [system dependency guide](../developer/system-dependencies.md) for
package-specific native dependencies, automatic setup behavior, and
platform-specific commands.

Installing FFmpeg:

- **Ubuntu / Debian**: `sudo apt install ffmpeg`
- **Arch Linux**: `sudo pacman -S ffmpeg`
- **macOS**: `brew install ffmpeg`
- **Android (Termux)**: `pkg install ffmpeg`
- **Windows**: `winget install Gyan.FFmpeg`

## Option 1: Bun/npm package launcher (easiest)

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
[package launcher guide](../developer/package.md) for Bun installation,
prerequisites, all CLI flags, and publishing details.

## Option 2: PyPI with uv

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) if it is
not already available:

```bash
uv tool install pyopenaudio
openaudio
```

Install FFmpeg separately (see [Requirements](#requirements) above).
`uv tool install` puts the `openaudio` command on your PATH. In a source
checkout, prefix project commands with `uv run` instead; this works on
Linux, macOS, and PowerShell.

## Option 3: Source checkout

For a source checkout, the platform setup scripts resolve required system
dependencies before installing Python packages:

```bash
git clone https://github.com/alphap365/openaudio.git
cd openaudio
bash scripts/setup.sh
uv run openaudio
```

On Windows, run `.\scripts\setup.bat` instead of `bash scripts/setup.sh`.

From a checkout, use `bash scripts/setup.sh` followed by
`bash scripts/run.sh --help` on Linux, macOS, or Termux. On Windows, use
`.\scripts\setup.bat` followed by `.\scripts\openaudio.bat --help`.

See the [script usage guide](../developer/scripts.md) for the launcher and
installer details.

## Android (Termux)

See the [Termux guide](termux.md) for installation, storage permissions, and
mobile mode.

## Next steps

- [Interactive TUI guide](../user-guide/tui.md) — tabs, shortcuts, playback
- [CLI guide](../user-guide/cli.md) — flags and examples
- [Configuration](../user-guide/configuration.md) — settings file and formats

---

**Next →** [📱 Termux guide](termux.md)

[🏠 Docs home](../README.md) · [OpenAudio](../../README.md) · [Report an issue](https://github.com/alphap365/openaudio/issues)
