"""
scrape_beeldbrengers.py — Galerie Beeldbrengers (Emmer-Compascuum): tentoonstellingen

Gebruik:
    python scrape_beeldbrengers.py              # scrape, sla op in DB
    python scrape_beeldbrengers.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. Elke ~8 weken een nieuwe tentoonstelling. `/exposities/` (WordPress, server-rendered) toont alle exposities
sinds 2023 als lijst (`cat-post-item`: titel, link en een uittreksel). Het uittreksel is soms kort ('28 november t/m 20 januari 2027')
en soms de hele beschrijving ('Van 31 oktober t/m 20 december 2026 is er een tentoonstelling ...'). In beide gevallen staat het
einde met jaartal. Het begin heeft soms geen jaar: dat is het jaar van het einde, of een jaar eerder als begin dan na het einde
valt (28 november t/m 20 januari 2027 = 2026-11-28). Items zonder herkenbaar 'D maand t/m D maand JJJJ' (oudere typefouten) worden
overgeslagen; die zijn bovendien afgelopen. robots.txt: alleen /wp-admin/ verboden.
"""

import argparse
import html as htmllib
import re
import urllib.request
from datetime import date

from events_db import insert_event, log_scrape, init_db
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE   = 'beeldbrengers'
BASE_URL = 'https://beeldbrengers.nl'
LISTING  = BASE_URL + '/exposities/'
VENUE    = 'Galerie Beeldbrengers, Emmer-Compascuum'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()

MONTHS_NL = {'januari': 1, 'februari': 2, 'maart': 3, 'april': 4, 'mei': 5, 'juni': 6, 'juli': 7,
             'augustus': 8, 'september': 9, 'oktober': 10, 'november': 11, 'december': 12}
MONTH_PAT = '|'.join(MONTHS_NL)
RANGE_RE = re.compile(rf'(\d{{1,2}})\s+({MONTH_PAT})(?:\s+(\d{{4}}))?\s*t/m\s*(\d{{1,2}})\s+({MONTH_PAT})\s+(\d{{4}})')
ITEM_RE = re.compile(
    r"<li class='cat-post-item'>.*?class=\"cat-post-title\" href=\"([^\"]+)\"[^>]*>(.*?)</a>\s*"
    r'<p class="cpwp-excerpt-text">(.*?)</p>', re.S)


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def toText(fragment: str) -> str:
    return htmllib.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', fragment))).strip()


def parse_period(text: str) -> tuple[str, str] | None:
    m = RANGE_RE.search(text)
    if not m:
        return None
    d1, mo1, y1, d2, mo2, y2 = m.groups()
    try:
        end = date(int(y2), MONTHS_NL[mo2], int(d2))
        start = date(int(y1) if y1 else end.year, MONTHS_NL[mo1], int(d1))
        if not y1 and start > end:
            start = date(end.year - 1, MONTHS_NL[mo1], int(d1))
    except ValueError:
        return None
    return (start.isoformat(), end.isoformat()) if start <= end else None


def parse_listing(page: str) -> list[dict]:
    events = []
    for url, title, excerpt in ITEM_RE.findall(page):
        period = parse_period(toText(excerpt))
        if not period or period[1] < TODAY:
            continue
        ev = {'title': toText(title), 'date': period[0], 'venue': VENUE, 'city': 'Emmer-Compascuum', 'province': 'Drenthe',
              'url': url, 'source': SOURCE, 'cats': ['expositie']}
        if period[1] > period[0]:
            ev['date_end'] = period[1]
        events.append(ev)
    return events


def scrape(dry_run: bool = False) -> tuple[int, int]:
    try:
        all_events = parse_listing(fetch(LISTING))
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
