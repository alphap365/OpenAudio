"use strict";

const fs = require("node:fs");
const path = require("node:path");

const { isExecutable, runCommand, samePath, which } = require("./platform.cjs");
const {
    MIN_PYTHON_TEXT,
    compareVersions,
    hasOpenAudio,
    pythonCandidates,
    probePython,
} = require("./checks.cjs");

const SELF_MARKER = /openaudio\.cjs|@alphap365[\\/]openaudio/i;
const CONSOLE_SCRIPT_NAMES = ["openaudio", "openaudio.exe", "openaudio.cmd", "openaudio.bat"];

/**
 * Were we invoked through our own npm shim?
 *
 * npm installs a symlink (POSIX) or a .cmd wrapper (Windows) named
 * `openaudio`. Resolving that as the Python CLI would recurse forever, so it
 * must be excluded from every lookup.
 */
function isSelfShim(file, options = {}) {
    if (!file) {
        return false;
    }

    const selfFile = options.selfFile ?? null;
    const selfBinDir = options.selfBinDir ?? null;
    const platform = options.platform ?? process.platform;
    const resolved = path.resolve(file);

    if (selfFile && samePath(resolved, selfFile, platform)) {
        return true;
    }

    if (selfBinDir && samePath(path.dirname(resolved), selfBinDir, platform)) {
        return /^openaudio(\.(exe|cmd|bat|ps1|sh))?$/i.test(path.basename(resolved));
    }

    try {
        const stat = fs.lstatSync(resolved);
        if (stat.isSymbolicLink()) {
            try {
                const real = fs.realpathSync.native(resolved);
                if (selfFile && samePath(real, selfFile, platform)) {
                    return true;
                }
            } catch {
                // Broken symlink: ignore it below.
            }
        }
        if (stat.size > 0 && stat.size <= 8192 && !/\.exe$/i.test(resolved)) {
            const text = fs.readFileSync(resolved, "utf8");
            if (SELF_MARKER.test(text)) {
                return true;
            }
        }
    } catch {
        return false;
    }

    return false;
}

function targetFromPython(candidate, run) {
    const python = probePython(candidate, run);
    if (!python) {
        return null;
    }
    const minimumVersion = MIN_PYTHON_TEXT.split(".").map((part) => Number.parseInt(part, 10));
    if (compareVersions(python.version, minimumVersion) < 0) {
        return null;
    }
    const installed = hasOpenAudio(python, run);
    if (!installed) {
        return null;
    }
    return {
        command: python.pythonPath || python.command,
        args: ["-m", "openaudio"],
        kind: "python",
        label: `${python.label} -m openaudio`,
        python,
        versionText: installed.versionText,
    };
}

/**
 * Work out how to start the Python app.
 *
 * Order: explicit override, Python interpreters on PATH, known console-script
 * directories, then a guarded PATH scan.
 *
 * @returns {{ target: null | { command: string, args: string[], kind: string, label: string, python?: object, versionText?: string }, notes: string[] }}
 */
function resolveTarget(options = {}) {
    const env = options.env ?? process.env;
    const platform = options.platform ?? process.platform;
    const run = options.run ?? runCommand;
    const whichFn = options.which ?? which;
    const selfFile = options.selfFile ?? null;
    const selfBinDir = options.selfBinDir ?? null;
    const extraDirs = options.extraDirs ?? [];
    const notes = [];

    const explicit = (env.OPEN_AUDIO_PYTHON || "").trim();
    if (explicit) {
        const target = targetFromPython({ command: explicit, args: [], label: explicit }, run);
        if (target) {
            return { target: { ...target, explicit: true }, notes };
        }
        notes.push(
            `OPEN_AUDIO_PYTHON is set to ${explicit}, but it is not a Python 3.10+ interpreter with pyopenaudio installed.`,
        );
    }

    const minimumVersion = MIN_PYTHON_TEXT.split(".").map((part) => Number.parseInt(part, 10));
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

        if (compareVersions(python.version, minimumVersion) < 0) {
            notes.push(
                `Found Python ${python.versionText} (${python.label}); OpenAudio needs 3.10 or newer.`,
            );
            continue;
        }

        const installed = hasOpenAudio(python, run);
        if (installed) {
            return {
                target: {
                    command: python.pythonPath || python.command,
                    args: ["-m", "openaudio"],
                    kind: "python",
                    label: `${python.label} -m openaudio`,
                    python,
                    versionText: installed.versionText,
                },
                notes,
            };
        }
        notes.push(
            `Python ${python.versionText} (${python.label}) is available, but pyopenaudio is not installed for it.`,
        );
    }

    for (const directory of extraDirs) {
        for (const name of CONSOLE_SCRIPT_NAMES) {
            const candidate = path.join(directory, name);
            if (!isExecutable(candidate, platform)) {
                continue;
            }
            if (isSelfShim(candidate, { selfFile, selfBinDir, platform })) {
                continue;
            }
            return {
                target: {
                    command: candidate,
                    args: [],
                    kind: "script",
                    label: candidate,
                },
                notes,
            };
        }
    }

    const onPath = whichFn("openaudio", { env, platform });
    if (onPath) {
        if (!isSelfShim(onPath, { selfFile, selfBinDir, platform })) {
            return {
                target: { command: onPath, args: [], kind: "script", label: onPath },
                notes,
            };
        }
        notes.push("Ignored the npm launcher shim while looking for the Python CLI.");
    }

    return { target: null, notes };
}

function targetArguments(target, argv) {
    return [...target.args, ...argv];
}

module.exports = {
    CONSOLE_SCRIPT_NAMES,
    isSelfShim,
    resolveTarget,
    targetArguments,
};
