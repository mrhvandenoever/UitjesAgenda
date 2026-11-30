"""
scrape_museumjanning.py — Museum Janning (Nieuw-Schoonebeek): evenementen

Gebruik:
    python scrape_museumjanning.py              # scrape, sla op in DB
    python scrape_museumjanning.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. WordPress. `/zien-doen/` toont tegels (`<a class="... blogitem" href=...>`); een tegel met een datumlabel
in de hoek ("12 dec '26", dag, maandafkorting en jaar met twee cijfers) is een evenement, tegels met 'Ontdek' of 'Overzicht'
zijn nieuws en onderzoek zonder datum en worden overgeslagen. Kleine bron: nu 1 evenement (Winterse kerstmarkt), maar het museum
organiseert ook lezingen en escaperoom-avonden die hier verschijnen zodra ze een datum hebben.
Het museum heeft geen vaste tentoonstellingen met datum (collectie plus een onderzoek naar een kruizencollectie, 'op weg naar een
tentoonstelling'). robots.txt: alleen /wp-admin/ verboden.
"""

import argparse
import html as htmllib
import re
import urllib.request
from datetime import date

from events_db import insert_event, log_scrape, init_db
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE   = 'museumjanning'
BASE_URL = 'https://museumjanning.nl'
LISTING  = BASE_URL + '/zien-doen/'
VENUE    = 'Museum Janning, Nieuw-Schoonebeek'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()

MONTHS_ABBR = {'jan': 1, 'feb': 2, 'mrt': 3, 'apr': 4, 'mei': 5, 'jun': 6, 'jul': 7, 'aug': 8, 'sep': 9, 'okt': 10,
               'nov': 11, 'dec': 12}
TILE_RE = re.compile(
    r'<a class="[^"]*blogitem"[^>]*href="([^"]+)".*?'
    r'>\s*(\d{1,2})\s+([a-z]{3})\s+\'(\d{2})\s*</div>.*?'
    r'<strong[^>]*>(.*?)</strong>\s*<p>(.*?)</p>', re.S | re.I)


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def toText(fragment: str) -> str:
    return htmllib.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', fragment))).strip()


def parse_listing(page: str) -> list[dict]:
    events = []
    for tile in re.split(r'(?=<a class="[^"]*blogitem")', page)[1:]:
        m = TILE_RE.match(tile)
        if not m:
            continue
        url, day, month_abbr, year2, title, blurb = m.groups()
        month = MONTHS_ABBR.get(month_abbr.lower())
        if not month:
            continue
        iso = date(2000 + int(year2), month, int(day)).isoformat()
        if iso < TODAY:
            continue
        events.append({
            'title': toText(title), 'date': iso, 'venue': VENUE, 'city': 'Nieuw-Schoonebeek', 'province': 'Drenthe',
            'url': url, 'source': SOURCE, 'subtitle': toText(blurb).rstrip('…').strip() or None,
        })
    return events


def scrape(dry_run: bool = False) -> tuple[int, int]:
    try:
        all_events = parse_listing(fetch(LISTING))
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in sorted(all_events, key=lambda e: e['date']):
            print(f"    [{ev['date']}] {ev['title']}")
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
