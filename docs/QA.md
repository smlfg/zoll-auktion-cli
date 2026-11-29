# Pflicht-QA: zollauktion

- Datum: 29.11.2026
- Version: `zollauktion 0.1.0`
- Commit: `a3782fc` (`docs(ux): UX-Gate-Bericht`, `origin/main`)
- Installation: frisch per `pipx install git+https://github.com/smlfg/zoll-auktion-cli`
  in `scratch/pipx` (Protokoll: `scratch/qa/pipx-install.log`), Aufruf ausschließlich
  über `PATH=$PWD/scratch/pipx/bin:$PATH`.
- Umgebung: `HOME`/`XDG_*` unter `scratch/qa/live-home`, Pseudo-Terminal mit
  `script -q -c`, Live-Quelle `https://www.zoll-auktion.de` nur lesend (GET).
- Fake-Server: `tests/harness/fake_server.py` mit den Routen aus `docs/UX.md`.
- Testsuite: `scratch/venv/bin/pytest -q` – 51 passed.

## Ergebnis

**60 OK / 63 Prüfungen. 3 FAIL (1 Doku, 2 Code mit gemeinsamer Ursache).**

Die beiden Code-FAILs haben dieselbe Ursache: Bei `--endet-in` wird vor dem
clientseitigen Restzeitfilter nur `limit` (maximal 100) Treffer in der
gewünschten Sortierung geladen. Bei `--sortierung preis` oder `neu` sind das
nicht die bald endenden Auktionen; der Filter sieht daher nur einen Ausschnitt
und liefert zu wenige oder gar keine Treffer.

## Prüfungen

| # | Prüfung | Befehl | Erwartet | Ergebnis | Beleg (gekürzt) |
|---:|---|---|---|---|---|
| 1 | pipx-Installation | `pipx install git+https://github.com/smlfg/zoll-auktion-cli` | Installation 0.1.0, Befehl im PATH | OK | `installed package zoll-auktion-cli 0.1.0`; `zollauktion --version` → `zollauktion 0.1.0` |
| 2 | Schnellstart 1 | `zollauktion suche Fahrrad --plz 74072 --umkreis 50` | Exit 0, plausible Treffer oder leer | OK | Exit 0, `Keine Treffer.`; 500-km-Kontrolle: nächster Treffer 53 km |
| 3 | Schnellstart 2 | `zollauktion suche Apple --kategorie Notebooks --max-preis 500 --sortierung preis` | Treffer ≤ 500 €, nach Preis | OK | 3 Treffer: 220,00 / 300,00 / 410,00 € |
| 4 | Schnellstart 3 | `zollauktion zeige "Ssangyong Rexton"` | Details der Auktion | FAIL | Exit 1, `nicht gefunden`; Auktion 988159 ist beendet, die Suche listet nur aktive Auktionen |
| 5 | Schnellstart 4 | `zollauktion endet-bald MacBook --stunden 24` | Exit 0, plausible Treffer oder leer | OK | Exit 0, 0 Treffer; nächster MacBook endet in ~35 Std (72-Std-Lauf: 3 Treffer) |
| 6 | Schnellstart 5 | `zollauktion watch Transporter --max-preis 5000` (2×) | Ausgangsstand, dann keine neuen | OK | `Ausgangsstand gespeichert: 20 Treffer`; danach `Keine neuen Treffer` |
| 7 | Schnellstart 6 | `zollauktion kategorien` | Kategorienamen | OK | 16 Hauptkategorien, Exit 0 |
| 8 | Fake-Server-Schnellstart | 6 Schnellstart-Sitzungen gegen `tests/harness/fake_server.py` | 6/6 Exit 0, Requests am Fake-Server | OK | `scratch/qa/fake-quickstart-1..6.log`; 7 Requests am Fake-Server |
| 9 | Version | `zollauktion --version` | Exit 0 | OK | `zollauktion 0.1.0`, Exit 0 |
| 10 | Hilfe | `zollauktion --help`; `zollauktion {suche,zeige,kategorien,endet-bald,watch,config} --help` | Exit 0, verständlich | OK | alle Exit 0; Positionals und Optionen erklärt |
| 11 | Ungültige Kommandos | `zollauktion`; `zollauktion unbekannt`; `zollauktion config` | Exit 2, nächster Schritt | OK | JSON mit `fehler` und `naechster_schritt` |
| 12 | Fehlende Positionals | `zollauktion suche`; `zollauktion zeige`; `zollauktion watch` | Exit 2, nächster Schritt | OK | Exit 2, `naechster_schritt: zollauktion --help` |
| 13 | Pagination | `zollauktion suche Fahrrad --limit 100 --json` | alle Seiten bis 100, keine Duplikate | OK | 86 Treffer, 9 Seiten, IDs eindeutig |
| 14 | PLZ + Umkreis 20 | `zollauktion suche Fahrrad --plz 48155 --umkreis 20 --limit 100 --json` | alle Treffer ≤ 20 km | OK | 21 Treffer, max. 2 km |
| 15 | PLZ + Umkreis 500 | `zollauktion suche Fahrrad --plz 74072 --umkreis 500 --limit 100 --json` | alle Treffer ≤ 500 km | OK | 84 Treffer, alle ≤ 500 km, Minimum 53 km |
| 16 | PLZ + Umkreis 50 | `zollauktion suche Fahrrad --plz 74072 --umkreis 50 --limit 100 --json` | konsistent 0 Treffer | OK | 0 Treffer, weil Minimum 53 km |
| 17 | PLZ + Umkreis 100 | `zollauktion suche Fahrrad --plz 74072 --umkreis 100 --limit 100 --json` | alle Treffer ≤ 100 km | OK | 4 Treffer, 53–88 km |
| 18 | Standard-Umkreis | `zollauktion suche Fahrrad --plz 48155 --limit 100 --json` | Seitenstandard (50 km) | OK | 21 Treffer, max. 2 km |
| 19 | Max-Preis | `zollauktion suche gebraucht --max-preis 50 --limit 100 --json` | alle Treffer ≤ 50 € | OK | 100 Treffer, max. 50,00 € |
| 20 | Max-Preis + Kategorie | `zollauktion suche Apple --kategorie Notebooks --max-preis 500 --limit 100 --json` | alle Treffer ≤ 500 € | OK | 3 Treffer; ohne Max-Preis 4 Treffer inkl. 695 € |
| 21 | Kategorie exakt | `zollauktion suche Apple --kategorie Notebooks --limit 100 --json` | nur Notebooks | OK | 4 MacBook-Treffer |
| 22 | Kategorie Tippfehler | `zollauktion suche Apple --kategorie Noteboks --max-preis 500 --json` | aufgelöst | OK | 3 Treffer, wie `Notebooks` |
| 23 | Kategorie Umlaut/Teilname | `zollauktion suche Apple --kategorie Bücher --json` | aufgelöst, 0 Treffer, Exit 0 | OK | `Bücher & Zeitschriften`, `anzahl: 0` |
| 24 | Kategorie Teilname | `zollauktion suche Apple --kategorie Werkzeuge --json` | aufgelöst | OK | 1 Treffer (Holzklappleiter) |
| 25 | Kategorie unbekannt | `zollauktion suche Apple --kategorie Unfug --json` | Exit 2, nächster Schritt | OK | `Kategorie 'Unfug' nicht gefunden.` → `zollauktion kategorien` |
| 26 | Umlaut-Suche | `zollauktion suche Zündapp --json` | Treffer, keine Encoding-Fehler | OK | 3 Treffer |
| 27 | Leere Suche | `zollauktion suche xyzzyqwertyuiop --json` | 0 Treffer, Exit 0 | OK | `{"anzahl": 0, "treffer": []}` |
| 28 | Endet-in, Default-Sortierung | `zollauktion suche Fahrrad --endet-in 48 --limit 100 --json` | alle Treffer ≤ 48 h | OK | 35 Treffer, max. ≤ 48 h |
| 29 | Endet-in + Preis-Sortierung | `zollauktion suche gebraucht --endet-in 72 --sortierung preis --limit 100 --json` | bis 100 Treffer ≤ 72 h, nach Preis | FAIL | nur 24 Treffer, max. 21 €; 86 Treffer > 21 € aus dem Ende-Kontrolllauf fehlen |
| 30 | Endet-in + Neu-Sortierung | `zollauktion suche gebraucht --endet-in 72 --sortierung neu --limit 100 --json` | bis 100 Treffer ≤ 72 h | FAIL | 0 Treffer, obwohl der Ende-Kontrolllauf 100 Treffer ≤ 72 h liefert |
| 31 | Endet-in Kontrolle | `zollauktion suche gebraucht --endet-in 72 --sortierung ende --limit 100 --json` | 100 Treffer ≤ 72 h | OK | 100 Treffer, max. 30,3 h |
| 32 | Preis-Sortierung | `zollauktion suche Apple --kategorie Notebooks --sortierung preis --limit 100 --json` | aufsteigend | OK | 220 / 300 / 410 / 695 € |
| 33 | Ende-Sortierung | `zollauktion suche Apple --kategorie Notebooks --sortierung ende --limit 100 --json` | aufsteigend | OK | 126840 / 206040 / 209640 / 454440 s |
| 34 | Neu-Sortierung | `zollauktion suche Apple --kategorie Notebooks --sortierung neu --limit 100 --json` | andere Reihenfolge, Exit 0 | OK | 4 Treffer, Reihenfolge 987958, 991443, 991662, 989779 |
| 35 | Endet-bald mit Stichwort | `zollauktion endet-bald MacBook --stunden 72 --json` | alle Treffer ≤ 72 h | OK | 3 Treffer |
| 36 | Endet-bald ohne Stichwort | `zollauktion endet-bald --stunden 72 --json` | alle Treffer ≤ 72 h | OK | 20 Treffer |
| 37 | Detail per ID | `zollauktion zeige 991443 --json` | Details, Exit 0 | OK | MacBook Pro 15, 220 €, 24 Gebote |
| 38 | Beendete Auktion | `zollauktion zeige 988159 --json` | `beendet: true`, Hinweis | OK | Ssangyong Rexton, `restzeit: "beendet"`; TTY zeigt `(beendet)` und Hinweis |
| 39 | Unbekannte ID | `zollauktion zeige 999999999 --json` | Exit 1, nächster Schritt | OK | `Auktion 999999999 nicht gefunden.` → `zollauktion suche <Stichwort>` |
| 40 | Mehrdeutig ohne TTY | `zollauktion zeige Fahrrad` (Pipe) | Exit 2, Trefferliste | OK | 86 Treffer im JSON, Exit 2 |
| 41 | Mehrdeutig TTY + EOF | `zollauktion zeige Fahrrad` (Pseudo-TTY, EOF) | Exit 2, nächster Schritt | OK | `Keine Auswahl getroffen.` → `--erster` |
| 42 | TTY-Auswahl | `zollauktion zeige Fahrrad`, Eingabe `2` | Detail, Exit 0 | OK | E-Bike 990690, Exit 0 |
| 43 | `--erster` | `zollauktion zeige Fahrrad --erster --json` | Detail, Exit 0 | OK | erster Treffer 990448 |
| 44 | Watch Ausgangsstand | `zollauktion watch Apple --max-preis 500 --limit 5 --json` | Baseline speichern | OK | `ausgangsstand: true`, 5 IDs |
| 45 | Watch neue IDs | Watch-State um eine ID kürzen, erneut aufrufen | genau die fehlende ID als neu | OK | `neu: [990891]` |
| 46 | Watch ohne neue IDs | dritter Aufruf | 0 neu, Exit 0 | OK | `Keine neuen Treffer seit dem letzten Aufruf.` |
| 47 | Watch leer | `zollauktion watch xyzzyqwertyuiop --json` (2×) | Baseline 0, dann 0 neu | OK | `ausgangsstand: true/false`, jeweils 0 |
| 48 | Watch-Rechte | `stat` auf State-Datei und Ordner | Datei 0600, Ordner 0700 | OK | `-rw------- watch.json`, `drwx------` |
| 49 | Config setzen/zeigen | `config plz 48155`; `config umkreis 20`; `config show --json` | Werte gespeichert | OK | `{"plz": "48155", "umkreis": 20}` |
| 50 | Config wirkt | `zollauktion suche Fahrrad --json` nach Config | Umkreis 20 km | OK | 21 Treffer, max. 2 km |
| 51 | Config reset | `config reset`; `config show` | entfernt, idempotent | OK | Datei weg, `{"plz": null, "umkreis": null}` |
| 52 | Config-Rechte | `stat` auf Config-Datei und Ordner | Datei 0600, Ordner 0700 | OK | `-rw------- config.json`, `drwx------` |
| 53 | Config ungültig | `config plz 12`; `config umkreis abc` | Exit 2, nächster Schritt | OK | Exit 2, `config plz 74072` bzw. `config umkreis 50` |
| 54 | Netzfehler | `ZOLLAUKTION_BASE_URL=http://127.0.0.1:9 zollauktion suche Fahrrad` | Exit 3, nächster Schritt, kein Traceback | OK | `ConnectError`, Exit 3; TTY-Text ohne Traceback |
| 55 | Ungültige Basis-URL | `ZOLLAUKTION_BASE_URL=not-a-url zollauktion suche Fahrrad` | Exit 3, nächster Schritt | OK | `UnsupportedProtocol`, Exit 3 |
| 56 | Ungültige Optionen | `--max-preis abc/nan/inf/-5/0`; `--limit 0/101/1.5/-1`; `--plz 123`; `--umkreis 50` ohne PLZ; `--endet-in -1`; `--sortierung falsch` | Exit 2, nächster Schritt | OK | alle Exit 2, JSON mit `fehler` und `naechster_schritt` |
| 57 | JSON valide | 62 gespeicherte `--json`-Ausgaben | genau ein JSON-Objekt | OK | `json.loads` 62/62, einzeilig |
| 58 | Text vs. JSON | TTY ohne `--json`; TTY mit `--json`; Pipe ohne `--json` | Text, JSON, JSON | OK | `script`-Logs: lesbarer Text; mit `--json` ein JSON-Objekt |
| 59 | Fehlerkanäle | TTY-Textfehler; `--json`-Fehler | Text auf stderr, JSON auf stdout | OK | stderr enthielt Fehlertext, stdout leer; mit `--json` umgekehrt |
| 60 | Strg+C | `timeout --preserve-status -s INT 2 zollauktion zeige Fahrrad` im Pseudo-TTY | Exit 130, kein Traceback | OK | `Abgebrochen.`, `COMMAND_EXIT_CODE="130"` |
| 61 | Rate-Limit und Cache | `suche gebraucht --limit 100 --json` mit frischem Cache, dann erneut | ~1 Request/s, Cache 5 min | OK | erster Lauf 11,42 s (10 Seiten), zweiter 0,23 s; Cache-Dateien 0600 |
| 62 | User-Agent und Query-Felder | lokaler Capture-Server, `ZOLLAUKTION_BASE_URL` | UA mit Repo-URL, Felder `n0/n2/s/n7/n6/n4/n1[]` | OK | `zollauktion/0.1.0 (+https://github.com/smlfg/zoll-auktion-cli)`; `n7=500`, `n6=74072`, `n4=2`, `s=11`, `n1[]=1130` |
| 63 | Testsuite | `scratch/venv/bin/pytest -q` | grün | OK | `51 passed, 7 warnings in 54.32s` |

## Offene FAILs

1. **F1 – README-Schnellstart `zeige "Ssangyong Rexton"` (Doku).**
   Die Auktion 988159 ist beendet und erscheint nicht mehr in der Suche; der
   Befehl endet mit Exit 1. Das Werkzeug meldet den Fehler korrekt mit
   nächstem Schritt, aber das README-Beispiel ist nicht mehr reproduzierbar.
   Vorschlag: Beispiel auf eine aktuelle Auktion oder auf `zeige 988159`
   (funktioniert, zeigt `(beendet)`) umstellen.
2. **F2 – `--endet-in` + `--sortierung preis` (Code).**
   `zollauktion suche gebraucht --endet-in 72 --sortierung preis --limit 100 --json`
   liefert 24 Treffer (max. 21 €), obwohl der Kontrolllauf mit
   `--sortierung ende` 100 Treffer ≤ 72 h liefert; 86 davon kosten mehr als
   21 € und fehlen. Ursache: Vor dem clientseitigen Restzeitfilter werden nur
   100 Treffer in der Preis-Sortierung geladen.
3. **F3 – `--endet-in` + `--sortierung neu` (Code, gleiche Ursache).**
   `zollauktion suche gebraucht --endet-in 72 --sortierung neu --limit 100 --json`
   liefert 0 Treffer, obwohl 100 Auktionen ≤ 72 h enden. Vorschlag für F2/F3:
   Bei gesetztem `--endet-in` immer mit `sortierung=ende` laden, danach
   clientseitig filtern und erst dann die gewünschte Sortierung anwenden.
   Zusätzlich fehlt eine Akzeptanztest-Abdeckung für diese Kombination mit
   mehr als 100 Gesamttreffern.

## Hinweise (keine FAILs)

- `kategorien` listet nur die 16 Hauptkategorien. Unterkategorien wie
  `Notebooks` funktionieren als `--kategorie`, werden aber nicht aufgelistet.
- `ZOLLAUKTION_HEUTE` ist in `INTERFACE.md`/`docs/UX.md` genannt, wird vom
  Code aber nicht gelesen. Das Werkzeug hat keine Datumsbefehle; die
  Restzeiten kommen direkt aus der Quelle, daher ist die Env ohne Wirkung.
- Die Live-Daten ändern sich; die Beispiele in `docs/UX.md` (2 Fahrräder bei
  74072, ein MacBook in 24 h, Ssangyong Rexton) sind Momentaufnahmen und
  stimmen am Prüftag nicht mehr. Die Befehle selbst verhalten sich korrekt.
