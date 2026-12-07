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

install_linux_ffmpeg() {
    if command -v apt-get >/dev/null 2>&1; then
        run_as_root apt-get update
        run_as_root apt-get install -y ffmpeg
    elif command -v dnf >/dev/null 2>&1; then
        run_as_root dnf install -y ffmpeg
    elif command -v pacman >/dev/null 2>&1; then
        run_as_root pacman -Sy --needed --noconfirm ffmpeg
    elif command -v zypper >/dev/null 2>&1; then
        run_as_root zypper install -y ffmpeg
    elif command -v apk >/dev/null 2>&1; then
        run_as_root apk add --no-cache ffmpeg
    else
        echo "Error: could not resolve FFmpeg automatically for this Linux distribution." >&2
        echo "Install the ffmpeg package with your system package manager." >&2
        return 1
    fi
}

if is_termux; then
    command -v pkg >/dev/null 2>&1 || {
        echo "Error: Termux package manager 'pkg' was not found." >&2
        exit 1
    }

    echo "Resolving Termux system dependencies for FFmpeg and locked native Python packages..."
    pkg update -y
    pkg install -y \
        python ffmpeg clang cmake make pkg-config libffi zlib \
        libjpeg-turbo freetype libpng libwebp libtiff
elif [[ "$(uname -s)" == "Darwin" ]]; then
    if ! command -v ffmpeg >/dev/null 2>&1; then
        command -v brew >/dev/null 2>&1 || {
            echo "Error: install Homebrew, then run 'brew install ffmpeg'." >&2
            exit 1
        }
        brew install ffmpeg
    fi
elif [[ "$(uname -s)" == "Linux" ]]; then
    if ! command -v ffmpeg >/dev/null 2>&1; then
        echo "Resolving required FFmpeg system dependency..."
        install_linux_ffmpeg
    fi
else
    echo "Error: automatic system dependency setup is unsupported on $(uname -s)." >&2
    exit 1
fi

echo "System dependency resolution complete."
