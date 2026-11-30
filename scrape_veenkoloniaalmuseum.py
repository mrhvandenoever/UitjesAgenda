"""
scrape_veenkoloniaalmuseum.py — Veenkoloniaal Museum (Veendam): tentoonstellingen

Gebruik:
    python scrape_veenkoloniaalmuseum.py              # scrape, sla op in DB
    python scrape_veenkoloniaalmuseum.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. Server-rendered lijst op `/tentoonstellingen-en-activiteiten/tentoonstellingen`: per tentoonstelling een
`object-date` ('27 september 2026 t/m 29 maart 2027' of '18 april t/m 3 oktober 2027': dan staat het jaar alleen bij de einddatum
en geldt dat voor het begin ook, tenzij het begin dan na het einde valt) en een titel met detailpagina-link. Volledigheid: de filter-
teller op de pagina ('Tijdelijk 5') moet gelijk zijn aan het aantal tentoonstellingslinks; de scraper meldt het verschil.
De pagina `/activiteiten` geeft nu 'Er zijn geen resultaten gevonden'; zodra daar activiteiten komen moet dat een eigen stap worden.

robots.txt: Crawl-Delay: 3 (nageleefd: één verzoek per run, een tweede zou 3 s wachten) en /site/, /cms/ e.d. verboden (niet gebruikt).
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

SOURCE   = 'veenkoloniaalmuseum'
BASE_URL = 'https://www.veenkoloniaalmuseum.nl'
LIST_URL = BASE_URL + '/tentoonstellingen-en-activiteiten/tentoonstellingen'
VENUE    = 'Veenkoloniaal Museum, Veendam'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()

MONTHS = {m: i for i, m in enumerate(
    ['januari', 'februari', 'maart', 'april', 'mei', 'juni', 'juli', 'augustus', 'september', 'oktober', 'november',
     'december'], 1)}


def http(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def clean(text: str) -> str:
    return htmllib.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', text or ''))).strip()


def parse_range(text: str) -> tuple[str, str] | None:
    """'27 september 2026 t/m 29 maart 2027' of '18 april t/m 3 oktober 2027' -> (begin, einde)."""
    m = re.search(r'(\d{1,2})\s+([a-z]+)(?:\s+(\d{4}))?\s+t/m\s+(\d{1,2})\s+([a-z]+)\s+(\d{4})', text.lower())
    if not m or m.group(2) not in MONTHS or m.group(5) not in MONTHS:
        return None
    end = date(int(m.group(6)), MONTHS[m.group(5)], int(m.group(4)))
    start_year = int(m.group(3) or end.year)
    start = date(start_year, MONTHS[m.group(2)], int(m.group(1)))
    if not m.group(3) and start > end:
        start = start.replace(year=start.year - 1)
    return start.isoformat(), end.isoformat()


def fetch_events() -> list[dict]:
    page = http(LIST_URL)
    events, links = [], set()
    for m in re.finditer(r'<span class="object-date">(.*?)</span>.*?<a href="(/tentoonstellingen-en-activiteiten/tentoonstellingen/'
                         r'\d+/[a-z0-9-]+)" rel="detail">(.*?)</a>', page, re.S):
        links.add(m.group(2))
        rng = parse_range(clean(m.group(1)))
        if not rng or rng[1] < TODAY:
            continue
        events.append({
            'title': clean(m.group(3)), 'date': rng[0], 'date_end': rng[1], 'venue': VENUE, 'city': 'Veendam',
            'province': 'Groningen', 'url': BASE_URL + m.group(2), 'source': SOURCE, 'cats': ['expositie'],
        })
    counter = re.search(r'Tijdelijk\s*(\d+)', clean(page))
    if not links:
        raise RuntimeError('geen tentoonstellingen op de lijstpagina (structuur gewijzigd?)')
    if counter and int(counter.group(1)) != len(links):
        print(f"  LET OP: filterteller zegt {counter.group(1)} tijdelijke tentoonstellingen, {len(links)} links gevonden")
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
            print(f"    [{ev['date']} t/m {ev['date_end']}] {ev['title']}  {ev.get('cats', '')}")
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
