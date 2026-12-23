[Home](../README.md) · [Install](installation.md) · [TUI](../user-guide/tui.md) · [CLI](../user-guide/cli.md) · [Config](../user-guide/configuration.md) · [FAQ](../user-guide/faq.md) · [Developers](../developer/architecture.md)

# Termux guide

*OpenAudio in your pocket, on Android.*

[Docs](../README.md) › Getting started › **Termux guide**

---

OpenAudio runs as a Python command-line app in Termux. It requires Python 3.10 or newer and the system `ffmpeg` executable.

## Install

1. Update Termux and install the base packages:

   ```bash
   pkg update && pkg upgrade
   pkg install python git
   ```

2. Confirm that the installed Python meets the project requirement:

   ```bash
   python --version
   ```

   It must report Python 3.10 or newer.

3. Clone OpenAudio:

   ```bash
   git clone https://github.com/alphap365/openaudio.git
   cd openaudio
   ```

4. Install the project. If `uv` is available in your Termux environment, run
   the setup script; it resolves FFmpeg and the native build dependencies
   needed by locked Python packages before syncing:

   ```bash
   bash scripts/setup.sh
   ```

   Otherwise, resolve system dependencies first, then create a virtual
   environment and install with pip:

   ```bash
   bash scripts/resolve-system-deps.sh
   python -m venv .venv
   .venv/bin/python -m pip install --upgrade pip
   .venv/bin/python -m pip install .
   ```

5. Start the compact mobile interface:

   ```bash
   uv run openaudio --mobile
   ```

   If you installed with pip, use `.venv/bin/openaudio --mobile`.

To open the full Textual interface (including the Stream tab), use:

```bash
uv run openaudio --interactive
```

> [!WARNING]
> Streaming in Termux requires a Termux-compatible LibVLC shared library and
> audio output plugin, which are not generally available. See the
> [system dependency guide](../developer/system-dependencies.md) before trying the Stream tab.

To run a download directly, pass a URL or search query:

```bash
.venv/bin/openaudio "https://music.youtube.com/playlist?list=PLAYLIST_ID" --mobile
.venv/bin/openaudio --search "Artist Song" --mobile
```

## Shared music storage

To let OpenAudio write to shared Android storage, grant Termux storage access:

```bash
termux-setup-storage
```

Accept Android's permission prompt. OpenAudio uses a writable shared Music directory when available; otherwise its fallback is `~/Music`. You can also set `output_dir` in the OpenAudio configuration file to a directory under `~/storage/shared`.

## Troubleshooting

- If installation reports an unsupported Python version, update Termux packages and confirm that `python --version` is at least 3.10.
- If audio conversion fails, check that FFmpeg is installed with `ffmpeg -version`.
- If shared storage is unavailable, run `termux-setup-storage` again and check Termux's storage permission in Android settings.
- If a download is slow or fails, retry on a stable network and verify that the source URL is publicly accessible.

---

**← Previous** [📦 Installation](installation.md) &nbsp;&nbsp;·&nbsp;&nbsp; **Next →** [🖥️ Interactive TUI guide](../user-guide/tui.md)

[🏠 Docs home](../README.md) · [OpenAudio](../../README.md) · [Report an issue](https://github.com/alphap365/openaudio/issues)
