# System dependencies

The Python package versions resolved in `uv.lock` include native extensions
(`rapidfuzz`, `Pillow`, `cffi`, `curl-cffi`, and `pymongo`). Their standard
Windows, Linux, and macOS wheels do not normally need separate development
libraries. Android/Termux does not use glibc-based Linux wheels, so native
packages may need to build locally.

| Package or feature | System dependency | Windows | Linux | macOS | Android (Termux) |
| --- | --- | --- | --- | --- | --- |
| Audio conversion and embedding | FFmpeg executable | Required | Required | Required | Required |
| `rapidfuzz` native extension | Microsoft Visual C++ 2015-2022 runtime | Installed by setup | Usually provided by the distribution | Not required | C/C++ toolchain may be needed |
| Native Python wheels (`Pillow`, `cffi`, `curl-cffi`, `pymongo`, `rapidfuzz`) | Compiler, Python headers, and package headers | C++ Build Tools installed by setup | Installed by setup | Xcode Command Line Tools plus Homebrew build tools | Installed by setup |
| `python-vlc` streaming | Native LibVLC runtime and VLC plugins | Installed by setup | Installed by setup | Installed by setup | VLC package installed by setup; Android audio/plugin support can vary |
| Source-checkout/install scripts | `uv`; `git` for `install.sh` | Required by the scripts | Required by the scripts | Required by the scripts | Required by the scripts |

## Automatic resolution

`scripts/setup.sh` and `scripts/install.sh` call
[`resolve-system-deps.sh`](../scripts/resolve-system-deps.sh) before syncing
Python dependencies. The resolver installs compiler/build prerequisites,
FFmpeg, and VLC through the platform package manager. On macOS, install Xcode
Command Line Tools first (`xcode-select --install`); Homebrew installs CMake,
pkg-config, FFmpeg, and VLC. On Windows, `setup.bat` uses `winget` to install
the Microsoft Visual C++ Redistributable, C++ Build Tools, FFmpeg, and VLC.
Package managers may request administrator permission, and installed commands
may require opening a new terminal to refresh `PATH`.

| Platform | LibVLC installation |
| --- | --- |
| Windows | `winget install VideoLAN.VLC` |
| Linux (Ubuntu/Debian) | `sudo apt install vlc` |
| Linux (Fedora) | `sudo dnf install vlc` (may require RPM Fusion) |
| Linux (Arch) | `sudo pacman -S vlc` |
| macOS | `brew install --cask vlc` |
| Android (Termux) | `pkg install vlc`; audio output/plugin support may vary by device |

If LibVLC is installed outside the standard library paths, see the
`PYTHON_VLC_LIB_PATH` and `PYTHON_VLC_MODULE_PATH` notes in the
[requirements section](../README.md#requirements).

## Manual package commands

The setup scripts install these dependencies automatically. To install FFmpeg
manually:

| Platform | Command |
| --- | --- |
| Windows | `winget install Gyan.FFmpeg` |
| Ubuntu/Debian | `sudo apt install ffmpeg` |
| Fedora | `sudo dnf install ffmpeg` (may require RPM Fusion) |
| Arch | `sudo pacman -S ffmpeg` |
| macOS | `brew install ffmpeg` |
| Android (Termux) | `pkg install ffmpeg` |

The resolver installs a compiler toolchain, CMake, pkg-config, Python headers,
and native library headers on Linux. On Termux it updates and upgrades packages,
then installs `python`, `python-pip`, `build-essential`, `clang`, `make`,
`cmake`, `ninja`, `pkg-config`, `rust`, `binutils`, `git`, `libffi`, `openssl`,
`zlib`, `libjpeg-turbo`, `libpng`, `libxml2`, `libxslt`, `freetype`,
`libsqlite`, `libzmq`, `libsodium`, `libgmp`, `libmpc`, `libmpfr`, `libwebp`,
`libtiff`, `ffmpeg`, and `vlc`.
