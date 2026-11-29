from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRATCH_TMP = REPO / "scratch" / "tmp"


def run(args: list[str], env: dict[str, str] | None = None):
    return subprocess.run(
        [sys.executable, "-m", "zollauktion", *args],
        cwd=str(REPO),
        env=env or os.environ.copy(),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=30,
    )


def private_env() -> tuple[dict[str, str], Path]:
    SCRATCH_TMP.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="zollauktion-contract-", dir=SCRATCH_TMP))
    env = os.environ.copy()
    env.update(
        {
            "HOME": str(root / "home"),
            "XDG_CONFIG_HOME": str(root / "config"),
            "XDG_STATE_HOME": str(root / "state"),
            "XDG_CACHE_HOME": str(root / "cache"),
            "NO_COLOR": "1",
        }
    )
    return env, root


def test_version_and_help_exit_zero():
    assert run(["--version"]).returncode == 0
    assert run(["--help"]).returncode == 0
    for command in ("suche", "zeige", "kategorien", "endet-bald", "watch", "config"):
        result = run([command, "--help"])
        assert result.returncode == 0, result.stderr


def test_unknown_command_is_usage_error_without_traceback():
    result = run(["gibtsnicht"])
    assert result.returncode == 2
    data = json.loads(result.stdout)
    assert "fehler" in data
    assert data["naechster_schritt"] == "zollauktion --help"
    assert "Traceback" not in result.stdout + result.stderr


def test_invalid_limit_is_usage_error():
    result = run(["suche", "Fahrrad", "--limit", "0", "--json"])
    assert result.returncode == 2
    data = json.loads(result.stdout)
    assert "fehler" in data
    assert "naechster_schritt" in data


def test_connection_error_is_source_error_without_traceback():
    env, root = private_env()
    try:
        env["ZOLLAUKTION_BASE_URL"] = "http://127.0.0.1:1"
        result = run(["suche", "Fahrrad", "--json"], env=env)
        assert result.returncode == 3, result.stdout + result.stderr
        data = json.loads(result.stdout)
        assert "fehler" in data
        assert "naechster_schritt" in data
        assert "Traceback" not in result.stdout + result.stderr
    finally:
        shutil.rmtree(root, ignore_errors=True)
