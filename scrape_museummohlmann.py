"""
scrape_museummohlmann.py — Museum Møhlmann (Appingedam): lopende en aankomende expositie

Gebruik:
    python scrape_museummohlmann.py              # scrape, sla op in DB
    python scrape_museummohlmann.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. WordPress (Divi). Het museum heeft per moment één expositie in een groot overzicht; `/expositie-overzicht/actueel/`
en `/expositie-overzicht/aankomend/` tonen die als één detailpagina met titel (h2) en 'Duur expositie: 11 oktober t/m 20 december
2026' (jaar alleen bij het einde, zie parse_range). Is er niets gepland, dan heeft de pagina geen 'Duur expositie' en geeft de scraper
niets terug (op 2026-11-30 was 'aankomend' leeg: geen datum van een volgende expositie gepubliceerd; in het archief
staan eerdere 'Winterstop'-pagina's). Het archief (`/expositie-overzicht/archief/`, 100+ oude exposities) hebben we gebruikt om de datumvormen te controleren, niet
voor de scraper. Niet-datumvormen ('Voorlopig komen te vervallen', '1998') geven geen event.
robots.txt: alles toegestaan behalve woocommerce-mappen, geen Crawl-delay.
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

SOURCE   = 'museummohlmann'
BASE_URL = 'https://www.museummohlmann.nl'
PAGES    = [BASE_URL + '/expositie-overzicht/actueel/', BASE_URL + '/expositie-overzicht/aankomend/']
VENUE    = 'Museum Møhlmann, Appingedam'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()
PAUSE_S  = 1.1

MONTHS = {m: i for i, m in enumerate(
    ['januari', 'februari', 'maart', 'april', 'mei', 'juni', 'juli', 'augustus', 'september', 'oktober', 'november',
     'december'], 1)}


def http(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def clean(text: str, limit: int = 200) -> str | None:
    t = htmllib.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', text or ''))).strip()
    if not t:
        return None
    return t if len(t) <= limit else t[:limit].rsplit(' ', 1)[0].rstrip(',.;:') + '…'


def parse_range(text: str) -> tuple[str, str] | None:
    """'11 oktober t/m 20 december 2026' of '18 december 2023 t/m 2 april 2024' -> (begin, einde)."""
    m = re.search(r'(\d{1,2})\s+([a-z]+)(?:\s+(\d{4}))?\s+t/m\s+(\d{1,2})\s+([a-z]+)\s+(\d{4})', text.lower())
    if not m or m.group(2) not in MONTHS or m.group(5) not in MONTHS:
        return None
    end = date(int(m.group(6)), MONTHS[m.group(5)], int(m.group(4)))
    start = date(int(m.group(3) or end.year), MONTHS[m.group(2)], int(m.group(1)))
    if not m.group(3) and start > end:
        start = start.replace(year=start.year - 1)
    return start.isoformat(), end.isoformat()


def parse_page(page: str, url: str) -> dict | None:
    duur = re.search(r'Duur expositie:</strong><br />(.*?)<', page, re.S)
    title = re.search(r'<h2[^>]*>(.*?)</h2>', page, re.S)
    rng = parse_range(clean(duur.group(1))) if duur else None
    if not (rng and title) or rng[1] < TODAY:
        return None
    return {
        'title': clean(title.group(1)), 'date': rng[0], 'date_end': rng[1], 'venue': VENUE, 'city': 'Appingedam',
        'province': 'Groningen', 'url': url, 'source': SOURCE, 'cats': ['expositie'],
    }


def fetch_events() -> list[dict]:
    events = []
    for i, url in enumerate(PAGES):
        if i:
            time.sleep(PAUSE_S)
        ev = parse_page(http(url), url)
        if ev:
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
