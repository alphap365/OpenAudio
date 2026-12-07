#!/usr/bin/env bash
set -euo pipefail

is_termux() {
    [[ -n "${TERMUX_VERSION:-}" || -d "/data/data/com.termux" ]]
}

run_as_root() {
    if [[ "${EUID:-$(id -u)}" -eq 0 ]]; then
        "$@"
    elif command -v sudo >/dev/null 2>&1; then
        sudo "$@"
    else
        echo "Error: system package installation requires root or sudo." >&2
        return 1
    fi
}

install_linux_system_dependencies() {
    if command -v apt-get >/dev/null 2>&1; then
        run_as_root apt-get update
        run_as_root apt-get install -y \
            build-essential cmake pkg-config python3-dev \
            libffi-dev zlib1g-dev libjpeg-dev libfreetype6-dev \
            libpng-dev libwebp-dev libtiff-dev ffmpeg vlc
    elif command -v dnf >/dev/null 2>&1; then
        run_as_root dnf install -y \
            gcc gcc-c++ make cmake pkgconf-pkg-config python3-devel \
            libffi-devel zlib-devel libjpeg-turbo-devel freetype-devel \
            libpng-devel libwebp-devel libtiff-devel ffmpeg vlc
    elif command -v pacman >/dev/null 2>&1; then
        run_as_root pacman -Sy --needed --noconfirm \
            base-devel cmake pkgconf python libffi zlib libjpeg-turbo \
            freetype2 libpng libwebp libtiff ffmpeg vlc
    elif command -v zypper >/dev/null 2>&1; then
        run_as_root zypper install -y \
            gcc gcc-c++ make cmake pkg-config python3-devel \
            libffi-devel zlib-devel libjpeg-devel freetype2-devel \
            libpng16-devel libwebp-devel libtiff-devel ffmpeg vlc
    elif command -v apk >/dev/null 2>&1; then
        run_as_root apk add --no-cache \
            build-base cmake pkgconf python3-dev libffi-dev zlib-dev \
            jpeg-dev freetype-dev libpng-dev libwebp-dev tiff-dev ffmpeg vlc
    else
        echo "Error: could not resolve system dependencies for this Linux distribution." >&2
        echo "Install a C/C++ toolchain, Python development headers, FFmpeg, and VLC." >&2
        return 1
    fi
}

install_macos_system_dependencies() {
    command -v brew >/dev/null 2>&1 || {
        echo "Error: install Homebrew to install macOS system dependencies." >&2
        return 1
    }

    if ! xcode-select -p >/dev/null 2>&1; then
        echo "Error: Xcode Command Line Tools are required. Run 'xcode-select --install' and retry." >&2
        return 1
    fi

    echo "Installing macOS build tools, FFmpeg, and VLC..."
    brew install cmake pkg-config ffmpeg
    if [[ ! -d "/Applications/VLC.app" && ! -d "$HOME/Applications/VLC.app" ]] &&
        ! brew list --cask --versions vlc >/dev/null 2>&1; then
        brew install --cask vlc
    fi
}

if is_termux; then
    command -v pkg >/dev/null 2>&1 || {
        echo "Error: Termux package manager 'pkg' was not found." >&2
        exit 1
    }

    echo "Updating Termux packages, then installing build tools, FFmpeg, and VLC..."
    pkg update -y
    pkg upgrade -y
    pkg install -y \
        python python-pip build-essential clang make cmake ninja pkg-config \
        rust binutils git libffi openssl zlib libjpeg-turbo libpng libxml2 \
        libxslt freetype libsqlite libzmq libsodium libgmp libmpc libmpfr \
        libwebp libtiff ffmpeg vlc
elif [[ "$(uname -s)" == "Darwin" ]]; then
    install_macos_system_dependencies
elif [[ "$(uname -s)" == "Linux" ]]; then
    echo "Installing Linux build tools, FFmpeg, and VLC..."
    install_linux_system_dependencies
else
    echo "Error: automatic system dependency setup is unsupported on $(uname -s)." >&2
    exit 1
fi

echo "System dependency resolution complete."
