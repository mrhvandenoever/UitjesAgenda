"""
scrape_museummartena.py — Museum Martena (Franeker): tentoonstellingen 'Nu te zien' en 'Verwacht'

Gebruik:
    python scrape_museummartena.py              # scrape, sla op in DB
    python scrape_museummartena.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. robots.txt: `Crawl-Delay: 3` (we wachten 3,5 s tussen de twee verzoeken); /cms, /site, /index.php e.d. zijn
verboden, de tentoonstellingenpagina's niet. Eén tentoonstelling per pagina: onder 'Lees voor' staan titel en ondertitel,
daarna een zin met de periode.

Alleen periodes met jaartal in beide datums tellen ('Van 19 december 2026 t/m 27 juni 2027'). 'Nu te zien' noemt nu
'Menonitas is van 17 oktober t/m 6 december te zien' zonder jaar; daar verzinnen we geen jaar voor, dus die expositie ontbreekt
(loopt t/m 6 december). De activiteitenpagina (`/activiteiten`) geeft '20 november Verhalenavond ...' ook zonder jaar en is
daarom niet gebruikt.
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

SOURCE   = 'museummartena'
BASE_URL = 'https://www.museummartena.nl'
PAGES    = ['/tentoonstellingen/nu-te-zien', '/tentoonstellingen/verwacht']
VENUE    = 'Museum Martena, Franeker'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()
PAUSE_S  = 3.5  # robots.txt: Crawl-Delay 3
MONTHS = {'januari': 1, 'februari': 2, 'maart': 3, 'april': 4, 'mei': 5, 'juni': 6, 'juli': 7, 'augustus': 8,
          'september': 9, 'oktober': 10, 'november': 11, 'december': 12}
DATE_RE = r'(\d{1,2}) (' + '|'.join(MONTHS) + r') (\d{4})'
PERIOD_RE = re.compile(r'(?:van )?' + DATE_RE + r' t/m ' + DATE_RE, re.I)


def http(path: str) -> str:
    req = urllib.request.Request(BASE_URL + path, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def toLines(page: str) -> list[str]:
    page = re.sub(r'<(script|style)\b.*?</\1>', '', page, flags=re.S)
    page = re.sub(r'<(?:br|/p|/div|/li|/h\d|/span)\b[^>]*>', '\n', page)
    page = re.sub(r'<[^>]+>', '', page)
    return [re.sub(r'\s+', ' ', htmllib.unescape(l)).strip() for l in page.split('\n') if l.strip()]


def toIso(day: str, month: str, year: str) -> str:
    return date(int(year), MONTHS[month.lower()], int(day)).isoformat()


def parse_exhibition(lines: list[str], url: str) -> dict | None:
    """Regels na 'Lees voor': titel (+ ondertitel), dan een regel met een volledige periode."""
    if 'Lees voor' not in lines:
        return None
    body = lines[lines.index('Lees voor') + 1:]
    for k, line in enumerate(body[:4]):
        m = PERIOD_RE.search(line)
        if m and k >= 1:
            title = ' – '.join(body[:k]).replace(' | ', ' – ')
            ev = {'title': title, 'date': toIso(*m.group(1, 2, 3)), 'date_end': toIso(*m.group(4, 5, 6)), 'venue': VENUE,
                  'city': 'Franeker', 'province': 'Friesland', 'url': url, 'source': SOURCE, 'cats': ['expositie']}
            return ev if ev['date_end'] >= TODAY else None
    return None


def fetch_events() -> list[dict]:
    events = []
    for k, path in enumerate(PAGES):
        if k:
            time.sleep(PAUSE_S)
        ev = parse_exhibition(toLines(http(path)), BASE_URL + path)
        if ev:
            events.append(ev)
    return sorted(events, key=lambda e: e['date'])


def scrape(dry_run: bool = False) -> tuple[int, int]:
    try:
        all_events = fetch_events()
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in all_events:
            print(f"    [{ev['date']} t/m {ev['date_end']}] {ev['title']}  {ev.get('cats', '')}  {ev['url']}")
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
