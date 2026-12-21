# Bun and npm package launcher

The [`@alphap365/openaudio`](https://www.npmjs.com/package/@alphap365/openaudio)
package is a launcher for the Python application. It does not bundle Python or
`pyopenaudio`; it checks the environment, installs the app on request, and then
forwards every argument to it.

Bun is the suggested package manager for installing the launcher and for
working on it. The package is still published to npm and can be installed or
run with either Bun or npm.

## Install Bun (suggested)

Download and install [Bun](https://bun.sh/) before installing the launcher.
See the [official installation guide](https://bun.sh/docs/installation), or use
one of these commands:

```bash
# macOS, Linux, WSL, or Termux
curl -fsSL https://bun.sh/install | bash

# Windows PowerShell
powershell -c "irm bun.sh/install.ps1 | iex"
```

Verify the installation:

```bash
bun --version
```

## Requirements

| Dependency | Required | Notes |
|---|---|---|
| [Bun](https://bun.sh/) | Suggested | Suggested package manager for installing and developing the launcher |
| Node.js | Yes | 18 or newer |
| Python | Yes | 3.10 or newer, with `pip` |
| [uv](https://docs.astral.sh/uv/getting-started/installation/) | Recommended | Used for an isolated install when present |
| FFmpeg | Yes | Needed to convert downloads |
| VLC | Optional | Needed for streaming playback |

## Install

With Bun (suggested):

```bash
bun add --global @alphap365/openaudio
openaudio setup
openaudio
```

With npm and Node.js 18 or newer:

```bash
npm install --global @alphap365/openaudio
openaudio setup
openaudio
```

`openaudio setup` is the required first step. It finds a supported Python
interpreter, installs `pyopenaudio` with `uv tool install` when uv is available
(pipx, then pip, otherwise), verifies the install, and reports missing system
dependencies. An existing install older than the launcher — or one that no
longer runs — is reinstalled automatically; `--force` reinstalls regardless.
When uv is available, Python does not need to be on `PATH`: uv fetches a
managed interpreter for the isolated tool environment. Without a global
install, use `bunx @alphap365/openaudio setup` and `bunx @alphap365/openaudio`,
or `npx @alphap365/openaudio setup` and `npx @alphap365/openaudio`.

## Commands

| Command | Purpose |
|---|---|
| `openaudio setup` (or `--setup`) | Check prerequisites, install or repair `pyopenaudio`, report system dependencies |
| `openaudio setup --force` | Reinstall even when OpenAudio is already available |
| `openaudio setup --python <path>` | Install with a specific interpreter |
| `openaudio setup --install-system-deps` (or `-y`, `--yes`) | Install FFmpeg/VLC with winget on Windows |
| `openaudio update` (or `--update`) | Upgrade `pyopenaudio` to the latest release |
| `openaudio uninstall` (or `--uninstall`) | Remove the `pyopenaudio` installation |
| `openaudio doctor` (or `--doctor`) | Show the detected environment without changing anything |
| `openaudio --launcher-help` | Show launcher-specific help |

`openaudio uninstall` removes the Python app installed with `uv tool`, pipx, or
pip; it does not remove the Bun/npm package launcher itself. Remove that with
`bun remove --global @alphap365/openaudio` or
`npm uninstall --global @alphap365/openaudio`.

The Python app reserves the bare words `setup`, `update`, `uninstall`,
`doctor`, and `help` so they are never silently searched as song names. When
invoked directly through `python -m openaudio`, `doctor` runs diagnostics and
`help` prints CLI help; `setup`, `update`, and `uninstall` print guidance for
using the package launcher. Use `--search "<name>"` to download a song whose
name matches one of those reserved words.

Every other command and flag is passed through to the Python CLI, for example:

```bash
openaudio "https://open.spotify.com/album/..." -f flac
openaudio --search "song name" -q 320k
python -m openaudio --version
```

## CLI flags

### Application CLI

These flags belong to `openaudio` / `python -m openaudio` and are forwarded
unchanged by the launcher:

| Flag | Description | Default |
|---|---|---|
| `url_or_query` | Positional Spotify/YouTube URL (track, playlist, album, artist) or song search query | Opens the interactive app |
| `-f`, `--format` | Target audio format: `mp3`, `flac`, `wav`, `opus`, `m4a` | `mp3` |
| `-q`, `--quality`, `--bitrate` | Audio quality/bitrate: `320k`, `256k`, `192k`, `128k`, `best` | `320k` |
| `-o`, `--output` | Destination directory for downloaded music | `~/Music` |
| `-c`, `--concurrency`, `--multi` | Number of concurrent downloads (`1`–`5`) | `3` |
| `--no-lyrics` | Disable lyrics fetching and embedding | Lyrics enabled |
| `--lrc` | Save synced lyrics as an external `.lrc` file | `false` |
| `--batch <path>` | Path to a text file with one URL/query per line | None |
| `--search <query>` | Search for a song and download the best match | None |
| `--stream` | Play one track directly without downloading it (requires VLC/LibVLC; cannot be combined with `--batch`) | `false` |
| `--search-source` | Catalog for typed searches: `auto`, `spotify`, `ytmusic` | `auto` |
| `--no-fill-metadata` | Do not fill missing album/year/cover metadata from Spotify | Metadata filling enabled |
| `--cookie-file <path>` | Path to a Netscape `cookies.txt` file for yt-dlp (YouTube/YT Music) | None |
| `--archive <path>` | Path to a text archive of downloaded tracks to skip on future runs | None |
| `--m3u` | Save an `.m3u8` playlist next to multi-track downloads | `false` |
| `--mobile`, `--simple` | Enable mobile / Termux compact simple UI mode | Auto-detected |
| `--overwrite` | Force overwrite existing downloaded files | `false` |
| `-i`, `--interactive`, `--tui` | Launch the full-screen interactive Textual TUI app | `false` |
| `--check`, `--diagnostics` | Run system and FFmpeg diagnostics | `false` |
| `-v`, `--version` | Print the OpenAudio version | |
| `-h`, `--help` | Show the application CLI help | |

### Launcher-specific flags

| Flag | Description |
|---|---|
| `setup`, `--setup` | Run the setup command |
| `update`, `--update` | Upgrade `pyopenaudio` to the latest version |
| `uninstall`, `--uninstall` | Remove the `pyopenaudio` installation |
| `doctor`, `--doctor` | Show the detected environment |
| `--launcher-help` | Show launcher-specific help |
| `-h`, `--help`, `help` | Show launcher help when the app is not installed; otherwise forwarded to the app |

`openaudio setup` accepts its own flags:

| Flag | Description |
|---|---|
| `--force` | Reinstall even when OpenAudio is already available |
| `--python <path>` | Install using a specific Python interpreter |
| `--install-system-deps` | Install FFmpeg/VLC with winget on Windows |
| `-y`, `--yes` | Alias for `--install-system-deps` |
| `-h`, `--help` | Show setup help |

`openaudio update` accepts `--python <path>`,
`--install-system-deps`, and `-h`/`--help`; it always installs the latest
version. `openaudio uninstall` accepts `-h`/`--help`.

### Repository maintenance flags

| Command | Description |
|---|---|
| `python bump.py --to <version>` | Run local checks, validate version files, and bump to a newer version |

## How the launcher finds OpenAudio

1. `OPEN_AUDIO_PYTHON`, if set, must point to an interpreter with
   `pyopenaudio` installed.
2. A Python on `PATH` that can import `openaudio` (including an activated
   virtual environment), started as `python -m openaudio`.
3. Console scripts in the locations pip, pipx, and `uv tool` use but that are
   often missing from `PATH`: `~/.local/bin` and
   `%APPDATA%\Python\Python*\Scripts`.
4. An `openaudio` executable on `PATH`.

The launcher excludes its own package shim from every lookup, so it cannot
recurse into itself.

## Launcher development

The launcher source lives in `.bun/`. Bun manages the repository workspace and
runs its Bun compatibility tests; Node.js runs the package's npm test script.
The release workflow uses `npm pack` and publishes that exact tarball to
npmjs.com and GitHub Packages. This keeps the package's npm lifecycle,
Node.js compatibility, and npm provenance on their native toolchain.

Install [Bun](https://bun.sh/) (suggested) and Node.js 18 or newer, then run
these commands from the repository root:

```bash
bun install
bun run test:launcher:bun
bun run test:launcher:node
bun run pack:launcher
```

The root `package.json` registers `.bun/` as a workspace, `bunfig.toml` points
the test runner at that directory, and the root `bun.lock` records the
workspace. Re-run `bun install` after changing workspace package metadata so
the lockfile stays in sync. The pack helper uses `npm pack`; its `prepack`
hook runs the Node.js tests before creating `dist-npm/`.

## Publishing (maintainers)

Stable releases are published to npm by
[`.github/workflows/npm-publish.yml`](../.github/workflows/npm-publish.yml),
which mirrors the PyPI publishing workflow: manual dispatch with a tag, tag and
version validation, launcher tests, tarball packing, then publishing that exact
tarball to npmjs.com with provenance and to GitHub Packages.

Before the first workflow run:

1. Publish the package once manually (`npm publish --access public` from
   `.bun/`); trusted publishing can only be configured for an existing package.
2. On npmjs.com, open the package settings and add a GitHub Actions trusted
   publisher with organization `alphap365`, repository `OpenAudio`, workflow
   filename `npm-publish.yml`, and no environment name. Complete the first OIDC
   publish within two days of saving the configuration.
3. Bump the version in `pyproject.toml`, `src/openaudio/__init__.py`, and
   `.bun/package.json` together, then run `bun install` from the repository
   root to refresh `bun.lock`. Both Node.js and Bun launcher tests verify the
   package and lockfile versions.

Then create the release tag with the standard release workflow and run
**Publish npm** with that tag. By default, the workflow publishes to both
registries. To publish only to GitHub Packages for a version already published
on npmjs.com, disable `publish_npm`:

```bash
gh workflow run npm-publish.yml -f tag=v1.1.3 -f publish_npm=false
```

Notes:

- The npmjs.com job requests an OIDC token and lets npm mint a short-lived
  credential; no `NPM_TOKEN` secret is used. Provenance requires the public
  repository.
- The GitHub Packages job uses the workflow's `GITHUB_TOKEN` with
  `packages: write`. The package links to this repository through its
  `repository` metadata. New packages default to private, but linked packages
  can inherit repository access. Check visibility in the package settings and
  make it public if you want public installs.
- Only stable semver versions can be published. PEP 440 pre-releases such as
  `1.1.0a1` do not have an identical npm semver version, so they are rejected by
  the version check.
- To add an approval gate, create a GitHub environment named `npm`, uncomment
  the `environment:` block in the workflow, and set the same environment name in
  the npm trusted-publisher form.
- `.bun/README.md` is the package-facing readme shown on npmjs.com.
