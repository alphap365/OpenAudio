import os
from pathlib import Path
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]


def _env() -> dict[str, str]:
    env = dict(os.environ)
    src = str(REPO_ROOT / "src")
    current = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{src}{os.pathsep}{current}" if current else src
    return env


def _run_python(code: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", code],
        check=True,
        capture_output=True,
        text=True,
        env=_env(),
        cwd=REPO_ROOT,
    )


def test_package_root_import_is_lazy_and_keeps_exports():
    result = _run_python(
        "\n".join(
            [
                "import sys",
                "import openaudio",
                "print(openaudio.__version__)",
                "print('textual' in sys.modules)",
                "print('vlc' in sys.modules)",
                "print('PIL' in sys.modules)",
                "print('openaudio.ui' in sys.modules)",
                "print(callable(openaudio.main))",
                "print(callable(openaudio.get_download_options))",
                "print(callable(openaudio.sanitize_filename))",
                "import importlib",
                "importlib.import_module('openaudio.main')",
                "from openaudio import main",
                "print(callable(main))",
            ]
        )
    )
    lines = result.stdout.splitlines()
    assert lines[0] == "1.1.8"
    assert lines[1:5] == ["False", "False", "False", "False"]
    assert lines[5:] == ["True", "True", "True", "True"]


def test_main_module_import_does_not_load_ui_stack():
    result = _run_python(
        "\n".join(
            [
                "import sys",
                "import openaudio.main",
                "print('textual' in sys.modules)",
                "print('vlc' in sys.modules)",
                "print('PIL' in sys.modules)",
            ]
        )
    )
    assert result.stdout.splitlines() == ["False", "False", "False"]


def test_cli_version_exits_before_importing_ui_dependencies():
    result = _run_python(
        "\n".join(
            [
                "import runpy, sys",
                "sys.argv = ['openaudio', '--version']",
                "try:",
                "    runpy.run_module('openaudio', run_name='__main__')",
                "except SystemExit as exc:",
                "    assert exc.code == 0",
                "print('textual' in sys.modules)",
                "print('vlc' in sys.modules)",
                "print('PIL' in sys.modules)",
            ]
        )
    )
    lines = result.stdout.splitlines()
    assert lines[0] == "OpenAudio 1.1.8"
    assert lines[-3:] == ["False", "False", "False"]


def test_cli_version_subprocess_output():
    env = _env()
    result = subprocess.run(
        [sys.executable, "-m", "openaudio", "--version"],
        check=True,
        capture_output=True,
        text=True,
        env=env,
        cwd=REPO_ROOT,
    )
    assert result.stdout.strip() == "OpenAudio 1.1.8"
