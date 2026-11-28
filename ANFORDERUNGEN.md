# Anforderungen: zollauktion

## Zweck

`zollauktion` macht die öffentlichen Behördenauktionen von
[zoll-auktion.de](https://www.zoll-auktion.de/) im Terminal durchsuchbar und
beobachtbar. Versteigert werden unter anderem Fahrzeuge, IT-Geräte, Werkzeug,
Fahrräder und Schmuck von Zoll, Bund, Ländern und Kommunen. Das Werkzeug ist
ausschließlich lesend: kein Login, keine Gebote, keine schreibenden
Web-Aktionen.

## Nutzer-Aufgaben

- **Schnäppchenjäger** sucht einen günstigen Transporter oder ein MacBook in
  der Nähe (PLZ und Umkreis) und will Preis, Gebotszahl, Standort und Restzeit
  auf einen Blick.
- **Studierende und Kleingewerbe** beobachten eine Kategorie oder ein
  Stichwort über mehrere Tage und wollen nur neue Treffer seit dem letzten
  Aufruf sehen.
- **Agenten und Skripte** rufen dieselben Daten als JSON ab, ohne ein Terminal
  zu brauchen, und erkennen Fehler an stabilen Exit-Codes.
- **Alle Nutzer** tippen Namen und Suchbegriffe positional ein, nie interne
  Kategorie-Nummern oder Pflicht-Optionen.

## Nachfrage

Quelle und Datum: Demand-Gate vom **28.11.2026** aus dem Tool-Brief.

- Suche nach `zoll-auktion` bei GitHub, PyPI und Glama ergab **0 CLI- oder
  MCP-Werkzeuge**.
- Wiederkehrende Eigenbauten belegen den Bedarf, decken aber keinen
  Endnutzer-Workflow ab:
  - `MrJoiny/zoll-scraper` (2020)
  - `alekseymalyk/ParserCars` (10/2025, parst unter anderem zoll-auktion)
  - `RobinStarkgraff/zoll-auktions-guessr` (11/2026)
- Lücke: kein gepflegtes Such- und Watch-Werkzeug für Endnutzer im Terminal.

## Datenquelle

- Öffentliche Auktionsübersicht:
  `GET /auktion/auktionsuebersicht.php` (Suche als GET-Formular).
- Öffentliche Detailseite:
  `GET /auktion/produkt/<slug>/<id>`; für reine ID-Aufrufe genügt der Slug
  `x`.
- Live erkundet am **28.11.2026** mit Browser-User-Agent und Repo-URL:
  kein Captcha, kein Cloudflare, kein Login, keine schreibende Aktion.
- Relevante Suchfelder: `n0=search`, `n2` Stichwort, `n1[]` Kategorie,
  `n6` PLZ, `n4` Umkreis, `n7` Maximalpreis, `s` Sortierung,
  `pagination` Seitennummer.
- Detailfelder: Titel, aktuelles Gebot, Gebotsanzahl, Auktionsende,
  Restlaufzeit, Standort, Anbieter, Beschreibung.

## Funktionale Anforderungen

1. `suche STICHWORT` mit optionalen Filtern nach Kategorie-Name, Maximalpreis,
   PLZ/Umkreis, Restlaufzeit, Sortierung und Trefferlimit.
2. `zeige ID|STICHWORT` zeigt alle Detailfelder; bei mehreren Treffern gibt es
   im TTY eine nummerierte Auswahl, ohne TTY eine Liste mit Exit-Code 2 und
   `--erster` für Agenten.
3. `kategorien` listet die wählbaren Kategorienamen, die direkt als
   `--kategorie` verwendet werden können.
4. `endet-bald [STICHWORT]` filtert clientseitig auf eine Restlaufzeit und
   nennt Tage, Stunden und Minuten.
5. `watch STICHWORT` speichert den Ausgangsstand einer Suche und meldet beim
   nächsten Aufruf nur neue IDs.
6. `config plz|umkreis` speichert dauerhafte Voreinstellungen mit Dateirechten
   0600.

## Nicht-funktionale Anforderungen

- Python >= 3.10, nur `argparse` und `httpx` oder `requests`
  (`beautifulsoup4` nur bei Bedarf).
- Console-Script `zollauktion`; `--help` und `--version` enden mit Exit 0.
- Lesbare Terminal-Ausgabe (Preis in Euro, Restzeit menschlich); JSON nur mit
  `--json` oder wenn stdout kein Terminal ist.
- Fehler nennen den nächsten Schritt, nie Tracebacks – auch nicht bei Strg+C
  oder EOF.
- Höflich zur Quelle: User-Agent mit Repo-URL, Cache 5 Minuten, höchstens ein
  Request pro Sekunde.
- Keine Secrets, keine echten Personendaten in Repo, Fixtures oder Logs;
  Fixtures anonymisieren Namen, Kontakte und Behörden.

## Grenzen

- **Inoffiziell:** Das Werkzeug ist kein Angebot von zoll-auktion.de und nicht
  mit dem Betreiber abgestimmt.
- Die Quelle ist HTML ohne öffentliche API. Änderungen am Seitenaufbau können
  das Parsen brechen; dann bleibt nur ein Update des Werkzeugs.
- Live getestet sind ausschließlich lesende GET-Anfragen an öffentliche
  Seiten. Login, Beobachten auf der Website und Bieten werden bewusst nicht
  gebaut.
- Es gibt keine Garantie auf Vollständigkeit oder Aktualität der Auktionen;
  maßgeblich ist immer die Website.
