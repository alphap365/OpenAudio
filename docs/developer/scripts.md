[Home](../README.md) · [Install](../getting-started/installation.md) · [TUI](../user-guide/tui.md) · [CLI](../user-guide/cli.md) · [Config](../user-guide/configuration.md) · [FAQ](../user-guide/faq.md) · [Developers](architecture.md)

# Repository script usage

*Setup and run scripts for every platform.*

[Docs](../README.md) › Developer › **Repository script usage**

---

The scripts in `scripts/` are convenience wrappers around the project's `uv`
configuration. Install Python 3.10 or newer and `uv` first; the setup scripts
resolve required system dependencies such as FFmpeg. They do not install `uv`.

## From a source checkout

Run commands from any directory; the wrappers resolve the project root relative to themselves.

### Linux, macOS, and Termux

```bash
bash scripts/setup.sh
bash scripts/run.sh --help
bash scripts/run.sh --mobile
```

`setup.sh` installs compiler/build dependencies, FFmpeg, and VLC, then runs
`uv sync`. On Termux it installs Python and these system packages through
`pkg`. `run.sh` runs `uv run openaudio` and passes all arguments through to the
CLI. See the [system dependency guide](system-dependencies.md) for platform
details.

`openaudio_cli` is an alternate launcher equivalent to `run.sh`:

```bash
bash scripts/openaudio_cli --search "Artist Song"
```

### Windows PowerShell

```powershell
.\scripts\setup.bat
.\scripts\openaudio.bat --help
.\scripts\openaudio.bat --mobile
```

`setup.bat` installs the Visual C++ runtime, C++ Build Tools, FFmpeg, and VLC
with `winget`, then runs `uv sync`. `openaudio.bat` runs `uv run openaudio`
and forwards its arguments.

## Benchmarks and quality baselines

Run the standalone benchmark harness from a checkout to compare against the
[recorded 1.1.6 baselines](baselines-1.1.6.md):

```bash
python scripts/benchmarks.py
python scripts/benchmarks.py --json --output .cache/benchmarks.json
```

The script reports median timings for `openaudio --version` startup, package
root import, matcher candidate scoring, and a 250-track no-change library
rescan. It is a reporting aid, not a pass/fail test. CI also runs report-only
formatting, expanded Ruff lint, strict `ty`, and coverage jobs so trends are
visible before those checks become blocking.

## Installer for Linux, macOS, and Termux

The installer clones the project into `~/.local/share/openaudio` by default, syncs its environment with uv, and creates an `openaudio` launcher in `~/.local/bin` (or `$PREFIX/bin` on Termux).

Run it from a checkout:

```bash
bash scripts/install.sh
```

Or install the latest version directly:

```bash
curl -fsSL https://raw.githubusercontent.com/alphap365/openaudio/main/scripts/install.sh | bash
```

Set `OPENAUDIO_DIR` to use another install directory:

```bash
OPENAUDIO_DIR="$HOME/apps/openaudio" bash scripts/install.sh
```

The installer requires `git` and `uv`, and resolves system dependencies before
syncing the Python environment. It does not delete an existing directory: it
only updates a Git checkout whose `origin` matches OpenAudio, using a
fast-forward-only pull. It refuses to modify a non-Git directory or a checkout
with a different origin. Ensure the launcher's directory is on `PATH`.

---

**← Previous** [🚀 Bun and npm package launcher](package.md) &nbsp;&nbsp;·&nbsp;&nbsp; **Next →** [🔧 System dependencies](system-dependencies.md)

[🏠 Docs home](../README.md) · [OpenAudio](../../README.md) · [Report an issue](https://github.com/alphap365/openaudio/issues)
