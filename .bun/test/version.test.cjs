"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { test } = require("node:test");

const repoRoot = path.resolve(__dirname, "..", "..");

function read(relativePath) {
    return fs.readFileSync(path.join(repoRoot, relativePath), "utf8");
}

function pyprojectVersion() {
    const match = /^version\s*=\s*"([^"]+)"/m.exec(read("pyproject.toml"));
    assert.ok(match, "pyproject.toml should declare a version");
    return match[1];
}

function packageVersion() {
    return JSON.parse(read(".bun/package.json")).version;
}

function lockVersion() {
    const match = /^    "\.bun": \{\r?\n      "name": "[^"]+",\r?\n      "version": "([^"]+)"/m.exec(
        read("bun.lock"),
    );
    assert.ok(match, "bun.lock should include the launcher workspace");
    return match[1];
}

function pythonVersion() {
    const match = /^__version__\s*=\s*"([^"]+)"/m.exec(read("src/openaudio/__init__.py"));
    assert.ok(match, "src/openaudio/__init__.py should declare __version__");
    return match[1];
}

test("the launcher workspace version matches the Python package version", () => {
    assert.equal(packageVersion(), pyprojectVersion());
    assert.equal(packageVersion(), pythonVersion());
    assert.equal(packageVersion(), lockVersion());
});

test("the npm tarball ships every runtime file", () => {
    const packageJson = JSON.parse(read(".bun/package.json"));
    assert.ok(packageJson.files.includes("bin/"));
    assert.ok(packageJson.files.includes("lib/"));
    assert.equal(packageJson.bin.openaudio, "bin/openaudio.cjs");
});
