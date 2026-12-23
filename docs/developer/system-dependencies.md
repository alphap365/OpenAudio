[Home](../README.md) · [Install](../getting-started/installation.md) · [TUI](../user-guide/tui.md) · [CLI](../user-guide/cli.md) · [Config](../user-guide/configuration.md) · [FAQ](../user-guide/faq.md) · [Developers](architecture.md)

# System dependencies

*Native packages and automatic setup.*

[Docs](../README.md) › Developer › **System dependencies**

---

The Python package versions resolved in `uv.lock` include native extensions
(`rapidfuzz`, `Pillow`, `cffi`, `curl-cffi`, and `pymongo`). Their standard
Windows, Linux, and macOS wheels do not normally need separate development
libraries. Android/Termux does not use glibc-based Linux wheels, so native
packages may need to build locally.

<table width="100%" align="center">
<thead>
<tr>
<th align="center">Package or feature</th>
<th align="center">System dependency</th>
<th align="center">Windows</th>
<th align="center">Linux</th>
<th align="center">macOS</th>
<th align="center">Android (Termux)</th>
</tr>
</thead>
<tbody>
<tr>
<td align="center">Audio conversion and embedding</td>
<td align="center">FFmpeg executable</td>
<td align="center">Required</td>
<td align="center">Required</td>
<td align="center">Required</td>
<td align="center">Required</td>
</tr>
<tr>
<td align="center"><code>rapidfuzz</code> native extension</td>
<td align="center">Microsoft Visual C++ 2015-2022 runtime</td>
<td align="center">Installed by setup</td>
<td align="center">Usually provided by the distribution</td>
<td align="center">Not required</td>
<td align="center">C/C++ toolchain may be needed</td>
</tr>
<tr>
<td align="center">Native Python wheels (<code>Pillow</code>, <code>cffi</code>, <code>curl-cffi</code>, <code>pymongo</code>, <code>rapidfuzz</code>)</td>
<td align="center">Compiler, Python headers, and package headers</td>
<td align="center">C++ Build Tools installed by setup</td>
<td align="center">Installed by setup</td>
<td align="center">Xcode Command Line Tools plus Homebrew build tools</td>
<td align="center">Installed by setup</td>
</tr>
<tr>
<td align="center"><code>python-vlc</code> streaming</td>
<td align="center">Native LibVLC runtime and VLC plugins</td>
<td align="center">Installed by setup</td>
<td align="center">Installed by setup</td>
<td align="center">Installed by setup</td>
<td align="center">VLC package installed by setup; Android audio/plugin support can vary</td>
</tr>
<tr>
<td align="center">Source-checkout/install scripts</td>
<td align="center"><code>uv</code>; <code>git</code> for <code>install.sh</code></td>
<td align="center">Required by the scripts</td>
<td align="center">Required by the scripts</td>
<td align="center">Required by the scripts</td>
<td align="center">Required by the scripts</td>
</tr>
</tbody>
</table>

## Automatic resolution

`scripts/setup.sh` and `scripts/install.sh` call
[`resolve-system-deps.sh`](../../scripts/resolve-system-deps.sh) before syncing
Python dependencies. The resolver installs compiler/build prerequisites,
FFmpeg, and VLC through the platform package manager. On macOS, install Xcode
Command Line Tools first (`xcode-select --install`); Homebrew installs CMake,
pkg-config, FFmpeg, and VLC. On Windows, `setup.bat` uses `winget` to install
the Microsoft Visual C++ Redistributable, C++ Build Tools, FFmpeg, and VLC.
Package managers may request administrator permission, and installed commands
may require opening a new terminal to refresh `PATH`.

<table width="100%" align="center">
<thead>
<tr>
<th align="center">Platform</th>
<th align="center">LibVLC installation</th>
</tr>
</thead>
<tbody>
<tr>
<td align="center">Windows</td>
<td align="center"><code>winget install VideoLAN.VLC</code></td>
</tr>
<tr>
<td align="center">Linux (Ubuntu/Debian)</td>
<td align="center"><code>sudo apt install vlc</code></td>
</tr>
<tr>
<td align="center">Linux (Fedora)</td>
<td align="center"><code>sudo dnf install vlc</code> (may require RPM Fusion)</td>
</tr>
<tr>
<td align="center">Linux (Arch)</td>
<td align="center"><code>sudo pacman -S vlc</code></td>
</tr>
<tr>
<td align="center">macOS</td>
<td align="center"><code>brew install --cask vlc</code></td>
</tr>
<tr>
<td align="center">Android (Termux)</td>
<td align="center"><code>pkg install vlc</code>; audio output/plugin support may vary by device</td>
</tr>
</tbody>
</table>

If LibVLC is installed outside the standard library paths, see the
`PYTHON_VLC_LIB_PATH` and `PYTHON_VLC_MODULE_PATH` notes in the
[requirements section](../getting-started/installation.md#requirements).

## Manual package commands

The setup scripts install these dependencies automatically. To install FFmpeg
manually:

<table width="100%" align="center">
<thead>
<tr>
<th align="center">Platform</th>
<th align="center">Command</th>
</tr>
</thead>
<tbody>
<tr>
<td align="center">Windows</td>
<td align="center"><code>winget install Gyan.FFmpeg</code></td>
</tr>
<tr>
<td align="center">Ubuntu/Debian</td>
<td align="center"><code>sudo apt install ffmpeg</code></td>
</tr>
<tr>
<td align="center">Fedora</td>
<td align="center"><code>sudo dnf install ffmpeg</code> (may require RPM Fusion)</td>
</tr>
<tr>
<td align="center">Arch</td>
<td align="center"><code>sudo pacman -S ffmpeg</code></td>
</tr>
<tr>
<td align="center">macOS</td>
<td align="center"><code>brew install ffmpeg</code></td>
</tr>
<tr>
<td align="center">Android (Termux)</td>
<td align="center"><code>pkg install ffmpeg</code></td>
</tr>
</tbody>
</table>

The resolver installs a compiler toolchain, CMake, pkg-config, Python headers,
and native library headers on Linux. On Termux it updates and upgrades packages,
then installs `python`, `python-pip`, `build-essential`, `clang`, `make`,
`cmake`, `ninja`, `pkg-config`, `rust`, `binutils`, `git`, `libffi`, `openssl`,
`zlib`, `libjpeg-turbo`, `libpng`, `libxml2`, `libxslt`, `freetype`,
`libsqlite`, `libzmq`, `libsodium`, `libgmp`, `libmpc`, `libmpfr`, `libwebp`,
`libtiff`, `ffmpeg`, and `vlc`.

---

**← Previous** [📜 Repository script usage](scripts.md)

[🏠 Docs home](../README.md) · [OpenAudio](../../README.md) · [Report an issue](https://github.com/alphap365/openaudio/issues)
