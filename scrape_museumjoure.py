"""
scrape_museumjoure.py — Museum Joure: agenda en exposities

Gebruik:
    python scrape_museumjoure.py              # scrape, sla op in DB
    python scrape_museumjoure.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. WordPress + The Events Calendar. `/agenda/` bevat per evenement een JSON-LD `Event` met `startDate` en
`endDate` (ISO, dus met jaar), ook voor doorlopende exposities. robots.txt: alles toegestaan. Controle op volledigheid: de pagina
meldt zelf '4 evenementen gevonden'; dat aantal moet gelijk zijn aan het aantal JSON-LD-events, anders waarschuwen we (de
kalender is gepagineerd en de scraper volgt geen vervolgpagina's). Bij de bouw klopte dat: 4 = 4, en de publieke Events Calendar
REST-API (`/wp-json/tribe/events/v1/events?start_date=...`) gaf voor komende start-data hetzelfde (niet gebruikt in de scraper).
Let op: de expositiepagina zegt 'Ben je Mal' is 'te zien tot eind 2026', de kalender zegt tot 30 november 2026; we volgen de kalender.
"""

import argparse
import html as htmllib
import json
import re
import urllib.request
from datetime import date

from events_db import insert_event, log_scrape, init_db
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE   = 'museumjoure'
URL      = 'https://www.museumjoure.nl/agenda/'
VENUE    = 'Museum Joure, Joure'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()


def http(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def parse_events(page: str) -> list[dict]:
    out = []
    for block in re.findall(r'<script[^>]*ld\+json[^>]*>(.*?)</script>', page, re.S | re.I):
        try:
            data = json.loads(block)
        except ValueError:
            continue
        for d in data if isinstance(data, list) else [data]:
            if isinstance(d, dict) and d.get('@type') == 'Event' and d.get('startDate'):
                out.append(d)
    return out


def fetch_events() -> list[dict]:
    page = http(URL)
    items = parse_events(page)
    expected = re.search(r'(\d+) evenementen? gevonden', page)
    if expected and int(expected.group(1)) != len(items):
        print(f"  WAARSCHUWING: pagina meldt {expected.group(1)} evenementen, {len(items)} JSON-LD-events gelezen")
    events = []
    for d in items:
        start, end = str(d['startDate'])[:10], str(d.get('endDate') or d['startDate'])[:10]
        if end < TODAY:
            continue
        title = htmllib.unescape(d.get('name', '')).strip()
        ev = {'title': title, 'date': start, 'venue': VENUE, 'city': 'Joure', 'province': 'Friesland',
              'url': d.get('url') or URL, 'source': SOURCE}
        if len(str(d['startDate'])) >= 16 and str(d['startDate'])[11:16] != '00:00' and end == start:
            ev['time'] = str(d['startDate'])[11:16]
        if end != start:
            ev['date_end'] = end
        if re.search(r'\bexpositie\b|\btentoonstelling\b', title, re.I):
            ev['cats'] = ['expositie']
        events.append(ev)
    return sorted(events, key=lambda e: e['date'])


def scrape(dry_run: bool = False) -> tuple[int, int]:
    try:
        all_events = fetch_events()
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in all_events:
            end_txt = f" t/m {ev['date_end']}" if ev.get('date_end') else ''
            print(f"    [{ev['date']}{end_txt} {ev.get('time', '?')}] {ev['title']}  {ev.get('cats', '')}  {ev['url']}")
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
