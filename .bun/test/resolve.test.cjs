"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { test } = require("node:test");

const { isSelfShim, resolveTarget } = require("../lib/resolve.cjs");

const FAKE_PYTHON = path.join(os.tmpdir(), "fake-python", "python");

function fakeRun(handlers) {
    return (command, args) => {
        const key = [command, ...args].join(" ");
        for (const handler of handlers) {
            if (handler.match(command, args, key)) {
                return {
                    ok: true,
                    status: 0,
                    stdout: "",
                    stderr: "",
                    error: null,
                    ...handler.result,
                };
            }
        }
        return { ok: false, status: 1, stdout: "", stderr: "not found", error: null };
    };
}

function pythonHandler(command, version, pythonPath = FAKE_PYTHON, installed = true) {
    return {
        match: (cmd, args) => cmd === command && args.some((arg) => arg.includes("version_info")),
        result: { stdout: `${version}\n${pythonPath}\n` },
    };
}

function moduleHandler(command, version = "1.1.3") {
    return {
        match: (cmd, args) => cmd === command && args.some((arg) => arg.includes("find_spec")),
        result: { stdout: `${version}\n` },
    };
}

function tempDir() {
    return fs.mkdtempSync(path.join(os.tmpdir(), "openaudio-npm-"));
}

test("uses OPEN_AUDIO_PYTHON when the interpreter has pyopenaudio", () => {
    const run = fakeRun([
        pythonHandler(FAKE_PYTHON, "3.12.4"),
        moduleHandler(FAKE_PYTHON),
    ]);

    const { target } = resolveTarget({
        env: { OPEN_AUDIO_PYTHON: FAKE_PYTHON, PATH: "" },
        platform: "linux",
        run,
        which: () => null,
    });

    assert.equal(target?.command, FAKE_PYTHON);
    assert.deepEqual(target?.args, ["-m", "openaudio"]);
    assert.equal(target?.versionText, "1.1.3");
    assert.equal(target?.explicit, true);
});

test("reports a broken OPEN_AUDIO_PYTHON override instead of silently ignoring it", () => {
    const run = fakeRun([]);

    const { target, notes } = resolveTarget({
        env: { OPEN_AUDIO_PYTHON: FAKE_PYTHON, PATH: "" },
        platform: "linux",
        run,
        which: () => null,
    });

    assert.equal(target, null);
    assert.ok(notes.some((note) => note.includes("OPEN_AUDIO_PYTHON")));
});

test("falls back to the next Python candidate", () => {
    const fallback = path.join(os.tmpdir(), "fallback-python");
    const run = fakeRun([
        {
            match: (command, args) => command === "python3" && args.some((arg) => arg.includes("version_info")),
            result: { ok: false, status: 127, stdout: "", stderr: "missing" },
        },
        pythonHandler("python", "3.11.9", fallback),
        moduleHandler(fallback),
    ]);

    const { target } = resolveTarget({
        env: { PATH: "" },
        platform: "linux",
        run,
        which: () => null,
    });

    assert.equal(target?.command, fallback);
    assert.deepEqual(target?.args, ["-m", "openaudio"]);
});

test("rejects Python older than 3.10 with a note", () => {
    const run = fakeRun([
        pythonHandler("python3", "3.9.18", FAKE_PYTHON, false),
        pythonHandler("python", "3.9.18", FAKE_PYTHON, false),
    ]);

    const { target, notes } = resolveTarget({
        env: { PATH: "" },
        platform: "linux",
        run,
        which: () => null,
    });

    assert.equal(target, null);
    assert.ok(notes.some((note) => note.includes("3.9.18")));
});

test("skips the npm shim so the launcher cannot recurse into itself", () => {
    const directory = tempDir();
    const shim = path.join(directory, "openaudio.cmd");
    fs.writeFileSync(
        shim,
        '@node "%~dp0\\node_modules\\@alphap365\\openaudio\\bin\\openaudio.cjs" %*\r\n',
    );
    fs.chmodSync(shim, 0o755);

    const { target } = resolveTarget({
        env: { PATH: "" },
        platform: process.platform,
        run: fakeRun([]),
        which: () => shim,
        extraDirs: [directory],
    });

    assert.equal(target, null);
    assert.equal(isSelfShim(shim), true);
});

test("accepts a console script installed outside PATH", () => {
    const directory = tempDir();
    const script = path.join(directory, "openaudio");
    fs.writeFileSync(script, "#!/bin/sh\nexec python -m openaudio \"$@\"\n");
    fs.chmodSync(script, 0o755);

    const { target } = resolveTarget({
        env: { PATH: "" },
        platform: process.platform,
        run: fakeRun([]),
        which: () => null,
        extraDirs: [directory],
    });

    assert.equal(target?.command, script);
    assert.deepEqual(target?.args, []);
    assert.equal(isSelfShim(script), false);
});
