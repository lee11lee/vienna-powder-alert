#!/usr/bin/env python3
"""Fetch the resort-reported snow report (piste snow depth on the mountain and in the valley,
open lifts and slopes) for every area and write it to snow.json, which the app reads from
its own origin. Run by .github/workflows/snow.yml a few times a day.

Source: the public snow report pages on schneehoehen.de (allowed by its robots.txt), which
carry the figures the lift companies report. Bergfex has the same numbers but blocks
automated access. Only standard library, so the workflow needs no installs.
"""
import html, json, re, sys, urllib.request
from datetime import datetime, timezone

PAGES = {
    'stuhleck':       'https://www.schneehoehen.de/skigebiete/schneebericht/stuhleck',
    'moenichkirchen': 'https://www.schneehoehen.de/skigebiete/schneebericht/skischaukel-moenichkirchen-mariensee',
    'annaberg':       'https://www.schneehoehen.de/skigebiete/schneebericht/voralpen-annaberg',
    'gemeindealpe':   'https://www.schneehoehen.de/skigebiete/schneebericht/gemeindealpe',
    'oetscher':       'https://www.schneehoehen.de/skigebiete/schneebericht/oetscher',
    'hochkar':        'https://www.schneehoehen.de/skigebiete/schneebericht/goestling-hochkar',
}
UA = 'vienna-powder-alert/1.0 (+https://github.com/lee11lee/vienna-powder-alert; private snow report app)'

def page_text(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'de'})
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read().decode('utf-8', 'replace')
    raw = re.sub(r'(?is)<(script|style|noscript)\b.*?</\1>', ' ', raw)
    txt = html.unescape(re.sub(r'<[^>]+>', ' ', raw))
    return re.sub(r'\s+', ' ', txt)

def cm(txt, label):
    m = re.search(re.escape(label) + r'\s*:\s*(\d+)\s*cm', txt)
    return int(m.group(1)) if m else None

def frac(txt, label):
    m = re.search(re.escape(label) + r'\s*:\s*(\d+(?:[.,]\d+)?)\s*/\s*(\d+(?:[.,]\d+)?)\s*(km)?', txt)
    if not m: return None
    num = lambda s: float(s.replace(',', '.'))
    return {'open': num(m.group(1)), 'total': num(m.group(2)), 'unit': 'km' if m.group(3) else ''}

def word(txt, label):
    m = re.search(re.escape(label) + r'\s*:\s*([^:]{1,40}?)(?=\s+(?:Schneehöhe|Neuschneemenge|Schneezustand|Letzter|Geöffnete|Pistenzustand|Rodelbahn|Snowpark|Talabfahrt|Langlauf|Klassische|Anzeige)\b|$)', txt)
    v = m.group(1).strip() if m else None
    return None if not v or v in ('k.A.', '-') else v

def date(txt, pattern):
    m = re.search(pattern + r'\s*(\d{1,2})\.(\d{1,2})\.(\d{4})', txt)
    return f'{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}' if m else None

def parse(txt):
    return {
        'berg': cm(txt, 'Schneehöhe (Bergstation)'),
        'tal': cm(txt, 'Schneehöhe (Talstation)'),
        'neu': cm(txt, 'Neuschneemenge'),
        'zustand': word(txt, 'Schneezustand'),
        'pistenzustand': word(txt, 'Pistenzustand'),
        'lifte': frac(txt, 'Geöffnete Lifte'),
        'pisten': frac(txt, 'Geöffnete Pisten'),
        'letzterSchneefall': date(txt, r'Letzter Schneefall\s*:'),
        'gemeldet': date(txt, r'zuletzt aktualisiert am'),
    }

def main():
    try:
        with open('snow.json', encoding='utf-8') as f: old = json.load(f).get('areas', {})
    except (OSError, ValueError):
        old = {}
    areas, failed = {}, []
    for rid, url in PAGES.items():
        try:
            areas[rid] = dict(parse(page_text(url)), quelle=url)
        except Exception as e:
            print(f'{rid}: {e}', file=sys.stderr)
            failed.append(rid)
            if rid in old: areas[rid] = old[rid]      # keep the last good report
        print(rid, json.dumps(areas.get(rid), ensure_ascii=False))
    if len(failed) == len(PAGES):
        sys.exit('every page failed, snow.json left unchanged')
    if all(a.get('berg') is None and a.get('tal') is None and a.get('gemeldet') is None for a in areas.values()):
        sys.exit('nothing parsed, the page layout probably changed; snow.json left unchanged')
    if areas == old:
        print('no change'); return
    out = {'fetchedAt': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'areas': areas}
    with open('snow.json', 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1); f.write('\n')

if __name__ == '__main__':
    main()
