"""
scrape_vangoghhuisdrenthe.py — Van Gogh Huis Drenthe (Veenoord/Nieuw-Amsterdam): workshops, lezingen en kleine exposities

Gebruik:
    python scrape_vangoghhuisdrenthe.py              # scrape, sla op in DB
    python scrape_vangoghhuisdrenthe.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. De pagina `/agenda/` (WordPress, server-rendered) toont een handvol komende activiteiten als
`<div class="img-eventitem">` met alleen dag en maand-afkorting ('29' + 'NOV'), zonder jaar. Het jaar halen we uit de bron: het
nieuwsbericht achter 'Meer informatie' heeft een publicatiedatum (`article:published_time`); het event valt op de eerste keer dat
dag+maand op of na die datum voorkomt. Zo kan een event nooit een jaar te vroeg of te laat landen door de huidige datum.
De exposities zijn zeldzaam (1 à 2 per jaar, kleine bruiklenen in de educatieruimte) en staan als vrije tekst op `/exposities/`
zonder vaste opmaak: niet meegenomen, controleer die pagina handmatig.
robots.txt: alles toegestaan.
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

SOURCE   = 'vangoghhuisdrenthe'
BASE_URL = 'https://www.vangogh-drenthe.nl'
AGENDA   = BASE_URL + '/agenda/'
VENUE    = 'Van Gogh Huis Drenthe, Veenoord'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()
PAUSE_S  = 1.1

MONTHS_ABBR = {'jan': 1, 'feb': 2, 'mrt': 3, 'maa': 3, 'apr': 4, 'mei': 5, 'jun': 6, 'jul': 7, 'aug': 8, 'sep': 9,
               'okt': 10, 'nov': 11, 'dec': 12}
ITEM_RE = re.compile(
    r'<div class="img-eventitem-datum">\s*(\d{1,2})<br>\s*<span>([A-Za-z]{3})</span>.*?'
    r'<div class="img-eventitem-titel"><a[^>]*>(.*?)</a></div>\s*'
    r'<div class="img-agenda-omschrijving">(.*?)</div>', re.S)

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
    return htmllib.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', fragment))).strip()


def findPublishedDate(url: str) -> date | None:
    m = re.search(r'article:published_time" content="(\d{4})-(\d{2})-(\d{2})', fetch(url))
    return date(*map(int, m.groups())) if m else None


def toEventDate(day: int, month: int, published: date) -> date:
    """Eerste voorkomen van dag+maand op of na de publicatiedatum."""
    for year in (published.year, published.year + 1):
        try:
            candidate = date(year, month, day)
        except ValueError:
            continue
        if candidate >= published:
            return candidate
    raise ValueError(f'geen datum voor {day}-{month} na {published}')


def parse_agenda(page: str) -> list[dict]:
    events = []
    for day, month_abbr, title, description in ITEM_RE.findall(page):
        month = MONTHS_ABBR.get(month_abbr.lower())
        link = re.search(r'href="(https?://[^"]+)"', description)
        if not month or not link:
            continue
        published = findPublishedDate(link.group(1))
        if not published:
            continue
        event_date = toEventDate(int(day), month, published)
        time_m = re.search(r'\b(\d{1,2})[.:](\d{2})\s*(?:-|–|tot)\s*\d{1,2}[.:]\d{2}\s*uur', toText(description))
        ev = {
            'title': toText(title).replace('*nieuw*', '').strip(), 'date': event_date.isoformat(), 'venue': VENUE,
            'city': 'Veenoord', 'province': 'Drenthe', 'url': link.group(1), 'source': SOURCE,
        }
        if time_m:
            ev['time'] = f'{int(time_m.group(1)):02d}:{time_m.group(2)}'
        events.append(ev)
    return events


def scrape(dry_run: bool = False) -> tuple[int, int]:
    try:
        all_events = [e for e in parse_agenda(fetch(AGENDA)) if e['date'] >= TODAY]
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in sorted(all_events, key=lambda e: e['date']):
            print(f"    [{ev['date']} {ev.get('time') or '?'}] {ev['title']}")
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
