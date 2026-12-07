# System dependencies

The Python package versions resolved in `uv.lock` include native extensions
(`rapidfuzz`, `Pillow`, `cffi`, `curl-cffi`, and `pymongo`). Their standard
Windows, Linux, and macOS wheels do not normally need separate development
libraries. Android/Termux does not use glibc-based Linux wheels, so native
packages may need to build locally.

| Package or feature | System dependency | Windows | Linux | macOS | Android (Termux) |
| --- | --- | --- | --- | --- | --- |
| Audio conversion and embedding | FFmpeg executable | Required | Required | Required | Required |
| `rapidfuzz` native extension | Microsoft Visual C++ 2015-2022 runtime | Required | Usually provided by the distribution | Not required | C/C++ toolchain may be needed |
| Native Python wheels (`Pillow`, `cffi`, `curl-cffi`, `pymongo`, `rapidfuzz`) | Compiler and package headers when no compatible wheel is available | Not normally needed | Not normally needed | Not normally needed | May be required; setup installs the Termux build tools and Pillow headers |
| `python-vlc` streaming | Native LibVLC runtime and VLC plugins | Optional | Optional | Optional | No generally supported Termux runtime; device and plugin availability vary |
| Source-checkout/install scripts | `uv`; `git` for `install.sh` | Required by the scripts | Required by the scripts | Required by the scripts | Required by the scripts |

## Automatic resolution

`scripts/setup.sh` and `scripts/install.sh` call
[`resolve-system-deps.sh`](../scripts/resolve-system-deps.sh) before syncing
Python dependencies. It installs FFmpeg when missing on Linux and macOS, and
installs FFmpeg plus the native build prerequisites on Termux. On Windows,
`setup.bat` uses `winget` to install FFmpeg and the Microsoft Visual C++
Redistributable when they are missing.

The setup scripts do not install VLC/LibVLC because streaming is optional and
the native runtime is not consistently packaged across platforms. Install it
separately if you want to use `--stream`:

| Platform | LibVLC installation |
| --- | --- |
| Windows | Install VLC from VideoLAN or run `winget install VideoLAN.VLC` |
| Linux (Ubuntu/Debian) | `sudo apt install vlc` |
| Linux (Fedora) | Install VLC from a repository that provides it (often RPM Fusion) |
| Linux (Arch) | `sudo pacman -S vlc` |
| macOS | `brew install --cask vlc` |
| Android (Termux) | A compatible LibVLC shared library and audio output plugin are not generally available; streaming may not work |

If LibVLC is installed outside the standard library paths, see the
`PYTHON_VLC_LIB_PATH` and `PYTHON_VLC_MODULE_PATH` notes in the
[requirements section](../README.md#requirements).

## Manual package commands

The setup scripts resolve the required FFmpeg dependency for supported package
managers. To install it manually:

| Platform | Command |
| --- | --- |
| Windows | `winget install Gyan.FFmpeg` |
| Ubuntu/Debian | `sudo apt install ffmpeg` |
| Fedora | `sudo dnf install ffmpeg` (may require RPM Fusion) |
| Arch | `sudo pacman -S ffmpeg` |
| macOS | `brew install ffmpeg` |
| Android (Termux) | `pkg install ffmpeg` |

On Termux, the resolver also installs `clang`, `cmake`, `make`, `pkg-config`,
`libffi`, `zlib`, and Pillow's image-library headers (`libjpeg-turbo`,
`freetype`, `libpng`, `libwebp`, and `libtiff`) for native Python packages
that cannot use a compatible wheel.
