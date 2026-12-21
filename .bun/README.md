# OpenAudio package launcher (Bun and npm)

`@alphap365/openaudio` is a small launcher for the [OpenAudio](https://github.com/alphap365/OpenAudio)
Python application. It does **not** bundle the app; it checks your environment,
installs the Python package on request, and then forwards every argument to it.

## Requirements

| Dependency | Required | Notes |
| --- | --- | --- |
| [Bun](https://bun.sh/) | Suggested | Suggested package manager for installing the launcher |
| Node.js | Yes | 18 or newer |
| Python | Yes | 3.10 or newer, with `pip` |
| [uv](https://docs.astral.sh/uv/getting-started/installation/) | Recommended | Used for an isolated install when present |
| FFmpeg | Yes | Needed to convert downloads |
| VLC | Optional | Needed for streaming playback |

## Install

We suggest downloading and installing [Bun](https://bun.sh/) first, then
installing the launcher with Bun:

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

`openaudio setup` is a required first step:

1. Finds a Python 3.10+ interpreter (`python`, `python3`, or `py -3` on Windows).
   With uv available, no system Python on `PATH` is needed — uv fetches a
   managed interpreter for its isolated tool environment.
2. Installs `pyopenaudio` with `uv tool install` if uv is available, otherwise
   with `pipx install`, falling back to `pip install --upgrade pyopenaudio`.
   An existing install older than this launcher, or one that no longer runs,
   is reinstalled automatically.
3. Verifies the install and reports missing FFmpeg/VLC with the right install
   command for your platform.

Once setup succeeds, `openaudio` behaves exactly like the Python CLI:

```bash
openaudio                                             # interactive dashboard
openaudio "https://open.spotify.com/album/..." -f flac
openaudio --search "song name" -q 320k
openaudio --version
```

### Try it without a global install

```bash
bunx @alphap365/openaudio setup
bunx @alphap365/openaudio --version
```

Or with npm:

```bash
npx @alphap365/openaudio setup
npx @alphap365/openaudio --version
```

## Commands

| Command | Purpose |
| --- | --- |
| `openaudio setup` | Check prerequisites, install/repair `pyopenaudio`, report system dependencies |
| `openaudio setup --force` | Reinstall even if OpenAudio is already available |
| `openaudio setup --python <path>` | Install using a specific interpreter |
| `openaudio setup --install-system-deps` (or `-y`, `--yes`) | Also install FFmpeg/VLC with winget on Windows |
| `openaudio update` (or `--update`) | Upgrade `pyopenaudio` to the latest version |
| `openaudio uninstall` (or `--uninstall`) | Remove the `pyopenaudio` installation |
| `openaudio doctor` | Show the detected environment without changing anything |
| `openaudio --launcher-help` | Show launcher-specific help |

Everything else is passed through to the OpenAudio app, including `--help`.
The Python app reserves bare `setup`, `update`, `uninstall`, `doctor`, and
`help` tokens so they are not treated as song searches; use `--search` to
download a song with one of those names.

## How the launcher finds OpenAudio

In order:

1. `OPEN_AUDIO_PYTHON`, if set, must be an interpreter with `pyopenaudio`
   installed.
2. A Python on `PATH` that can `import openaudio` (this includes an activated
   virtual environment), started as `python -m openaudio`.
3. Console scripts in the usual install locations that are often missing from
   `PATH`: `~/.local/bin` (uv/pipx) and `%APPDATA%\Python\Python*\Scripts`
   (pip `--user` on Windows).
4. An `openaudio` executable on `PATH`.

The launcher refuses to execute its own npm shim, so it cannot recurse into
itself.

## Troubleshooting

**"OpenAudio is not set up yet."** Run `openaudio setup`.

**Setup says Python 3.10+ is required.** Install a newer Python, then rerun
setup. On Windows: `winget install Python.Python.3.13`.

**pip refuses to install into the system Python.** Install uv and rerun setup;
uv creates an isolated tool environment:

```bash
uv tool install pyopenaudio
```

**`openaudio` is not recognized after a global install.** Your package manager's
global binary directory is not on `PATH`. Use `bunx @alphap365/openaudio` or
`npx @alphap365/openaudio`, or add the global binary directory to `PATH`.

**FFmpeg or VLC is missing.** `openaudio doctor` prints the install command for
your platform. FFmpeg is required; VLC is only needed for streaming.

## License

MIT. The application source lives at
[github.com/alphap365/OpenAudio](https://github.com/alphap365/OpenAudio).
