"""
scrape_museumheerenveen.py — Museum Heerenveen: tentoonstellingen

Gebruik:
    python scrape_museumheerenveen.py              # scrape, sla op in DB
    python scrape_museumheerenveen.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. Webflow-site (museumheerenveen.frl; museumheerenveen.nl stuurt hierheen). robots.txt is leeg/200.
`/zien-en-doen` toont alleen korte datums zonder jaar ('17 nov'), maar elke detailpagina begint met een volledige datum
('18 oktober 2026') direct onder het menu, gevolgd door de titel. Die datum nemen we als startdatum. Een einddatum staat alleen
als de pagina 'tot en met D maand JJJJ' schrijft (Reiny Bourgonje); anders blijft er een start zonder einde.
Pagina's zonder datumregel (vaste opstellingen als '475 jaar Heerenveen', Kunstkabinet, Zilverkabinet) zijn permanent en
vallen af. De zomer-expositie 'Frysk II' (Museum Belvédère te gast, zomer 2027) heeft nog geen datums en komt dus nog niet mee.
Een pagina krijgt cats ['expositie'] alleen als er 'tentoonstelling' of 'expositie' in de tekst staat.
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

SOURCE   = 'museumheerenveen'
BASE_URL = 'https://www.museumheerenveen.frl'
VENUE    = 'Museum Heerenveen, Heerenveen'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()
PAUSE_S  = 1.1
MONTHS = {'januari': 1, 'februari': 2, 'maart': 3, 'april': 4, 'mei': 5, 'juni': 6, 'juli': 7, 'augustus': 8,
          'september': 9, 'oktober': 10, 'november': 11, 'december': 12}
DATE_RE = r'(\d{1,2}) (' + '|'.join(MONTHS) + r') (\d{4})'


def http(path: str) -> str:
    req = urllib.request.Request(BASE_URL + path, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def toLines(page: str) -> list[str]:
    page = re.sub(r'<(script|style|nav|header|footer)\b.*?</\1>', '', page, flags=re.S)
    page = re.sub(r'<(?:br|/p|/h\d|/div|/li|/span)\b[^>]*>', '\n', page)
    page = re.sub(r'<[^>]+>', '', page)
    return [re.sub(r'[\s‍]+', ' ', htmllib.unescape(l)).strip() for l in page.split('\n') if l.strip('‍ \t\r')]


def toIso(match: tuple) -> str:
    return date(int(match[2]), MONTHS[match[1]], int(match[0])).isoformat()


def parse_exhibition(lines: list[str], path: str) -> dict | None:
    """Detailpagina -> event, of None zonder datumregel direct boven de titel."""
    for k, line in enumerate(lines[:8]):
        if re.fullmatch(DATE_RE, line.lower()) and k + 1 < len(lines):
            start, title = toIso(re.findall(DATE_RE, line.lower())[0]), lines[k + 1]
            break
    else:
        return None
    text = ' '.join(lines)
    end_match = re.search(r'(?:tot en met|t/m) ' + DATE_RE, text.lower())
    end = toIso(re.findall(DATE_RE, end_match.group(0))[0]) if end_match else None
    if (end or start) < TODAY:
        return None
    ev = {'title': title, 'date': start, 'venue': VENUE, 'city': 'Heerenveen', 'province': 'Friesland',
          'url': BASE_URL + path, 'source': SOURCE}
    if end and end != start:
        ev['date_end'] = end
    if re.search(r'tentoonstelling|expositie', text, re.I):
        ev['cats'] = ['expositie']
    return ev


def fetch_events() -> list[dict]:
    index = http('/zien-en-doen')
    paths = sorted(set(re.findall(r'href="(/zien-en-doen/[^"#?]+)"', index)))
    if not paths:
        raise RuntimeError('geen detailpagina\'s onder /zien-en-doen (structuur gewijzigd?)')
    events = []
    for path in paths:
        time.sleep(PAUSE_S)
        ev = parse_exhibition(toLines(http(path)), path)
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
            end_txt = f" t/m {ev['date_end']}" if ev.get('date_end') else ''
            print(f"    [{ev['date']}{end_txt}] {ev['title']}  {ev.get('cats', '')}  {ev['url']}")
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
