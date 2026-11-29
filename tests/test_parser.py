from __future__ import annotations

from pathlib import Path

import pytest

from zollauktion.errors import NotFound
from zollauktion.parsing import (
    format_duration,
    format_eur,
    parse_categories,
    parse_detail,
    parse_duration,
    parse_search,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "ux"
BASE = "https://example.invalid"


def read(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_parse_search_reads_listing_fields():
    result = parse_search(read("suche_fahrrad.html"), BASE)
    assert result.total == 2
    assert [item.id for item in result.treffer] == [990690, 990691]
    first = result.treffer[0]
    assert first.titel == "1 E-Bike, Marke Fischer EM 1725, gebraucht, 27,5 Zoll"
    assert first.preis_eur == 202.0
    assert first.gebote == 28
    assert first.standort == "74072 Heilbronn"
    assert first.restzeit == "1 T 1 Std 48 Min"
    assert first.restzeit_sekunden == 92880
    assert first.url == f"{BASE}/auktion/produkt/1_EBike_Marke_Fischer_EM_1725_gebraucht_27_5_Zoll/990690"


def test_parse_search_without_hits():
    result = parse_search(read("suche_leer.html"), BASE)
    assert result.total == 0
    assert result.treffer == []


def test_parse_detail_reads_all_fields():
    detail = parse_detail(
        read("detail_rexton.html"),
        BASE,
        f"{BASE}/auktion/produkt/x/988159",
    )
    assert detail.id == 988159
    assert detail.titel == "1 Ssangyong Rexton"
    assert detail.aktuelles_gebot_eur == 4650.0
    assert detail.gebote == 26
    assert detail.ende == "Sa., 28.11.2026 - 18:00 Uhr"
    assert detail.restzeit == "noch 8 Std 18 Min"
    assert detail.restzeit_sekunden == 29880
    assert detail.beendet is False
    assert detail.standort == "12345 Beispielstadt"
    assert detail.anbieter == "Stadt Beispielstadt"
    assert detail.beschreibung.startswith("Gebrauchtes Fahrzeug, Baujahr 2011")


def test_parse_detail_detects_ended_auction():
    detail = parse_detail(
        read("detail_beendet.html"),
        BASE,
        f"{BASE}/auktion/produkt/x/980000",
    )
    assert detail.beendet is True
    assert detail.restzeit == "beendet"
    assert detail.restzeit_sekunden is None
    assert detail.aktuelles_gebot_eur == 9000.0


def test_parse_detail_reports_not_found_hint():
    with pytest.raises(NotFound):
        parse_detail(
            read("detail_nicht_gefunden.html"),
            BASE,
            f"{BASE}/auktion/produkt/x/424242",
        )


def test_parse_categories_finds_leaf_and_top_level():
    categories = parse_categories(read("uebersicht.html"))
    by_name = {category.name: category for category in categories}
    assert by_name["Notebooks"].id == 1107
    assert by_name["Notebooks"].ebene > 1
    assert by_name["Elektronik"].id == 1130
    assert by_name["Elektronik"].ebene == 1
    assert by_name["Werkzeuge & Maschinen"].ebene == 1


def test_duration_and_currency_formatting():
    assert parse_duration("noch 2 Tage 4 Std. 0 Min.") == (187200, "2 T 4 Std")
    assert parse_duration("beendet") == (None, "beendet")
    assert format_duration(0) == "0 Min"
    assert format_eur(202.0) == "202,00 €"
    assert format_eur(4650.0) == "4.650,00 €"
    assert format_eur(5000.0, decimals=False) == "5.000 €"
