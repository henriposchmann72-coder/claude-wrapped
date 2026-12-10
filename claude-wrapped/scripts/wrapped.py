#!/usr/bin/env python3
"""Claude Wrapped – ein Jahresrückblick deiner Claude-Nutzung im Story-Stil.

Liest die lokalen Claude-Code-Verläufe (~/.claude/projects) plus alles, was in
~/claude-wrapped/eingang/ liegt: ZIPs von anderen Rechnern (mit --paket erstellt)
und den claude.ai-Datenexport (ZIP mit conversations.json).
Alles bleibt auf deinem Rechner, es wird nichts hochgeladen.

  python3 wrapped.py                 Wrapped bauen -> ~/claude-wrapped/claude-wrapped.html
  python3 wrapped.py --jahr 2026     nur ein Kalenderjahr
  python3 wrapped.py --teilen        ohne die Folie mit deinen Wörtern (zum Weitergeben)
  python3 wrapped.py --paket         Verläufe dieses Rechners als ZIP packen (für den Hauptrechner)
  python3 wrapped.py --oeffnen       Ergebnis danach im Browser öffnen
"""
import json, os, re, glob, collections, datetime, html, sys, zipfile

ROOT = os.path.join(os.environ.get('CLAUDE_CONFIG_DIR') or os.path.expanduser('~/.claude'), 'projects')
HIER = os.path.dirname(os.path.abspath(__file__))
AUSGABE = os.environ.get('CLAUDE_WRAPPED_DIR') or os.path.expanduser('~/claude-wrapped')
TZ = datetime.datetime.now().astimezone().tzinfo
EINGANG = os.path.join(AUSGABE, 'eingang')
os.makedirs(EINGANG, exist_ok=True)
JAHR = int(sys.argv[sys.argv.index('--jahr') + 1]) if '--jahr' in sys.argv else None
if '--paket' in sys.argv:
    import socket
    os.makedirs(AUSGABE, exist_ok=True)
    name = {'darwin': 'Mac', 'win32': 'PC'}.get(sys.platform) or re.sub(r'[^A-Za-z0-9_-]', '', socket.gethostname().split('.')[0]) or 'Rechner'
    ziel = os.path.join(AUSGABE, f'verlaeufe-{name}.zip')
    n = 0
    with zipfile.ZipFile(ziel, 'w', zipfile.ZIP_DEFLATED) as zf:
        for f in glob.glob(ROOT + '/**/*.jsonl', recursive=True):
            zf.write(f, os.path.relpath(f, ROOT)); n += 1
    print(f'{n} Verläufe gepackt: {ziel}')
    print(f'Diese Datei auf dem Hauptrechner nach {os.path.join("~", "claude-wrapped", "eingang")} legen.')
    sys.exit(0)
chat = dict(konversationen=0, nachrichten=0, tokens=0, quellen=0)
code_quellen = collections.Counter()

msgs = {}                     # message.id -> info (dedupe, usage steht in jeder Zeile gleich)
tools = collections.Counter()
seen_tool_ids = set()
seen_user = set()           # gleiche Nachricht aus zwei Quellen nur einmal zählen
prompts = []                  # (zeit, text, projekt)
sessions = collections.defaultdict(lambda: {'start': None, 'ende': None, 'titel': None, 'projekt': None,
                                             'tokens': 0, 'prompts': 0, 'kosten': None, 'plus': 0, 'minus': 0})
modelle = collections.Counter()

def projekt_aus(cwd):
    if not cwd: return '?'
    cwd = cwd.replace('\\', '/')
    m = re.search(r'/worktrees/(.+?)-[0-9a-f]{6}$', cwd)
    if m: return m.group(1)
    if 'scratch-workspaces' in cwd or '/scratch' in cwd: return 'Scratch'
    return os.path.basename(cwd.rstrip('/'))

def zeit(s):
    try: d = datetime.datetime.fromisoformat(s.replace('Z', '+00:00')).astimezone(TZ)
    except Exception: return None
    return d if JAHR is None or d.year == JAHR else None

def menschlich(e):
    """Echte Nachricht von dir (neue Versionen haben origin.kind, ältere nicht)."""
    o = (e.get('origin') or {}).get('kind')
    if o: return o == 'human'
    if e.get('isMeta') or e.get('isCompactSummary') or e.get('toolUseResult'): return False
    c = (e.get('message') or {}).get('content')
    if isinstance(c, list) and any(isinstance(x, dict) and x.get('type') == 'tool_result' for x in c): return False
    return True

# ZIPs mit Verläufen (z. B. vom PC) einmal auspacken: eingang/PC.zip -> eingang/PC/
for z in glob.glob(EINGANG + '/*.zip'):
    ziel = z[:-4]
    with zipfile.ZipFile(z) as zf:
        if not os.path.isdir(ziel) and any(n.endswith('.jsonl') for n in zf.namelist()):
            for n in zf.namelist():
                if n.endswith('.jsonl') and '..' not in n:   # nur Verläufe, nichts außerhalb
                    out = os.path.join(ziel, n.replace('\\', '/').lstrip('/'))
                    os.makedirs(os.path.dirname(out), exist_ok=True)
                    open(out, 'wb').write(zf.read(n))

dateien = glob.glob(ROOT + '/**/*.jsonl', recursive=True)
code_quellen[{'darwin':'Mac','win32':'PC'}.get(sys.platform,'Dieser Rechner')] = len(dateien)
for f in glob.glob(EINGANG + '/**/*.jsonl', recursive=True):
    dateien.append(f); code_quellen[os.path.relpath(f, EINGANG).split(os.sep)[0].replace('verlaeufe-', '')] += 1

for f in dateien:
    sub = '/subagents/' in f.replace('\\\\', '/')
    for line in open(f, encoding='utf-8', errors='ignore'):
        try: e = json.loads(line)
        except Exception: continue
        t = e.get('type'); sid = e.get('sessionId')
        s = sessions[sid] if sid else None
        ts = zeit(e['timestamp']) if e.get('timestamp') else None
        if s is not None and ts:
            s['start'] = min(s['start'] or ts, ts); s['ende'] = max(s['ende'] or ts, ts)
        if s is not None and e.get('cwd') and not s['projekt']: s['projekt'] = projekt_aus(e['cwd'])
        if t == 'custom-title' and s is not None: s['titel'] = e.get('customTitle')
        elif t == 'cost-state' and s is not None:
            s['kosten'] = e.get('totalCostUSD'); s['plus'] = e.get('totalLinesAdded', 0); s['minus'] = e.get('totalLinesRemoved', 0)
        elif t == 'assistant':
            m = e.get('message') or {}
            mid = m.get('id'); u = m.get('usage') or {}
            mod = m.get('model', '')
            if mid and mid not in msgs and mod.startswith('claude'):
                msgs[mid] = dict(ts=ts, sid=sid, sub=sub, model=mod,
                                 inp=u.get('input_tokens', 0), out=u.get('output_tokens', 0),
                                 cr=u.get('cache_read_input_tokens', 0), cw=u.get('cache_creation_input_tokens', 0),
                                 think=(u.get('output_tokens_details') or {}).get('thinking_tokens', 0))
                modelle[mod] += 1
            for b in m.get('content') or []:
                if isinstance(b, dict) and b.get('type') == 'tool_use' and b.get('id') not in seen_tool_ids:
                    seen_tool_ids.add(b.get('id')); tools[b.get('name', '?')] += 1
        elif t == 'user' and not sub and menschlich(e) and e.get('uuid') not in seen_user:
            seen_user.add(e.get('uuid'))
            c = (e.get('message') or {}).get('content')
            if isinstance(c, list):
                c = ' '.join(x.get('text', '') for x in c if isinstance(x, dict) and x.get('type') == 'text')
            if isinstance(c, str): c = re.sub(r'<([a-z_\-]+)[^>]*>.*?</\1>', ' ', c, flags=re.S)
            if isinstance(c, str) and c.strip() and ts:
                prompts.append((ts, c, s['projekt'] if s else '?'))
                if s is not None: s['prompts'] += 1

# claude.ai-Export: Token-Zahlen gibt es dort nicht -> grob schätzen (4 Zeichen ~ 1 Token,
# jede Antwort liest den bisherigen Verlauf als Eingabe mit)
def exporte():
    for f in glob.glob(EINGANG + '/**/*', recursive=True):
        if f.endswith('conversations.json'):
            yield json.load(open(f, encoding='utf-8'))
        elif f.endswith('.zip'):
            with zipfile.ZipFile(f) as z:
                for n in z.namelist():
                    if n.endswith('conversations.json'): yield json.loads(z.read(n).decode('utf-8'))

gesehen_chat = set()
for liste in exporte():
    chat['quellen'] += 1
    for k in liste:
        if k.get('uuid') in gesehen_chat: continue
        gesehen_chat.add(k.get('uuid'))
        sid = 'chat-' + str(k.get('uuid')); s = sessions[sid]
        s['titel'] = k.get('name') or 'Chat'; s['projekt'] = 'claude.ai Chats'
        kontext = 0; zaehlt = False
        for n in k.get('chat_messages') or []:
            ts = zeit(n.get('created_at') or '')
            if not ts: continue
            txt = n.get('text') or ' '.join(x.get('text', '') for x in n.get('content') or [] if isinstance(x, dict))
            tok = max(1, len(txt) // 4); zaehlt = True
            s['start'] = min(s['start'] or ts, ts); s['ende'] = max(s['ende'] or ts, ts)
            if n.get('sender') == 'human':
                prompts.append((ts, txt, 'claude.ai Chats')); s['prompts'] += 1; kontext += tok
            else:
                msgs[f"{sid}-{n.get('uuid')}"] = dict(ts=ts, sid=sid, sub=False, model='claude-chat', inp=kontext, out=tok, cr=0, cw=0, think=0, chat=True)
                chat['nachrichten'] += 1; chat['tokens'] += kontext + tok; kontext += tok
        if zaehlt: chat['konversationen'] += 1

if chat['nachrichten']: modelle['claude.ai Chats'] = chat['nachrichten']

for m in msgs.values():
    if m['sid'] in sessions: sessions[m['sid']]['tokens'] += m['inp'] + m['out'] + m['cr'] + m['cw']

S = lambda k: sum(m[k] for m in msgs.values())
inp, out, cr, cw, think = S('inp'), S('out'), S('cr'), S('cw'), S('think')
gesamt = inp + out + cr + cw
echte = {k: v for k, v in sessions.items() if v['start'] and (v['tokens'] or v['prompts'])}
kosten = sum(v['kosten'] or 0 for v in echte.values())

# Projekte nach Tokens
proj = collections.Counter()
for v in echte.values(): proj[v['projekt'] or '?'] += v['tokens']

# Zeit
stunden = [0] * 24; wochentage = [0] * 7; tage = collections.Counter()
for ts, _, _ in prompts:
    stunden[ts.hour] += 1; wochentage[ts.weekday()] += 1; tage[ts.date().isoformat()] += 1
tok_tag = collections.Counter()
for m in msgs.values():
    if m['ts']: tok_tag[m['ts'].date().isoformat()] += m['inp'] + m['out'] + m['cr'] + m['cw']
alle_tage = sorted(set(tage) | set(tok_tag))
nacht = sum(stunden[h] for h in list(range(22, 24)) + list(range(0, 5)))
peak = max(range(24), key=lambda h: stunden[h]) if prompts else 0

# Aktive Zeit: alle Zeitpunkte (deine Nachrichten + Antworten) auf einer Zeitachse,
# Lücken bis 15 Min. zählen als Arbeit, längere Pausen nicht. Parallele Sessions zählen nur einmal.
PAUSE = 15 * 60
punkte = sorted({ts for ts, _, _ in prompts} | {m['ts'] for m in msgs.values() if m['ts']})
sek_tag = collections.Counter()
for a, b in zip(punkte, punkte[1:]):
    d = (b - a).total_seconds()
    if d <= PAUSE: sek_tag[a.date().isoformat()] += d
aktiv_std = sum(sek_tag.values()) / 3600
code_tage = len({m['ts'].date() for m in msgs.values() if m['ts'] and not m.get('chat')})

# Serie aufeinanderfolgender Tage
serie = best = 0; vorher = None
for d in alle_tage:
    dd = datetime.date.fromisoformat(d)
    serie = serie + 1 if vorher and (dd - vorher).days == 1 else 1
    best = max(best, serie); vorher = dd

# Wörter
STOP = set('''viel damit sachen bisschen müssen mussen gerade nochmal they them their folder user path directory session worktree there from your should would der die das und ist ich du es in zu den mit von auf für nicht ein eine einen dem im sich auch an
wie so was wenn noch kann mal bitte man mir mich dir dich wir uns sie er ja nein oder aber dass da hier schon
nur noch alle alles am als bei bis doch dann denn diese dieser dieses durch hat haben habe hast sind sein war
wird werden mehr muss soll sollte kannst können könnte machen mach mache jetzt einfach the and to of a is it
for this that on you be with are can will not do have was so if just no yes in what my me i we also eben
einem einer eines vom zum zur ab aus um über unter nach vor ohne gibt geht gut dort immer wieder etwa etc
ok okay dieser denn halt bzw ganz sowie sehr soll will wo wer warum weil keine kein keinen klar richtig'''.split())
woerter = collections.Counter()
for _, txt, _ in prompts:
    txt = re.sub(r'<([a-z_\-]+)[^>]*>.*?</\1>', ' ', txt, flags=re.S)
    txt = re.sub(r'```.*?```', ' ', txt, flags=re.S)
    for w in re.findall(r'[a-zäöüß][a-zäöüß\-]{2,}', txt.lower()):
        if w not in STOP and not w.startswith('http'): woerter[w] += 1

# Längste / teuerste Session
def dauer(v): return (v['ende'] - v['start']).total_seconds()
laengste = max(echte.values(), key=dauer, default=None)
teuerste = max(echte.values(), key=lambda v: v['kosten'] or 0, default=None)
fleissig = max(echte.values(), key=lambda v: v['prompts'], default=None)

def sess(v):
    if not v: return None
    return dict(titel=v['titel'] or v['projekt'], projekt=v['projekt'], std=round(dauer(v) / 3600, 1),
                kosten=round(v['kosten'] or 0, 2), prompts=v['prompts'], tokens=v['tokens'])

WT = ['Montag', 'Dienstag', 'Mittwoch', 'Donnerstag', 'Freitag', 'Samstag', 'Sonntag']
top_tag = max(tok_tag, key=tok_tag.get) if tok_tag else None
laengster_prompt = max(prompts, key=lambda p: len(p[1]), default=None)

daten = dict(
    von=alle_tage[0] if alle_tage else None, bis=alle_tage[-1] if alle_tage else None,
    tage_aktiv=len(alle_tage), serie=best,
    gesamt=gesamt, inp=inp, out=out, cr=cr, cw=cw, think=think,
    kosten=round(kosten, 2), antworten=len(msgs), subagent=sum(1 for m in msgs.values() if m['sub']),
    sessions=len(echte), prompts=len(prompts),
    plus=sum(v['plus'] for v in echte.values()), minus=sum(v['minus'] for v in echte.values()),
    tools=tools.most_common(8), tool_calls=sum(tools.values()), tool_arten=len(tools),
    projekte=proj.most_common(6), modelle=modelle.most_common(),
    stunden=stunden, wochentage=wochentage, peak=peak, nacht_anteil=round(100 * nacht / max(1, len(prompts))),
    top_wochentag=WT[max(range(7), key=lambda i: wochentage[i])],
    top_tag=top_tag, top_tag_tokens=tok_tag.get(top_tag, 0), top_tag_prompts=tage.get(top_tag, 0),
    tag_verlauf=[[d, tok_tag.get(d, 0)] for d in alle_tage],
    woerter=woerter.most_common(12),
    laengste=sess(laengste), teuerste=sess(teuerste), fleissig=sess(fleissig),
    laengster_prompt=len(laengster_prompt[1]) if laengster_prompt else 0,
    aktiv_std=round(aktiv_std, 1), std_tag=round(aktiv_std / max(1, len(alle_tage)), 1),
    max_tag=max(sek_tag, key=sek_tag.get) if sek_tag else None,
    max_tag_std=round(max(sek_tag.values(), default=0) / 3600, 1), code_tage=code_tage,
    chat=chat, quellen=dict(code_quellen), jahr=JAHR,
    erzeugt=datetime.datetime.now(TZ).strftime('%d.%m.%Y %H:%M'),
)

teilen = '--teilen' in sys.argv
if teilen: daten['woerter'] = []   # Wörter aus deinen Nachrichten bleiben privat
tpl = open(os.path.join(HIER, 'vorlage.html'), encoding='utf-8').read()
ziel = os.path.join(AUSGABE, 'claude-wrapped-teilen.html' if teilen else 'claude-wrapped.html')
open(ziel, 'w', encoding='utf-8').write(tpl.replace('/*DATEN*/null', json.dumps(daten, ensure_ascii=False, default=str)))
if '--json' in sys.argv: print(json.dumps(daten, ensure_ascii=False, indent=1, default=str))
print('geschrieben:', ziel)
if '--oeffnen' in sys.argv:
    import webbrowser, pathlib; webbrowser.open(pathlib.Path(ziel).as_uri())
