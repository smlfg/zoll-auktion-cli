# UX-Spec: zollauktion

`zollauktion` macht die öffentlichen Behördenauktionen von zoll-auktion.de im Terminal
durchsuchbar: Fahrzeuge, IT, Werkzeug, Fahrräder, Schmuck und mehr. Das Werkzeug ist
ausschließlich lesend; es gibt keinen Login, keine Gebote und keine schreibenden
Web-Aktionen. Alle Befehle sind so abtippbar, wie ein Mensch sie im Terminal eingibt.

## Meta

```ux-meta
{"tool": "zollauktion",
 "install": "pipx install git+https://github.com/smlfg/zoll-auktion-cli",
 "base_url_env": "ZOLLAUKTION_BASE_URL",
 "env": {"ZOLLAUKTION_HEUTE": "2026-11-28"}}
```

## Sitzungen

### Installation und erste Suche

Die Installation legt den Befehl `zollauktion` in den PATH. Die erste Suche nimmt den
Stichwortbegriff positional und schränkt über Postleitzahl und Umkreis ein.

```ux-session
$ pipx install git+https://github.com/smlfg/zoll-auktion-cli
$ zollauktion suche Fahrrad --plz 74072 --umkreis 50
< 2 Treffer (Seite 1/1)
< 1) 1 E-Bike, Marke Fischer EM 1725, gebraucht, 27,5 Zoll (ID 990690)
<    74072 Heilbronn · 202,00 € · 28 Gebote · endet in 1 T 1 Std 48 Min
< 2) 1 Citybike, Marke Beispiel, 28 Zoll (ID 990691)
<    74076 Heilbronn · 120,00 € · 5 Gebote · endet in 2 T 3 Std
! exit 0
```

### Suche mit Kategorie, Preis und Sortierung

Die Kategorie wird per Name angegeben, nie als interne Nummer. Mehrere Filter lassen
sich kombinieren; die Ausgabe nennt die aktive Sortierung.

```ux-session
$ zollauktion suche Apple --kategorie Notebooks --max-preis 500 --sortierung preis
< 1 Treffer (Seite 1/1, Sortierung: Preis aufsteigend)
< 1) 1 Apple MacBook Pro 15 Zoll A1707 (ID 991443)
<    55131 Mainz · 165,00 € · 18 Gebote · endet in 2 T 6 Std 16 Min
! exit 0
```

### Auktionsdetails per Name oder ID anzeigen

`zeige` akzeptiert eine ID oder einen Suchbegriff. Bei einem eindeutigen Treffer werden
Gebot, Gebotsanzahl, Ende, Standort, anbietende Behörde und Beschreibung angezeigt.
Die numerische ID funktioniert auch bei bereits beendeten Auktionen.

```ux-session
$ zollauktion zeige "Ssangyong Rexton"
< 1 Ssangyong Rexton (ID 988159)
< Aktuelles Gebot: 4.650,00 €
< Gebote: 26
< Ende: Sa., 28.11.2026 - 18:00 Uhr (noch 8 Std 18 Min)
< Standort: 12345 Beispielstadt
< Anbieter: Stadt Beispielstadt
< Beschreibung:
< Gebrauchtes Fahrzeug, Baujahr 2011, 2,7 l Diesel, 165.000 km, Bastlerfahrzeug.
$ zollauktion zeige 988159
< 1 Ssangyong Rexton (ID 988159)
< Aktuelles Gebot: 4.650,00 €
! exit 0
```

### Auktionen, die bald enden

`endet-bald` sucht optional nach einem Stichwort und filtert clientseitig auf die
Restlaufzeit. Die Ausgabe nennt die Restzeit in Tagen, Stunden und Minuten.

```ux-session
$ zollauktion endet-bald MacBook --stunden 24
< Endet in den nächsten 24 Stunden: 1 Treffer
< 1) 1 Apple MacBook Pro 15 Zoll A1707 (ID 991443)
<    55131 Mainz · 165,00 € · endet in 5 Std 10 Min
! exit 0
```

### Gespeicherte Suche beobachten

`watch` merkt sich den Ausgangsstand einer Suche. Der erste Aufruf speichert die
aktuellen IDs, der zweite Aufruf meldet nur neue Treffer seit dem letzten Aufruf.

```ux-session
$ zollauktion watch Transporter --max-preis 5000
< Ausgangsstand gespeichert: 1 Treffer (Transporter, max. 5.000 €)
$ zollauktion watch Transporter --max-preis 5000
< Keine neuen Treffer seit dem letzten Aufruf.
! exit 0
```

### Kategorien anzeigen

`kategorien` listet die wählbaren Kategorien mit ihren Namen. Die Namen können direkt
als `--kategorie` verwendet werden.

```ux-session
$ zollauktion kategorien
< Kategorien:
< - Elektronik
< - Fahrzeuge
< - Freizeit & Sport
< - Werkzeuge & Maschinen
! exit 0
```

## Lesende Routen

Alle Sitzungen nutzen ausschließlich GET-Anfragen an die Auktionsübersicht und die
Detailseite. Die Suche ist ein GET-Formular (`n0=search`, `n2` Stichwort, `n1[]`
Kategorie, `n6` PLZ, `n4` Umkreis, `n7` Maximalpreis, `s` Sortierung). Die
Detailseite akzeptiert eine beliebige Slug vor der numerischen ID; für reine
ID-Aufrufe wird `x` verwendet. Die Übersicht wird zusätzlich zum Auflösen von
Kategorienamen geladen und steht deshalb als letzte Route ohne `query_contains`.

```ux-routes
[{"method":"GET","path":"/auktion/auktionsuebersicht.php","query_contains":"n2=Fahrrad","response":"tests/fixtures/ux/suche_fahrrad.html","status":200,"content_type":"text/html; charset=utf-8"},
 {"method":"GET","path":"/auktion/auktionsuebersicht.php","query_contains":"n2=Apple","response":"tests/fixtures/ux/suche_apple.html","status":200,"content_type":"text/html; charset=utf-8"},
 {"method":"GET","path":"/auktion/auktionsuebersicht.php","query_contains":"n2=Ssangyong","response":"tests/fixtures/ux/suche_rexton.html","status":200,"content_type":"text/html; charset=utf-8"},
 {"method":"GET","path":"/auktion/auktionsuebersicht.php","query_contains":"n2=MacBook","response":"tests/fixtures/ux/suche_macbook.html","status":200,"content_type":"text/html; charset=utf-8"},
 {"method":"GET","path":"/auktion/auktionsuebersicht.php","query_contains":"n2=Transporter","response":"tests/fixtures/ux/suche_transporter.html","status":200,"content_type":"text/html; charset=utf-8"},
 {"method":"GET","path":"/auktion/produkt/1_Ssangyong_Rexton/988159","response":"tests/fixtures/ux/detail_rexton.html","status":200,"content_type":"text/html; charset=utf-8"},
 {"method":"GET","path":"/auktion/produkt/x/988159","response":"tests/fixtures/ux/detail_rexton.html","status":200,"content_type":"text/html; charset=utf-8"},
 {"method":"GET","path":"/auktion/auktionsuebersicht.php","response":"tests/fixtures/ux/uebersicht.html","status":200,"content_type":"text/html; charset=utf-8"}]
```

## Keine Formularschritte

Das Werkzeug ist rein lesend. Es gibt keine schreibende Aktion, keine Bestätigung mit
`[j/N]`, keine Anmeldung und damit auch keine `ux-formsteps`. Ein `ux-formsteps`-Block
fehlt bewusst; das UX-Gate überspringt die schreibenden Prüfungen (UX07/UX08/UX09).
