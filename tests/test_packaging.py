"""Guards on the packaging metadata that CI depends on."""

import subprocess
import sys
from pathlib import Path

try:  # Python 3.11+
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python 3.10
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]


def load_pyproject():
    with open(ROOT / "pyproject.toml", "rb") as handle:
        return tomllib.load(handle)


def test_runtime_has_no_dependencies():
    assert load_pyproject()["project"]["dependencies"] == []


def test_dev_extra_installs_pytest():
    dev = load_pyproject()["project"]["optional-dependencies"]["dev"]
    assert any(requirement.startswith("pytest") for requirement in dev)


def test_console_script_entry_point_is_declared():
    scripts = load_pyproject()["project"]["scripts"]
    assert scripts["changelogforge"] == "changelogforge.cli:run"


def test_package_runs_as_a_module():
    result = subprocess.run(
        [sys.executable, "-m", "changelogforge", "--version"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert result.stdout.startswith("changelogforge ")


def test_dev_extra_backports_the_toml_reader_for_python_310():
    dev = load_pyproject()["project"]["optional-dependencies"]["dev"]
    assert any(requirement.startswith("tomli") for requirement in dev)
