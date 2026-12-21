"use strict";

const path = require("node:path");
const { spawnSync } = require("node:child_process");

const { runCommand } = require("./platform.cjs");
const { detectPython, findFfmpeg, findUv, userScriptDirs } = require("./checks.cjs");
const { resolveTarget } = require("./resolve.cjs");
const { runDoctor, runSetup, runUninstall, runUpdate } = require("./setup.cjs");

const SIGNAL_EXIT_CODES = {
    SIGHUP: 129,
    SIGINT: 130,
    SIGQUIT: 131,
    SIGKILL: 137,
    SIGTERM: 143,
    SIGBREAK: 149,
};

const HELP_FLAGS = new Set(["-h", "--help", "help"]);

function selfPaths() {
    const selfFile = path.resolve(__dirname, "..", "bin", "openaudio.cjs");
    const invokedFrom = process.argv[1] ? path.dirname(process.argv[1]) : path.dirname(selfFile);
    return { selfFile, selfBinDir: invokedFrom };
}

function launcherTarget() {
    const { selfFile, selfBinDir } = selfPaths();
    return resolveTarget({
        env: process.env,
        platform: process.platform,
        run: runCommand,
        selfFile,
        selfBinDir,
        extraDirs: userScriptDirs(),
    });
}

function printLauncherHelp() {
    console.log(`OpenAudio npm launcher

Usage:
  openaudio [options] [URL or query]   Forward everything to the OpenAudio app
  openaudio setup [options]            Check prerequisites and install pyopenaudio
  openaudio update [options]           Upgrade pyopenaudio to the latest version
  openaudio uninstall                  Remove the pyopenaudio installation
  openaudio doctor                     Show the detected environment
  openaudio --launcher-help            Show this help

Examples:
  openaudio                            Open the interactive dashboard
  openaudio "https://open.spotify.com/album/..." -f flac
  openaudio setup --install-system-deps

Environment:
  OPEN_AUDIO_PYTHON  Interpreter that has pyopenaudio installed (optional)

The npm package is only a launcher. Run "openaudio setup" once to install the
Python application. Python 3.10+ is required; uv is used when available.`);
}

function describePython() {
    const { python, rejected } = detectPython({ run: runCommand });
    if (python) {
        return `${python.versionText} (${python.pythonPath || python.label})`;
    }
    if (rejected.length > 0) {
        return `too old (${rejected.map((item) => item.versionText).join(", ")})`;
    }
    return "missing";
}

function printNotInstalled(notes) {
    const uv = findUv(runCommand);
    const ffmpeg = findFfmpeg(runCommand);

    console.error("OpenAudio is not set up yet.\n");
    for (const note of notes) {
        console.error(`  ${note}`);
    }
    if (notes.length > 0) {
        console.error("");
    }

    console.error("Detected:");
    console.error(`  Python    ${describePython()}`);
    console.error(`  uv        ${uv ? uv.versionText : "missing (optional)"}`);
    console.error(`  FFmpeg    ${ffmpeg ? ffmpeg.versionText : "missing"}`);
    console.error(
        "\nRun:\n" +
            "  openaudio setup\n" +
            "  npx @alphap365/openaudio setup   (without a global install)\n\n" +
            "This installs the pyopenaudio package. Python 3.10+ is required.",
    );
}

function forwardToApp(target, argv) {
    const result = spawnSync(target.command, [...target.args, ...argv], {
        stdio: "inherit",
        windowsHide: true,
        shell: false,
    });

    if (result.error) {
        if (result.error.code === "ENOENT") {
            console.error(`OpenAudio could not start ${target.command}.`);
            console.error('Run "openaudio setup" to repair the installation.');
            return 1;
        }
        console.error(`Failed to start OpenAudio: ${result.error.message}`);
        return 1;
    }

    if (result.signal) {
        return SIGNAL_EXIT_CODES[result.signal] ?? 1;
    }
    return result.status ?? 1;
}

/**
 * @param {string[]} argv arguments after the npm bin name
 * @returns {number} process exit code
 */
function run(argv) {
    const first = argv[0];

    if (first === "setup" || first === "--setup") {
        return runSetup(argv.slice(1));
    }
    if (first === "update" || first === "--update") {
        return runUpdate(argv.slice(1));
    }
    if (first === "uninstall" || first === "--uninstall") {
        return runUninstall(argv.slice(1));
    }
    if (first === "doctor" || first === "--doctor") {
        return runDoctor();
    }
    if (first === "--launcher-help") {
        printLauncherHelp();
        return 0;
    }

    const { target, notes } = launcherTarget();

    if (!target) {
        if (argv.length === 1 && HELP_FLAGS.has(first)) {
            printLauncherHelp();
            return 0;
        }
        printNotInstalled(notes);
        return 1;
    }

    return forwardToApp(target, argv);
}

module.exports = {
    forwardToApp,
    launcherTarget,
    printLauncherHelp,
    printNotInstalled,
    run,
};
