"""
coverage_sample.py — volledigheidssteekproef: staat wat andere bronnen kennen ook in de agenda?

Gebruik:
    python coverage_sample.py                 # draait de steekproef tegen events_categorized.json, schrijft coverage_log.md
    python coverage_sample.py --no-write      # alleen tonen

Nulmeting voor doel 1 van de BHAG (visie.md): 'staat >= 90% van wat er publiek te beleven is in de agenda?'. We hebben geen
echte grondwaarheid. Dit is een PROXY: events uit bronnen die wij NIET scrapen (nu Eventbrite Groningen en Visit Leeuwarden),
vergeleken op datum + titel met onze agenda. Elke laag heeft een eigen vertekening (Eventbrite: expat/gemeenschap/niche;
Visit Leeuwarden: populairste items van één stad); geef de cijfers dus per laag, nooit als één getal.

Match: dezelfde dag (bij een looptijd: de dag valt erbinnen) en minstens 60% van de titelwoorden (>= 4 letters) van het
kortste titelwoordenpaar komt overeen. Een 'gemist' event is niet per se fout: het kan buiten scope zijn (online, besloten).
Elke nieuwe run voegt een regel toe aan coverage_log.md zodat de trend zichtbaar wordt (maandelijks herhalen).
"""

import argparse
import html
import json
import re
import unicodedata
import urllib.request
from datetime import date, datetime

UA = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
MONTHS = {'januari': 1, 'februari': 2, 'maart': 3, 'april': 4, 'mei': 5, 'juni': 6, 'juli': 7, 'augustus': 8,
          'september': 9, 'oktober': 10, 'november': 11, 'december': 12}
TODAY = date.today()
OUT_OF_SCOPE = re.compile(r'webinar|livestream|conference|conferentie|symposium|\bonline\b|zoom', re.I)


def get(url: str, limit: int = 900_000) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read(limit).decode('utf-8', 'replace')


def words(title: str) -> set:
    t = unicodedata.normalize('NFD', title.lower()).encode('ascii', 'ignore').decode()
    return {w for w in re.findall(r'[a-z0-9]{4,}', t)}


def _year_for(day: int, month: int) -> date | None:
    for y in (TODAY.year, TODAY.year + 1):
        try:
            d = date(y, month, day)
        except ValueError:
            continue
        if (d - TODAY).days >= -1:
            return d
    return None


# ---- laag 1: Eventbrite Groningen (JSON-LD)
def eventbrite() -> list[dict]:
    page = get('https://www.eventbrite.nl/d/netherlands--groningen/events/')
    found = []

    def walk(o):
        if isinstance(o, dict):
            if 'startDate' in o and 'name' in o:
                found.append(o)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    for block in re.findall(r'<script[^>]*ld\+json[^>]*>(.*?)</script>', page, re.S):
        try:
            walk(json.loads(block))
        except ValueError:
            continue
    out, seen = [], set()
    for e in found:
        loc = e.get('location') if isinstance(e.get('location'), dict) else {}
        name = html.unescape(str(e['name']))
        d = str(e['startDate'])[:10]
        if (name, d) in seen or d < TODAY.isoformat():
            continue
        seen.add((name, d))
        out.append({'layer': 'Eventbrite Groningen', 'title': name, 'start': d, 'end': d, 'venue': loc.get('name') or '',
                    'physical': bool(loc.get('name')) and not OUT_OF_SCOPE.search(name)})
    return out


# ---- laag 2: Visit Leeuwarden (tegels: categorie | datum | titel | zaal)
DATE_TOKEN = re.compile(r'^(?:(?:maandag|dinsdag|woensdag|donderdag|vrijdag|zaterdag|zondag)\s+)?(\d{1,2})\s+([a-z]+)(?:\s+(\d{4}))?$', re.I)
RANGE_TOKEN = re.compile(r'^(?:(\d{1,2})\s+([a-z]+)(?:\s+(\d{4}))?\s+)?t/m\s+(\d{1,2})\s+([a-z]+)(?:\s+(\d{4}))?$', re.I)


def visit_leeuwarden(pages: int = 4) -> list[dict]:
    out = []
    for n in range(1, pages + 1):
        url = 'https://www.visitleeuwarden.com/nl/agenda' if n == 1 else f'https://visitleeuwarden.com/agenda/page/{n}/'
        try:
            page = get(url)
        except Exception:
            break
        text = re.sub(r'<script.*?</script>|<style.*?</style>', '', page, flags=re.S)
        tokens = [html.unescape(x).strip() for x in re.sub(r'<[^>]+>', '|', text).split('|') if x.strip()]
        for i, tok in enumerate(tokens):
            if i < 1 or i + 2 >= len(tokens):
                continue
            m1, m2 = DATE_TOKEN.match(tok), RANGE_TOKEN.match(tok)
            if m1 and m1.group(2).lower() in MONTHS:
                d = _year_for(int(m1.group(1)), MONTHS[m1.group(2).lower()])
                start = end = d
            elif m2 and m2.group(5).lower() in MONTHS:
                end = _year_for(int(m2.group(4)), MONTHS[m2.group(5).lower()])
                start = _year_for(int(m2.group(1)), MONTHS[m2.group(2).lower()]) if m2.group(1) and m2.group(2).lower() in MONTHS else TODAY
            else:
                continue
            if not start or not end:
                continue
            out.append({'layer': 'Visit Leeuwarden', 'title': tokens[i + 1], 'start': start.isoformat(), 'end': end.isoformat(),
                        'venue': tokens[i + 2], 'category': tokens[i - 1], 'physical': True})
    seen, uniq = set(), []
    for e in out:
        k = (e['title'], e['start'], e['end'])
        if k not in seen:
            seen.add(k)
            uniq.append(e)
    return uniq


def is_covered(item: dict, agenda: list[dict]) -> dict | None:
    iw = words(item['title'])
    if not iw:
        return None
    for ev in agenda:
        s, e = ev['date'], ev.get('date_end') or ev['date']
        if not (s <= item['end'] and e >= item['start']):
            continue
        ew = words(ev['title'])
        if ew and len(iw & ew) / min(len(iw), len(ew)) >= 0.6:
            return ev
    return None


def main(write: bool = True):
    agenda = json.load(open('events_categorized.json', encoding='utf-8'))
    agenda = [e for e in agenda if (e.get('date_end') or e['date']) >= TODAY.isoformat()]
    layers = {}
    for fn in (eventbrite, visit_leeuwarden):
        try:
            for it in fn():
                layers.setdefault(it['layer'], []).append(it)
        except Exception as exc:
            print(f'  {fn.__name__}: mislukt ({exc})')
    lines, summary = [], []
    for layer, items in layers.items():
        phys = [i for i in items if i['physical']]
        hit = [(i, is_covered(i, agenda)) for i in phys]
        got = [i for i, ev in hit if ev]
        miss = [i for i, ev in hit if not ev]
        pct = 100 * len(got) // max(1, len(phys))
        summary.append(f"{layer}: {len(got)}/{len(phys)} gedekt ({pct}%), {len(items) - len(phys)} buiten scope overgeslagen")
        lines.append(f"\n### {layer}: {len(got)} van {len(phys)} gedekt ({pct}%)")
        for i in sorted(miss, key=lambda x: x['start'])[:40]:
            lines.append(f"- gemist: {i['start']} {i['title'][:70]} @ {i['venue'][:30]}")
    print('\n'.join(summary))
    print('\n'.join(lines))
    if write:
        with open('coverage_log.md', 'a', encoding='utf-8') as f:
            if f.tell() == 0:
                f.write('# Volledigheidssteekproef (proxy, zie coverage_sample.py)\n\nElke run voegt een blok toe. Cijfers per laag, niet optellen.\n')
            f.write(f"\n## {TODAY.isoformat()}  ({len(agenda)} events in de agenda)\n")
            f.write('\n'.join(f'- {s}' for s in summary) + '\n' + '\n'.join(lines) + '\n')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--no-write', action='store_true')
    main(write=not ap.parse_args().no_write)
