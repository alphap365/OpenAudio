"use strict";

const assert = require("node:assert/strict");
const { test } = require("node:test");

const {
    installWithUv,
    needsInstall,
    parseVersionTuple,
    probeTargetVersion,
    uvToolInstallArgs,
} = require("../lib/setup.cjs");

function recordingRun(handler) {
    const calls = [];
    const run = (command, args = []) => {
        calls.push([command, ...args]);
        return { ok: false, status: 1, stdout: "", stderr: "", error: null, ...handler(command, args) };
    };
    run.calls = calls;
    return run;
}

test("uv tool install does not force a system Python by default", () => {
    assert.deepEqual(uvToolInstallArgs(null), ["tool", "install", "--force", "pyopenaudio"]);
    assert.deepEqual(uvToolInstallArgs("C:\\Python312\\python.exe"), [
        "tool",
        "install",
        "--force",
        "--python",
        "C:\\Python312\\python.exe",
        "pyopenaudio",
    ]);
});

test("uv install retries once after removing a broken partial install", () => {
    let installs = 0;
    const run = recordingRun((command, args) => {
        if (command === "uv" && args[0] === "--version") {
            return { ok: true, stdout: "uv 0.5.0\n" };
        }
        if (command === "uv" && args[1] === "install") {
            installs += 1;
            return installs > 1 ? { ok: true } : { ok: false, stderr: "Access is denied" };
        }
        return { ok: true };
    });

    assert.equal(installWithUv(run), true);
    assert.equal(installs, 2);
    assert.ok(run.calls.some((call) => call.join(" ") === "uv tool uninstall pyopenaudio"));
});

test("uv install reports unavailable uv without attempting an install", () => {
    const run = recordingRun(() => ({ ok: false }));

    assert.equal(installWithUv(run), false);
    assert.deepEqual(run.calls, [["uv", "--version"]]);
});

test("an outdated Python install needs reinstalling, a current one does not", () => {
    const run = recordingRun(() => ({ ok: false }));
    const older = { kind: "python", versionText: "1.1.3", command: "python", args: ["-m", "openaudio"] };
    const current = { kind: "python", versionText: "1.2.3", command: "python", args: ["-m", "openaudio"] };

    assert.equal(needsInstall(older, run, "1.2.3"), true);
    assert.equal(needsInstall(current, run, "1.2.3"), false);
    assert.equal(run.calls.length, 0);
});

test("console-script versions are probed with --version", () => {
    const run = recordingRun((command, args) =>
        command.endsWith("openaudio.exe") && args.includes("--version")
            ? { ok: true, stdout: "OpenAudio 1.0.9\n" }
            : { ok: false },
    );
    const target = { kind: "script", command: "C:\\bin\\openaudio.exe", args: [], label: "C:\\bin\\openaudio.exe" };

    assert.equal(probeTargetVersion(target, run), "1.0.9");
    assert.equal(needsInstall(target, run, "1.2.3"), true);
});

test("a broken console script needs reinstalling", () => {
    const run = recordingRun(() => ({ ok: false }));
    const target = { kind: "script", command: "C:\\bin\\openaudio.exe", args: [], label: "C:\\bin\\openaudio.exe" };

    assert.equal(needsInstall(target, run, "1.2.3"), true);
    assert.equal(needsInstall(null, run, "1.2.3"), true);
});

test("parseVersionTuple extracts semver tuples", () => {
    assert.deepEqual(parseVersionTuple("pyopenaudio 1.2.3"), [1, 2, 3]);
    assert.equal(parseVersionTuple("unknown"), null);
    assert.equal(parseVersionTuple(null), null);
});
