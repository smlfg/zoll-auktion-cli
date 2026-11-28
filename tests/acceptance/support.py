"""Gemeinsame Helfer für die Akzeptanztests von zollauktion.

Die Tests starten das Tool als Subprozess gegen den Fake-Server aus
``tests/harness``. Alle temporären Dateien liegen unter ``scratch/tmp`` im Repo,
niemals in ``/tmp``.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator
from urllib.parse import unquote

REPO = Path(__file__).resolve().parents[2]
HARNESS = REPO / "tests" / "harness"
SCRATCH_TMP = REPO / "scratch" / "tmp"

if str(HARNESS) not in sys.path:
    sys.path.insert(0, str(HARNESS))

from fake_server import FakeServer  # noqa: E402
from ux_spec import Route, UxSpec, parse  # noqa: E402
from ux_session import PtySession, strip_ansi  # noqa: E402

TOOL = "zollauktion"
MODULE = "zollauktion"
HEUTE = "2026-11-28"
NOT_FOUND_FIXTURE = "tests/fixtures/ux/detail_nicht_gefunden.html"


def load_spec() -> UxSpec:
    return parse(REPO / "docs" / "UX.md")


def make_env(base_url: str | None = None) -> tuple[dict[str, str], Path]:
    SCRATCH_TMP.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="zollauktion-acc-", dir=SCRATCH_TMP))
    home = root / "home"
    home.mkdir()
    pythonpath = [str(REPO / "src"), str(REPO), str(HARNESS)]
    if os.environ.get("PYTHONPATH"):
        pythonpath.append(os.environ["PYTHONPATH"])
    env = os.environ.copy()
    env.update(
        {
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(root / "config"),
            "XDG_STATE_HOME": str(root / "state"),
            "XDG_CACHE_HOME": str(root / "cache"),
            "PYTHONPATH": os.pathsep.join(pythonpath),
            "PYTHONNOUSERSITE": "1",
            "ACCEPTANCE_SANDBOX": "1",
            "ACCEPTANCE_NET_LOG": str(root / "net.log"),
            "ZOLLAUKTION_HEUTE": HEUTE,
            "NO_COLOR": "1",
            "TERM": "dumb",
        }
    )
    if base_url:
        env["ZOLLAUKTION_BASE_URL"] = base_url
    return env, root


@contextmanager
def fake_with(spec: UxSpec) -> Iterator[tuple[FakeServer, dict[str, str]]]:
    with FakeServer(spec, REPO) as server:
        env, root = make_env(server.base_url)
        try:
            yield server, env
        finally:
            shutil.rmtree(root, ignore_errors=True)


def _command(args: list[str]) -> list[str]:
    return [sys.executable, "-m", MODULE, *args]


def run_pipe(
    env: dict[str, str], args: list[str], timeout: float = 30.0
) -> tuple[int, str, str]:
    """Startet das Tool ohne TTY; liefert (Exit, stdout, stderr) unverändert."""
    proc = subprocess.run(
        _command(args),
        cwd=str(REPO),
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=timeout,
    )
    return proc.returncode, proc.stdout, proc.stderr


def run_tty(
    env: dict[str, str], args: list[str], timeout: float = 30.0
) -> tuple[int | None, str]:
    """Startet das Tool in einer PTY; liefert (Exit, normalisierte Ausgabe)."""
    session = PtySession(_command(args), env=env, cwd=REPO)
    try:
        code = session.wait_exit(timeout)
        text = strip_ansi(session.transcript)
    finally:
        session.close()
    return code, normalize(text)


def normalize(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\xa0", " ").replace("\u202f", " ")
    return re.sub(r"[ \t]+", " ", text)


def queries(server: FakeServer) -> list[str]:
    return [unquote(record.query) for record in server.requests]


def detail_spec(
    status: int,
    content_type: str,
    response: str = NOT_FOUND_FIXTURE,
    path: str = "/auktion/produkt/x/424242",
) -> UxSpec:
    route = Route(
        method="GET",
        path=path,
        response=response,
        status=status,
        content_type=content_type,
    )
    return UxSpec(
        meta={"tool": TOOL, "base_url_env": "ZOLLAUKTION_BASE_URL"},
        routes=[route],
    )


def search_spec(
    response: str,
    query_contains: str = "n2=xyzzy",
    status: int = 200,
    content_type: str = "text/html; charset=utf-8",
) -> UxSpec:
    route = Route(
        method="GET",
        path="/auktion/auktionsuebersicht.php",
        query_contains=query_contains,
        response=response,
        status=status,
        content_type=content_type,
    )
    return UxSpec(
        meta={"tool": TOOL, "base_url_env": "ZOLLAUKTION_BASE_URL"},
        routes=[route],
    )
