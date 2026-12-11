"""
scrape_gczuidlaren.py — Grand Café Zuidlaren

Gebruik:
    python scrape_gczuidlaren.py              # scrape, sla op in DB
    python scrape_gczuidlaren.py --dry-run    # toon events zonder op te slaan

HERBOUWD 2026-12-11: de site gaf tot 2026-12-08 JSON-LD Event-schema's; sindsdien is de agenda eigen markup
(`smoothentree-list__item` met `<time datetime="2026-12-13T16:00:00+01:00">` en `<h3 class="smoothentree-list__title"><a href>`)
en staan er geen Events meer in de JSON-LD. De scraper meldde 0 events zonder fout, tot check_alarms.py het opmerkte (NUL).
Daarom faalt hij nu hard als geen enkele `smoothentree-list__item` én geen `smoothentree-list` (lege agenda) in de pagina staat.
Titel bevat een "Weekdag D maand:"-voorvoegsel dat we wegknippen (de echte datum staat al in `datetime`).
Eén pagina (~6 events), geen paginering; `robots.txt` staat alles toe.
"""

import argparse
import html
import re
import urllib.request

from events_db import delete_stale, init_db, insert_event, log_scrape
from page_cache import unchanged

SOURCE   = 'grandcafe_zuidlaren'
BASE_URL = 'https://grandcafezuidlaren.nl/agenda/'
VENUE    = 'Grand Café Zuidlaren'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'

TITLE_PREFIX = re.compile(
    r'^(maandag|dinsdag|woensdag|donderdag|vrijdag|zaterdag|zondag)\s+\d{1,2}\s+\w+\s*:\s*', re.I
)
ITEM_PAT  = re.compile(r'<li class="smoothentree-list__item">(.*?)</li>', re.S)
TIME_PAT  = re.compile(r'<time datetime="(\d{4}-\d{2}-\d{2})(?:T(\d{2}:\d{2}))?')
TITLE_PAT = re.compile(r'<h3 class="smoothentree-list__title">\s*<a href="([^"]+)">(.*?)</a>', re.S)


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode('utf-8', errors='replace')


def parse_events(page: str) -> list[dict]:
    items = ITEM_PAT.findall(page)
    if not items and 'smoothentree-list' not in page:
        raise RuntimeError("geen 'smoothentree-list' in de agenda-pagina (site gewijzigd?)")
    events = []
    for item in items:
        when, title = TIME_PAT.search(item), TITLE_PAT.search(item)
        if not when or not title:
            raise RuntimeError(f'agenda-item zonder datum of titel (markup gewijzigd?): {item[:120]!r}')
        events.append({
            'title': TITLE_PREFIX.sub('', html.unescape(re.sub(r'<[^>]+>', '', title.group(2))).strip()),
            'date': when.group(1), 'time': when.group(2), 'venue': VENUE, 'url': title.group(1), 'source': SOURCE,
        })
    return events


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    # Faalt hard bij netwerk- of structuurfout: bewust niet afgevangen (quarantaine na twee nachten).
    events = parse_events(fetch(BASE_URL))
    found = len(events)

    if dry_run:
        for ev in events:
            print(f"    [{ev['date']} {ev['time'] or '?'}] {ev['title']}")
        print(f"\nDry-run: {found} events gevonden (niets opgeslagen)")
        return found, 0

    delete_stale(SOURCE, events)
    if unchanged(SOURCE, events):
        log_scrape(SOURCE, found, 0, notes='ongewijzigd sinds vorige run, geskipt')
        print(f"✓ Klaar: {found} gevonden, geen wijzigingen sinds vorige run (geskipt)")
        return found, 0
    added = sum(1 for ev in events if insert_event(ev))
    log_scrape(SOURCE, found, added)
    print(f"✓ Klaar: {found} gevonden, {added} nieuw in DB")
    return found, added


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()

    print(f"Scraping Grand Café Zuidlaren [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
