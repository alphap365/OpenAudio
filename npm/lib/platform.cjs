"use strict";

const fs = require("node:fs");
const path = require("node:path");
const { spawnSync } = require("node:child_process");

const DEFAULT_TIMEOUT_MS = 120000;

/**
 * Run a command without a shell and normalise the result.
 *
 * @param {string} command
 * @param {string[]} args
 * @param {{ cwd?: string, env?: NodeJS.ProcessEnv, stdio?: "pipe" | "inherit", timeout?: number }} [options]
 */
function runCommand(command, args = [], options = {}) {
    const timeout = options.timeout === 0 ? undefined : options.timeout ?? DEFAULT_TIMEOUT_MS;
    const result = spawnSync(command, args, {
        cwd: options.cwd,
        env: options.env ?? process.env,
        encoding: "utf8",
        windowsHide: true,
        shell: false,
        stdio: options.stdio ?? "pipe",
        timeout,
    });

    if (result.error) {
        return {
            ok: false,
            status: null,
            stdout: "",
            stderr: result.error.message,
            error: result.error,
        };
    }

    return {
        ok: result.status === 0,
        status: result.status,
        stdout: result.stdout ?? "",
        stderr: result.stderr ?? "",
        error: null,
    };
}

function pathEntries(env = process.env) {
    const raw = env.PATH ?? env.Path ?? env.path ?? "";
    return raw.split(path.delimiter).filter(Boolean);
}

function windowsExtensions(env = process.env) {
    const raw = env.PATHEXT ?? ".COM;.EXE;.BAT;.CMD";
    return ["", ...raw.split(";").filter(Boolean)];
}

function isExecutable(filePath, platform = process.platform) {
    try {
        const stat = fs.statSync(filePath);
        if (!stat.isFile()) {
            return false;
        }
        if (platform !== "win32") {
            fs.accessSync(filePath, fs.constants.X_OK);
        }
        return true;
    } catch {
        return false;
    }
}

/**
 * Locate an executable without invoking a shell.
 *
 * Unlike `shutil.which`, this is injectable so the resolver stays testable.
 */
function which(command, options = {}) {
    if (!command) {
        return null;
    }

    const env = options.env ?? process.env;
    const platform = options.platform ?? process.platform;
    const hasSeparator = command.includes("/") || command.includes("\\");

    if (hasSeparator) {
        return isExecutable(command, platform) ? path.resolve(command) : null;
    }

    const extensions = platform === "win32" ? windowsExtensions(env) : [""];
    for (const directory of pathEntries(env)) {
        for (const extension of extensions) {
            const candidate = path.join(directory, `${command}${extension}`);
            if (isExecutable(candidate, platform)) {
                return candidate;
            }
        }
    }

    return null;
}

function canonicalPath(filePath) {
    try {
        return fs.realpathSync.native(filePath);
    } catch {
        return path.resolve(filePath);
    }
}

function samePath(left, right, platform = process.platform) {
    if (!left || !right) {
        return false;
    }
    const a = canonicalPath(left);
    const b = canonicalPath(right);
    return platform === "win32" ? a.toLowerCase() === b.toLowerCase() : a === b;
}

module.exports = {
    isExecutable,
    pathEntries,
    runCommand,
    samePath,
    which,
};
