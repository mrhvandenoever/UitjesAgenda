"""
scrape_gevangenismuseum.py — Nationaal Gevangenismuseum (Veenhuizen): activiteiten, colleges en de nieuwe tentoonstelling

Gebruik:
    python scrape_gevangenismuseum.py              # scrape, sla op in DB
    python scrape_gevangenismuseum.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. WordPress met The Events Calendar. De site adverteert zelf de REST-route
`/wp-json/tribe/events/v1/events` (in de <head>, niet verboden door robots.txt, geen sleutel nodig); die geeft ISO-datum+tijd met
jaar, einddatum en categorie. Controle met een tweede route: het jaaroverzicht 2026 (31 events) komt overeen met de agenda-pagina's.

Tentoonstellingen staan niet in de Events Calendar. De enige met een datum is 'Naar Veenhuizen' (nieuwe vleugel): het nieuwsbericht
`/verwacht-nieuwe-tentoonstelling-naar-veenhuizen/` noemt 'is vanaf D maand JJJJ open voor het publiek'. Dat wordt één event op de
openingsdag (geen einddatum: vaste presentatie). 'On/t/schuld' en de vaste tentoonstelling hebben geen datum en worden overgeslagen.
"""

import argparse
import html as htmllib
import json
import re
import time
import urllib.request
from datetime import date, timedelta

from events_db import insert_event, log_scrape, init_db
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE   = 'gevangenismuseum'
BASE_URL = 'https://gevangenismuseum.nl'
API      = BASE_URL + '/wp-json/tribe/events/v1/events'
OPENING_NEWS = BASE_URL + '/verwacht-nieuwe-tentoonstelling-naar-veenhuizen/'
VENUE    = 'Nationaal Gevangenismuseum, Veenhuizen'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today()
HORIZON  = TODAY + timedelta(days=366)
PAUSE_S  = 1.1
MAX_PAGES = 10

MONTHS_NL = {'januari': 1, 'februari': 2, 'maart': 3, 'april': 4, 'mei': 5, 'juni': 6, 'juli': 7,
             'augustus': 8, 'september': 9, 'oktober': 10, 'november': 11, 'december': 12}

_last_request = 0.0


def fetch(url: str) -> str:
    global _last_request
    wait = PAUSE_S - (time.time() - _last_request)
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        body = r.read().decode('utf-8', errors='replace')
    _last_request = time.time()
    return body


def clean(text: str, limit: int = 180) -> str | None:
    t = htmllib.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', text or ''))).strip()
    if not t:
        return None
    return t if len(t) <= limit else t[:limit].rsplit(' ', 1)[0].rstrip(',.;:') + '…'


def fetch_calendar_events() -> list[dict]:
    url = f'{API}?start_date={TODAY.isoformat()}&end_date={HORIZON.isoformat()}&per_page=50'
    events = []
    for _ in range(MAX_PAGES):
        reply = json.loads(fetch(url))
        events += reply['events']
        url = reply.get('next_rest_url')
        if not url:
            break
    return events


def build_calendar_events(raw: list[dict]) -> list[dict]:
    events = []
    for e in raw:
        start, end = e['start_date'], e['end_date']
        ev = {
            'title': clean(e['title']), 'date': start[:10], 'venue': VENUE, 'city': 'Veenhuizen', 'province': 'Drenthe',
            'url': e['url'], 'source': SOURCE, 'subtitle': clean(e.get('description')),
        }
        if not e.get('all_day') and start[11:16] != '00:00':
            ev['time'] = start[11:16]
        if end[:10] > start[:10]:
            ev['date_end'] = end[:10]
        if e.get('cost'):
            ev['price'] = e['cost']
        events.append(ev)
    return events


def build_opening_event() -> list[dict]:
    """Openingsdag van de nieuwe tentoonstelling 'Naar Veenhuizen'; leeg als de zin op het nieuwsbericht verdwenen is."""
    text = clean(fetch(OPENING_NEWS), limit=10**7) or ''
    m = re.search(r'(Naar Veenhuizen[^.]{0,80}?) is vanaf (\d{1,2}) (' + '|'.join(MONTHS_NL) + r') (\d{4}) open voor het publiek', text)
    if not m:
        return []
    opening = date(int(m.group(4)), MONTHS_NL[m.group(3)], int(m.group(2)))
    if opening < TODAY:
        return []
    return [{
        'title': 'Opening tentoonstelling ' + m.group(1).replace('–', '-').strip(), 'date': opening.isoformat(), 'venue': VENUE,
        'city': 'Veenhuizen', 'province': 'Drenthe', 'url': BASE_URL + '/tentoonstellingen/naar-veenhuizen/',
        'source': SOURCE, 'cats': ['expositie'],
    }]


def scrape(dry_run: bool = False) -> tuple[int, int]:
    try:
        all_events = build_calendar_events(fetch_calendar_events()) + build_opening_event()
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in sorted(all_events, key=lambda e: e['date']):
            end_txt = f" t/m {ev['date_end']}" if ev.get('date_end') else ''
            print(f"    [{ev['date']}{end_txt} {ev.get('time') or '?'}] {ev['title']}  {ev.get('cats', '')}")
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
