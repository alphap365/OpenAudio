[Home](../README.md) · [Install](../getting-started/installation.md) · [TUI](../user-guide/tui.md) · [CLI](../user-guide/cli.md) · [Config](../user-guide/configuration.md) · [FAQ](../user-guide/faq.md) · [Developers](architecture.md)

# Bun and npm package launcher

*The Bun and npm launcher.*

[Docs](../README.md) › Developer › **Bun and npm package launcher**

---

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

<table width="100%" align="center">
<thead>
<tr>
<th align="center">Dependency</th>
<th align="center">Required</th>
<th align="center">Notes</th>
</tr>
</thead>
<tbody>
<tr>
<td align="center"><a href="https://bun.sh/">Bun</a></td>
<td align="center">Suggested</td>
<td align="center">Suggested package manager for installing and developing the launcher</td>
</tr>
<tr>
<td align="center">Node.js</td>
<td align="center">For npm</td>
<td align="center">18 or newer; Bun is enough otherwise</td>
</tr>
<tr>
<td align="center">Python</td>
<td align="center">Yes</td>
<td align="center">3.10 or newer, with <code>pip</code></td>
</tr>
<tr>
<td align="center"><a href="https://docs.astral.sh/uv/getting-started/installation/">uv</a></td>
<td align="center">Recommended</td>
<td align="center">Used for an isolated install when present</td>
</tr>
<tr>
<td align="center">FFmpeg</td>
<td align="center">Yes</td>
<td align="center">Needed to convert downloads</td>
</tr>
<tr>
<td align="center">VLC</td>
<td align="center">Optional</td>
<td align="center">Needed for streaming playback</td>
</tr>
</tbody>
</table>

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

<table width="100%" align="center">
<thead>
<tr>
<th align="center">Command</th>
<th align="center">Purpose</th>
</tr>
</thead>
<tbody>
<tr>
<td align="center"><code>openaudio setup</code> (or <code>--setup</code>)</td>
<td align="center">Check prerequisites, install or repair <code>pyopenaudio</code>, report system dependencies</td>
</tr>
<tr>
<td align="center"><code>openaudio setup --force</code></td>
<td align="center">Reinstall even when OpenAudio is already available</td>
</tr>
<tr>
<td align="center"><code>openaudio setup --python &lt;path&gt;</code></td>
<td align="center">Install with a specific interpreter</td>
</tr>
<tr>
<td align="center"><code>openaudio setup --install-system-deps</code> (or <code>-y</code>, <code>--yes</code>)</td>
<td align="center">Install FFmpeg/VLC with winget on Windows</td>
</tr>
<tr>
<td align="center"><code>openaudio update</code> (or <code>--update</code>)</td>
<td align="center">Upgrade <code>pyopenaudio</code> to the latest release</td>
</tr>
<tr>
<td align="center"><code>openaudio uninstall</code> (or <code>--uninstall</code>)</td>
<td align="center">Remove the <code>pyopenaudio</code> installation</td>
</tr>
<tr>
<td align="center"><code>openaudio doctor</code> (or <code>--doctor</code>)</td>
<td align="center">Show the detected environment without changing anything</td>
</tr>
<tr>
<td align="center"><code>openaudio --launcher-help</code></td>
<td align="center">Show launcher-specific help</td>
</tr>
</tbody>
</table>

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

<table width="100%" align="center">
<thead>
<tr>
<th align="center">Flag</th>
<th align="center">Description</th>
<th align="center">Default</th>
</tr>
</thead>
<tbody>
<tr>
<td align="center"><code>url_or_query</code></td>
<td align="center">Positional Spotify/YouTube URL (track, playlist, album, artist) or song search query</td>
<td align="center">Opens the interactive app</td>
</tr>
<tr>
<td align="center"><code>-f</code>, <code>--format</code></td>
<td align="center">Target audio format: <code>mp3</code>, <code>flac</code>, <code>wav</code>, <code>opus</code>, <code>m4a</code></td>
<td align="center"><code>mp3</code></td>
</tr>
<tr>
<td align="center"><code>-q</code>, <code>--quality</code>, <code>--bitrate</code></td>
<td align="center">Audio quality/bitrate: <code>320k</code>, <code>256k</code>, <code>192k</code>, <code>128k</code>, <code>best</code></td>
<td align="center"><code>320k</code></td>
</tr>
<tr>
<td align="center"><code>-o</code>, <code>--output</code></td>
<td align="center">Destination directory for downloaded music</td>
<td align="center"><code>~/Music</code></td>
</tr>
<tr>
<td align="center"><code>-c</code>, <code>--concurrency</code>, <code>--multi</code></td>
<td align="center">Number of concurrent downloads (<code>1</code>–<code>5</code>)</td>
<td align="center"><code>3</code></td>
</tr>
<tr>
<td align="center"><code>--no-lyrics</code></td>
<td align="center">Disable lyrics fetching and embedding</td>
<td align="center">Lyrics enabled</td>
</tr>
<tr>
<td align="center"><code>--lrc</code></td>
<td align="center">Save synced lyrics as an external <code>.lrc</code> file</td>
<td align="center"><code>false</code></td>
</tr>
<tr>
<td align="center"><code>--batch &lt;path&gt;</code></td>
<td align="center">Path to a text file with one URL/query per line</td>
<td align="center">None</td>
</tr>
<tr>
<td align="center"><code>--search &lt;query&gt;</code></td>
<td align="center">Search for a song and download the best match</td>
<td align="center">None</td>
</tr>
<tr>
<td align="center"><code>--stream</code></td>
<td align="center">Play one track directly without downloading it (requires VLC/LibVLC; cannot be combined with <code>--batch</code>)</td>
<td align="center"><code>false</code></td>
</tr>
<tr>
<td align="center"><code>--search-source</code></td>
<td align="center">Catalog for typed searches: <code>auto</code>, <code>spotify</code>, <code>ytmusic</code></td>
<td align="center"><code>auto</code></td>
</tr>
<tr>
<td align="center"><code>--no-fill-metadata</code></td>
<td align="center">Do not fill missing album/year/cover metadata from Spotify</td>
<td align="center">Metadata filling enabled</td>
</tr>
<tr>
<td align="center"><code>--cookie-file &lt;path&gt;</code></td>
<td align="center">Path to a Netscape <code>cookies.txt</code> file for yt-dlp (YouTube/YT Music)</td>
<td align="center">None</td>
</tr>
<tr>
<td align="center"><code>--archive &lt;path&gt;</code></td>
<td align="center">Path to a text archive of downloaded tracks to skip on future runs</td>
<td align="center">None</td>
</tr>
<tr>
<td align="center"><code>--m3u</code></td>
<td align="center">Save an <code>.m3u8</code> playlist next to multi-track downloads</td>
<td align="center"><code>false</code></td>
</tr>
<tr>
<td align="center"><code>--mobile</code>, <code>--simple</code></td>
<td align="center">Enable mobile / Termux compact simple UI mode</td>
<td align="center">Auto-detected</td>
</tr>
<tr>
<td align="center"><code>--overwrite</code></td>
<td align="center">Force overwrite existing downloaded files</td>
<td align="center"><code>false</code></td>
</tr>
<tr>
<td align="center"><code>-i</code>, <code>--interactive</code>, <code>--tui</code></td>
<td align="center">Launch the full-screen interactive Textual TUI app</td>
<td align="center"><code>false</code></td>
</tr>
<tr>
<td align="center"><code>--check</code>, <code>--diagnostics</code></td>
<td align="center">Run system and FFmpeg diagnostics</td>
<td align="center"><code>false</code></td>
</tr>
<tr>
<td align="center"><code>-v</code>, <code>--version</code></td>
<td align="center">Print the OpenAudio version</td>
<td align="center"></td>
</tr>
<tr>
<td align="center"><code>-h</code>, <code>--help</code></td>
<td align="center">Show the application CLI help</td>
<td align="center"></td>
</tr>
</tbody>
</table>

### Launcher-specific flags

<table width="100%" align="center">
<thead>
<tr>
<th align="center">Flag</th>
<th align="center">Description</th>
</tr>
</thead>
<tbody>
<tr>
<td align="center"><code>setup</code>, <code>--setup</code></td>
<td align="center">Run the setup command</td>
</tr>
<tr>
<td align="center"><code>update</code>, <code>--update</code></td>
<td align="center">Upgrade <code>pyopenaudio</code> to the latest version</td>
</tr>
<tr>
<td align="center"><code>uninstall</code>, <code>--uninstall</code></td>
<td align="center">Remove the <code>pyopenaudio</code> installation</td>
</tr>
<tr>
<td align="center"><code>doctor</code>, <code>--doctor</code></td>
<td align="center">Show the detected environment</td>
</tr>
<tr>
<td align="center"><code>--launcher-help</code></td>
<td align="center">Show launcher-specific help</td>
</tr>
<tr>
<td align="center"><code>-h</code>, <code>--help</code>, <code>help</code></td>
<td align="center">Show launcher help when the app is not installed; otherwise forwarded to the app</td>
</tr>
</tbody>
</table>

`openaudio setup` accepts its own flags:

<table width="100%" align="center">
<thead>
<tr>
<th align="center">Flag</th>
<th align="center">Description</th>
</tr>
</thead>
<tbody>
<tr>
<td align="center"><code>--force</code></td>
<td align="center">Reinstall even when OpenAudio is already available</td>
</tr>
<tr>
<td align="center"><code>--python &lt;path&gt;</code></td>
<td align="center">Install using a specific Python interpreter</td>
</tr>
<tr>
<td align="center"><code>--install-system-deps</code></td>
<td align="center">Install FFmpeg/VLC with winget on Windows</td>
</tr>
<tr>
<td align="center"><code>-y</code>, <code>--yes</code></td>
<td align="center">Alias for <code>--install-system-deps</code></td>
</tr>
<tr>
<td align="center"><code>-h</code>, <code>--help</code></td>
<td align="center">Show setup help</td>
</tr>
</tbody>
</table>

`openaudio update` accepts `--python <path>`,
`--install-system-deps`, and `-h`/`--help`; it always installs the latest
version. `openaudio uninstall` accepts `-h`/`--help`.

### Repository maintenance flags

<table width="100%" align="center">
<thead>
<tr>
<th align="center">Command</th>
<th align="center">Description</th>
</tr>
</thead>
<tbody>
<tr>
<td align="center"><code>python bump.py --to &lt;version&gt;</code></td>
<td align="center">Run local checks, validate version files, and bump to a newer version</td>
</tr>
</tbody>
</table>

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
[`.github/workflows/npm-publish.yml`](../../.github/workflows/npm-publish.yml),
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

---

**← Previous** [🐍 Python API](python-api.md) &nbsp;&nbsp;·&nbsp;&nbsp; **Next →** [📜 Repository script usage](scripts.md)

[🏠 Docs home](../README.md) · [OpenAudio](../../README.md) · [Report an issue](https://github.com/alphap365/openaudio/issues)
