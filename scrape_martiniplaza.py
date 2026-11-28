"""
scrape_martiniplaza.py — Martiniplaza (Groningen) via de theater.nl-aggregator

Gebruik:
    python scrape_martiniplaza.py              # scrape, sla op in DB
    python scrape_martiniplaza.py --dry-run    # toon events zonder op te slaan

Martiniplaza heeft geen bruikbare eigen agenda-scrape; theater.nl vermeldt
hun programma wel, met nette JSON-LD Event-schema's (geen regex-geknoei
nodig). Paginering via ?pagina=N (was ?start=N in stappen van 6, tot nov 2026) — stopt zodra een pagina
dezelfde events als de vorige teruggeeft (of leeg is).

Let op: theater.nl blokkeert een simpele User-Agent (403) — een volledige
browser-UA is nodig.

Change-detection: als de verzamelde events exact gelijk zijn aan de vorige
run (zelfde titels+datums+urls), wordt de insert-stap overgeslagen — zie
page_cache.py voor het patroon (bespaart geen netwerktijd, wel CPU/DB-tijd).
"""

import urllib.request
import re
import json
import argparse
from events_db import insert_event, log_scrape, init_db
from page_cache import unchanged

SOURCE   = 'martiniplaza'
BASE_URL = 'https://www.theater.nl/groningen/martini-plaza-groningen'
VENUE    = 'Martiniplaza, Groningen'
UA       = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
            '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')


def fetch(page: int) -> str:
    # Paginering is `?pagina=N` (2026-11-28, overleg punt 27); de oude `?start=N`
    # (stappen van 6) wordt genegeerd en gaf steeds dezelfde eerste pagina.
    url = BASE_URL if page == 1 else f'{BASE_URL}?pagina={page}'
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode('utf-8')


def with_performers(item: dict) -> str:
    """Titel met artiest voorop als die er nog niet in staat ('Alles is Comedy' ->
    'Roué Verveer, Najib Amhali - Alles is Comedy'), zelfde stijl als Posthuis en
    friesland.nl (2026-11-28, overleg punt 27): zonder artiest zegt de titel op de
    kaart vaak niets ('THREADS', 'Wereldzangers')."""
    title = item.get('name', '').strip()
    perf = item.get('performer') or []
    if isinstance(perf, dict):
        perf = [perf]
    names = ', '.join(p.get('name', '').strip() for p in perf[:2] if isinstance(p, dict) and p.get('name'))
    if names and names.lower() not in title.lower():
        return f'{names} - {title}'
    return title


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    seen_keys = set()
    prev_batch = None
    all_events = []  # (title, date, time, url), gededupliceerd over alle pagina's

    for page in range(1, 41):  # ruime marge, stopt vanzelf eerder
        try:
            html = fetch(page)
        except Exception as e:
            print(f"  pagina={page} fout: {e}")
            break

        # [^>]* na het type-attribuut (2026-11-28, overleg punt 27): theater.nl
        # zet er nu `data-hid="json-ld-theater-..."` bij; het oude patroon met de
        # exacte tag vond daardoor 0 blokken -> 0 events, zonder foutmelding.
        blocks = re.findall(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', html, re.S)
        batch = []
        for b in blocks:
            try:
                data = json.loads(b)
            except json.JSONDecodeError:
                continue
            for item in data.get('@graph', [data]):
                if 'Event' in str(item.get('@type', '')):
                    batch.append((with_performers(item), item.get('startDate', ''), item.get('url') or item.get('@id')))

        if not batch or batch == prev_batch:
            break
        prev_batch = batch

        for title, start_date, url in batch:
            key = (title, start_date)
            if key in seen_keys or not start_date:
                continue
            seen_keys.add(key)
            all_events.append((
                title,
                start_date[:10],
                start_date[11:16] if len(start_date) >= 16 else None,
                url or BASE_URL,
            ))

    found = len(all_events)

    if dry_run:
        for title, date, time_, url in all_events:
            print(f"    [{date} {time_ or '?'}] {title}")
        print(f"\nDry-run: {found} events gevonden (niets opgeslagen)")
        return found, 0

    if unchanged(SOURCE, all_events):
        log_scrape(SOURCE, found, 0, notes='ongewijzigd sinds vorige run, geskipt')
        print(f"✓ Klaar: {found} gevonden, geen wijzigingen sinds vorige run (geskipt)")
        return found, 0

    added = 0
    for title, date, time_, url in all_events:
        ev = {
            'title':  title,
            'date':   date,
            'time':   time_,
            'venue':  VENUE,
            'url':    url,
            'source': SOURCE,
        }
        if insert_event(ev):
            added += 1

    log_scrape(SOURCE, found, added)
    print(f"✓ Klaar: {found} gevonden, {added} nieuw in DB")
    return found, added


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()

    print(f"Scraping Martiniplaza (via theater.nl) [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
