"""
scrape_museumvalsekunst.py — Museum Valse Kunst (Vledder): wisselexposities

Gebruik:
    python scrape_museumvalsekunst.py              # scrape, sla op in DB
    python scrape_museumvalsekunst.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. WordPress/Elementor. `/exposities/` toont per expositie een kop en een knop 'Meer informatie' naar een
berichtpagina; elke berichtpagina heeft een regel 'Periode: woensdag 2 september 2026 t/m zondag 3 januari 2027' met dag, maand en
jaar. Alleen die regel wordt gebruikt; de vrije tekst op de overzichtspagina is niet eenduidig ('van 3 september ... tot en met').
Beeldentuin en vaste collectie hebben geen periode en worden overgeslagen. robots.txt: alleen /wp-admin/ verboden.
Het museum draait in de winter mogelijk met beperkte openingstijden: de pagina noemt alleen 'April t/m Oktober' (11-17 uur).
"""

import argparse
import html as htmllib
import re
import time
import urllib.request
from datetime import date

from events_db import insert_event, log_scrape, init_db
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE   = 'museumvalsekunst'
BASE_URL = 'https://museumvalsekunst.nl'
LISTING  = BASE_URL + '/exposities/'
VENUE    = 'Museum Valse Kunst, Vledder'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()
PAUSE_S  = 1.1

MONTHS_NL = {'januari': 1, 'februari': 2, 'maart': 3, 'april': 4, 'mei': 5, 'juni': 6, 'juli': 7,
             'augustus': 8, 'september': 9, 'oktober': 10, 'november': 11, 'december': 12}
DATE_PAT = r'(\d{1,2})\s+(' + '|'.join(MONTHS_NL) + r')\s+(\d{4})'
PERIOD_RE = re.compile(r'Periode:\s*(?:\w+\s+)?' + DATE_PAT + r'\s*t/m\s*(?:\w+\s+)?' + DATE_PAT)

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


def toText(fragment: str) -> str:
    fragment = re.sub(r'<(script|style)[^>]*>.*?</\1>', ' ', fragment, flags=re.S)
    return htmllib.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', fragment))).strip()


def toIso(day: str, month: str, year: str) -> str:
    return date(int(year), MONTHS_NL[month], int(day)).isoformat()


def find_exhibition_urls(listing: str) -> list[str]:
    return list(dict.fromkeys(re.findall(r'href="(https://museumvalsekunst\.nl/\d{4}/\d{2}/\d{2}/[^"]+)"', listing)))


def parse_exhibition(url: str, page: str) -> dict | None:
    m = PERIOD_RE.search(toText(page))
    title_m = re.search(r'<title>(.*?)</title>', page, re.S)
    if not m or not title_m:
        return None
    start, end = toIso(*m.group(1, 2, 3)), toIso(*m.group(4, 5, 6))
    if end < TODAY:
        return None
    title = re.sub(r'\s*[|]\s*Vledder.*$|\s*[-–|]\s*Museum Valse Kunst.*$', '', htmllib.unescape(title_m.group(1)).strip())
    ev = {'title': title, 'date': start, 'venue': VENUE, 'city': 'Vledder', 'province': 'Drenthe', 'url': url,
          'source': SOURCE, 'cats': ['expositie']}
    if end > start:
        ev['date_end'] = end
    return ev


def scrape(dry_run: bool = False) -> tuple[int, int]:
    try:
        all_events = []
        for url in find_exhibition_urls(fetch(LISTING)):
            ev = parse_exhibition(url, fetch(url))
            if ev:
                all_events.append(ev)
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
