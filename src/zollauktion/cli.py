from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import math
import sys
import time

from . import __version__
from .client import SORT_LABELS, Client
from .config import Config, WatchStore
from .errors import NotFound, ToolError, UsageError
from .parsing import Category, Detail, Listing, SearchResult, format_eur

SORT_KEYS = ("ende", "preis", "neu")


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise UsageError(
            f"Ungültiger Aufruf: {message}",
            "zollauktion --help",
        )


def _add_json(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--json", action="store_true", help="JSON statt Text ausgeben")


def build_parser() -> Parser:
    parser = Parser(
        prog="zollauktion",
        description=(
            "Behördenauktionen von zoll-auktion.de im Terminal durchsuchen, "
            "Details ansehen und gespeicherte Suchen beobachten. Rein lesend."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", metavar="KOMMANDO")

    suche = subparsers.add_parser("suche", help="Auktionen nach Stichwort durchsuchen")
    suche.add_argument("stichwort", metavar="STICHWORT", help="Suchbegriff, z. B. Fahrrad")
    suche.add_argument("--kategorie", action="append", default=[], metavar="NAME", help="Kategoriename aus 'kategorien'")
    suche.add_argument("--max-preis", type=float, metavar="EUR", help="Maximalpreis in Euro")
    suche.add_argument("--plz", metavar="PLZ", help="fünfstellige Postleitzahl")
    suche.add_argument("--umkreis", type=int, metavar="KM", help="Umkreis in Kilometern, nur mit --plz")
    suche.add_argument("--endet-in", type=int, metavar="STUNDEN", help="nur Auktionen, die in so vielen Stunden enden")
    suche.add_argument("--sortierung", choices=SORT_KEYS, default=None, help="Sortierung der Treffer (Default: ende)")
    suche.add_argument("--limit", type=int, default=20, metavar="N", help="höchstens N Treffer (1-100)")
    _add_json(suche)

    zeige = subparsers.add_parser("zeige", help="Details einer Auktion anzeigen")
    zeige.add_argument("kennung", metavar="KENNUNG", help="numerische Auktions-ID oder Suchbegriff")
    zeige.add_argument("--erster", action="store_true", help="bei mehreren Treffern den ersten nehmen")
    _add_json(zeige)

    kategorien = subparsers.add_parser("kategorien", help="wählbare Kategorienamen auflisten")
    _add_json(kategorien)

    endet_bald = subparsers.add_parser("endet-bald", help="Auktionen mit bald ablaufender Restzeit")
    endet_bald.add_argument("stichwort", nargs="?", metavar="STICHWORT", help="optionaler Suchbegriff")
    endet_bald.add_argument("--stunden", type=int, default=24, metavar="N", help="Grenze in Stunden (Default 24)")
    endet_bald.add_argument("--limit", type=int, default=20, metavar="N", help="höchstens N Treffer (1-100)")
    _add_json(endet_bald)

    watch = subparsers.add_parser("watch", help="neue Treffer einer gespeicherten Suche melden")
    watch.add_argument("stichwort", metavar="STICHWORT", help="Suchbegriff")
    watch.add_argument("--kategorie", action="append", default=[], metavar="NAME", help="Kategoriename aus 'kategorien'")
    watch.add_argument("--max-preis", type=float, metavar="EUR", help="Maximalpreis in Euro")
    watch.add_argument("--plz", metavar="PLZ", help="fünfstellige Postleitzahl")
    watch.add_argument("--umkreis", type=int, metavar="KM", help="Umkreis in Kilometern, nur mit --plz")
    watch.add_argument("--endet-in", type=int, metavar="STUNDEN", help="nur Auktionen, die in so vielen Stunden enden")
    watch.add_argument("--limit", type=int, default=20, metavar="N", help="höchstens N Treffer (1-100)")
    _add_json(watch)

    config = subparsers.add_parser("config", help="Voreinstellungen speichern und anzeigen")
    config_sub = config.add_subparsers(dest="config_command", metavar="AKTION", required=True)
    config_plz = config_sub.add_parser("plz", help="Standard-Postleitzahl speichern")
    config_plz.add_argument("plz", metavar="PLZ")
    _add_json(config_plz)
    config_umkreis = config_sub.add_parser("umkreis", help="Standard-Umkreis speichern")
    config_umkreis.add_argument("km", metavar="KM")
    _add_json(config_umkreis)
    config_show = config_sub.add_parser("show", help="gespeicherte Werte anzeigen")
    _add_json(config_show)
    config_reset = config_sub.add_parser("reset", help="gespeicherte Werte entfernen")
    _add_json(config_reset)

    return parser


def _emit(payload: dict, json_mode: bool, text_lines: list[str]) -> None:
    if json_mode:
        print(json.dumps(payload, ensure_ascii=False))
    else:
        for line in text_lines:
            print(line)


def _emit_error(error: ToolError, json_mode: bool) -> None:
    if json_mode:
        payload = {"fehler": error.message}
        if error.naechster_schritt:
            payload["naechster_schritt"] = error.naechster_schritt
        payload.update(error.payload)
        print(json.dumps(payload, ensure_ascii=False))
        return
    print(f"Fehler: {error.message}", file=sys.stderr)
    if error.naechster_schritt:
        print(f"Nächster Schritt: {error.naechster_schritt}", file=sys.stderr)


def _validate_common(args, *, umkreis: int | None, plz: str | None) -> None:
    limit = getattr(args, "limit", None)
    if limit is not None and not 1 <= limit <= 100:
        raise UsageError(
            f"Ungültiges Limit {limit}. Erlaubt sind 1 bis 100.",
            "zollauktion suche <Stichwort> --limit 20",
        )
    max_preis = getattr(args, "max_preis", None)
    if max_preis is not None:
        if not math.isfinite(max_preis) or max_preis <= 0:
            raise UsageError(
                f"Ungültiger Maximalpreis {max_preis!r}.",
                "zollauktion suche <Stichwort> --max-preis 500",
            )
    if plz is not None and not (len(plz) == 5 and plz.isdigit()):
        raise UsageError(
            f"Ungültige PLZ {plz!r}. Erwartet werden fünf Ziffern.",
            "zollauktion suche <Stichwort> --plz 74072 --umkreis 50",
        )
    if umkreis is not None and umkreis <= 0:
        raise UsageError(
            f"Ungültiger Umkreis {umkreis!r}. Erwartet wird eine positive Ganzzahl in km.",
            "zollauktion suche <Stichwort> --plz 74072 --umkreis 50",
        )
    if umkreis is not None and plz is None:
        raise UsageError(
            "--umkreis braucht eine PLZ.",
            "zollauktion suche <Stichwort> --plz 74072 --umkreis 50",
        )
    endet_in = getattr(args, "endet_in", None)
    if endet_in is not None and endet_in <= 0:
        raise UsageError(
            f"Ungültige Stundenzahl {endet_in!r}.",
            "zollauktion suche <Stichwort> --endet-in 24",
        )


def _resolve_effective_location(args) -> tuple[str | None, int | None]:
    config = Config()
    plz = args.plz or config.plz
    if args.umkreis is not None:
        umkreis = args.umkreis
    elif plz is not None:
        umkreis = config.umkreis
    else:
        umkreis = None
    if umkreis is not None and plz is None:
        raise UsageError(
            "--umkreis braucht eine PLZ.",
            "zollauktion config plz 74072",
        )
    return plz, umkreis


def _resolve_categories(client: Client, names: list[str]) -> tuple[list[int], list[str]]:
    if not names:
        return [], []
    categories = client.categories()
    by_name = {category.name.casefold(): category for category in categories}
    resolved: list[int] = []
    resolved_names: list[str] = []
    for raw_name in names:
        key = raw_name.strip().casefold()
        category: Category | None = by_name.get(key)
        if category is None:
            candidates = difflib.get_close_matches(key, list(by_name), n=3, cutoff=0.55)
            if not candidates:
                contained = [name for name in by_name if key in name]
                if len(contained) == 1:
                    candidates = contained
            if not candidates:
                raise UsageError(
                    f"Kategorie {raw_name!r} nicht gefunden.",
                    "zollauktion kategorien",
                )
            category = by_name[candidates[0]]
        if category.id not in resolved:
            resolved.append(category.id)
            resolved_names.append(category.name)
    return resolved, resolved_names


def _apply_filters(
    listings: list[Listing],
    *,
    max_preis: float | None,
    endet_in: int | None,
    sortierung: str,
) -> list[Listing]:
    result = list(listings)
    if max_preis is not None:
        result = [
            item
            for item in result
            if item.preis_eur is None or item.preis_eur <= max_preis
        ]
    if endet_in is not None:
        limit_seconds = endet_in * 3600
        result = [
            item
            for item in result
            if item.restzeit_sekunden is not None
            and item.restzeit_sekunden <= limit_seconds
        ]
    if sortierung == "preis":
        result.sort(key=lambda item: (item.preis_eur is None, item.preis_eur or 0))
    elif sortierung == "ende":
        result.sort(
            key=lambda item: (
                item.restzeit_sekunden is None,
                item.restzeit_sekunden or 0,
            )
        )
    return result


def _filter_description(
    stichwort: str | None,
    category_names: list[str],
    max_preis: float | None,
    plz: str | None,
    umkreis: int | None,
    endet_in: int | None,
) -> str:
    parts: list[str] = []
    if stichwort:
        parts.append(stichwort)
    if category_names:
        parts.append("Kategorie: " + ", ".join(category_names))
    if max_preis is not None:
        parts.append("max. " + format_eur(max_preis, decimals=False))
    if plz:
        parts.append(f"PLZ {plz}")
    if umkreis:
        parts.append(f"Umkreis {umkreis} km")
    if endet_in:
        parts.append(f"endet in {endet_in} Std")
    return ", ".join(parts) if parts else "alle Auktionen"


def _item_line(item: Listing, *, with_gebote: bool = True) -> str:
    parts: list[str] = []
    if item.standort:
        parts.append(item.standort)
    if item.preis_eur is not None:
        parts.append(format_eur(item.preis_eur))
    if with_gebote and item.gebote is not None:
        parts.append(f"{item.gebote} Gebote")
    if item.restzeit:
        parts.append(f"endet in {item.restzeit}")
    return " · ".join(parts)


def _search_text(
    result: SearchResult,
    *,
    sortierung: str | None,
    with_gebote: bool = True,
) -> list[str]:
    if not result.treffer:
        return ["Keine Treffer."]
    header = f"{len(result.treffer)} Treffer (Seite {result.seite}/{result.seiten}"
    if sortierung is not None:
        header += f", Sortierung: {SORT_LABELS[sortierung]}"
    header += ")"
    lines = [header]
    for index, item in enumerate(result.treffer, start=1):
        lines.append(f"{index}) {item.titel} (ID {item.id})")
        lines.append(f"   {_item_line(item, with_gebote=with_gebote)}")
    return lines


def _search_payload(result: SearchResult, sortierung: str) -> dict:
    return {
        "anzahl": len(result.treffer),
        "seite": result.seite,
        "seiten": result.seiten,
        "sortierung": sortierung,
        "treffer": [item.as_dict() for item in result.treffer],
    }


def _detail_text(detail: Detail) -> list[str]:
    lines = [f"{detail.titel} (ID {detail.id})"]
    lines.append(f"Aktuelles Gebot: {format_eur(detail.aktuelles_gebot_eur)}")
    lines.append(f"Gebote: {detail.gebote if detail.gebote is not None else 0}")
    ende = f"Ende: {detail.ende}" if detail.ende else "Ende: unbekannt"
    if detail.beendet:
        ende += " (beendet)"
    elif detail.restzeit:
        ende += f" ({detail.restzeit})"
    lines.append(ende)
    if detail.standort:
        lines.append(f"Standort: {detail.standort}")
    if detail.anbieter:
        lines.append(f"Anbieter: {detail.anbieter}")
    lines.append("Beschreibung:")
    lines.append(detail.beschreibung or "(keine Beschreibung)")
    if detail.beendet:
        lines.append("Hinweis: Die Auktion ist beendet")
    return lines


def _cmd_suche(args, json_mode: bool) -> int:
    plz, umkreis = _resolve_effective_location(args)
    _validate_common(args, plz=plz, umkreis=umkreis)
    sortierung = args.sortierung or "ende"
    # Bei --endet-in zuerst nach Auktionsende laden: nur so enthält die
    # Treffermenge die bald endenden Auktionen, die der clientseitige
    # Restzeitfilter braucht. Erst danach wird die gewünschte Sortierung
    # angewendet.
    fetch_sortierung = "ende" if args.endet_in is not None else sortierung
    fetch_limit = 100 if args.endet_in is not None else args.limit
    with Client() as client:
        category_ids, category_names = _resolve_categories(client, args.kategorie)
        result = client.search(
            args.stichwort,
            kategorie_ids=category_ids,
            max_preis=args.max_preis,
            plz=plz,
            umkreis=umkreis,
            sortierung=fetch_sortierung,
            limit=fetch_limit,
        )
    treffer = _apply_filters(
        result.treffer,
        max_preis=args.max_preis,
        endet_in=args.endet_in,
        sortierung=sortierung,
    )[: args.limit]
    result = SearchResult(
        treffer=treffer,
        seite=result.seite,
        seiten=result.seiten,
        total=result.total,
    )
    if json_mode:
        _emit(_search_payload(result, sortierung), True, [])
    else:
        explicit_sort = args.sortierung is not None
        for line in _search_text(result, sortierung=sortierung if explicit_sort else None):
            print(line)
    return 0


def _choose(listings: list[Listing], kennung: str) -> Listing:
    for index, item in enumerate(listings, start=1):
        print(f"{index}) {item.titel} (ID {item.id})", file=sys.stderr)
    print(f"Auswahl [1-{len(listings)}]: ", end="", file=sys.stderr, flush=True)
    line = sys.stdin.readline()
    if line == "":
        raise UsageError(
            "Keine Auswahl getroffen.",
            "zollauktion zeige <ID> --erster",
        )
    try:
        index = int(line.strip())
    except ValueError:
        raise UsageError(
            f"Ungültige Auswahl {line.strip()!r}.",
            f"zollauktion zeige {kennung} --erster",
        ) from None
    if not 1 <= index <= len(listings):
        raise UsageError(
            f"Auswahl {index} liegt außerhalb von 1 bis {len(listings)}.",
            f"zollauktion zeige {kennung} --erster",
        )
    return listings[index - 1]


def _cmd_zeige(args, json_mode: bool) -> int:
    with Client() as client:
        if args.kennung.isdigit():
            detail = client.detail(args.kennung)
            return _emit_detail(detail, json_mode)
        result = client.search(args.kennung, limit=100)
        listings = result.treffer
        if not listings:
            raise NotFound(
                f"Zu {args.kennung!r} wurde keine Auktion gefunden – nicht gefunden.",
                "zollauktion suche <Stichwort>",
            )
        if len(listings) == 1 or args.erster:
            chosen = listings[0]
        elif json_mode or not sys.stdin.isatty():
            raise UsageError(
                f"Mehrdeutige Kennung {args.kennung!r}: {len(listings)} Treffer.",
                "zollauktion zeige <ID> --erster",
                treffer=[item.as_dict() for item in listings],
            )
        else:
            chosen = _choose(listings, args.kennung)
        detail = client.detail(str(chosen.id), href=chosen.url)
    return _emit_detail(detail, json_mode)


def _emit_detail(detail: Detail, json_mode: bool) -> int:
    _emit(detail.as_dict(), json_mode, _detail_text(detail))
    return 0


def _cmd_kategorien(args, json_mode: bool) -> int:
    with Client() as client:
        categories = client.categories()
    top = [category for category in categories if category.ebene == 1]
    payload = {"kategorien": [category.as_dict() for category in top]}
    lines = ["Kategorien:"]
    lines.extend(f"- {category.name}" for category in top)
    _emit(payload, json_mode, lines)
    return 0


def _cmd_endet_bald(args, json_mode: bool) -> int:
    _validate_common(args, plz=None, umkreis=None)
    if args.stunden <= 0:
        raise UsageError(
            f"Ungültige Stundenzahl {args.stunden!r}.",
            "zollauktion endet-bald --stunden 24",
        )
    with Client() as client:
        if args.stichwort:
            result = client.search(args.stichwort, sortierung="ende", limit=100)
        else:
            result = client.search("", sortierung="ende", limit=100)
    treffer = _apply_filters(
        result.treffer,
        max_preis=None,
        endet_in=args.stunden,
        sortierung="ende",
    )[: args.limit]
    result = SearchResult(
        treffer=treffer,
        seite=result.seite,
        seiten=result.seiten,
        total=result.total,
    )
    if not treffer:
        text = f"Keine Auktionen enden in den nächsten {args.stunden} Stunden."
        payload = {
            "anzahl": 0,
            "seite": result.seite,
            "seiten": result.seiten,
            "sortierung": "ende",
            "stunden": args.stunden,
            "treffer": [],
        }
        _emit(payload, json_mode, [text])
        return 0
    header = f"Endet in den nächsten {args.stunden} Stunden: {len(treffer)} Treffer"
    lines = [header]
    for index, item in enumerate(treffer, start=1):
        lines.append(f"{index}) {item.titel} (ID {item.id})")
        lines.append(f"   {_item_line(item, with_gebote=False)}")
    payload = _search_payload(result, "ende")
    payload["stunden"] = args.stunden
    _emit(payload, json_mode, lines)
    return 0


def _watch_key(
    stichwort: str,
    category_ids: list[int],
    max_preis: float | None,
    plz: str | None,
    umkreis: int | None,
    endet_in: int | None,
    limit: int,
) -> str:
    raw = json.dumps(
        {
            "stichwort": stichwort,
            "kategorien": sorted(category_ids),
            "max_preis": max_preis,
            "plz": plz,
            "umkreis": umkreis,
            "endet_in": endet_in,
            "limit": limit,
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _cmd_watch(args, json_mode: bool) -> int:
    plz, umkreis = _resolve_effective_location(args)
    _validate_common(args, plz=plz, umkreis=umkreis)
    with Client() as client:
        category_ids, category_names = _resolve_categories(client, args.kategorie)
        result = client.search(
            args.stichwort,
            kategorie_ids=category_ids,
            max_preis=args.max_preis,
            plz=plz,
            umkreis=umkreis,
            sortierung="ende",
            limit=100 if args.endet_in else args.limit,
        )
    treffer = _apply_filters(
        result.treffer,
        max_preis=args.max_preis,
        endet_in=args.endet_in,
        sortierung="ende",
    )[: args.limit]
    beschreibung = _filter_description(
        args.stichwort,
        category_names,
        args.max_preis,
        plz,
        umkreis,
        args.endet_in,
    )
    key = _watch_key(
        args.stichwort,
        category_ids,
        args.max_preis,
        plz,
        umkreis,
        args.endet_in,
        args.limit,
    )
    store = WatchStore()
    previous = store.get(key)
    ids = [item.id for item in treffer]
    if previous is None:
        store.set(
            key,
            {
                "ids": ids,
                "beschreibung": beschreibung,
                "zeit": int(time.time()),
            },
        )
        payload = {
            "ausgangsstand": True,
            "neu": [],
            "anzahl": len(treffer),
            "treffer": [item.as_dict() for item in treffer],
            "filter": beschreibung,
        }
        text = [f"Ausgangsstand gespeichert: {len(treffer)} Treffer ({beschreibung})"]
        _emit(payload, json_mode, text)
        return 0
    old_ids = previous.get("ids") if isinstance(previous.get("ids"), list) else []
    old_set = {int(value) for value in old_ids if isinstance(value, (int, str)) and str(value).isdigit()}
    new_items = [item for item in treffer if item.id not in old_set]
    store.set(
        key,
        {
            "ids": ids,
            "beschreibung": beschreibung,
            "zeit": int(time.time()),
        },
    )
    if not new_items:
        payload = {
            "ausgangsstand": False,
            "neu": [],
            "anzahl": 0,
            "treffer": [],
            "filter": beschreibung,
        }
        _emit(payload, json_mode, ["Keine neuen Treffer seit dem letzten Aufruf."])
        return 0
    payload = {
        "ausgangsstand": False,
        "neu": [item.id for item in new_items],
        "anzahl": len(new_items),
        "treffer": [item.as_dict() for item in new_items],
        "filter": beschreibung,
    }
    lines = [f"Neue Treffer seit dem letzten Aufruf: {len(new_items)}"]
    for index, item in enumerate(new_items, start=1):
        lines.append(f"{index}) {item.titel} (ID {item.id})")
        lines.append(f"   {_item_line(item)}")
    _emit(payload, json_mode, lines)
    return 0


def _cmd_config(args, json_mode: bool) -> int:
    config = Config()
    if args.config_command == "plz":
        config.set_plz(args.plz)
        payload = {"plz": config.plz}
        _emit(payload, json_mode, [f"PLZ {args.plz} gespeichert."])
        return 0
    if args.config_command == "umkreis":
        config.set_umkreis(args.km)
        payload = {"umkreis": config.umkreis}
        _emit(payload, json_mode, [f"Umkreis {config.umkreis} km gespeichert."])
        return 0
    if args.config_command == "show":
        payload = {"plz": config.plz, "umkreis": config.umkreis}
        lines: list[str] = []
        if config.plz:
            lines.append(f"PLZ: {config.plz}")
        if config.umkreis:
            lines.append(f"Umkreis: {config.umkreis} km")
        if not lines:
            lines.append("Keine Konfiguration gespeichert.")
        _emit(payload, json_mode, lines)
        return 0
    config.reset()
    _emit({}, json_mode, ["Konfiguration entfernt."])
    return 0


def dispatch(args, json_mode: bool) -> int:
    if args.command == "suche":
        return _cmd_suche(args, json_mode)
    if args.command == "zeige":
        return _cmd_zeige(args, json_mode)
    if args.command == "kategorien":
        return _cmd_kategorien(args, json_mode)
    if args.command == "endet-bald":
        return _cmd_endet_bald(args, json_mode)
    if args.command == "watch":
        return _cmd_watch(args, json_mode)
    if args.command == "config":
        return _cmd_config(args, json_mode)
    raise UsageError("Kein Kommando angegeben.", "zollauktion --help")


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    json_mode = "--json" in argv or not sys.stdout.isatty()
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except ToolError as error:
        _emit_error(error, json_mode)
        return error.exit_code
    except SystemExit as error:
        code = error.code
        if code is None:
            return 0
        if isinstance(code, int):
            return code
        print(code, file=sys.stderr)
        return 2
    try:
        return dispatch(args, json_mode)
    except KeyboardInterrupt:
        if json_mode:
            print(json.dumps({"fehler": "Abgebrochen.", "naechster_schritt": "Erneut starten."}, ensure_ascii=False))
        else:
            print("Abgebrochen.", file=sys.stderr)
        return 130
    except EOFError:
        error = UsageError("Eingabe abgebrochen.", "Erneut starten oder --erster verwenden.")
        _emit_error(error, json_mode)
        return 2
    except BrokenPipeError:
        return 0
    except ToolError as error:
        _emit_error(error, json_mode)
        return error.exit_code
    except Exception as error:
        wrapped = ToolError(
            f"Unerwarteter Fehler: {error}",
            "Erneut versuchen; wenn es bleibt, ein Issue melden.",
        )
        _emit_error(wrapped, json_mode)
        return 3
