"""Akzeptanztests: jede UX-Sitzung aus docs/UX.md wird als Subprozess geprüft.

Die Tests laufen gegen tests/harness/fake_server.py mit den ux-routes. Sie dürfen
vor dem Bau des Tools rot sein; sie beschreiben den Zielzustand.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import support  # noqa: E402


def test_suche_fahrrad_mit_plz_und_umkreis(fake, env):
    code, out = support.run_tty(
        env, ["suche", "Fahrrad", "--plz", "74072", "--umkreis", "50"]
    )
    assert code == 0, out
    assert "2 Treffer" in out
    assert "1 E-Bike, Marke Fischer EM 1725" in out
    assert "ID 990690" in out
    assert "74072 Heilbronn" in out
    assert "202,00 €" in out
    assert "28 Gebote" in out
    assert "1 T 1 Std 48 Min" in out
    assert "1 Citybike" in out
    assert "ID 990691" in out

    sent = support.queries(fake)
    assert any(
        "n2=Fahrrad" in query and "n6=74072" in query and "n4=2" in query
        for query in sent
    ), sent


def test_suche_apple_kategorie_preis_sortierung(fake, env):
    code, out = support.run_tty(
        env,
        [
            "suche",
            "Apple",
            "--kategorie",
            "Notebooks",
            "--max-preis",
            "500",
            "--sortierung",
            "preis",
        ],
    )
    assert code == 0, out
    assert "1 Treffer" in out
    assert "Sortierung: Preis aufsteigend" in out
    assert "1 Apple MacBook Pro 15 Zoll A1707" in out
    assert "ID 991443" in out
    assert "55131 Mainz" in out
    assert "165,00 €" in out
    assert "18 Gebote" in out

    sent = support.queries(fake)
    assert any(
        "n2=Apple" in query
        and "n1[]=1107" in query
        and "n7=500" in query
        and "s=11" in query
        for query in sent
    ), sent


def test_zeige_per_name_zeigt_details(fake, env):
    code, out = support.run_tty(env, ["zeige", "Ssangyong Rexton"])
    assert code == 0, out
    assert "Ssangyong Rexton" in out
    assert "ID 988159" in out
    assert "Aktuelles Gebot: 4.650,00 €" in out
    assert "Gebote: 26" in out
    assert "Sa., 28.11.2026 - 18:00 Uhr" in out
    assert "noch 8 Std 18 Min" in out
    assert "Standort: 12345 Beispielstadt" in out
    assert "Anbieter: Stadt Beispielstadt" in out
    assert "Gebrauchtes Fahrzeug, Baujahr 2011" in out

    paths = [record.path for record in fake.requests]
    assert "/auktion/produkt/1_Ssangyong_Rexton/988159" in paths


def test_zeige_per_id_zeigt_details(fake, env):
    code, out = support.run_tty(env, ["zeige", "988159"])
    assert code == 0, out
    assert "1 Ssangyong Rexton (ID 988159)" in out
    assert "Aktuelles Gebot: 4.650,00 €" in out

    paths = [record.path for record in fake.requests]
    assert "/auktion/produkt/x/988159" in paths


def test_endet_bald_filtert_restlaufzeit(fake, env):
    code, out = support.run_tty(env, ["endet-bald", "MacBook", "--stunden", "24"])
    assert code == 0, out
    assert "Endet in den nächsten 24 Stunden: 1 Treffer" in out
    assert "1 Apple MacBook Pro 15 Zoll A1707" in out
    assert "ID 991443" in out
    assert "5 Std 10 Min" in out
    assert "989779" not in out


def test_watch_erst_ausgangsstand_dann_keine_neuen(fake, env):
    args = ["watch", "Transporter", "--max-preis", "5000"]

    code, first = support.run_tty(env, args)
    assert code == 0, first
    assert "Ausgangsstand gespeichert: 1 Treffer" in first
    assert "Transporter" in first
    assert "5.000 €" in first

    code, second = support.run_tty(env, args)
    assert code == 0, second
    assert "Keine neuen Treffer seit dem letzten Aufruf." in second


def test_kategorien_listet_namen(fake, env):
    code, out = support.run_tty(env, ["kategorien"])
    assert code == 0, out
    assert "Kategorien:" in out
    for name in (
        "Elektronik",
        "Fahrzeuge",
        "Freizeit & Sport",
        "Werkzeuge & Maschinen",
    ):
        assert f"- {name}" in out


def test_pipe_ohne_tty_liefert_json(fake, env):
    code, stdout, stderr = support.run_pipe(env, ["suche", "Fahrrad"])
    assert code == 0, stdout + stderr
    data = json.loads(stdout)
    assert data["anzahl"] == 2
    assert data["treffer"][0]["id"] == 990690
    assert data["treffer"][0]["preis_eur"] == 202.0
    assert data["treffer"][1]["id"] == 990691


def test_json_flag_liefert_genau_ein_objekt(fake, env):
    code, stdout, stderr = support.run_pipe(
        env, ["zeige", "988159", "--json"]
    )
    assert code == 0, stdout + stderr
    data = json.loads(stdout)
    assert data["id"] == 988159
    assert data["gebote"] == 26
    assert data["aktuelles_gebot_eur"] == 4650.0
    assert data["anbieter"] == "Stadt Beispielstadt"
