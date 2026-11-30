"""
scrape_museumstadappingedam.py — Museum Stad Appingedam: tentoonstellingen en evenementen

Gebruik:
    python scrape_museumstadappingedam.py              # scrape, sla op in DB
    python scrape_museumstadappingedam.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. WordPress + Modern Events Calendar. De lijstpagina `/events/` toont maar een deel van de lopende events
(2026-11-30: 1 van de 2 lopende: 'Nieuwjaarswensen' ontbrak, 'Rembrandt x Helmantel' stond er wel), de homepage toont er andere.
Betrouwbaar is alleen de volledige route: `mec-events-sitemap.xml` (alle ~20 events, ook oude) en per event het JSON-LD `Event` op de
detailpagina met `startDate`/`endDate` (ISO, met jaar). Dat kost ~20 verzoeken (1 per seconde); oude events vallen af op einddatum.
Alle MEC-events hier zijn (meerdelige) tentoonstellingen of museumdagen; titels met 'MSA Jouw Museum:' zijn de wisselpresentaties in
de vaste opstelling. Tentoonstellingen met einddatum krijgen cats=['expositie'].
robots.txt: alles toegestaan behalve /wp-admin/, geen Crawl-delay.
"""

import argparse
import html as htmllib
import json
import re
import time
import urllib.request
from datetime import date

from events_db import insert_event, log_scrape, init_db
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE   = 'museumstadappingedam'
BASE_URL = 'https://museumstadappingedam.nl'
SITEMAP  = BASE_URL + '/mec-events-sitemap.xml'
VENUE    = 'Museum Stad Appingedam, Appingedam'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()
PAUSE_S  = 1.1


def http(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def clean(text: str, limit: int = 180) -> str | None:
    t = htmllib.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', htmllib.unescape(text or '')))).strip()
    if not t:
        return None
    return t if len(t) <= limit else t[:limit].rsplit(' ', 1)[0].rstrip(',.;:') + '…'


def parse_event(page: str, url: str) -> dict | None:
    for block in re.findall(r'<script[^>]*ld\+json[^>]*>(.*?)</script>', page, re.S | re.I):
        try:
            d = json.loads(block)
        except ValueError:
            continue
        if isinstance(d, dict) and d.get('@type') == 'Event' and d.get('startDate'):
            start, end = str(d['startDate'])[:10], str(d.get('endDate') or d['startDate'])[:10]
            ev = {
                'title': clean(d.get('name'), 200), 'date': start, 'venue': VENUE, 'city': 'Appingedam',
                'province': 'Groningen', 'url': url, 'source': SOURCE, 'subtitle': clean(d.get('description')),
            }
            if end != start:
                ev['date_end'] = end
                ev['cats'] = ['expositie']
            if end < TODAY:
                return None
            return ev
    return None


def fetch_events() -> list[dict]:
    urls = [u for u in re.findall(r'<loc>(.*?)</loc>', http(SITEMAP)) if u.rstrip('/') != BASE_URL + '/events']
    if not urls:
        raise RuntimeError('lege mec-events-sitemap (structuur gewijzigd?)')
    events = []
    for url in urls:
        time.sleep(PAUSE_S)
        ev = parse_event(http(url), url)
        if ev and ev['title']:
            events.append(ev)
    return events


def scrape(dry_run: bool = False) -> tuple[int, int]:
    try:
        all_events = fetch_events()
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
