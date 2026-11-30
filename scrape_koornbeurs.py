"""
scrape_koornbeurs.py — Theater De Koornbeurs (Franeker) via de server-gerenderde programma-pagina, zonder browser

Gebruik:
    python scrape_koornbeurs.py              # scrape, sla op in DB
    python scrape_koornbeurs.py --dry-run    # toon events zonder op te slaan

HERBOUWD 2026-11-29 na het tweede blind-experiment: `/programma` is één server-gerenderde HTML-pagina met alle voorstellingen
(geen JSON, geen paginering); Playwright was niet nodig. Eén verzoek per run, eerlijke UA. Het jaar komt uit de maandkop
(`december 2026`) en de weekdag in de bron wordt als controle vergeleken: een afwijking wordt gemeld in de uitvoer, het event
blijft. De pagina toont geen uitverkocht of geannuleerd; de export haalt zulke markeringen uit de titel (events_db.split_status).
"""

import argparse
import html as html_lib
import re
import urllib.request
from datetime import date

from events_db import delete_stale, init_db, insert_event, log_scrape
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE   = 'koornbeurs'
BASE_URL = 'https://www.theaterdekoornbeurs.nl'
URL      = f'{BASE_URL}/programma'
VENUE    = 'Koornbeurs, Franeker'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()

MONTHS = {'januari': 1, 'februari': 2, 'maart': 3, 'april': 4, 'mei': 5, 'juni': 6, 'juli': 7, 'augustus': 8,
          'september': 9, 'oktober': 10, 'november': 11, 'december': 12}
SHORT  = {name[:3]: n for name, n in MONTHS.items()} | {'mrt': 3}
WEEKDAYS = ['ma', 'di', 'wo', 'do', 'vr', 'za', 'zo']


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def text_of(fragment: str) -> str:
    return html_lib.unescape(re.sub(r'<[^>]+>', '', fragment)).strip()


def build_title(artist: str, title: str) -> str:
    if artist and title and artist != title:
        return f'{artist} - {title}'
    return title or artist


def parse_events(page: str) -> tuple[list[dict], list[str]]:
    events, problems = [], []
    parts = re.split(r'<p class="performance-month-year">([^<]+)<', page)
    for i in range(1, len(parts), 2):
        head = re.match(r'(\w+)\s+(\d{4})', parts[i].strip())
        if not head or head.group(1).lower() not in MONTHS:
            continue
        month, year = MONTHS[head.group(1).lower()], int(head.group(2))
        for block in parts[i + 1].split('<div class="row performance-preview">')[1:]:
            def field(cls: str) -> str:
                m = re.search(r'class="%s">(.*?)</p>' % cls, block, re.S)
                return text_of(m.group(1)) if m else ''
            try:
                d = date(year, month, int(field('performance-day')))
            except ValueError:
                continue
            if SHORT.get(field('performance-month').lower()[:3]) != month:
                problems.append(f"maand wijkt af van de maandkop: {field('performance-artist')}")
                continue
            if field('performance-daystring').lower() != WEEKDAYS[d.weekday()]:
                problems.append(f"weekdag klopt niet: {field('performance-artist')} {d}")
            href = re.search(r'<a href="([^"]+)"', block)
            title = build_title(field('performance-artist'), field('performance-title'))
            if not (href and title):
                continue
            tm = re.fullmatch(r'(\d{1,2}):(\d{2})', field('performance-time'))
            events.append({
                'title': title, 'date': d.isoformat(), 'time': f'{int(tm.group(1)):02d}:{tm.group(2)}' if tm else None,
                'venue': VENUE, 'url': BASE_URL + href.group(1), 'source': SOURCE,
            })
    return events, problems


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    try:
        events, problems = parse_events(fetch(URL))
        if not events:
            raise RuntimeError('geen events gevonden (site-structuur gewijzigd?)')
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0
    for p in problems:
        print(f"  let op: {p}")
    all_events = [e for e in events if e['date'] >= TODAY]

    found = len(all_events)
    if dry_run:
        for ev in all_events:
            print(f"    [{ev['date']} {ev['time'] or '?'}] {ev['title']}")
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

    print(f"Scraping Koornbeurs (plain urllib) [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
