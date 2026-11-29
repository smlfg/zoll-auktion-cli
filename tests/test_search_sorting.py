from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path

import pytest

from zollauktion import cli
from zollauktion.parsing import Listing, SearchResult

REPO = Path(__file__).resolve().parents[1]
SCRATCH_TMP = REPO / "scratch" / "tmp"


def _listing(auction_id: int, restzeit: int, preis: float) -> Listing:
    return Listing(
        id=auction_id,
        titel=f"Auktion {auction_id}",
        preis_eur=preis,
        gebote=1,
        standort="12345 Beispielstadt",
        restzeit=f"{restzeit} s",
        restzeit_sekunden=restzeit,
        url=f"https://example.invalid/auktion/produkt/x/{auction_id}",
    )


SOON = [_listing(1000 + index, 100 + index * 100, 5000.0 - index) for index in range(120)]
LATE = [_listing(2000 + index, 72 * 3600 + 3600 + index, float(index + 1)) for index in range(120)]


class FakeClient:
    def __init__(self):
        self.sortierungen: list[str] = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return None

    def search(self, stichwort, *, sortierung="ende", limit=20, **kwargs):
        self.sortierungen.append(sortierung)
        if sortierung == "preis":
            treffer = sorted(SOON + LATE, key=lambda item: item.preis_eur or 0)
        elif sortierung == "neu":
            treffer = LATE
        else:
            treffer = SOON
        return SearchResult(
            treffer=treffer[:limit],
            seite=1,
            seiten=1,
            total=len(treffer),
        )


@pytest.fixture()
def isolated_env(monkeypatch):
    SCRATCH_TMP.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="zollauktion-sorting-", dir=SCRATCH_TMP))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(root / "config"))
    monkeypatch.setenv("XDG_STATE_HOME", str(root / "state"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(root / "cache"))
    try:
        yield root
    finally:
        shutil.rmtree(root, ignore_errors=True)


def _run_suche(monkeypatch, capsys, sortierung: str) -> tuple[FakeClient, dict]:
    fake = FakeClient()
    monkeypatch.setattr(cli, "Client", lambda: fake)
    code = cli.main(
        [
            "suche",
            "gebraucht",
            "--endet-in",
            "72",
            "--sortierung",
            sortierung,
            "--limit",
            "100",
            "--json",
        ]
    )
    assert code == 0
    captured = capsys.readouterr()
    return fake, json.loads(captured.out)


@pytest.mark.parametrize("sortierung", ["preis", "neu"])
def test_endet_in_fetches_by_end_and_keeps_all_soon_ending(
    monkeypatch, capsys, isolated_env, sortierung
):
    fake, data = _run_suche(monkeypatch, capsys, sortierung)

    assert fake.sortierungen == ["ende"]
    assert data["anzahl"] == 100
    assert all(item["restzeit_sekunden"] <= 72 * 3600 for item in data["treffer"])
    assert any(item["preis_eur"] > 21 for item in data["treffer"])


def test_endet_in_mit_preis_sortiert_die_gefilterten_treffer(
    monkeypatch, capsys, isolated_env
):
    _, data = _run_suche(monkeypatch, capsys, "preis")
    preise = [item["preis_eur"] for item in data["treffer"]]
    assert preise == sorted(preise)
    assert preise[0] == 4901.0
