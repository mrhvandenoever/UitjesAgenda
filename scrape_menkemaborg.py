"""
scrape_menkemaborg.py — Museum Menkemaborg (Uithuizen): seizoenstentoonstelling

Gebruik:
    python scrape_menkemaborg.py              # scrape, sla op in DB
    python scrape_menkemaborg.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. De 'agenda' van menkemaborg.nl (`/zien-en-doen`) is in werkelijkheid een nieuwsoverzicht: elk bericht heeft
een periode `dd.mm.jjjj tot dd.mm.jjjj` (met jaar) en een titel. De seizoenstentoonstelling is zo'n bericht (bv. 'Menkemaborg start
seizoen met nieuwe tentoonstelling over koninklijk bezoek', 01.03.2026 tot 31.12.2026); de echte naam van de tentoonstelling staat
tussen aanhalingstekens in de berichttekst en wordt daar uit gehaald. Alleen berichten met 'tentoonstelling' of 'expositie' in de
titel tellen mee (de rest is nieuws, vacatures en sluitingen). Concerten en andere evenementen op de borg komen via andere bronnen
binnen (visitgroningen).

Het museum is in jan/feb gesloten en heropent steeds begin maart met een nieuwe tentoonstelling; zolang dat bericht er nog niet
staat geeft de scraper 0 events (en dat is dan juist). robots.txt staat alles toe, geen Crawl-delay.
"""

import argparse
import html as htmllib
import re
import time
import urllib.request
from datetime import date

from events_db import insert_event, log_scrape, init_db
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE   = 'menkemaborg'
BASE_URL = 'https://menkemaborg.nl'
LIST_URL = BASE_URL + '/zien-en-doen'
VENUE    = 'Menkemaborg, Uithuizen'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()
PAUSE_S  = 1.1


def http(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def clean(text: str, limit: int = 180) -> str | None:
    t = htmllib.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', text or ''))).strip()
    if not t:
        return None
    return t if len(t) <= limit else t[:limit].rsplit(' ', 1)[0].rstrip(',.;:') + '…'


def to_iso(dmy: str) -> str:
    d, m, y = dmy.split('.')
    return f'{y}-{m}-{d}'


def parse_list(page: str) -> list[dict]:
    out = []
    for m in re.finditer(r'<a href= (https://menkemaborg\.nl/agenda/[^\s>]+)>.*?<p class="date">(\d\d\.\d\d\.\d{4})(?: tot '
                         r'(\d\d\.\d\d\.\d{4}))?</p>\s*<h3>(.*?)</h3>', page, re.S):
        out.append({'url': m.group(1), 'start': to_iso(m.group(2)), 'end': to_iso(m.group(3)) if m.group(3) else None,
                    'title': clean(m.group(4), 200)})
    return out


def find_expo_name(detail: str, fallback: str) -> tuple[str, str | None]:
    """Naam uit de tekst: ... met de tentoonstelling 'Naam'. ... Valt terug op de berichttitel."""
    text = htmllib.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', re.sub(r'<(script|style)[^>]*>.*?</(?:script|style)>', '', detail, flags=re.S))))
    m = re.search(r"(?:tentoonstelling|expositie)\s+['‘\"“]([^'’\"”]{4,120})['’\"”]", text, re.I)
    body = re.search(r'<h1[^>]*>.*?</h1>(.*?)(?:Organisatie|Contact)\b', detail, re.S)
    summary = clean(body.group(1), 200) if body else None
    return (m.group(1).strip().rstrip('.'), summary) if m else (fallback, summary)


def fetch_events() -> list[dict]:
    items = parse_list(http(LIST_URL))
    if not items:
        raise RuntimeError('geen berichten op /zien-en-doen (structuur gewijzigd?)')
    events = []
    for it in items:
        if not re.search(r'tentoonstelling|expositie', it['title'], re.I):
            continue
        if (it['end'] or it['start']) < TODAY:
            continue
        time.sleep(PAUSE_S)
        title, summary = find_expo_name(http(it['url']), it['title'])
        ev = {'title': title, 'date': it['start'], 'venue': VENUE, 'city': 'Uithuizen', 'province': 'Groningen',
              'url': it['url'], 'source': SOURCE, 'subtitle': summary, 'cats': ['expositie']}
        if it['end'] and it['end'] != it['start']:
            ev['date_end'] = it['end']
        events.append(ev)
    return events


def scrape(dry_run: bool = False) -> tuple[int, int]:
    try:
        all_events = fetch_events()
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in sorted(all_events, key=lambda e: e['date']):
            end_txt = f" t/m {ev['date_end']}" if ev.get('date_end') else ''
            print(f"    [{ev['date']}{end_txt}] {ev['title']}  {ev.get('cats', '')}")
        print(f"\nDry-run: {found} events gevonden (niets opgeslagen)")
        return found, 0

    init_db()
    if unchanged(SOURCE, all_events):
        log_scrape(SOURCE, found, 0, notes='ongewijzigd sinds vorige run, geskipt')
        print(f"✓ Klaar: {found} gevonden, geen wijzigingen sinds vorige run (geskipt)")
        return found, 0

    added = sum(1 for ev in all_events if insert_event(ev))
    log_scrape(SOURCE, found, added)
    print(f"✓ Klaar: {found} gevonden, {added} nieuw in DB")
    return found, added


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--dry-run', action='store_true')
    scrape(dry_run=parser.parse_args().dry_run)
