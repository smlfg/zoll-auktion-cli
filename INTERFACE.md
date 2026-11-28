# Interface: zollauktion

Kommando: `zollauktion` (Console-Script), Python-Modul: `python -m zollauktion`.
Alle Kommandos sind rein lesend. Basis-URL ist standardmäßig
`https://www.zoll-auktion.de`, überschreibbar mit `ZOLLAUKTION_BASE_URL`
(Fake-Server, Tests).

## Aufrufformen

```text
zollauktion [--version] [--help] KOMMANDO [ARGUMENTE] [OPTIONEN]
```

Globale Optionen:

| Option | Bedeutung |
|---|---|
| `--version` | Version ausgeben, Exit 0. |
| `-h`, `--help` | Hilfe ausgeben, Exit 0. Gilt auch für jedes Unterkommando. |

`--json` ist bei jedem Unterkommando verfügbar. Es gibt auf stdout genau ein
JSON-Objekt aus; im Fehlerfall enthält es `fehler` und `naechster_schritt`.

## Unterkommandos

### `suche STICHWORT`

```text
zollauktion suche STICHWORT [--kategorie NAME]... [--max-preis EUR]
                 [--plz PLZ] [--umkreis KM] [--endet-in STUNDEN]
                 [--sortierung ende|preis|neu] [--limit N] [--json]
```

- `STICHWORT` (positional, Pflicht): Freitext, wird als `n2` an die Suche
  gegeben. Leerzeichen sind erlaubt (`suche "Ssangyong Rexton"`).
- `--kategorie NAME` (mehrfach möglich): Kategoriename aus `kategorien`,
  tippfehlertolerant aufgelöst, nie eine interne Nummer. Intern wird die
  Kategorie-ID als `n1[]` gesendet.
- `--max-preis EUR`: Maximalpreis als positive Zahl, intern `n7`.
- `--plz PLZ`: fünfstellige Postleitzahl, intern `n6`.
- `--umkreis KM`: Umkreis in Kilometern, nur mit `--plz`; intern `n4`:
  bis 20 → `1`, bis 50 → `2`, bis 100 → `3`, bis 250 → `4`, bis 500 → `5`,
  darüber → `6`. Ohne Angabe gilt der Seitenstandard (50 km).
- `--endet-in STUNDEN`: clientseitiger Filter auf die Restlaufzeit.
- `--sortierung ende|preis|neu`: `ende` (Default, `s=12`), `preis`
  (`s=11`, aufsteigend) oder `neu` (`s=24`).
- `--limit N`: höchstens N Treffer ausgeben, Default 20, Maximum 100.
- Ohne Treffer: Text `Keine Treffer.` und Exit 0 (die Suche selbst war
  erfolgreich).

Textausgabe:

```text
2 Treffer (Seite 1/1)
1) 1 E-Bike, Marke Fischer EM 1725, gebraucht, 27,5 Zoll (ID 990690)
   74072 Heilbronn · 202,00 € · 28 Gebote · endet in 1 T 1 Std 48 Min
2) 1 Citybike, Marke Beispiel, 28 Zoll (ID 990691)
   74076 Heilbronn · 120,00 € · 5 Gebote · endet in 2 T 3 Std
```

Mit Sortierung enthält die erste Zeile zusätzlich
`Sortierung: Preis aufsteigend` (bzw. `Auktionsende`, `Neueste zuerst`).

JSON:

```json
{"anzahl": 2, "seite": 1, "seiten": 1, "sortierung": "ende",
 "treffer": [{"id": 990690, "titel": "1 E-Bike, Marke Fischer EM 1725, gebraucht, 27,5 Zoll",
              "preis_eur": 202.0, "gebote": 28, "standort": "74072 Heilbronn",
              "restzeit": "1 T 1 Std 48 Min", "restzeit_sekunden": 92928,
              "url": "https://www.zoll-auktion.de/auktion/produkt/…/990690"}]}
```

### `zeige KENNUNG`

```text
zollauktion zeige KENNUNG [--erster] [--json]
```

- `KENNUNG` (positional, Pflicht): numerische Auktions-ID oder Suchbegriff.
  Rein numerische Eingaben werden direkt als Detailseite geladen
  (`/auktion/produkt/x/<id>`), alles andere zuerst gesucht.
- Suchbegriff mit 0 Treffern: Exit 1, `nicht gefunden`, nächster Schritt.
- Suchbegriff mit 1 Treffer: Detailseite wird geladen.
- Suchbegriff mit mehreren Treffern: im TTY nummerierte Auswahl; ohne TTY
  Liste plus Exit 2; `--erster` nimmt den ersten Treffer ohne Nachfrage.
- Unbekannte oder abgelaufene ID: Exit 1, `nicht gefunden`, nächster Schritt.
  Das gilt auch, wenn die Quelle mit 404, 410, 3xx oder mit 200 und falschem
  Inhalt (HTML-Hinweis „nicht verfügbar“, falscher Content-Type) antwortet.

Textausgabe:

```text
1 Ssangyong Rexton (ID 988159)
Aktuelles Gebot: 4.650,00 €
Gebote: 26
Ende: Sa., 28.11.2026 - 18:00 Uhr (noch 8 Std 18 Min)
Standort: 12345 Beispielstadt
Anbieter: Stadt Beispielstadt
Beschreibung:
Gebrauchtes Fahrzeug, Baujahr 2011, 2,7 l Diesel, 165.000 km, Bastlerfahrzeug.
```

Bei beendeten Auktionen steht statt der Restzeit `(beendet)` und darunter
`Hinweis: Die Auktion ist beendet`.

JSON:

```json
{"id": 988159, "titel": "1 Ssangyong Rexton",
 "aktuelles_gebot_eur": 4650.0, "gebote": 26,
 "ende": "Sa., 28.11.2026 - 18:00 Uhr", "restzeit": "noch 8 Std 18 Min",
 "restzeit_sekunden": 29880, "beendet": false,
 "standort": "12345 Beispielstadt", "anbieter": "Stadt Beispielstadt",
 "beschreibung": "Gebrauchtes Fahrzeug, Baujahr 2011, 2,7 l Diesel, 165.000 km, Bastlerfahrzeug.",
 "url": "https://www.zoll-auktion.de/auktion/produkt/…/988159"}
```

### `kategorien`

```text
zollauktion kategorien [--json]
```

Listet die wählbaren Kategorien mit Namen; die Namen sind direkt für
`--kategorie` verwendbar. Textausgabe:

```text
Kategorien:
- Elektronik
- Fahrzeuge
- Freizeit & Sport
- Werkzeuge & Maschinen
```

JSON: `{"kategorien": [{"name": "Elektronik", "id": 1130, "ebene": 1}]}`.

### `endet-bald [STICHWORT]`

```text
zollauktion endet-bald [STICHWORT] [--stunden N] [--limit N] [--json]
```

- `STICHWORT` (optional): ohne Angabe wird die aktuelle Übersicht geladen.
- `--stunden N`: Grenze in Stunden, Default 24.
- Filtert clientseitig über die Restlaufzeit jedes Treffers.
- Keine Treffer: `Keine Auktionen enden in den nächsten N Stunden.` und
  Exit 0.

Textausgabe:

```text
Endet in den nächsten 24 Stunden: 1 Treffer
1) 1 Apple MacBook Pro 15 Zoll A1707 (ID 991443)
   55131 Mainz · 165,00 € · endet in 5 Std 10 Min
```

JSON: wie `suche`, zusätzlich `{"stunden": 24}`.

### `watch STICHWORT`

```text
zollauktion watch STICHWORT [--kategorie NAME]... [--max-preis EUR]
                 [--plz PLZ] [--umkreis KM] [--endet-in STUNDEN]
                 [--limit N] [--json]
```

Filter wie `suche`, jedoch ohne `--sortierung` (immer Auktionsende
aufsteigend). Der Zustand wird pro Suche (Stichwort plus Filter) gespeichert.

- Erster Aufruf: speichert die aktuellen IDs und meldet
  `Ausgangsstand gespeichert: N Treffer (<Beschreibung>)`.
- Folgende Aufrufe: melden nur IDs, die seit dem letzten Aufruf neu sind.
  Ohne neue IDs: `Keine neuen Treffer seit dem letzten Aufruf.`
- Neue IDs: `Neue Treffer seit dem letzten Aufruf: N` plus Trefferliste.

JSON: `{"ausgangsstand": false, "neu": [991443], "anzahl": 1,
"treffer": [...], "filter": "Transporter, max. 5.000 €"}`.

### `config`

```text
zollauktion config plz PLZ
zollauktion config umkreis KM
zollauktion config show [--json]
zollauktion config reset
```

- `plz`: fünfstellige PLZ als Voreinstellung für `suche` und `watch`.
- `umkreis`: positive Ganzzahl in Kilometern als Voreinstellung.
- `show`: zeigt die gespeicherten Werte.
- `reset`: entfernt die Konfiguration (idempotent).
- Ungültige Werte: Exit 2 mit nächstem Schritt.

## Exit-Codes

| Code | Bedeutung |
|---|---|
| `0` | Erfolg (auch Suche ohne Treffer, Watch ohne neue Treffer, `--help`, `--version`). |
| `1` | Nicht gefunden oder fachlicher Fehler (unbekannte ID, 0 Treffer bei `zeige`, unlesbare Detailseite). |
| `2` | Usage-Fehler (unbekanntes Kommando, fehlendes Argument, ungültiger Wert, Mehrdeutigkeit ohne TTY/`--erster`, EOF an einer Auswahl). |
| `3` | Netz- oder Quellenfehler (Verbindung, HTTP-Fehler außerhalb der Nicht-gefunden-Formen, unlesbare Übersicht). |
| `4` | Login erforderlich. Reserviert; das Werkzeug hat keinen Login und gibt ihn nie zurück. |
| `130` | Abbruch durch Strg+C; keine Traceback-Ausgabe. |

Bei `--json` liefert auch ein Fehler genau ein JSON-Objekt, z. B.:

```json
{"fehler": "Auktion 424242 nicht gefunden.", "naechster_schritt": "zollauktion suche <Stichwort>"}
```

## Umgebungsvariablen

| Variable | Bedeutung |
|---|---|
| `ZOLLAUKTION_BASE_URL` | Basis-URL der Quelle, z. B. `http://127.0.0.1:8000` für den Fake-Server. |
| `ZOLLAUKTION_HEUTE` | Nur für deterministische Tests: `JJJJ-MM-TT` als „heute“ für menschliche Restzeiten. |
| `XDG_CONFIG_HOME` | Basis für die Konfiguration, Default `~/.config`. |
| `XDG_STATE_HOME` | Basis für den Watch-Zustand, Default `~/.local/state`. |
| `XDG_CACHE_HOME` | Basis für den Cache, Default `~/.cache`. |

## Pfade und Rechte

| Inhalt | Pfad | Rechte |
|---|---|---|
| Konfiguration | `$XDG_CONFIG_HOME/zoll-auktion-cli/config.json` | Datei 0600, Ordner 0700 |
| Watch-Zustand | `$XDG_STATE_HOME/zoll-auktion-cli/watch.json` | Datei 0600, Ordner 0700 |
| Cache (5 Minuten) | `$XDG_CACHE_HOME/zoll-auktion-cli/` | Ordner 0700 |

Es werden keine Cookies, Sitzungen oder Zugangsdaten gespeichert.

## Ausgabeformat

- stdout ist ein TTY und `--json` fehlt: lesbarer Text mit `€` und
  menschlicher Restzeit (`noch 2 T 4 Std`, `1 T 1 Std 48 Min`).
- stdout ist kein TTY oder `--json` gesetzt: genau ein JSON-Objekt.
- Fehler im Textmodus gehen auf stderr, inklusive nächstem Schritt.
- Prompts (nummerierte Auswahl) gehen auf stderr; bei `--json` gibt es keine
  interaktive Auswahl, sondern Exit 2 mit Liste.

## Höflichkeit und Cache

- User-Agent enthält die Repo-URL
  `https://github.com/smlfg/zoll-auktion-cli`.
- Höchstens ein Request pro Sekunde.
- Übersicht und Detailseiten werden 5 Minuten gecacht; `watch` nutzt denselben
  Cache, damit zwei Aufrufe kurz hintereinander keine zusätzliche Last
  erzeugen.
