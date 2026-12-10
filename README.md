# Claude Wrapped ✳︎

Dein Jahresrückblick mit Claude im Story-Stil: verarbeitete Tokens, Top-Werkzeuge, Top-Projekte, Hauptsendezeit, Rekordtag, aktive Zeit, Aktivitätsringe und API-Gegenwert im Vergleich zum Durchschnitt. Das Ganze ist eine einzelne HTML-Seite im Apple-Look.

**Alles bleibt auf deinem Rechner.** Das Skript liest nur deine lokalen Claude-Code-Verläufe und lädt nichts hoch.

## Installieren (als Claude-Code-Skill)

```bash
git clone https://github.com/henriposchmann72-coder/claude-wrapped.git
cp -r claude-wrapped/claude-wrapped ~/.claude/skills/
```

Danach in Claude Code einfach fragen: **„Mach mir mein Claude Wrapped“**.

## Oder direkt ausführen

```bash
python3 claude-wrapped/claude-wrapped/scripts/wrapped.py --oeffnen
```

Die Seite landet in `~/claude-wrapped/claude-wrapped.html`.

| Option | Was sie tut |
|---|---|
| `--jahr 2026` | nur ein Kalenderjahr |
| `--teilen` | ohne die Wörter-Folie, zum Weitergeben |
| `--paket` | Verläufe dieses Rechners als ZIP packen (für einen zweiten Rechner) |
| `--oeffnen` | Ergebnis im Browser öffnen |

## Mac + PC + claude.ai zusammen

1. Auf dem zweiten Rechner `wrapped.py --paket` laufen lassen. Das erzeugt `~/claude-wrapped/verlaeufe-PC.zip`.
2. Diese ZIP und, wenn du magst, deinen claude.ai-Export (Einstellungen → Datenschutz → Daten exportieren) auf dem Hauptrechner nach `~/claude-wrapped/eingang/` legen.
3. `wrapped.py` neu laufen lassen.

Tipp: Claude Code löscht Verläufe nach 30 Tagen. Mit `"cleanupPeriodDays": 365` in `~/.claude/settings.json` hast du nächstes Jahr ein vollständiges Wrapped.

## Woher die Vergleichswerte kommen

Die aktive Zeit zählt, solange zwischen zwei Nachrichten höchstens 15 Minuten liegen. Der Durchschnitt ($13 pro aktivem Tag, 90 % unter $30) stammt aus Anthropics Claude-Code-Doku „Manage costs“ und gilt für Firmen-Nutzer.

MIT-Lizenz.
