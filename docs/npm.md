# npm launcher

The [`@alphap365/openaudio`](https://www.npmjs.com/package/@alphap365/openaudio)
package is a launcher for the Python application. It does not bundle Python or
`pyopenaudio`; it checks the environment, installs the app on request, and then
forwards every argument to it.

The launcher source lives in `.bun/` and uses Bun for development, tests, and
tarball creation. It remains an npm package for end users; release workflows
publish the Bun-packed tarball to npmjs.com and GitHub Packages.

## Launcher development

Run Bun commands from the repository root:

```bash
bun install
bun test
```

The root `package.json` registers `.bun/` as a workspace, `bunfig.toml` points
the test runner at that directory, and the root `bun.lock` records the
workspace. Re-run `bun install` after changing workspace package metadata so
the lockfile stays in sync.

## Requirements

| Dependency | Required | Notes |
|---|---|---|
| Node.js | Yes | 18 or newer |
| Python | Yes | 3.10 or newer, with `pip` |
| [uv](https://docs.astral.sh/uv/getting-started/installation/) | Recommended | Used for an isolated install when present |
| FFmpeg | Yes | Needed to convert downloads |
| VLC | Optional | Needed for streaming playback |

## Install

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
install, use `npx @alphap365/openaudio setup` and
`npx @alphap365/openaudio`.

## Commands

| Command | Purpose |
|---|---|
| `openaudio setup` | Check prerequisites, install or repair `pyopenaudio`, report system dependencies |
| `openaudio setup --force` | Reinstall even when OpenAudio is already available |
| `openaudio setup --python <path>` | Install with a specific interpreter |
| `openaudio setup --install-system-deps` | Install FFmpeg/VLC with winget on Windows |
| `openaudio doctor` | Show the detected environment without changing anything |
| `openaudio --launcher-help` | Show launcher-specific help |

Every other command and flag is passed through to the Python CLI, for example:

```bash
openaudio "https://open.spotify.com/album/..." -f flac
openaudio --search "song name" -q 320k
python -m openaudio --version
```

## How the launcher finds OpenAudio

1. `OPEN_AUDIO_PYTHON`, if set, must point to an interpreter with
   `pyopenaudio` installed.
2. A Python on `PATH` that can import `openaudio` (including an activated
   virtual environment), started as `python -m openaudio`.
3. Console scripts in the locations pip, pipx, and `uv tool` use but that are
   often missing from `PATH`: `~/.local/bin` and
   `%APPDATA%\Python\Python*\Scripts`.
4. An `openaudio` executable on `PATH`.

The launcher excludes its own npm shim from every lookup, so it cannot recurse
into itself.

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
   root to refresh `bun.lock`. `bun test` checks that all four versions match.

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
