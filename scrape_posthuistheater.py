"""
scrape_posthuistheater.py — Posthuis Theater (Heerenveen)

Gebruik:
    python scrape_posthuistheater.py              # scrape, sla op in DB
    python scrape_posthuistheater.py --dry-run    # toon events zonder op te slaan

Twee routes, in deze volgorde:

1. De eigen site (posthuistheater.nl/agenda/): statische HTML met data-
   attributen per event (data-production-title, data-event-start) — geen JS
   nodig. Paginering via ?page=N. (Vroeger met een browser-UA; sinds 2026-11-29 eerlijke
   UA, zie UA hieronder. De site zit nu sowieso achter een challenge.) Volledigst: de hele programmering, ook de komende weken.

2. TERUGVAL (2026-11-28, overleg.md punt 27): sinds eind nov 2026 zit de eigen
   site achter een JavaScript-challenge ("Establishing a secure connection…
   Please enable JavaScript", 403 via BunnyCDN, ook met een eerlijke UA). Die
   challenge omzeilen we bewust niet (besluit bij TivoliVredenburg). Geeft
   route 1 daardoor geen enkel event, dan gebruiken we theater.nl's venue-
   pagina met JSON-LD Event-schema's (zelfde aanpak als scrape_martiniplaza.py,
   paginering ?pagina=N).

   BEKENDE BEPERKING van de terugval: theater.nl heeft alleen de events die het
   theater daar aanlevert — de komende ~10 dagen zijn vaak onvolledig (bij de
   eerste test: 4 datums vóór 10 dec, tegenover 21 events in de eigen agenda),
   terwijl de verdere toekomst (tot juni, ~97 events) goed gedekt is. Wat
   theater.nl mist, komt deels via scrape_friesland.py (friesland.nl-aggregator)
   binnen. Bij elke terugval-run staat dat in de output.
"""

import urllib.request
import re
import json
import argparse
from events_db import insert_event, log_scrape, init_db
from page_cache import unchanged
from parallel_fetch import fetch_many

SOURCE   = 'posthuistheater'
BASE_URL = 'https://www.posthuistheater.nl/agenda/'
FALLBACK_URL = 'https://www.theater.nl/heerenveen/posthuis-theater-heerenveen'
VENUE    = 'Posthuis Theater, Heerenveen'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'   # eerlijke UA (2026-11-29; was een browser-UA)


def fetch(page: int) -> str:
    url = BASE_URL if page == 1 else f'{BASE_URL}?page={page}'
    return fetch_url(url)


def fetch_url(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode('utf-8', errors='replace')


def find_events_direct() -> list[dict]:
    """Route 1: de eigen agenda. Leeg resultaat bij een fout of challenge."""
    events, seen = [], set()
    # De 9 pagina's zijn een vast, klein maximum — gewoon allemaal gelijktijdig
    # ophalen (Niveau B, overleg.md punt 2 / decisions.md 2026-08-16), maar
    # nog steeds in paginavolgorde VERWERKEN en stoppen bij de eerste fout of
    # lege pagina, exact zoals de oude sequentiële versie.
    pages = list(range(1, 10))
    for page, (html, exc) in zip(pages, fetch_many(pages, fetch)):
        if exc is not None:
            print(f"  Pagina {page} fout: {exc}")
            break

        pairs = re.findall(r'data-production-title="([^"]+)"[^>]*data-event-start="([^"]+)"', html)
        pairs += [(t, d) for d, t in re.findall(r'data-event-start="([^"]+)"[^>]*data-production-title="([^"]+)"', html)]
        if not pairs:
            break

        for title, dt_str in pairs:
            key = (title, dt_str)
            if key in seen:
                continue
            seen.add(key)
            m = re.match(r'(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2})', dt_str)
            if not m:
                continue
            events.append({
                'title':  title.strip(),
                'date':   m.group(1),
                'time':   m.group(2),
                'venue':  VENUE,
                'url':    BASE_URL,
                'source': SOURCE,
            })
    return events


def _performers(item: dict) -> str:
    perf = item.get('performer') or []
    if isinstance(perf, dict):
        perf = [perf]
    names = [p.get('name', '').strip() for p in perf if isinstance(p, dict) and p.get('name')]
    return ', '.join(names[:2])


def find_events_theaternl() -> list[dict]:
    """Route 2 (terugval): theater.nl-venuepagina, JSON-LD, ?pagina=N."""
    events, seen, prev_batch = [], set(), None
    for page in range(1, 41):  # ruime marge, stopt vanzelf eerder
        url = FALLBACK_URL if page == 1 else f'{FALLBACK_URL}?pagina={page}'
        try:
            html = fetch_url(url)
        except Exception as e:
            print(f"  theater.nl pagina {page} fout: {e}")
            break
        batch = []
        for block in re.findall(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', html, re.S):
            try:
                data = json.loads(block)
            except json.JSONDecodeError:
                continue
            for item in data.get('@graph', [data]):
                if 'Event' in str(item.get('@type', '')):
                    batch.append((item.get('name', '').strip(), item.get('startDate', ''),
                                  item.get('url') or item.get('@id'), _performers(item)))
        if not batch or batch == prev_batch:
            break
        prev_batch = batch
        for title, start, link, performers in batch:
            if not title or not start or (title, start) in seen:
                continue
            seen.add((title, start))
            # Artiest voorop als die niet al in de titel staat ('Wereldzangers' ->
            # 'Syb van der Ploeg - Wereldzangers'): zelfde stijl als friesland.nl
            # en de eigen agenda, en voorkomt dat de artiest uit beeld verdwijnt.
            if performers and performers.lower() not in title.lower():
                title = f'{performers} - {title}'
            events.append({
                'title':  title,
                'date':   start[:10],
                'time':   start[11:16] if len(start) >= 16 else None,
                'venue':  VENUE,
                'url':    link or FALLBACK_URL,
                'source': SOURCE,
            })
    return events


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()

    all_events = find_events_direct()
    if not all_events:
        print("  Eigen site gaf geen events (challenge/blokkade?) — terugval op theater.nl")
        all_events = find_events_theaternl()
        if all_events:
            print("  LET OP: theater.nl is voor de komende ~10 dagen vaak onvolledig (zie docstring)")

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

    print(f"Scraping Posthuis Theater [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
