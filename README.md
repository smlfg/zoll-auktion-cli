# zollauktion

Behördenauktionen von [zoll-auktion.de](https://www.zoll-auktion.de/) im Terminal:
Fahrzeuge, IT, Werkzeug, Fahrräder, Schmuck und mehr durchsuchen, Details ansehen,
„endet bald“ filtern und gespeicherte Suchen beobachten. Rein lesend – kein Login,
keine Gebote, keine schreibenden Aktionen.

## Schnellstart

```bash
pipx install git+https://github.com/smlfg/zoll-auktion-cli
zollauktion suche Fahrrad --plz 74072 --umkreis 50
zollauktion suche Apple --kategorie Notebooks --max-preis 500 --sortierung preis
zollauktion zeige "Ssangyong Rexton"
zollauktion endet-bald MacBook --stunden 24
zollauktion watch Transporter --max-preis 5000
zollauktion kategorien
```

`pipx install` legt den Befehl `zollauktion` in den PATH. Die Suche nimmt das
Stichwort positional; Filter sind optional. Kategorien werden per Name angegeben,
nie als interne Nummer.

## Befehle

- `zollauktion suche STICHWORT [--kategorie NAME] [--max-preis EUR] [--plz PLZ --umkreis KM] [--endet-in STUNDEN] [--sortierung ende|preis|neu] [--limit N]`
  – Stichwortsuche mit Filtern.
- `zollauktion zeige ID|STICHWORT [--erster]`
  – Details einer Auktion; mehrere Treffer werden im TTY zur Auswahl gestellt.
- `zollauktion endet-bald [STICHWORT] [--stunden N]`
  – Auktionen, deren Restlaufzeit unter dem Grenzwert liegt.
- `zollauktion watch STICHWORT [Filter]`
  – speichert den Ausgangsstand und meldet beim nächsten Aufruf nur neue IDs.
- `zollauktion kategorien`
  – listet die wählbaren Kategorienamen.
- `zollauktion config plz 74072` / `zollauktion config umkreis 50`
  – dauerhafte Voreinstellungen für Suche und `watch`; `config show` und
  `config reset` gehören dazu.

Alle Unterkommandos akzeptieren `--json`. `zollauktion --help` und
`zollauktion --version` enden mit Exit 0.

## Ausgabe und Konfiguration

Im Terminal erscheint eine lesbare Ausgabe mit Preis in Euro und menschlicher
Restzeit („noch 2 T 4 Std“). Mit `--json` oder wenn stdout kein Terminal ist, liefert
das Werkzeug genau ein JSON-Objekt. Fehler nennen den nächsten Schritt und enden
ohne Traceback.

Die Basis-URL lässt sich für Tests über `ZOLLAUKTION_BASE_URL` überschreiben.
Konfiguration und Watch-Zustand liegen unter `~/.config/zoll-auktion-cli` bzw.
`~/.local/state/zoll-auktion-cli` (Dateien 0600, Ordner 0700); der Cache liegt unter
`~/.cache/zoll-auktion-cli` (5 Minuten). Es wird höchstens ein Request pro Sekunde
gesendet.

## Exit-Codes

| Code | Bedeutung |
|---|---|
| `0` | Erfolg, auch Suche ohne Treffer und Watch ohne neue Treffer. |
| `1` | Nicht gefunden oder fachlicher Fehler. |
| `2` | Usage-Fehler, fehlendes Argument oder Mehrdeutigkeit ohne TTY. |
| `3` | Netz- oder Quellenfehler. |
| `4` | Login erforderlich (reserviert, wird nicht verwendet). |
| `130` | Abbruch durch Strg+C, ohne Traceback. |

## Hinweis

Dieses Werkzeug ist **inoffiziell** und gehört nicht zu zoll-auktion.de. Es liest
nur öffentliche Seiten; der Seitenaufbau kann sich ändern. Maßgeblich ist immer
die Website.

## Lizenz

MIT – Copyright smlfg
