---
name: claude-wrapped
description: Baut ein „Claude Wrapped“ – einen Jahresrückblick der eigenen Claude-Nutzung im Story-Stil (Tokens, Werkzeuge, Projekte, Uhrzeiten, Rekordtag, API-Gegenwert) als HTML-Seite im Apple-Look. Nutze den Skill, wenn jemand nach Claude Wrapped, Jahresrückblick, Token-Statistik oder „wie viel hab ich Claude genutzt“ fragt, oder die Verläufe eines zweiten Rechners dafür packen will.
---

# Claude Wrapped

Alles läuft lokal. Das Skript liest die Claude-Code-Verläufe dieses Rechners (`~/.claude/projects`) und alles in `~/claude-wrapped/eingang/`. Es lädt nichts hoch.

Skript: `scripts/wrapped.py` (Python 3, keine Abhängigkeiten). Unter Windows heißt der Befehl oft `py` statt `python3`.

## Wrapped bauen

```bash
python3 <skill-ordner>/scripts/wrapped.py --oeffnen
```

Ergebnis: `~/claude-wrapped/claude-wrapped.html`. Optionen:

- `--jahr 2026`: nur ein Kalenderjahr
- `--teilen`: ohne die Folie mit den häufigsten Wörtern aus den eigenen Nachrichten. Diese Version nehmen, wenn die Seite weitergegeben wird.
- `--json`: die Zahlen zusätzlich als JSON ausgeben

Danach dem Nutzer die wichtigsten Zahlen in zwei, drei Sätzen nennen und den Pfad zur HTML-Datei geben.

## Mehrere Rechner zusammenführen

1. Auf dem **zweiten Rechner** (dort muss der Skill auch installiert sein):
   ```bash
   python3 <skill-ordner>/scripts/wrapped.py --paket
   ```
   Das erzeugt `~/claude-wrapped/verlaeufe-PC.zip` (bzw. `-Mac`).
2. Die ZIP auf den Hauptrechner nach `~/claude-wrapped/eingang/` legen, per USB, Mail oder Cloud-Ordner.
3. Auf dem Hauptrechner das Wrapped neu bauen. Die ZIP wird automatisch ausgepackt. Doppelte Nachrichten zählen nur einmal.

## claude.ai-Chats dazunehmen

Der Nutzer fordert seinen Export auf claude.ai an (Einstellungen → Datenschutz → Daten exportieren) und legt die ZIP aus der Mail unverändert nach `~/claude-wrapped/eingang/`. Darin gibt es keine Token-Zahlen, das Skript schätzt sie aus der Textlänge und weist auf der Seite darauf hin.

## Gut zu wissen

- Claude Code löscht Verläufe standardmäßig nach 30 Tagen. Für einen echten Jahresrückblick in der eigenen `~/.claude/settings.json` `"cleanupPeriodDays": 365` setzen, aber nur nach Rückfrage beim Nutzer.
- Die Kosten sind der API-Gegenwert aus den Verläufen, nicht das, was jemand mit Abo tatsächlich zahlt.
- Der Titel passt sich dem Zeitraum an („Dein Dezember“, „Deine 6 Wochen“, „Dein Jahr 2026“).
