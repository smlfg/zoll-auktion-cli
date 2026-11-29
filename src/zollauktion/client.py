from __future__ import annotations

import os
import time
from dataclasses import dataclass
from urllib.parse import urlencode

import httpx

from .cache import Cache
from .config import cache_dir
from .errors import NotFound, SourceError
from .parsing import (
    Category,
    Detail,
    Listing,
    SearchResult,
    parse_categories,
    parse_detail,
    parse_search,
)

DEFAULT_BASE_URL = "https://www.zoll-auktion.de"
USER_AGENT = (
    "zollauktion/0.1.0 (+https://github.com/smlfg/zoll-auktion-cli) "
    "Mozilla/5.0 (X11; Linux x86_64)"
)
OVERVIEW_PATH = "/auktion/auktionsuebersicht.php"
DETAIL_PATH = "/auktion/produkt/{slug}/{auction_id}"
SORT_VALUES = {"ende": "12", "preis": "11", "neu": "24"}
SORT_LABELS = {
    "ende": "Auktionsende",
    "preis": "Preis aufsteigend",
    "neu": "Neueste zuerst",
}
UMKREIS_VALUES = ((20, "1"), (50, "2"), (100, "3"), (250, "4"), (500, "5"))


def base_url() -> str:
    value = os.environ.get("ZOLLAUKTION_BASE_URL") or DEFAULT_BASE_URL
    return value.rstrip("/")


def umkreis_code(km: int) -> str:
    for limit, code in UMKREIS_VALUES:
        if km <= limit:
            return code
    return "6"


@dataclass
class Response:
    status: int
    content_type: str
    text: str
    url: str


class Client:
    def __init__(self, base: str | None = None, use_cache: bool = True):
        self.base = (base or base_url()).rstrip("/")
        self.cache = Cache(cache_dir()) if use_cache else None
        self._last_request = 0.0
        self._http = httpx.Client(
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "text/html,application/xhtml+xml",
                "Accept-Language": "de-DE,de;q=0.9",
            },
            timeout=httpx.Timeout(15.0, connect=10.0),
            follow_redirects=False,
        )

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "Client":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def _url(self, path: str) -> str:
        if path.startswith("http://") or path.startswith("https://"):
            return path
        return self.base + (path if path.startswith("/") else "/" + path)

    def _rate_limit(self) -> None:
        elapsed = time.monotonic() - self._last_request
        if elapsed < 1.0:
            time.sleep(1.0 - elapsed)

    def _get(self, url: str, *, follow_redirects: bool, use_cache: bool = True) -> Response:
        if use_cache and self.cache is not None:
            cached = self.cache.get(url)
            if cached is not None:
                return cached
        self._rate_limit()
        try:
            response = self._http.get(url, follow_redirects=follow_redirects)
        except httpx.TimeoutException:
            raise SourceError(
                "Die Quelle hat nicht rechtzeitig geantwortet.",
                "Später erneut versuchen.",
            ) from None
        except httpx.HTTPError as exc:
            raise SourceError(
                f"Die Quelle war nicht erreichbar ({type(exc).__name__}).",
                "Internetverbindung prüfen und später erneut versuchen.",
            ) from None
        finally:
            self._last_request = time.monotonic()
        result = Response(
            status=response.status_code,
            content_type=response.headers.get("content-type", ""),
            text=response.text,
            url=str(response.url),
        )
        if use_cache and self.cache is not None and result.status == 200:
            self.cache.put(url, result)
        return result

    def search(
        self,
        stichwort: str,
        *,
        kategorie_ids: list[int] | None = None,
        max_preis: float | None = None,
        plz: str | None = None,
        umkreis: int | None = None,
        sortierung: str = "ende",
        limit: int = 20,
    ) -> SearchResult:
        params: list[tuple[str, str]] = [
            ("n0", "search"),
            ("t", "t1"),
            ("s", SORT_VALUES.get(sortierung, SORT_VALUES["ende"])),
        ]
        if stichwort:
            params.append(("n2", stichwort))
        for category_id in kategorie_ids or []:
            params.append(("n1[]", str(category_id)))
        if max_preis is not None:
            params.append(("n7", _number_text(max_preis)))
        if plz:
            params.append(("n6", plz))
        if umkreis:
            params.append(("n4", umkreis_code(umkreis)))
        collected: list[Listing] = []
        seen: set[int] = set()
        page = 1
        pages = 1
        while page <= 50 and len(collected) < limit:
            page_params = list(params)
            if page > 1:
                page_params.append(("pagination", str(page)))
            url = self._url(OVERVIEW_PATH) + "?" + urlencode(page_params, doseq=True)
            response = self._get(url, follow_redirects=True)
            if response.status >= 400:
                raise SourceError(
                    f"Die Suche antwortete mit HTTP {response.status}.",
                    "Später erneut versuchen.",
                )
            if response.status != 200:
                raise SourceError(
                    f"Die Suche antwortete unerwartet mit HTTP {response.status}.",
                    "Später erneut versuchen.",
                )
            if response.content_type and "html" not in response.content_type.lower():
                raise SourceError(
                    "Die Suche lieferte keine HTML-Seite.",
                    "Später erneut versuchen.",
                )
            result = parse_search(response.text, self.base)
            if page == 1:
                pages = result.seiten
            if not result.treffer:
                if result.total and "Keine Treffer" not in response.text:
                    raise SourceError(
                        "Die Trefferliste der Suche war nicht lesbar.",
                        "Später erneut versuchen.",
                    )
                break
            fresh = [item for item in result.treffer if item.id not in seen]
            if not fresh:
                break
            for item in fresh:
                seen.add(item.id)
                collected.append(item)
            if page >= pages:
                break
            page += 1
        return SearchResult(
            treffer=collected,
            seite=1,
            seiten=pages,
            total=len(seen),
        )

    def categories(self) -> list[Category]:
        url = self._url(OVERVIEW_PATH)
        response = self._get(url, follow_redirects=True)
        if response.status != 200:
            raise SourceError(
                f"Die Übersicht antwortete mit HTTP {response.status}.",
                "Später erneut versuchen.",
            )
        if response.content_type and "html" not in response.content_type.lower():
            raise SourceError(
                "Die Übersicht lieferte keine HTML-Seite.",
                "Später erneut versuchen.",
            )
        return parse_categories(response.text)

    def detail(self, kennung: str, href: str | None = None) -> Detail:
        if href:
            url = self._url(href)
        else:
            url = self._url(DETAIL_PATH.format(slug="x", auction_id=kennung))
        response = self._get(url, follow_redirects=False)
        if response.status in (404, 410) or 300 <= response.status < 400:
            raise NotFound(
                f"Auktion {kennung} nicht gefunden.",
                "zollauktion suche <Stichwort>",
            )
        if response.status != 200:
            raise SourceError(
                f"Die Detailseite antwortete mit HTTP {response.status}.",
                "Später erneut versuchen.",
            )
        if response.content_type and "html" not in response.content_type.lower():
            raise NotFound(
                f"Auktion {kennung} nicht gefunden.",
                "zollauktion suche <Stichwort>",
            )
        try:
            return parse_detail(response.text, self.base, url)
        except NotFound:
            raise NotFound(
                f"Auktion {kennung} nicht gefunden.",
                "zollauktion suche <Stichwort>",
            ) from None


def _number_text(value: float) -> str:
    if float(value).is_integer():
        return str(int(value))
    return f"{value:.2f}".rstrip("0").rstrip(".")
