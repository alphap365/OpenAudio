"use strict";

const fs = require("node:fs");
const path = require("node:path");

const { isExecutable, runCommand, which } = require("./platform.cjs");

const MIN_PYTHON = [3, 10];
const MIN_PYTHON_TEXT = "3.10";

const PYTHON_PROBE = [
    "import sys",
    'print("%d.%d.%d" % sys.version_info[:3])',
    "print(sys.executable)",
].join("; ");

const OPEN_AUDIO_PROBE = [
    "import importlib.util",
    "try:",
    "    from importlib.metadata import version as _v",
    '    _version = _v("pyopenaudio")',
    "except Exception:",
    '    _version = ""',
    'print(_version or "unknown")',
    'raise SystemExit(0 if importlib.util.find_spec("openaudio") else 1)',
].join("\n");

function compareVersions(left, right) {
    const a = Array.isArray(left) ? left : [];
    const b = Array.isArray(right) ? right : [];
    const length = Math.max(a.length, b.length);
    for (let index = 0; index < length; index += 1) {
        const diff = (a[index] ?? 0) - (b[index] ?? 0);
        if (diff !== 0) {
            return diff > 0 ? 1 : -1;
        }
    }
    return 0;
}

function pythonCandidates(platform = process.platform) {
    const candidates = [];
    if (platform === "win32") {
        candidates.push({ command: "py", args: ["-3"], label: "py -3" });
    }
    candidates.push({ command: "python3", args: [], label: "python3" });
    candidates.push({ command: "python", args: [], label: "python" });
    return candidates;
}

function probePython(candidate, run = runCommand) {
    const result = run(candidate.command, [...candidate.args, "-c", PYTHON_PROBE]);
    if (!result.ok || !result.stdout) {
        return null;
    }

    const lines = result.stdout
        .split(/\r?\n/)
        .map((line) => line.trim())
        .filter(Boolean);
    const versionLine = lines.find((line) => /^\d+\.\d+\.\d+$/.test(line));
    if (!versionLine) {
        return null;
    }

    const version = versionLine.split(".").map((part) => Number.parseInt(part, 10));
    const executable = [...lines].reverse().find((line) => path.isAbsolute(line));

    return {
        command: candidate.command,
        args: candidate.args,
        label: candidate.label,
        version,
        versionText: versionLine,
        pythonPath: executable && path.isAbsolute(executable) ? executable : null,
    };
}

function pythonCommand(python) {
    return python.pythonPath ? [python.pythonPath] : [python.command, ...python.args];
}

function hasOpenAudio(python, run = runCommand) {
    const [command, ...args] = pythonCommand(python);
    const result = run(command, [...args, "-c", OPEN_AUDIO_PROBE]);
    if (!result.ok) {
        return null;
    }
    const versionText = (result.stdout || "").trim().split(/\r?\n/).pop() || "unknown";
    return { versionText: versionText || "unknown" };
}

/**
 * Find the first supported Python interpreter, keeping rejected ones for
 * actionable diagnostics.
 */
function detectPython(options = {}) {
    const platform = options.platform ?? process.platform;
    const run = options.run ?? runCommand;
    const rejected = [];
    const seen = new Set();

    for (const candidate of pythonCandidates(platform)) {
        const python = probePython(candidate, run);
        if (!python) {
            continue;
        }
        const key = (python.pythonPath || python.label).toLowerCase();
        if (seen.has(key)) {
            continue;
        }
        seen.add(key);
        if (compareVersions(python.version, MIN_PYTHON) >= 0) {
            return { python, rejected };
        }
        rejected.push(python);
    }

    return { python: null, rejected };
}

function findUv(run = runCommand) {
    const result = run("uv", ["--version"]);
    if (!result.ok) {
        return null;
    }
    const text = (result.stdout || "").trim();
    const match = /uv\s+(\d+\.\d+\.\d+[^\s]*)/.exec(text);
    return { versionText: match ? match[1] : text || "installed" };
}

function findPipx(run = runCommand) {
    const result = run("pipx", ["--version"]);
    if (!result.ok) {
        return null;
    }
    const text = (result.stdout || "").trim();
    const match = /(\d+\.\d+\.\d+[^\s]*)/.exec(text);
    return { versionText: match ? match[1] : text || "installed" };
}

function findFfmpeg(run = runCommand) {
    const result = run("ffmpeg", ["-version"]);
    if (!result.ok && !result.stdout) {
        return null;
    }
    const firstLine = (result.stdout || "").split(/\r?\n/).find(Boolean) ?? "";
    const match = /ffmpeg version (\S+)/i.exec(firstLine);
    return { versionText: match ? match[1] : "installed" };
}

function findVlc(options = {}) {
    const env = options.env ?? process.env;
    const platform = options.platform ?? process.platform;
    const run = options.run ?? runCommand;

    const candidates = [];
    if (platform === "win32") {
        const roots = [env.ProgramFiles, env["ProgramFiles(x86)"]].filter(Boolean);
        for (const root of roots) {
            candidates.push(path.join(root, "VideoLAN", "VLC", "vlc.exe"));
        }
    } else if (platform === "darwin") {
        candidates.push("/Applications/VLC.app/Contents/MacOS/VLC");
    }

    for (const candidate of candidates) {
        if (isExecutable(candidate, platform)) {
            return { versionText: "installed" };
        }
    }

    const onPath = which("vlc", { env, platform });
    if (onPath) {
        return { versionText: "installed" };
    }

    if (platform !== "win32" && platform !== "darwin") {
        const result = run("vlc", ["--version"]);
        if (result.ok) {
            return { versionText: "installed" };
        }
    }

    return null;
}

/**
 * Directories where pip, pipx, and `uv tool install` place console scripts.
 * These are frequently missing from PATH, which is why the launcher checks
 * them explicitly.
 */
function userScriptDirs(options = {}) {
    const env = options.env ?? process.env;
    const platform = options.platform ?? process.platform;
    const home = env.HOME || env.USERPROFILE;

    const dirs = [];
    if (home) {
        dirs.push(path.join(home, ".local", "bin"));
    }

    if (platform === "win32" && env.APPDATA) {
        const pythonRoot = path.join(env.APPDATA, "Python");
        for (const entry of safeReaddir(pythonRoot)) {
            if (/^Python\d+$/i.test(entry)) {
                dirs.push(path.join(pythonRoot, entry, "Scripts"));
            }
        }
    }

    return [...new Set(dirs)];
}

function safeReaddir(directory) {
    try {
        return fs.readdirSync(directory);
    } catch {
        return [];
    }
}

function ffmpegInstructions(platform = process.platform, env = process.env) {
    if (env.TERMUX_VERSION || fs.existsSync("/data/data/com.termux")) {
        return "pkg update && pkg install ffmpeg";
    }
    if (platform === "win32") {
        return "winget install Gyan.FFmpeg";
    }
    if (platform === "darwin") {
        return "brew install ffmpeg";
    }
    return "sudo apt install ffmpeg  (Debian/Ubuntu) or the equivalent for your distribution";
}

function vlcInstructions(platform = process.platform) {
    if (platform === "win32") {
        return "winget install VideoLAN.VLC";
    }
    if (platform === "darwin") {
        return "brew install --cask vlc";
    }
    return "install VLC with your package manager (e.g. sudo apt install vlc)";
}

module.exports = {
    MIN_PYTHON_TEXT,
    compareVersions,
    detectPython,
    ffmpegInstructions,
    findFfmpeg,
    findPipx,
    findUv,
    findVlc,
    hasOpenAudio,
    probePython,
    pythonCandidates,
    pythonCommand,
    userScriptDirs,
    vlcInstructions,
};
