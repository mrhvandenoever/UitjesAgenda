"""
scrape_rotterdamsphilharmonisch.py — Rotterdams Philharmonisch Orkest (concerten, o.a. in De Doelen)

Gebruik:
    python scrape_rotterdamsphilharmonisch.py              # scrape, sla op in DB
    python scrape_rotterdamsphilharmonisch.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30 als ALTERNATIEF voor de agenda van De Doelen, die achter een Bunny Shield bot-controle zit (HTTP 403, proof-of-work;
niet omzeild, zie decisions.md 2026-11-30). Het orkest speelt het grootste deel van zijn concerten in De Doelen (Grote Zaal), dus dit dekt
een belangrijk deel van de klassieke programmering daar; concerten van andere gezelschappen, popconcerten en congressen in De Doelen blijven
onbereikbaar.

`/agenda` is een Next.js-pagina met de lijst in `__NEXT_DATA__` (Algolia-initialResults); `?page=N` geeft de volgende 24 server-gerenderd
(67 concerten in 3 pagina's). We gebruiken NIET de Algolia-API met de sleutel uit de pagina zelf. robots.txt staat dit toe (alleen `?refinementList`
is uitgesloten). Het jaar komt uit de timestamp (`datetime`, de dagtijd is wandkloktijd als UTC: 12:30 in de pagina is 12:30 in de timestamp).
Een niet-gepubliceerd of geannuleerd concert wordt overgeslagen, uitverkocht komt als '(UITVERKOCHT)' achter de titel. De lijst is het hele
komende programma, dus `delete_stale` ruimt hernoemde concerten op.
"""

import argparse
import json
import re
import time
import urllib.request
from datetime import date, datetime, timezone

from events_db import delete_stale, init_db, insert_event, log_scrape
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE   = 'rotterdamsphilharmonisch'
BASE_URL = 'https://www.rotterdamsphilharmonisch.nl'
LIST_URL = f'{BASE_URL}/agenda'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()
MAX_PAGES = 10
PAUSE_S  = 1.2


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def parse_page(page: str) -> tuple[list[dict], int]:
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', page, re.S)
    if not m:
        raise RuntimeError('geen __NEXT_DATA__ in de pagina (bot-controle of gewijzigde site); gestopt, niet omzeild')
    queries = json.loads(m.group(1))['props']['pageProps']['dehydrated']['queries']
    result = next(q['state']['data']['pageData']['algolia']['initialResults']['rawResults'][0]
                  for q in queries if 'pageData' in (q.get('state', {}).get('data') or {}))
    return result['hits'], result['nbPages']


def fetch_hits() -> list[dict]:
    hits, pages = parse_page(fetch(LIST_URL))
    for n in range(2, min(pages, MAX_PAGES) + 1):
        time.sleep(PAUSE_S)
        more, _ = parse_page(fetch(f'{LIST_URL}?page={n}'))
        hits += more
    return hits


def build_events(hits: list[dict]) -> list[dict]:
    events, seen = [], set()
    for h in hits:
        if not h.get('status', True) or 'cancel' in str(h.get('sales_status', '')).lower():
            continue
        if h.get('filter_where') not in ('In Rotterdam', 'In Nederland'):
            continue                                  # buitenlandse concerten (Parijs, Dortmund, Brugge) horen er niet bij
        moment = datetime.fromtimestamp(h['datetime'], timezone.utc)
        day = moment.strftime('%Y-%m-%d')
        if day < TODAY:
            continue
        hall = (h.get('location_theatre') or '').strip()
        city = (h.get('location_venue') or '').strip() or 'Rotterdam'
        title = h['title'].strip() + (' (UITVERKOCHT)' if 'sold' in str(h.get('sales_status', '')).lower() else '')
        key = (title, day, moment.strftime('%H:%M'))
        if key in seen:
            continue
        seen.add(key)
        events.append({
            'title': title, 'date': day, 'time': moment.strftime('%H:%M'),
            'venue': f'{hall}, {city}' if hall else f'Rotterdams Philharmonisch Orkest, {city}',
            'url': BASE_URL + h['path'], 'source': SOURCE, 'cats': ['klassiek'],
        })
    return events


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    try:
        all_events = build_events(fetch_hits())
        if not all_events:
            raise RuntimeError('geen concerten gevonden (site-structuur gewijzigd?)')
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in all_events:
            print(f"    [{ev['date']} {ev['time']}] {ev['title']} @ {ev['venue']}")
        print(f"\nDry-run: {found} events gevonden (niets opgeslagen)")
        return found, 0

    delete_stale(SOURCE, all_events)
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
    args = parser.parse_args()

    print(f"Scraping Rotterdams Philharmonisch Orkest (plain urllib) [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
