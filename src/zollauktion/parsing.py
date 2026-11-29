from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from urllib.parse import urljoin

from .dom import Node, normalize_text, parse_html
from .errors import NotFound, ParseError

TOTAL_RE = re.compile(r"Auktionssuche:\s*([\d.]+)\s*Treffer", re.I)
ANY_TOTAL_RE = re.compile(r"([\d.]+)\s*Treffer", re.I)
GEBOTE_RE = re.compile(r"(\d+)\s*Gebot", re.I)
DURATION_RE = re.compile(r"(\d+)\s*([A-Za-zÄÖÜäöüß]+)\.?")


@dataclass
class Listing:
    id: int
    titel: str
    preis_eur: float | None = None
    gebote: int | None = None
    standort: str | None = None
    restzeit: str = ""
    restzeit_sekunden: int | None = None
    url: str = ""

    def as_dict(self) -> dict:
        return {
            "id": self.id,
            "titel": self.titel,
            "preis_eur": self.preis_eur,
            "gebote": self.gebote,
            "standort": self.standort,
            "restzeit": self.restzeit,
            "restzeit_sekunden": self.restzeit_sekunden,
            "url": self.url,
        }


@dataclass
class SearchResult:
    treffer: list[Listing] = field(default_factory=list)
    seite: int = 1
    seiten: int = 1
    total: int = 0


@dataclass
class Detail:
    id: int
    titel: str
    aktuelles_gebot_eur: float | None
    gebote: int | None
    ende: str
    restzeit: str
    restzeit_sekunden: int | None
    beendet: bool
    standort: str | None
    anbieter: str | None
    beschreibung: str
    url: str

    def as_dict(self) -> dict:
        return {
            "id": self.id,
            "titel": self.titel,
            "aktuelles_gebot_eur": self.aktuelles_gebot_eur,
            "gebote": self.gebote,
            "ende": self.ende,
            "restzeit": self.restzeit,
            "restzeit_sekunden": self.restzeit_sekunden,
            "beendet": self.beendet,
            "standort": self.standort,
            "anbieter": self.anbieter,
            "beschreibung": self.beschreibung,
            "url": self.url,
        }


def parse_eur(text: str | None) -> float | None:
    if not text:
        return None
    match = re.search(r"\d[\d.,]*", text)
    if match is None:
        return None
    raw = match.group(0).rstrip(".,")
    if "," in raw:
        raw = raw.replace(".", "").replace(",", ".")
    else:
        raw = raw.replace(".", "")
    try:
        return float(raw)
    except ValueError:
        return None


def format_eur(value: float | None, decimals: bool = True) -> str:
    if value is None:
        return "kein Gebot"
    text = f"{value:,.2f}" if decimals else f"{value:,.0f}"
    text = text.replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{text} €"


def parse_german_int(text: str | None) -> int | None:
    if not text:
        return None
    match = re.search(r"\d[\d.]*", text)
    if match is None:
        return None
    try:
        return int(match.group(0).replace(".", ""))
    except ValueError:
        return None


def parse_duration(text: str | None) -> tuple[int | None, str]:
    if not text:
        return None, ""
    clean = normalize_text(text).lower()
    if "beendet" in clean:
        return None, "beendet"
    days = hours = minutes = seconds = 0
    found = False
    for number, unit in DURATION_RE.findall(clean):
        unit = unit.lower()
        value = int(number)
        if unit.startswith("t"):
            days = value
        elif unit.startswith("std"):
            hours = value
        elif unit.startswith("min"):
            minutes = value
        elif unit.startswith("sek"):
            seconds = value
        else:
            continue
        found = True
    if not found:
        return None, normalize_text(text)
    total = days * 86400 + hours * 3600 + minutes * 60 + seconds
    return total, format_duration(total)


def format_duration(total: int | None) -> str:
    if total is None:
        return ""
    total = max(0, int(total))
    days, rest = divmod(total, 86400)
    hours, rest = divmod(rest, 3600)
    minutes = rest // 60
    parts: list[str] = []
    if days:
        parts.append(f"{days} T")
    if hours:
        parts.append(f"{hours} Std")
    if minutes:
        parts.append(f"{minutes} Min")
    if not parts:
        parts.append("0 Min")
    return " ".join(parts)


def _node_text(node: Node | None) -> str:
    return node.text() if node is not None else ""


def _li_text_for_label(article: Node, label: str) -> str | None:
    marker = article.find(attr="aria-label", value=label)
    if marker is None:
        return None
    for ancestor in marker.ancestors():
        if ancestor.tag == "li":
            return ancestor.text()
        if ancestor is article:
            break
    return None


def _price_from_article(article: Node) -> float | None:
    for node in article.find_all(cls="font-weight-bold"):
        text = node.text()
        if "EUR" in text.upper():
            value = parse_eur(text)
            if value is not None:
                return value
    for node in article.find_all(cls="text-right"):
        text = node.text()
        if "EUR" in text.upper():
            value = parse_eur(text)
            if value is not None:
                return value
    return None


def _total_from_tree(tree: Node) -> int | None:
    for node in tree.walk():
        if node.tag == "nav":
            text = node.text()
            match = TOTAL_RE.search(text) or ANY_TOTAL_RE.search(text)
            if match:
                return parse_german_int(match.group(1))
    for node in tree.walk():
        if "breadcrumb" in node.classes:
            text = node.text()
            match = TOTAL_RE.search(text) or ANY_TOTAL_RE.search(text)
            if match:
                return parse_german_int(match.group(1))
    return None


def parse_search(html: str, base_url: str) -> SearchResult:
    tree = parse_html(html)
    articles = tree.find_all("article")
    treffer: list[Listing] = []
    for article in articles:
        link = None
        container = article.find(cls="kachel_auktion_link")
        if container is not None:
            link = container.find("a")
        if link is None:
            for candidate in article.find_all("a"):
                if "/auktion/produkt/" in candidate.attrs.get("href", ""):
                    link = candidate
                    break
        if link is None:
            continue
        href = link.attrs.get("href", "")
        match = re.search(r"/auktion/produkt/[^/]+/(\d+)", href)
        if match is None:
            continue
        auction_id = int(match.group(1))
        titel = link.text() or link.attrs.get("title", "")
        titel = normalize_text(titel)
        restzeit_text = _li_text_for_label(article, "Restlaufzeit")
        seconds, restzeit = parse_duration(restzeit_text)
        gebote_text = _li_text_for_label(article, "Gebotsstatus")
        gebote_match = GEBOTE_RE.search(gebote_text or "")
        standort = _li_text_for_label(article, "Artikelstandort")
        if standort:
            standort = normalize_text(standort)
        treffer.append(
            Listing(
                id=auction_id,
                titel=titel,
                preis_eur=_price_from_article(article),
                gebote=int(gebote_match.group(1)) if gebote_match else None,
                standort=standort,
                restzeit=restzeit,
                restzeit_sekunden=seconds,
                url=urljoin(base_url.rstrip("/") + "/", href.lstrip("/")),
            )
        )
    total = _total_from_tree(tree)
    if total is None:
        total = len(treffer)
    if not treffer:
        text = tree.text()
        if "Keine Treffer" in text:
            total = 0
        elif total and total > 0:
            raise ParseError(
                "Die Trefferliste der Suche war nicht lesbar.",
                "Später erneut versuchen oder zollauktion kategorien prüfen.",
            )
    seite = 1
    seiten = 1
    if treffer and total > len(treffer):
        per_page = len(treffer)
        seiten = max(1, math.ceil(total / per_page))
    return SearchResult(treffer=treffer, seite=seite, seiten=seiten, total=total)


def _dl_value(tree: Node, label: str) -> str | None:
    wanted = label.rstrip(":").strip().casefold()
    for dt in tree.find_all("dt"):
        if dt.text().rstrip(":").strip().casefold() != wanted:
            continue
        sibling = dt.next_element_sibling()
        if sibling is not None and sibling.tag == "dd":
            return sibling.text()
    return None


def parse_detail(html: str, base_url: str, url: str) -> Detail:
    tree = parse_html(html)
    id_node = tree.find(id="bilder_auktionen_id")
    title_node = tree.find(id="ueberschrift_auktion")
    if id_node is None or title_node is None:
        text = tree.text()
        lowered = text.casefold()
        if (
            "nicht verfügbar" in lowered
            or "nicht verfuegbar" in lowered
            or "nicht gefunden" in lowered
        ):
            raise NotFound("Auktion nicht gefunden.")
        raise ParseError(
            "Die Detailseite war nicht lesbar.",
            "zollauktion suche <Stichwort>",
        )
    try:
        auction_id = int(re.search(r"\d+", id_node.text()).group(0))
    except (AttributeError, ValueError):
        raise ParseError(
            "Die Auktions-ID der Detailseite war nicht lesbar.",
            "zollauktion suche <Stichwort>",
        ) from None
    titel = normalize_text(title_node.text())
    ende = _node_text(tree.find(id="auktions_ende"))
    restzeit_raw = _node_text(tree.find(id="verbleibende_zeit"))
    seconds, restzeit = parse_duration(restzeit_raw)
    hinweis = _node_text(tree.find(id="auktions_hinweis"))
    beendet = restzeit == "beendet" or "beendet" in hinweis.casefold()
    if beendet:
        restzeit = "beendet"
        seconds = None
    else:
        restzeit = f"noch {restzeit}" if restzeit else ""
    gebot = parse_eur(_node_text(tree.find(id="hoechstgebot")))
    gebote = parse_german_int(_node_text(tree.find(id="anz_gebote_zahl")))
    standort = _dl_value(tree, "Ort")
    anbieter = _dl_value(tree, "Anbieter")
    beschreibung = _node_text(tree.find(id="gegenstandsbeschreibung"))
    return Detail(
        id=auction_id,
        titel=titel,
        aktuelles_gebot_eur=gebot,
        gebote=gebote,
        ende=ende,
        restzeit=restzeit,
        restzeit_sekunden=seconds,
        beendet=beendet,
        standort=standort,
        anbieter=anbieter,
        beschreibung=beschreibung,
        url=url,
    )


@dataclass
class Category:
    name: str
    id: int
    ebene: int

    def as_dict(self) -> dict:
        return {"name": self.name, "id": self.id, "ebene": self.ebene}


def parse_categories(html: str) -> list[Category]:
    tree = parse_html(html)
    result: list[Category] = []
    seen: set[int] = set()
    for checkbox in tree.find_all("input"):
        if checkbox.attrs.get("name") != "n1[]":
            continue
        raw_id = checkbox.attrs.get("value", "")
        if not raw_id.isdigit():
            continue
        category_id = int(raw_id)
        if category_id in seen:
            continue
        label_node = None
        checkbox_id = checkbox.attrs.get("id", "")
        if checkbox_id:
            for label in tree.find_all("label"):
                if label.attrs.get("for") == checkbox_id:
                    label_node = label
                    break
        if label_node is None:
            parent = checkbox.parent
            if parent is not None:
                label_node = parent.find("label")
        if label_node is None:
            continue
        name = normalize_text(label_node.text())
        if not name:
            continue
        level = sum(1 for ancestor in checkbox.ancestors() if ancestor.tag == "ul")
        result.append(Category(name=name, id=category_id, ebene=level))
        seen.add(category_id)
    if not result:
        raise ParseError(
            "Die Kategorienliste war nicht lesbar.",
            "Später erneut versuchen.",
        )
    minimum = min(category.ebene for category in result)
    for category in result:
        category.ebene = category.ebene - minimum + 1
    return result
