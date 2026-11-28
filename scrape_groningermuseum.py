"""
scrape_groningermuseum.py — Groninger Museum, via de server-gerenderde /programma-pagina

Gebruik:
    python scrape_groningermuseum.py              # scrape, sla op in DB
    python scrape_groningermuseum.py --dry-run    # toon events zonder op te slaan

HERBOUWD 2026-11-28 (overleg.md punt 21, akkoord Michiel). Geschiedenis:
  - 2026-08-17: de oude Craft-CMS-site had publieke JSON-endpoints
    (`/api/exhibitions`, `/api/activities`); daar draaide dit script op.
  - 2026-08-22: de site is herbouwd (Next.js), die endpoints geven 404, het script
    gaf 0 events (en stond maanden stil op 0 -- vandaar nu ook `check_alarms.py`).
  - Nu: `groningermuseum.nl/programma` is volledig server-rendered; elk item is een
    kaart `<a href="<slug>"><article>` met begin- en einddatum ("19 sep 2026" "-"
    "9 mei 2027"), een type (EXHIBITION of EVENT) en een titel (`<h3>`). Plain
    urllib, geen browser. Detailpagina: `https://www.groningermuseum.nl/<slug>`.

Keuzes (zelfde principe als het oude script, 'geen datum verzinnen'):
  - EXHIBITION -> Exposities (cats=['expositie']), date + date_end uit de kaart.
  - EVENT alleen met één concrete datum. Een EVENT met een lang bereik ("Elke dag",
    bv. 'Familietour', 25 okt 2025 t/m 7 jan 2029) is een terugkerende
    rondleiding, geen losse gebeurtenis en zou maandenlang onder 'Nu lopend'
    staan: overgeslagen.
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

SOURCE   = 'groningermuseum'
BASE_URL = 'https://www.groningermuseum.nl'
PAGE_URL = f'{BASE_URL}/programma'
VENUE    = 'Groninger Museum'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()

MONTHS = {
    'januari': 1, 'jan': 1, 'februari': 2, 'feb': 2, 'maart': 3, 'mrt': 3, 'april': 4, 'apr': 4,
    'mei': 5, 'juni': 6, 'jun': 6, 'juli': 7, 'jul': 7, 'augustus': 8, 'aug': 8,
    'september': 9, 'sep': 9, 'oktober': 10, 'okt': 10, 'november': 11, 'nov': 11,
    'december': 12, 'dec': 12,
}
CARD_PAT = re.compile(r'<a [^>]*href="([^"]+)"[^>]*>\s*<article[^>]*>(.*?)</article>\s*</a>', re.S)
DATE_PAT = re.compile(r'(\d{1,2})\s+([A-Za-z]+)\.?\s+(\d{4})')
TYPE_PAT = re.compile(r'<p[^>]*uppercase[^>]*>\s*([A-Z]+)\s*</p>')
TITLE_PAT = re.compile(r'<h3[^>]*>(.*?)</h3>', re.S)


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def _iso(day: str, month: str, year: str) -> str | None:
    mon = MONTHS.get(month.lower())
    if not mon:
        return None
    try:
        return date(int(year), mon, int(day)).isoformat()
    except ValueError:
        return None


def parse_cards(page: str) -> list[dict]:
    cards = []
    for href, body in CARD_PAT.findall(page):
        dates = [_iso(*m) for m in DATE_PAT.findall(re.sub(r'<[^>]+>', ' ', body))]
        dates = [d for d in dates if d]
        kind = TYPE_PAT.search(body)
        title = TITLE_PAT.search(body)
        if not dates or not kind or not title:
            continue
        cards.append({
            'slug':  href.strip('/'),
            'kind':  kind.group(1),
            'title': ' '.join(htmllib.unescape(re.sub(r'<[^>]+>', ' ', title.group(1))).split()),
            'start': dates[0],
            'end':   dates[-1] if len(dates) > 1 and dates[-1] != dates[0] else None,
        })
    return cards


def build_events(cards: list[dict]) -> list[dict]:
    events = []
    for c in cards:
        if (c['end'] or c['start']) < TODAY:
            continue
        if c['kind'] == 'EVENT' and c['end']:
            continue                                   # terugkerend ("Elke dag"), zie docstring
        ev = {
            'title':    c['title'],
            'date':     c['start'],
            'venue':    VENUE,
            'city':     'Groningen',
            'province': 'Groningen',
            'url':      f"{BASE_URL}/{c['slug']}",
            'source':   SOURCE,
        }
        if c['end']:
            ev['date_end'] = c['end']
        if c['kind'] == 'EXHIBITION':
            ev['cats'] = ['expositie']
        events.append(ev)
    return events


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    try:
        cards = parse_cards(fetch(PAGE_URL))
        if not cards:
            raise RuntimeError('geen programmakaarten gevonden (site-structuur gewijzigd?)')
        all_events = build_events(cards)
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in sorted(all_events, key=lambda e: e['date']):
            end_txt = f" t/m {ev['date_end']}" if ev.get('date_end') else ''
            print(f"    [{ev['date']}{end_txt}] {ev['title']}")
        print(f"\nDry-run: {found} events gevonden (niets opgeslagen)")
        return found, 0

    if unchanged(SOURCE, all_events):
        log_scrape(SOURCE, found, 0, notes='ongewijzigd sinds vorige run, geskipt')
        print(f"✓ Klaar: {found} gevonden, geen wijzigingen sinds vorige run (geskipt)")
        return found, 0

    added = 0
    for ev in all_events:
        if insert_event(ev):
            added += 1
    log_scrape(SOURCE, found, added)
    print(f"✓ Klaar: {found} gevonden, {added} nieuw in DB")
    return found, added


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()

    print(f"Scraping Groninger Museum [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
