"""
scrape_hunebedcentrum.py — Hunebedcentrum (Borger, Drenthe): evenementen en exposities

Gebruik:
    python scrape_hunebedcentrum.py              # scrape, sla op in DB
    python scrape_hunebedcentrum.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-29. Eerder stond deze bron als 'bot-bescherming, 403' (notitie van 2026-08-13); een hertest met de eerlijke
User-Agent gaf 200 (zelfde patroon als OntdekPoort). Zie decisions.md 2026-11-29.

`https://www.hunebedcentrum.eu/events/` bevat per voorkomen (dag) een JSON-LD `Event`. Een doorlopende expositie staat dus als een los
event op ELKE openingsdag ('Expositie OERbotanie' 10x). Die dagen voegen we samen tot één event met datumbereik (de Exposities-modus
kan dat tonen). Het bereik loopt zo ver als de lijst van de site reikt (nu ~3 weken vooruit): de site geeft nergens de echte einddatum;
elke nacht schuift het bereik mee. Pagina 2 (`/events/page/2/`) geeft geen events meer; we lezen door tot een pagina zonder events.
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

SOURCE   = 'hunebedcentrum'
BASE_URL = 'https://www.hunebedcentrum.eu/events/'
VENUE    = 'Hunebedcentrum, Borger'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()
MAX_PAGES = 6


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def parse_events(page: str) -> list[dict]:
    found = []

    def walk(node):
        if isinstance(node, dict):
            if 'Event' in str(node.get('@type', '')) and node.get('startDate'):
                found.append(node)
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    for block in re.findall(r'<script[^>]*ld\+json[^>]*>(.*?)</script>', page, re.S | re.I):
        try:
            walk(json.loads(block))
        except ValueError:
            continue
    return found


def clean(text: str, limit: int = 180) -> str | None:
    t = htmllib.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', text or ''))).strip()
    if not t:
        return None
    return t if len(t) <= limit else t[:limit].rsplit(' ', 1)[0].rstrip(',.;:') + '…'


def build_events(raw: list[dict]) -> list[dict]:
    """Groepeer per (naam, url): één event, bij meerdere dagen met datumbereik."""
    groups: dict = {}
    for e in raw:
        name = htmllib.unescape(e.get('name', '')).strip()
        url = (e.get('offers') or {}).get('url') or BASE_URL
        start = str(e['startDate'])
        groups.setdefault((name, url), []).append((start, e))
    events = []
    for (name, url), items in groups.items():
        days = sorted({s[:10] for s, _ in items if s[:10] >= TODAY})
        if not name or not days:
            continue
        first = next(e for s, e in items if s[:10] == days[0])
        start_s = next(s for s, _ in items if s[:10] == days[0])
        time_ = start_s[11:16] if len(start_s) >= 16 and start_s[11:16] != '00:00' else None
        price = (first.get('offers') or {}).get('price')
        ev = {
            'title': name, 'date': days[0], 'time': time_, 'venue': VENUE, 'city': 'Borger', 'province': 'Drenthe',
            'url': url, 'source': SOURCE, 'subtitle': clean(first.get('description')),
        }
        if len(days) > 1:
            ev['date_end'] = days[-1]
        if price not in (None, '', '0', 0):
            ev['price'] = f'€ {price}'
        if re.search(r'\bexpositie\b|\btentoonstelling\b', name, re.I):
            ev['cats'] = ['expositie']
        events.append(ev)
    return events


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    try:
        raw, seen = [], set()
        for page in range(1, MAX_PAGES + 1):
            url = BASE_URL if page == 1 else f'{BASE_URL}page/{page}/'
            try:
                batch = parse_events(fetch(url))
            except urllib.error.HTTPError:
                break
            new = [b for b in batch if (b.get('name'), b.get('startDate')) not in seen]
            if not new:
                break
            seen.update((b.get('name'), b.get('startDate')) for b in new)
            raw += new
        if not raw:
            raise RuntimeError('geen JSON-LD-events gevonden (structuur gewijzigd?)')
        all_events = build_events(raw)
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in sorted(all_events, key=lambda e: e['date']):
            end_txt = f" t/m {ev['date_end']}" if ev.get('date_end') else ''
            print(f"    [{ev['date']}{end_txt} {ev['time'] or '?'}] {ev['title']}  {ev.get('cats', '')}")
        print(f"\nDry-run: {found} events gevonden (niets opgeslagen)")
        return found, 0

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
