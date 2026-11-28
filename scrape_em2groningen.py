"""
scrape_em2groningen.py — EM2 Groningen (poppodium/eventlocatie)

Gebruik:
    python scrape_em2groningen.py              # scrape, sla op in DB
    python scrape_em2groningen.py --dry-run    # toon events zonder op te slaan

Tot 2026-11-28 had deze bron GEEN script: de events zijn op 2026-07-05 eenmalig
geladen (met kapotte tekens in de titel, 'Republiek � Dansavond') en daarna nooit
ververst. De oude notitie ("datum staat inconsistent midden in vrije tekst") gold
voor het WordPress-REST-endpoint; de agenda-pagina zelf is gewoon server-rendered
en heeft in de HTML een schema.org `ItemList` met `MusicEvent`-items:

    https://em2groningen.nl/agenda/            (+ /agenda/page/N/ voor de rest)
    item: name, url, startDate ("2026-11-28T21:00:00+01:00"), image, eventStatus

Plain urllib, geen browser.

Voorzichtigheid, 'geen datum verzinnen': de site zet bij onzekere datums
`T00:00:00` als starttijd. Voorbeeld: 'TOP2000 Band' staat in de feed op
2026-11-30T00:00, terwijl de tekst zegt "Op 30 december beginnen wij vast met
aftellen" -- de feed-datum is daar vrijwel zeker fout. Events met een starttijd
van exact 00:00 worden daarom overgeslagen i.p.v. met een mogelijk foute datum
getoond (overleg.md punt 29: EM2 vragen/controleren).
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

SOURCE   = 'em2groningen'
BASE_URL = 'https://em2groningen.nl/agenda/'
VENUE    = 'EM2 Groningen'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def parse_items(page: str) -> list[dict]:
    """Alle events uit de JSON-LD ItemList(s) van één pagina."""
    items = []
    for block in re.findall(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', page, re.S):
        try:
            data = json.loads(block)
        except json.JSONDecodeError:
            continue
        nodes = data.get('@graph', [data]) if isinstance(data, dict) else data
        for node in nodes:
            if isinstance(node, dict) and node.get('@type') == 'ItemList':
                for li in node.get('itemListElement', []):
                    item = li.get('item') if isinstance(li, dict) else None
                    if isinstance(item, dict) and 'Event' in str(item.get('@type', '')):
                        items.append(item)
    # Dezelfde ItemList staat meermaals in de pagina (elk event kwam 4x terug): ontdubbelen.
    unique = {}
    for it in items:
        unique.setdefault((it.get('url'), it.get('startDate')), it)
    return list(unique.values())


def build_events(items: list[dict]) -> list[dict]:
    events = []
    for it in items:
        start = it.get('startDate', '')
        name = htmllib.unescape(it.get('name', '')).strip()
        if not start or not name or start[:10] < TODAY:
            continue
        time_ = start[11:16] if len(start) >= 16 else None
        if time_ == '00:00':
            continue                       # onzekere datum, zie docstring
        if 'cancel' in str(it.get('eventStatus', '')).lower():
            continue
        events.append({
            'title':    name,
            'date':     start[:10],
            'time':     time_,
            'venue':    VENUE,
            'city':     'Groningen',
            'province': 'Groningen',
            'url':      it.get('url') or BASE_URL,
            'source':   SOURCE,
        })
    return events


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    try:
        # De pagina's overlappen (page/2 en page/3 herhalen events) en na de laatste
        # pagina begint het weer bij page 1: lees door tot een pagina niets NIEUWS
        # (op url + startDate) meer oplevert.
        items, seen = [], set()
        for page in range(1, 31):
            url = BASE_URL if page == 1 else f'{BASE_URL}page/{page}/'
            try:
                batch = parse_items(fetch(url))
            except urllib.error.HTTPError:
                break                      # voorbij de laatste pagina
            fresh = [b for b in batch if (b.get('url'), b.get('startDate')) not in seen]
            if not fresh:
                break
            seen.update((b.get('url'), b.get('startDate')) for b in fresh)
            items += fresh
        if not items:
            raise RuntimeError('geen events in de JSON-LD ItemList (structuur gewijzigd?)')
        all_events = build_events(items)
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

    print(f"Scraping EM2 Groningen [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
