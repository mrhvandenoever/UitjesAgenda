"""
scrape_expohalassen.py — Expo Hal Assen (Assen): beurzen, markten en publieksevenementen

Gebruik:
    python scrape_expohalassen.py              # scrape, sla op in DB
    python scrape_expohalassen.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-29 (tip Michiel). `https://expohalassen.nl/agenda` is server-gerenderd (Astro): per maand een
`<section class="agenda__month">` met `<article class="card">`-kaarten. Elke kaart heeft een `<time datetime="JJJJ-MM-DD">` met de
startdatum en een leesbare tekst met het jaar ('27 november t/m 29 november 2026'), waaruit de einddatum komt. Er staat geen
aanvangstijd op de kaart (die staat op de detailpagina; enrich_times.py vult hem zo nodig aan). De pagina toont ook net
voorbije evenementen van deze maand; die vallen weg op datum. robots.txt: alles toegestaan behalve de zoekpagina. Eén verzoek per run.
"""

import argparse
import html as htmllib
import re
import urllib.request
from datetime import date

from events_db import delete_stale, init_db, insert_event, log_scrape
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE   = 'expohalassen'
BASE_URL = 'https://expohalassen.nl'
URL      = f'{BASE_URL}/agenda'
VENUE    = 'Expo Hal Assen, Assen'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()
MONTHS   = {'januari': 1, 'februari': 2, 'maart': 3, 'april': 4, 'mei': 5, 'juni': 6, 'juli': 7, 'augustus': 8,
            'september': 9, 'oktober': 10, 'november': 11, 'december': 12}
END_PAT  = re.compile(r't/m\s+(\d{1,2})\s+([a-z]+)\s+(\d{4})', re.I)


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def text_of(fragment: str) -> str:
    return re.sub(r'\s+', ' ', htmllib.unescape(re.sub(r'<[^>]+>', ' ', fragment))).strip()


def parse_cards(page: str) -> list[dict]:
    events = []
    for card in re.findall(r'<article class="card".*?</article>', page, re.S):
        href = re.search(r'href="([^"]+)"', card)
        start = re.search(r'<time[^>]*datetime="(\d{4}-\d{2}-\d{2})"[^>]*>(.*?)</time>', card, re.S)
        title = re.search(r'class="card__title"[^>]*>(.*?)</h\d>', card, re.S)
        if not (href and start and title):
            continue
        end_iso = None
        m = END_PAT.search(text_of(start.group(2)))
        if m and MONTHS.get(m.group(2).lower()):
            try:
                end_iso = date(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1))).isoformat()
            except ValueError:
                end_iso = None
        ev = {'title': text_of(title.group(1)), 'date': start.group(1), 'url': BASE_URL + href.group(1),
              'venue': VENUE, 'city': 'Assen', 'province': 'Drenthe', 'source': SOURCE}
        if end_iso and end_iso > ev['date']:
            ev['date_end'] = end_iso
        events.append(ev)
    return events


def build_events(page: str) -> list[dict]:
    events = [e for e in parse_cards(page) if (e.get('date_end') or e['date']) >= TODAY]
    if not events:
        raise RuntimeError('geen evenementen gevonden (site-structuur gewijzigd?)')
    return events


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    try:
        all_events = build_events(fetch(URL))
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in all_events:
            end_txt = f" t/m {ev['date_end']}" if ev.get('date_end') else ''
            print(f"    [{ev['date']}{end_txt}] {ev['title']}")
        print(f"\nDry-run: {found} events gevonden (niets opgeslagen)")
        return found, 0

    delete_stale(SOURCE, all_events)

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
    args = parser.parse_args()

    print(f"Scraping Expo Hal Assen [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
