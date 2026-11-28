"""
scrape_summerstage.py — Summerstage (SPOT Groningen, Stadspark)

Gebruik:
    python scrape_summerstage.py              # scrape, sla op in DB
    python scrape_summerstage.py --dry-run    # toon events zonder op te slaan

Tip van Michiel (2026-11-28): spotgroningen.nl/events/summerstage/ toont de
bevestigde acts van de zomerconcertenreeks in het Stadspark (2027: Kingfishr,
Noah Kahan, TOTO, Robbie Williams). Die zaten nog niet onder een eigen titel
in onze data (scrape_spotgroningen.py leest alleen /programma/; visitgroningen
had alleen 'Amerikaanse rockband TOTO komt naar Stadspark Groningen').

De hoofdpagina linkt naar /events/summerstage/programma/<act>/; elke detailpagina
heeft een schema.org `Event` in JSON-LD (naam, beschrijving, startDate MET tijd =
aanvang, locatie). Die JSON heeft soms een afsluitende komma ('..., }'), dus
eerst schoonmaken. Plain urllib, geen browser.

Titel = alleen de artiest ('Robbie Williams'): zo ontdubbelt events_db de
visitgroningen-rij ('Robbie Williams komt naar Stadspark Groningen') vanzelf
(titel moet >= 10 tekens zijn; 'TOTO' is te kort, die staat dus nog dubbel).
De gemeente-jaarplanning (scrape_groningen_jaarplanning.py) noemt alleen
'Summerstage 1..5' zonder acts en laat die rijen daarom weg.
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

SOURCE   = 'summerstage'
BASE_URL = 'https://www.spotgroningen.nl/events/summerstage/'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
VENUE    = 'Stadspark Groningen (Summerstage)'
TODAY    = date.today().isoformat()


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def find_act_urls(page: str) -> list[str]:
    urls = re.findall(r'href="(https://www\.spotgroningen\.nl/events/summerstage/programma/[^"/]+/)"', page)
    return sorted(set(urls))


def parse_event_jsonld(page: str) -> dict | None:
    for block in re.findall(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', page, re.S):
        cleaned = re.sub(r',\s*([}\]])', r'\1', block)         # afsluitende komma's
        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError:
            continue
        for item in (data.get('@graph', [data]) if isinstance(data, dict) else data):
            if isinstance(item, dict) and 'Event' in str(item.get('@type', '')):
                return item
    return None


def build_event(url: str, item: dict) -> dict | None:
    start = item.get('startDate', '')
    if not start or start[:10] < TODAY:
        return None
    name = htmllib.unescape(item.get('name', '')).strip()
    if not name:
        return None
    ev = {
        'title':    name,
        'date':     start[:10],
        'time':     start[11:16] if len(start) >= 16 else None,
        'venue':    VENUE,
        'city':     'Groningen',
        'province': 'Groningen',
        'url':      url,
        'source':   SOURCE,
        'cats':     ['pop'],
    }
    desc = htmllib.unescape(item.get('description', '') or '').strip()
    ev['subtitle'] = 'Summerstage' + (f' — {desc}' if desc else '')
    return ev


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    try:
        urls = find_act_urls(fetch(BASE_URL))
        if not urls:
            raise RuntimeError('geen act-links gevonden op de Summerstage-pagina (structuur gewijzigd?)')
        all_events = []
        for url in urls:
            item = parse_event_jsonld(fetch(url))
            if not item:
                print(f"  waarschuwing: geen Event-JSON-LD op {url}")
                continue
            ev = build_event(url, item)
            if ev:
                all_events.append(ev)
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in sorted(all_events, key=lambda e: e['date']):
            print(f"    [{ev['date']} {ev['time'] or '?'}] {ev['title']} @ {ev['venue']}")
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

    print(f"Scraping Summerstage (SPOT) [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
