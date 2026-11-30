"""
scrape_storyworld.py — Storyworld (Forum Groningen): Spotlight-exposities

Gebruik:
    python scrape_storyworld.py              # scrape, sla op in DB
    python scrape_storyworld.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. Storyworld is het Nederlandse museum voor strips, animatie en games, gevestigd in Forum Groningen (de opvolger
van het gesloten Nederlands Stripmuseum). `forum.nl` levert Storyworld alleen als losse openingsdagen (80 rijen 'Storyworld'); de
tentoonstellingen met looptijd staan nergens in events.db.
De homepage toont het Spotlight-programma als links met een label: 'Nu te zien | Asjemenou!', 'Binnenkort | Michael Dudok de Wit',
'Geweest | ...'. Alleen 'Nu te zien' en 'Binnenkort' worden opgehaald; de detailpagina noemt de looptijd in lopende tekst
('van 27 juni 2026 t/m 17 januari 2027' of 'vanaf 23 januari 2027': dan is er alleen een begindatum, geen einde). Het jaar komt altijd
uit die tekst. Het label is de titel; de metabeschrijving staat in subtitle.
robots.txt: /views/, /mvc/, /stats/, /cgi-bin/, /test/, /controls/ verboden (niet gebruikt), geen Crawl-delay.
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

SOURCE   = 'storyworld'
BASE_URL = 'https://www.storyworld.nl'
VENUE    = 'Storyworld, Groningen'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()
PAUSE_S  = 1.1

MONTHS = {m: i for i, m in enumerate(
    ['januari', 'februari', 'maart', 'april', 'mei', 'juni', 'juli', 'augustus', 'september', 'oktober', 'november',
     'december'], 1)}
D = r'(\d{1,2})\s+([a-z]+)\s+(\d{4})'


def http(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def clean(text: str, limit: int = 200) -> str | None:
    t = htmllib.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', text or ''))).strip()
    if not t:
        return None
    return t if len(t) <= limit else t[:limit].rsplit(' ', 1)[0].rstrip(',.;:') + '…'


def iso(day: str, month: str, year: str) -> str | None:
    m = MONTHS.get(month)
    return date(int(year), m, int(day)).isoformat() if m else None


def parse_period(page: str) -> tuple[str, str | None] | None:
    """('van 27 juni 2026 t/m 17 januari 2027') of ('vanaf 23 januari 2027') -> (begin, einde of None)."""
    text = clean(re.sub(r'<(script|style)[^>]*>.*?</(?:script|style)>', '', page, flags=re.S), 100000).lower()
    m = re.search(D + r'\s+t/m\s+' + D, text)
    if m:
        start, end = iso(*m.group(1, 2, 3)), iso(*m.group(4, 5, 6))
        return (start, end) if start and end else None
    m = re.search(r'vanaf\s+' + D, text)
    if m and iso(*m.group(1, 2, 3)):
        return iso(*m.group(1, 2, 3)), None
    return None


def fetch_events() -> list[dict]:
    home = http(f'{BASE_URL}/')
    links = {}
    for m in re.finditer(r'<a[^>]+href="(https://www\.storyworld\.nl/nl/storyworld-spotlight/[^"]+)"[^>]*>(.*?)</a>', home, re.S):
        label = re.match(r'(Nu te zien|Binnenkort)\s*\|\s*(.+)', clean(m.group(2)) or '')
        if label:
            links.setdefault(m.group(1), label.group(2).strip())
    if not links:
        raise RuntimeError("geen 'Nu te zien'/'Binnenkort'-links op de homepage (structuur gewijzigd?)")
    events = []
    for url, title in links.items():
        time.sleep(PAUSE_S)
        page = http(url)
        period = parse_period(page)
        if not period or (period[1] or period[0]) < TODAY:
            print(f"  LET OP: geen bruikbare looptijd voor {title} ({url})")
            continue
        desc = re.search(r'<meta name="description" content="([^"]*)"', page)
        ev = {'title': title, 'date': period[0], 'venue': VENUE, 'city': 'Groningen', 'province': 'Groningen', 'url': url,
              'source': SOURCE, 'subtitle': clean(desc.group(1)) if desc else None, 'cats': ['expositie']}
        if period[1]:
            ev['date_end'] = period[1]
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
            end_txt = f" t/m {ev['date_end']}" if ev.get('date_end') else ' (alleen begindatum bekend)'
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
