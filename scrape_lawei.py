"""
scrape_lawei.py — De Lawei (Drachten), via de theater.nl-venuepagina

Gebruik:
    python scrape_lawei.py              # scrape, sla op in DB
    python scrape_lawei.py --dry-run    # toon events zonder op te slaan

Tot 2026-11-28 had deze bron GEEN script: de ~320 events zijn op 2026-07-05
eenmalig lokaal geladen (via een Chrome-sessie) en daarna nooit ververst. De eigen
site (lawei.nl/agenda/) zit inmiddels achter een JavaScript-challenge (403,
"Establishing a secure connection…", BunnyCDN), net als posthuistheater.nl. Die
challenge omzeilen we bewust niet (besluit bij TivoliVredenburg/OntdekPoort).

Wel bruikbaar: theater.nl heeft een venuepagina voor De Lawei
(https://www.theater.nl/drachten/de-lawei, ~213 events tot okt 2027) met een JSON-LD
Event per voorstelling, gepagineerd via ?pagina=N -- dezelfde aanpak als
scrape_martiniplaza.py en de terugval in scrape_posthuistheater.py. De artiest uit
`performer` gaat voor de titel ('Lisa Ostermann - De baas'), zodat de nieuwe titels
overeenkomen met de oude rijen ('Lisa Ostermann — De baas') en bij het inladen
samenvoegen i.p.v. dubbel te staan.

BEKENDE BEPERKING: theater.nl heeft alleen de events die het theater daar aanlevert
en kan van de eigen agenda afwijken (bij Posthuis ontbraken de komende ~10 dagen
deels). Zie decisions.md 2026-11-28.
"""

import argparse
import json
import re
import urllib.request

from events_db import insert_event, log_scrape, init_db
from page_cache import unchanged

SOURCE   = 'lawei'
BASE_URL = 'https://www.theater.nl/drachten/de-lawei'
VENUE    = 'De Lawei, Drachten'
# theater.nl geeft een simpele User-Agent een 403; een volledige browser-UA is nodig
# (zelfde als scrape_martiniplaza.py en scrape_posthuistheater.py).
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode('utf-8', errors='replace')


def performers(item: dict) -> str:
    perf = item.get('performer') or []
    if isinstance(perf, dict):
        perf = [perf]
    return ', '.join(p.get('name', '').strip() for p in perf[:2] if isinstance(p, dict) and p.get('name'))


def parse_page(page: str) -> list[tuple[str, str, str, str]]:
    """[(titel, startDate, url, artiesten)] uit de JSON-LD van één pagina."""
    batch = []
    for block in re.findall(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', page, re.S):
        try:
            data = json.loads(block)
        except json.JSONDecodeError:
            continue
        for item in data.get('@graph', [data]):
            if isinstance(item, dict) and 'Event' in str(item.get('@type', '')):
                batch.append((item.get('name', '').strip(), item.get('startDate', ''),
                              item.get('url') or item.get('@id') or BASE_URL, performers(item)))
    return batch


def build_events() -> list[dict]:
    events, seen, prev = [], set(), None
    for page in range(1, 80):                      # ruime marge, stopt vanzelf eerder
        batch = parse_page(fetch(BASE_URL if page == 1 else f'{BASE_URL}?pagina={page}'))
        if not batch or batch == prev:
            break
        prev = batch
        for name, start, url, artists in batch:
            if not name or not start or (name, start) in seen:
                continue
            seen.add((name, start))
            title = f'{artists} - {name}' if artists and artists.lower() not in name.lower() else name
            events.append({
                'title':    title,
                'date':     start[:10],
                'time':     start[11:16] if len(start) >= 16 else None,
                'venue':    VENUE,
                'city':     'Drachten',
                'province': 'Friesland',
                'url':      url,
                'source':   SOURCE,
            })
    return events


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    try:
        all_events = build_events()
        if not all_events:
            raise RuntimeError('geen events op de theater.nl-venuepagina (structuur gewijzigd?)')
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in sorted(all_events, key=lambda e: (e['date'], e['time'] or '')):
            print(f"    [{ev['date']} {ev['time'] or '?'}] {ev['title']}")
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

    print(f"Scraping De Lawei (theater.nl) [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
