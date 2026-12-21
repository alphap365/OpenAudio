"use strict";

const assert = require("node:assert/strict");
const path = require("node:path");
const { spawnSync } = require("node:child_process");
const { test } = require("node:test");

const { compareVersions, pythonCandidates } = require("../lib/checks.cjs");

const BIN = path.resolve(__dirname, "..", "bin", "openaudio.cjs");

function runBin(args) {
    return spawnSync(process.execPath, [BIN, ...args], {
        encoding: "utf8",
        timeout: 30000,
    });
}

test("compareVersions orders tuples numerically", () => {
    assert.equal(compareVersions([3, 10, 0], [3, 9, 18]), 1);
    assert.equal(compareVersions([3, 10], [3, 10, 2]), -1);
    assert.equal(compareVersions([3, 13, 1], [3, 13, 1]), 0);
});

test("window's python launcher is tried first on win32", () => {
    const candidates = pythonCandidates("win32");
    assert.deepEqual(candidates[0], { command: "py", args: ["-3"], label: "py -3" });
});

test("the launcher prints its own help without needing the Python app", () => {
    const result = runBin(["--launcher-help"]);
    assert.equal(result.status, 0);
    assert.match(result.stdout, /OpenAudio npm launcher/);
    assert.match(result.stdout, /openaudio setup/);
});

test("setup --help documents the installation flow", () => {
    const result = runBin(["setup", "--help"]);
    assert.equal(result.status, 0);
    assert.match(result.stdout, /openaudio setup/);
    assert.match(result.stdout, /pyopenaudio/);
});

test("unknown setup options fail with guidance", () => {
    const result = runBin(["setup", "--nope"]);
    assert.equal(result.status, 1);
    assert.match(result.stderr, /Unknown setup option/);
    assert.match(result.stderr, /setup --help/);
});

test("setup --python requires a value", () => {
    const result = runBin(["setup", "--python"]);
    assert.equal(result.status, 1);
    assert.match(result.stderr, /--python requires an interpreter path/);
});

test("update --help documents the update flow", () => {
    const result = runBin(["update", "--help"]);
    assert.equal(result.status, 0);
    assert.match(result.stdout, /OpenAudio update/);
    assert.match(result.stdout, /pyopenaudio/);
});

test("uninstall --help documents the uninstall flow", () => {
    const result = runBin(["uninstall", "--help"]);
    assert.equal(result.status, 0);
    assert.match(result.stdout, /OpenAudio uninstall/);
    assert.match(result.stdout, /pyopenaudio/);
});

test("unknown uninstall options fail with guidance", () => {
    const result = runBin(["uninstall", "--nope"]);
    assert.equal(result.status, 1);
    assert.match(result.stderr, /Unknown uninstall option/);
    assert.match(result.stderr, /uninstall --help/);
});
