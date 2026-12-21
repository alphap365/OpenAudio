"use strict";

const path = require("node:path");

const { runCommand, which } = require("./platform.cjs");
const {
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
    pythonCommand,
    userScriptDirs,
    vlcInstructions,
} = require("./checks.cjs");
const { resolveTarget } = require("./resolve.cjs");

function parseSetupArgs(argv) {
    const flags = { force: false, installSystemDeps: false, help: false, python: null };
    for (let index = 0; index < argv.length; index += 1) {
        const arg = argv[index];
        if (arg === "--force") {
            flags.force = true;
        } else if (arg === "--install-system-deps") {
            flags.installSystemDeps = true;
        } else if (arg === "--yes" || arg === "-y") {
            flags.installSystemDeps = true;
        } else if (arg === "--help" || arg === "-h") {
            flags.help = true;
        } else if (arg === "--python") {
            const value = argv[index + 1];
            if (!value || value.startsWith("-")) {
                throw new Error("--python requires an interpreter path.");
            }
            flags.python = value;
            index += 1;
        } else {
            throw new Error(`Unknown setup option: ${arg}`);
        }
    }
    return flags;
}

function printSetupHelp() {
    console.log(`OpenAudio setup

Usage:
  openaudio setup [options]

Options:
  --force                 Reinstall even if pyopenaudio is already available
  --python <path>         Use a specific Python interpreter
  --install-system-deps   Also install FFmpeg/VLC where the platform supports it (Windows/winget)
  -h, --help              Show this help

Setup checks Python ${MIN_PYTHON_TEXT}+, installs the pyopenaudio package with
"uv tool install" when uv is available (pipx, then pip, otherwise), upgrades
outdated or broken installs, then reports missing system dependencies such as
FFmpeg and VLC. With uv available, no system Python on PATH is needed: uv
fetches a managed interpreter.`);
}

function padLabel(label) {
    return label.padEnd(10);
}

function logOk(label, value) {
    console.log(`  ${padLabel(label)} ${value}`);
}

function logWarn(label, value) {
    console.log(`  ${padLabel(label)} ${value}`);
}

function launcherVersion() {
    try {
        return require("../package.json").version || null;
    } catch {
        return null;
    }
}

function parseVersionTuple(text) {
    if (!text) {
        return null;
    }
    const match = /(\d+)\.(\d+)\.(\d+)/.exec(text);
    if (!match) {
        return null;
    }
    return [Number(match[1]), Number(match[2]), Number(match[3])];
}

/**
 * Best-known app version for a resolved target. Python targets usually carry
 * the package metadata version; console-script targets (uv/pipx installs)
 * do not, so ask the executable itself. Returns null when unverifiable
 * (e.g. an orphaned script whose venv was half-deleted).
 */
function probeTargetVersion(target, run) {
    if (!target) {
        return null;
    }
    if (parseVersionTuple(target.versionText)) {
        return target.versionText;
    }
    const result = run(target.command, [...(target.args ?? []), "--version"], { timeout: 15000 });
    if (!result.ok) {
        return null;
    }
    const match = /(\d+\.\d+\.\d+)/.exec(result.stdout || "");
    return match ? match[1] : null;
}

/**
 * An install counts as usable only if it runs and is at least as new as this
 * launcher. Anything older, or unverifiable, is (re)installed by setup.
 */
function needsInstall(target, run, expected = launcherVersion()) {
    if (!target) {
        return true;
    }
    if (!parseVersionTuple(expected)) {
        return false;
    }
    const version = parseVersionTuple(probeTargetVersion(target, run));
    if (!version) {
        return true;
    }
    return compareVersions(version, parseVersionTuple(expected)) < 0;
}

function detectRequestedPython(pythonPath, run) {
    if (!pythonPath) {
        return detectPython({ run });
    }
    const python = probePython({ command: pythonPath, args: [], label: pythonPath }, run);
    if (!python) {
        return { python: null, rejected: [] };
    }
    const minimumVersion = MIN_PYTHON_TEXT.split(".").map((part) => Number.parseInt(part, 10));
    if (compareVersions(python.version, minimumVersion) < 0) {
        return { python: null, rejected: [python] };
    }
    return { python, rejected: [] };
}

function pythonMissingMessage(rejected, platform) {
    console.error(`OpenAudio requires Python ${MIN_PYTHON_TEXT} or newer.`);

    for (const python of rejected) {
        console.error(`  Found Python ${python.versionText} (${python.label}); that version is too old.`);
    }

    console.error("\nInstall Python, then run setup again:");
    if (platform === "win32") {
        console.error("  winget install Python.Python.3.13");
        console.error('  (tick "Add python.exe to PATH" in the installer)');
    } else if (platform === "darwin") {
        console.error("  brew install python@3.13");
    } else if (platform === "linux") {
        console.error("  sudo apt install python3 python3-venv   (Debian/Ubuntu)");
    } else {
        console.error("  https://www.python.org/downloads/");
    }
}

function uvToolInstallArgs(pythonArg) {
    const args = ["tool", "install", "--force"];
    if (pythonArg) {
        args.push("--python", pythonArg);
    }
    args.push("pyopenaudio");
    return args;
}

function installWithUv(run, options = {}) {
    const uv = findUv(run);
    if (!uv) {
        return false;
    }

    // Only pin an interpreter when the user asked for one. Forcing the
    // newest system Python makes uv recreate the tool venv (which fails
    // on Windows with "Access is denied" removing the old Scripts dir)
    // and can pick a Python too new for dependency wheels. Without
    // --python, uv reuses or fetches a compatible interpreter itself.
    const pythonArg = options.pythonArg || null;

    console.log(`\nInstalling pyopenaudio with uv ${uv.versionText}...`);
    let result = run("uv", uvToolInstallArgs(pythonArg), { stdio: "inherit", timeout: 0 });
    if (result.ok) {
        return true;
    }

    console.error("\nuv tool install failed; removing any broken partial install and retrying once...");
    run("uv", ["tool", "uninstall", "pyopenaudio"], { stdio: "inherit", timeout: 0 });
    result = run("uv", uvToolInstallArgs(pythonArg), { stdio: "inherit", timeout: 0 });
    if (!result.ok) {
        console.error("uv tool install failed again; falling back to another installer.");
    }
    return result.ok;
}

function installWithPipx(run) {
    const pipx = findPipx(run);
    if (!pipx) {
        return false;
    }

    console.log(`\nInstalling pyopenaudio with pipx ${pipx.versionText}...`);
    const result = run("pipx", ["install", "--force", "pyopenaudio"], { stdio: "inherit", timeout: 0 });
    if (!result.ok) {
        console.error("pipx install failed; falling back to pip.");
    }
    return result.ok;
}

function pipFailureHelp(python, run) {
    const executable = python.pythonPath || python.command;
    const externallyManaged = run(executable, [
        "-c",
        "import os, sysconfig; print(os.path.exists(os.path.join(sysconfig.get_path('stdlib'), 'EXTERNALLY-MANAGED')))",
    ]);
    if (/true/i.test(externallyManaged.stdout)) {
        console.error("\nThis Python is managed by the system, so pip cannot install packages into it.");
        console.error("Install uv or pipx and re-run setup:");
        console.error("  https://docs.astral.sh/uv/getting-started/installation/");
        console.error("  uv tool install pyopenaudio");
        return;
    }

    const pipAvailable = run(executable, ["-m", "pip", "--version"]);
    if (!pipAvailable.ok) {
        console.error("\npip is missing from this Python. Install it with:");
        console.error(`  ${executable} -m ensurepip --upgrade`);
        return;
    }

    console.error("\npip could not install pyopenaudio. Check your network or proxy, then try again.");
    console.error("Alternatively install uv and run: uv tool install pyopenaudio");
}

function installWithPip(python, run) {
    const executable = python.pythonPath || python.command;
    console.log(`\nInstalling pyopenaudio with ${python.label} -m pip...`);

    const result = run(
        executable,
        ["-m", "pip", "install", "--upgrade", "pyopenaudio"],
        { stdio: "inherit", timeout: 0 },
    );
    if (result.ok) {
        return true;
    }

    pipFailureHelp(python, run);
    return false;
}

function currentTarget(run) {
    return resolveTarget({
        run,
        selfFile: path.resolve(__dirname, "..", "bin", "openaudio.cjs"),
        selfBinDir: path.dirname(process.argv[1] ?? ""),
        extraDirs: userScriptDirs(),
    });
}

function verifyInstall(run) {
    const { target, notes } = currentTarget(run);
    if (!target) {
        console.error("\npyopenaudio was installed, but the launcher could not find it.");
        for (const note of notes) {
            console.error(`  ${note}`);
        }
        console.error("\nTry opening a new terminal, or set OPEN_AUDIO_PYTHON to the interpreter you used.");
        return null;
    }
    return target;
}

function reportSystemDependencies(options) {
    const run = options.run ?? runCommand;
    const platform = options.platform ?? process.platform;
    const env = options.env ?? process.env;
    let ffmpegReady = false;

    const ffmpeg = findFfmpeg(run);
    if (ffmpeg) {
        logOk("FFmpeg", ffmpeg.versionText);
        ffmpegReady = true;
    } else {
        logWarn("FFmpeg", "missing (required to convert audio)");
        console.log(`\n  Install FFmpeg:\n    ${ffmpegInstructions(platform, env)}`);
        if (options.installSystemDeps && platform === "win32" && which("winget", { env, platform })) {
            console.log("\n  Installing FFmpeg with winget...");
            const result = run(
                "winget",
                [
                    "install",
                    "--id",
                    "Gyan.FFmpeg",
                    "--exact",
                    "--accept-package-agreements",
                    "--accept-source-agreements",
                ],
                { stdio: "inherit", timeout: 0 },
            );
            if (result.ok) {
                console.log("  FFmpeg installed. Reopen your terminal to refresh PATH.");
                ffmpegReady = true;
            } else {
                console.error("  FFmpeg installation failed; install it manually with the command above.");
            }
        }
    }

    const vlc = findVlc({ env, platform, run });
    if (vlc) {
        logOk("VLC", vlc.versionText);
    } else {
        logWarn("VLC", "missing (streaming playback will be unavailable)");
        console.log(`\n  Install VLC if you want streaming:\n    ${vlcInstructions(platform)}`);
        if (options.installSystemDeps && platform === "win32" && which("winget", { env, platform })) {
            console.log("\n  Installing VLC with winget...");
            const result = run(
                "winget",
                [
                    "install",
                    "--id",
                    "VideoLAN.VLC",
                    "--exact",
                    "--accept-package-agreements",
                    "--accept-source-agreements",
                ],
                { stdio: "inherit", timeout: 0 },
            );
            if (!result.ok) {
                console.error("  VLC installation failed; install it manually with the command above.");
            }
        }
    }

    return ffmpegReady;
}

function runSetup(argv, options = {}) {
    let flags;
    try {
        flags = options.flags ?? parseSetupArgs(argv);
    } catch (error) {
        console.error(error.message);
        console.error('Run "openaudio setup --help" for usage.');
        return 1;
    }

    if (flags.help) {
        printSetupHelp();
        return 0;
    }

    const run = runCommand;
    const platform = process.platform;
    console.log(`${options.heading ?? "OpenAudio setup"}\n`);

    const { python, rejected } = detectRequestedPython(flags.python, run);
    const uv = findUv(run);
    if (python) {
        logOk("Python", `${python.versionText} (${python.pythonPath || python.label})`);
    } else if (uv) {
        logOk("Python", "not on PATH; uv will fetch a managed interpreter");
    } else if (!findPipx(run)) {
        pythonMissingMessage(rejected, platform);
        return 1;
    }

    const existing = currentTarget(run);
    if (existing.target && !flags.force && !needsInstall(existing.target, run)) {
        const version = probeTargetVersion(existing.target, run) || existing.target.versionText || "installed";
        logOk("OpenAudio", `${version} via ${existing.target.label}`);
        console.log("\nOpenAudio is already installed. Use --force to reinstall.");
    } else {
        if (existing.target && !flags.force) {
            console.log("\nExisting OpenAudio install is outdated or broken; reinstalling...");
        }
        const pythonArg = flags.python ? python?.pythonPath || flags.python : null;
        let installed = installWithUv(run, { pythonArg });
        if (!installed) {
            installed = installWithPipx(run);
        }
        if (!installed && python) {
            installed = installWithPip(python, run);
        }
        if (!installed) {
            console.error("\nInstallation failed.");
            return 1;
        }

        const target = verifyInstall(run);
        if (!target) {
            return 1;
        }
        const version = probeTargetVersion(target, run) || target.versionText || "installed";
        logOk("OpenAudio", `${version} via ${target.label}`);
        if (needsInstall(target, run)) {
            console.log(
                "\nNote: an older or broken install still takes precedence over the one just installed.\n" +
                    "Deactivate any virtual environment (or upgrade pyopenaudio inside it) and re-run setup.",
            );
        }
    }

    const systemReady = reportSystemDependencies({
        env: process.env,
        platform,
        run,
        installSystemDeps: flags.installSystemDeps,
    });

    if (!systemReady) {
        console.log("\nOpenAudio is installed, but FFmpeg is still missing. Install it, then run openaudio.");
        return 1;
    }

    console.log('\nDone. Start OpenAudio with "openaudio" (or "npx @alphap365/openaudio").');
    return 0;
}

function printUpdateHelp() {
    console.log(`OpenAudio update

Usage:
  openaudio update [options]

Options:
  --python <path>         Upgrade using a specific Python interpreter
  --install-system-deps   Also install FFmpeg/VLC where the platform supports it (Windows/winget)
  -h, --help              Show this help

Update reinstalls the latest pyopenaudio with uv tool when available, then
pipx, then pip. Existing installs are replaced in place.`);
}

function runUpdate(argv) {
    let flags;
    try {
        flags = parseSetupArgs(argv);
    } catch (error) {
        console.error(error.message);
        console.error('Run "openaudio update --help" for usage.');
        return 1;
    }

    if (flags.help) {
        printUpdateHelp();
        return 0;
    }

    flags.force = true;
    return runSetup([], { flags, heading: "OpenAudio update" });
}

function printUninstallHelp() {
    console.log(`OpenAudio uninstall

Usage:
  openaudio uninstall

Options:
  -h, --help              Show this help

Removes the pyopenaudio installation managed by uv tool, pipx, or pip. The
Bun/npm package launcher itself is removed with your package manager.`);
}

function parseUninstallArgs(argv) {
    const flags = { help: false };
    for (const arg of argv) {
        if (arg === "--help" || arg === "-h") {
            flags.help = true;
        } else {
            throw new Error(`Unknown uninstall option: ${arg}`);
        }
    }
    return flags;
}

function forwardCapturedOutput(result) {
    if (result.stdout) {
        process.stdout.write(result.stdout);
    }
    if (result.stderr) {
        process.stderr.write(result.stderr);
    }
}

function uninstallWithUv(run) {
    if (!findUv(run)) {
        return false;
    }
    const result = run("uv", ["tool", "uninstall", "pyopenaudio"], { timeout: 0 });
    if (!result.ok) {
        return false;
    }
    forwardCapturedOutput(result);
    return true;
}

function uninstallWithPipx(run) {
    if (!findPipx(run)) {
        return false;
    }
    const result = run("pipx", ["uninstall", "pyopenaudio"], { timeout: 0 });
    if (!result.ok) {
        return false;
    }
    forwardCapturedOutput(result);
    return true;
}

function uninstallWithPip(python, run) {
    if (!hasOpenAudio(python, run)) {
        return false;
    }
    const [command, ...args] = pythonCommand(python);
    const result = run(command, [...args, "-m", "pip", "uninstall", "-y", "pyopenaudio"], {
        timeout: 0,
    });
    if (!result.ok) {
        return false;
    }
    forwardCapturedOutput(result);
    return true;
}

function runUninstall(argv, options = {}) {
    let flags;
    try {
        flags = parseUninstallArgs(argv);
    } catch (error) {
        console.error(error.message);
        console.error('Run "openaudio uninstall --help" for usage.');
        return 1;
    }

    if (flags.help) {
        printUninstallHelp();
        return 0;
    }

    const run = options.run ?? runCommand;
    console.log("OpenAudio uninstall\n");

    let removedBy = null;
    if (uninstallWithUv(run)) {
        removedBy = "uv";
    } else if (uninstallWithPipx(run)) {
        removedBy = "pipx";
    } else {
        const { target } = currentTarget(run);
        const detected = detectPython({ run });
        const python = target?.python ?? detected.python;
        if (python && uninstallWithPip(python, run)) {
            removedBy = `pip (${python.label})`;
        }
    }

    if (!removedBy) {
        console.error("Could not find a pyopenaudio installation to remove with uv, pipx, or pip.");
        return 1;
    }

    console.log(`\npyopenaudio uninstalled with ${removedBy}.`);
    console.log("To remove the package launcher itself:");
    console.log("  bun remove --global @alphap365/openaudio");
    console.log("  npm uninstall --global @alphap365/openaudio");
    return 0;
}

function runDoctor() {
    const run = runCommand;
    const platform = process.platform;
    const env = process.env;

    console.log("OpenAudio environment\n");

    const { target, notes } = currentTarget(run);
    const detected = detectPython({ run });
    const python = target?.python ?? detected.python;

    if (python) {
        logOk("Python", `${python.versionText} (${python.pythonPath || python.label})`);
    } else if (target) {
        logOk("Python", "provided by the isolated tool install (uv/pipx)");
    } else {
        logWarn("Python", `missing (${MIN_PYTHON_TEXT}+ required)`);
        for (const unsupported of detected.rejected) {
            logWarn("", `found ${unsupported.versionText}, which is too old`);
        }
    }

    const uv = findUv(run);
    logOk("uv", uv ? uv.versionText : "not installed (optional)");

    if (target) {
        const version = probeTargetVersion(target, run) || target.versionText || "installed";
        logOk("OpenAudio", `${version} via ${target.label}`);
    } else {
        logWarn("OpenAudio", "not installed");
        for (const note of notes) {
            logWarn("", note);
        }
    }

    const ffmpeg = findFfmpeg(run);
    logOk("FFmpeg", ffmpeg ? ffmpeg.versionText : "missing (required to convert audio)");

    const vlc = findVlc({ env, platform, run });
    logOk("VLC", vlc ? vlc.versionText : "missing (optional, for streaming)");

    if (!target) {
        console.log('\nRun "openaudio setup" to install OpenAudio.');
        return 1;
    }
    if (!ffmpeg) {
        console.log(`\nInstall FFmpeg:\n  ${ffmpegInstructions(platform, env)}`);
        return 1;
    }

    console.log("\nReady.");
    return 0;
}

module.exports = {
    installWithPipx,
    installWithUv,
    launcherVersion,
    needsInstall,
    parseSetupArgs,
    parseUninstallArgs,
    parseVersionTuple,
    printSetupHelp,
    printUninstallHelp,
    printUpdateHelp,
    probeTargetVersion,
    runDoctor,
    runSetup,
    runUninstall,
    runUpdate,
    uninstallWithPip,
    uninstallWithPipx,
    uninstallWithUv,
    uvToolInstallArgs,
};
