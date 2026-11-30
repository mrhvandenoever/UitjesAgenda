"""
scrape_museumdokkum.py — Museum Dokkum: wisselexpositie

Gebruik:
    python scrape_museumdokkum.py              # scrape, sla op in DB
    python scrape_museumdokkum.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. robots.txt: `User-agent: *` / `Disallow:` (alles toegestaan). Het museum heeft geen agenda ('Er zijn op
dit moment geen geplande activiteiten'), alleen een rubriek Exposities met vaste opstellingen (Bonifatius, Zilvercollectie,
Textiel, ...) en één pagina `/exposities/wisselexpositie/` met een zin als 'Van 18 september 2026 t/m 2 januari 2027 is de
expositie Keerpunt van kunstcollectief KOMM ...'. Alleen die zin leveren we als event; de vaste opstellingen hebben geen datum.
Let op: de homepage noemt als einddatum 4 januari 2027, de detailpagina 2 januari 2027; we nemen de detailpagina.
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

SOURCE   = 'museumdokkum'
URL      = 'https://www.museumdokkum.nl/exposities/wisselexpositie/'
VENUE    = 'Museum Dokkum, Dokkum'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()
MONTHS = {'januari': 1, 'februari': 2, 'maart': 3, 'april': 4, 'mei': 5, 'juni': 6, 'juli': 7, 'augustus': 8,
          'september': 9, 'oktober': 10, 'november': 11, 'december': 12}
DATE_RE = r'(\d{1,2}) (' + '|'.join(MONTHS) + r') (\d{4})'
SENTENCE_RE = re.compile(r'Van ' + DATE_RE + r' t/m ' + DATE_RE + r' is de (?:expositie|tentoonstelling) (.+?) (?:van|door|met) ([^.]*)', re.I)


def http(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def parse_exhibition(page: str) -> dict | None:
    text = re.sub(r'\s+', ' ', htmllib.unescape(re.sub(r'<[^>]+>', ' ', page)))
    m = SENTENCE_RE.search(text)
    if not m:
        return None
    start = date(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1))).isoformat()
    end = date(int(m.group(6)), MONTHS[m.group(5).lower()], int(m.group(4))).isoformat()
    return {'title': m.group(7).strip(), 'date': start, 'date_end': end, 'subtitle': m.group(8).strip()[:120]}


def fetch_events() -> list[dict]:
    found = parse_exhibition(http(URL))
    if not found:
        raise RuntimeError('geen "Van ... t/m ... is de expositie ..."-zin op de wisselexpositie-pagina (tekst gewijzigd, of geen wisselexpositie?)')
    if found['date_end'] < TODAY:
        return []
    return [{**found, 'venue': VENUE, 'city': 'Dokkum', 'province': 'Friesland', 'url': URL, 'source': SOURCE,
             'cats': ['expositie']}]


def scrape(dry_run: bool = False) -> tuple[int, int]:
    try:
        all_events = fetch_events()
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in all_events:
            print(f"    [{ev['date']} t/m {ev['date_end']}] {ev['title']}  {ev.get('cats', '')}  ({ev['subtitle']})")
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
