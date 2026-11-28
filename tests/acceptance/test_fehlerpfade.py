"""Fehlerpfade: „nicht gefunden“ hat viele Gesichter.

Für den Detailabruf (``zeige``) liefert der Fake-Server vier Formen einer
unbekannten Kennung: 404, 410, 302 (Redirect auf die Suche) und 200 mit
falschem Inhaltstyp. Zusätzlich wird der realistische 200-HTML-Hinweis
„Diese Auktion ist nicht verfügbar.“ geprüft. Jede Form muss Exit 1 mit
„nicht gefunden“ und einem nächsten Schritt liefern – nie Exit 0 und nie
einen Traceback.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import support  # noqa: E402

NICHT_GEFUNDEN_FORMEN = [
    pytest.param(404, "text/html; charset=utf-8", id="404"),
    pytest.param(410, "text/html; charset=utf-8", id="410"),
    pytest.param(302, "text/html; charset=utf-8", id="302-redirect-auf-suche"),
    pytest.param(200, "application/json", id="200-falscher-content-type"),
]


def _assert_nicht_gefunden(code: int, output: str) -> None:
    assert code == 1, output
    assert "nicht gefunden" in output.lower(), output
    assert "Traceback" not in output, output
    assert "zollauktion suche" in output, output


@pytest.mark.parametrize("status,content_type", NICHT_GEFUNDEN_FORMEN)
def test_zeige_unbekannte_id_in_allen_formen(status, content_type):
    spec = support.detail_spec(status, content_type)
    with support.fake_with(spec) as (server, env):
        code, stdout, stderr = support.run_pipe(env, ["zeige", "424242"])
        output = support.normalize(stdout + stderr)
        _assert_nicht_gefunden(code, output)
        assert server.requests, "Tool hat den Fake-Server nicht erreicht"
        assert server.requests[-1].path == "/auktion/produkt/x/424242"


def test_zeige_200_mit_html_hinweis_ist_nicht_gefunden():
    spec = support.detail_spec(
        200,
        "text/html; charset=utf-8",
        response="tests/fixtures/ux/detail_nicht_gefunden.html",
    )
    with support.fake_with(spec) as (server, env):
        code, stdout, stderr = support.run_pipe(env, ["zeige", "424242"])
        output = support.normalize(stdout + stderr)
        _assert_nicht_gefunden(code, output)
        assert server.requests, "Tool hat den Fake-Server nicht erreicht"


def test_zeige_stichwort_ohne_treffer_ist_nicht_gefunden():
    spec = support.search_spec(
        "tests/fixtures/ux/suche_leer.html", query_contains="n2=xyzzy"
    )
    with support.fake_with(spec) as (server, env):
        code, stdout, stderr = support.run_pipe(env, ["zeige", "xyzzy"])
        output = support.normalize(stdout + stderr)
        _assert_nicht_gefunden(code, output)
        assert server.requests, "Tool hat den Fake-Server nicht erreicht"
        assert server.requests[-1].path == "/auktion/auktionsuebersicht.php"
