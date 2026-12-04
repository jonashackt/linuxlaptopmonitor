# AGENTS.md

Anweisungen für Coding-Agents in diesem Projekt. Menschen lesen die README, Agents lesen diese Datei.

## Zweck

Ein kleiner Monitor, der Neuigkeiten zu Linux-tauglichen Laptops sammelt, filtert und als Webseite aufbereitet. Er ersetzt das manuelle Filtern auf notebookcheck.com. Die Seite wird täglich neu gebaut und ist am Desktop wie am Handy nutzbar.

Fokus, in dieser Reihenfolge:

1. ThinkPads mit Fingerabdrucksensor (T-, X-, P-, E-Serie, jeweils inkl. AMD-Varianten)
2. Framework Laptops (13, 16, Desktop)
3. Laptops und Mini-PCs für lokale KI: AMD Ryzen AI Max / Max+ (PRO), Strix Halo, große Unified-Memory-Konfigurationen, NPU-Support unter Linux
4. Angrenzende Hersteller: HP (EliteBook, ZBook), Dell (Pro, XPS), Tuxedo, Slimbook, System76

Relevanzkriterien pro Meldung: Fingerabdrucksensor vorhanden, Linux-Kompatibilität (fprintd/libfprint, Kernel, Firmware via LVFS), Eignung für lokale LLMs (RAM, Speicherbandbreite, iGPU/NPU), neues Modell, Test, Preisänderung.

## Architektur

```
GitHub Actions (Cron, täglich)
  -> Fetcher (Python) -> Normalisierung -> Filter/Scoring -> data/*.json
  -> Watchlist-Abgleich -> ntfy-Push
  -> Astro-Build (liest data/*.json) -> GitHub Pages
```

- **Pipeline:** Python 3.12+, Paketverwaltung mit `uv`. `httpx` und `feedparser` zum Abrufen, ein Modul pro Quelle in `pipeline/sources/`.
- **Datenhaltung:** JSON-Dateien im Repo unter `data/` auf `main`, kein Datenbankserver. Der Pfad kommt aus der Konfiguration, damit `data/` später auf einen eigenen Branch ziehen kann. Items werden per URL und Inhalts-Hash dedupliziert. Alte Items wandern nach einem festgelegten Zeitraum in ein Jahresarchiv, damit Dateien klein bleiben.
- **Bot-Commits:** Der Workflow committet `data/` als `monitor-bot`, nur wenn sich Dateien geändert haben (höchstens ein Commit pro Lauf), und macht vor dem Push einen Rebase, damit parallele Handy-Edits an `config/` nicht kollidieren.
- **Filter:** erst deterministisch (Keywords und Regex aus `config/topics.yaml`), danach optional LLM-Klassifikation für Grenzfälle über die Claude API.
- **Frontend:** Astro in `site/`, statisch gebaut, Schrift Manrope (lokal eingebunden, kein Google-Fonts-Abruf). Die Liste wird beim Build aus `data/*.json` gerendert und funktioniert auch ohne JavaScript. Ein kleines Skript in `src/pages/index.astro` übernimmt Filter, Suche, "Heute/Gestern" und die "Neu"-Markierung. Zusätzlich ein RSS-Feed unter `rss.xml` und ein Web-Manifest.
- **Design:** Gewählte Richtung ist "Posteingang": eine Zeile pro Meldung, chronologisch nach Tagen, links ein farbiges Kürzel-Quadrat (TP, FW, AI, PC). Standard ist das weiße Design, weil die verlinkten Seiten ebenfalls hell sind. Ein Schalter oben rechts wechselt auf dunkel und merkt sich die Wahl im `localStorage` (`lm-theme`). Das System-Farbschema wird bewusst nicht ausgewertet. Es gibt keinen Linux-Filter, da alle Geräte ohnehin für Linux ausgewählt sind.
- **Zustand:** Gelesen/ungelesen liegt pro Gerät im `localStorage`. Alles, was geräteübergreifend gelten soll, steht als YAML im Repo.
- **Trennung:** Die Pipeline schreibt nur Daten, das Frontend liest nur Daten. Keine Logik im Frontend, die die Pipeline kennen muss.

## Konfiguration als YAML im Repo

Alles Steuerbare liegt in `config/` und lässt sich über die GitHub-Weboberfläche vom Handy oder Desktop bearbeiten. Ein Commit löst einen neuen Lauf aus.

- `config/watchlist.yaml`: Modelle und Begriffe, die der Nutzer beobachten will, mit optionaler Notiz. Treffer lösen eine ntfy-Nachricht aus und werden im Digest hervorgehoben.
- `config/topics.yaml`: Themen, Keywords, Regex und Gewichtung für das Scoring.
- `config/sources.yaml`: aktive Quellen, Feed-URLs, Rate-Limits.

Regeln dafür:
- Schemas sind dokumentiert und werden beim Pipeline-Start validiert. Bei einem Fehler bricht der Lauf mit einer verständlichen Meldung ab (bei YAML-Syntaxfehlern mit Zeile und Spalte, bei Schemafehlern mit Datei und Feldpfad). Ein Tippfehler im Handy-Editor darf die Seite nicht kaputt machen: Der letzte gültige Stand bleibt online.
- Die Dateien enthalten kurze Kommentare mit Beispielen, damit man sie unterwegs ohne Dokumentation bearbeiten kann.
- Keine Secrets in `config/`.

Beispiel `config/watchlist.yaml`:

```yaml
- name: ThinkPad T14 Gen 6 AMD
  match: ["T14 Gen 6", "T14 G6"]
  require: ["AMD"]
  note: Fingerprint-Sensor und Linux-Test interessieren mich
- name: Framework Desktop
  match: ["Framework Desktop"]
```

## Quellen

Reihenfolge nach Priorität. RSS und offizielle APIs vor HTML-Scraping.

| Quelle | Zugang | Nutzen |
|---|---|---|
| notebookcheck.net | RSS (siehe unten) | Tests und News, Hauptquelle |
| Lenovo PSREF | Spezifikationsseiten | Ob ein Modell einen Fingerabdrucksensor hat |
| Framework Blog und Marketplace | RSS, Webseite | Neue Mainboards, Batches, Preise |
| libfprint Supported Devices | Webseite/Git | Welche Sensor-IDs unter Linux laufen |
| LVFS / fwupd | Webseite | Firmware-Support je Gerät |
| Phoronix | RSS | Kernel- und Treiberthemen, AMD AI |
| Reddit (r/thinkpad, r/framework, r/LocalLLaMA) | RSS | Erfahrungsberichte, frühe Hinweise |
| Hacker News | Algolia API | Ergänzend |

Neue Quellen kommen nur hinzu, wenn sie einen Mehrwert bringen, den keine bestehende Quelle liefert.

### Notebookcheck-Feeds (geprüft am 2026-12-03)

`robots.txt` sperrt nur `/nbcbattery/` und `/cdn-cgi/`, die Feeds sind erlaubt.

- Alle Artikel: `https://www.notebookcheck.net/RSS-Feed-All-Articles-EN.165552.0.html` (500 Items, rund 7 Tage, `<category>` news oder reviews)
- News: `https://www.notebookcheck.net/News.152.100.html` (500 Items, rund 7 Tage)
- Tests: `https://www.notebookcheck.net/RSS-Feed-Notebook-Reviews.8156.0.html` (nur 20 Items, reicht nur für kurze Zeiträume)

Die Feeds sind groß (rund 550 KB), also ETag/Last-Modified nutzen und nur einmal täglich abrufen. Tests erscheinen selten, deshalb "Alle Artikel" als Hauptfeed nehmen und den Test-Feed nur als Ergänzung. Der Feed enthält keine strukturierten Specs, der Fingerabdrucksensor muss aus Text oder später aus Lenovo PSREF kommen.

## Regeln für Agents

### Umgang mit externen Seiten
- `robots.txt` und Nutzungsbedingungen respektieren. Keine Umgehung von Paywalls oder Bot-Schutz.
- Eigenen User-Agent mit Kontaktangabe setzen, Rate-Limit pro Host (mindestens 2 Sekunden Abstand), Ergebnisse cachen (ETag/Last-Modified).
- Das Repo und die Seite sind öffentlich. Volltexte fremder Artikel werden nicht gespeichert oder veröffentlicht, nur Titel, URL, Datum, kurze eigene Zusammenfassung und extrahierte Fakten.

### Code
- Pipeline: Typannotationen überall, `ruff` für Lint und Format, `pytest` für Tests.
- Jede Quelle bekommt Tests gegen gespeicherte Fixtures in `tests/fixtures/`, nie gegen das Live-Netz.
- Frontend: Astro mit TypeScript, so wenig clientseitiges JavaScript wie möglich.
- Keine neuen Abhängigkeiten ohne Begründung. Standardbibliothek und bestehende Pakete zuerst.
- Kommentare nur, wenn das Warum nicht offensichtlich ist.

### LLM-Nutzung
- Kein LLM-Aufruf, wenn Regeln die Entscheidung treffen können. Ergebnisse werden pro Item-Hash gecacht, damit nichts doppelt bezahlt wird.
- Ausgaben immer als strukturiertes JSON mit Schema validieren.
- Extrahierte Fakten (z. B. "hat Fingerabdrucksensor") tragen ihre Quelle (URL). Nichts erfinden: Wenn eine Angabe fehlt, steht dort `unbekannt`.
- Der API-Schlüssel kommt aus einem GitHub-Actions-Secret, nie ins Repo.

### Pipeline-Verhalten in Actions
- Fällt eine Quelle aus, läuft der Rest weiter. Der Ausfall wird im Lauf-Log und auf der Seite (Statuszeile) sichtbar, bricht aber den Build nicht ab.
- Der Lauf ist idempotent: Zweimal ausführen liefert dasselbe Ergebnis und keine doppelten Benachrichtigungen.
- Benachrichtigungen (ntfy) gehen nur für neue Watchlist-Treffer raus. Das Thema bzw. der Token steht in einem Secret.

### Inhalt der Seite
- Gruppiert nach Fokusthema, neueste zuerst, Duplikate zusammengefasst.
- Pro Eintrag: Titel, Quelle, Datum, ein bis zwei Sätze, Tags (`fingerprint`, `linux`, `local-ai`, `framework`, `thinkpad`, ...).
- Watchlist-Treffer sind hervorgehoben. Unsichere Einordnungen sind als solche markiert.
- Bedienung muss auf dem Handy funktionieren, nicht nur am Desktop.

## Befehle

Werden beim Aufsetzen des Projekts ergänzt und hier gepflegt:

```
uv sync                       # Pipeline-Abhängigkeiten
uv run pytest                 # Pipeline-Tests
uv run ruff check . && uv run ruff format .
uv run python -m pipeline validate  # config/*.yaml prüfen
uv run python -m pipeline fetch     # Quellen abrufen, data/ aktualisieren (--no-notify für lokal)
uv run python -m pipeline reclassify  # gespeicherte Items nach Änderung an topics.yaml neu bewerten
cd site && npm install && npm run dev     # Frontend lokal
cd site && npx astro check                # Typ-Check
cd site && npm run build                  # statischer Build nach site/dist
```

## Arbeitsweise

- Kleine, in sich geschlossene Änderungen. Nach jeder neuen Quelle Tests laufen lassen und das Ergebnis im Frontend prüfen.
- Vor größeren Änderungen an Architektur oder Datenmodell kurz mit dem Nutzer abstimmen.
- Keine Commits und kein Push ohne ausdrückliche Aufforderung.
- Der Cron-Workflow committet generierte Daten selbst (Autor `monitor-bot`). Von Hand werden `data/` und `site/dist/` nicht angefasst.

## Offene Entscheidungen

Entschieden (Standard, später änderbar):
- `data/` liegt auf `main`, Bot-Commits nur bei Änderungen (ein eigener Branch wurde verworfen, weil er für diese Datenmenge unnötig kompliziert ist)
- Benachrichtigung über `ntfy.sh` mit schwer erratbarem Themennamen als GitHub-Secret
- Erster Schnitt: Notebookcheck-RSS, Watchlist, einfaches Astro-Frontend, weitere Quellen danach

Noch offen:
- Einmalig im GitHub-Repo: unter Settings, Pages die Quelle auf "GitHub Actions" stellen, sonst scheitert der Deploy-Job
- Eigene ntfy-Instanz auf dem Homeserver statt `ntfy.sh`
- Ob und wann die Claude API für Grenzfälle dazukommt
