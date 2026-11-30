"""
scrape_museumnienoord.py — Museum Nienoord (Leek): tentoonstellingen en activiteiten van het museum zelf

Gebruik:
    python scrape_museumnienoord.py              # scrape, sla op in DB
    python scrape_museumnienoord.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. Niet te verwarren met `scrape_nienoord.py` (Podium Nienoord, concerten in het park, bron 'podiumnienoordleek').
Kunstpunt Groningen kent van dit museum alleen de vaste presentaties (tot 2030) en 'PaperPaper'; de lopende expositie van Geert Jan
Jansen en de Wintertuin stonden op 2026-11-30 nergens in events.db.
WordPress + The Events Calendar. `/activiteitenagenda/` (lijstweergave) bevat een JSON-LD-array met alle komende events (`startDate`/
`endDate` met jaar; de tijdzone-aanduiding '+00:00' is onjuist, de lokale tijd staat er wel goed in, dus we nemen de tekst zoals hij is).
De pagina meldt zelf 'N evenementen gevonden'; dat aantal wordt met de JSON-LD vergeleken. De 'volgende'-knop is nu uitgeschakeld; zou
hij actief worden dan waarschuwt de scraper, omdat paginering hier niet getest kon worden.
robots.txt: alles toegestaan behalve /site/wp-admin/, geen Crawl-delay.
"""

import argparse
import html as htmllib
import json
import re
import urllib.request
from datetime import date

from events_db import insert_event, log_scrape, init_db
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE   = 'museumnienoord'
BASE_URL = 'https://museumnienoord.nl'
LIST_URL = BASE_URL + '/activiteitenagenda/'
VENUE    = 'Museum Nienoord, Leek'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()


def http(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def clean(text: str, limit: int = 180) -> str | None:
    t = htmllib.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', htmllib.unescape(text or '')))).strip()
    if not t:
        return None
    return t if len(t) <= limit else t[:limit].rsplit(' ', 1)[0].rstrip(',.;:') + '…'


def parse_events(page: str) -> list[dict]:
    out = []
    for block in re.findall(r'<script[^>]*ld\+json[^>]*>(.*?)</script>', page, re.S | re.I):
        try:
            data = json.loads(block)
        except ValueError:
            continue
        for d in data if isinstance(data, list) else [data]:
            if isinstance(d, dict) and d.get('@type') == 'Event' and d.get('startDate'):
                out.append(d)
    return out


def fetch_events() -> list[dict]:
    page = http(LIST_URL)
    found = parse_events(page)
    counter = re.search(r'(\d+)\s+evenementen? gevonden', page)
    if counter and int(counter.group(1)) != len(found):
        print(f"  LET OP: pagina meldt {counter.group(1)} evenementen, JSON-LD bevat er {len(found)}")
    if re.search(r'tribe-events-c-nav__next\s(?![^>]*disabled)[^>]*>', page):
        print("  LET OP: de 'volgende'-knop is actief; paginering is niet geimplementeerd")
    if not found and not counter:
        raise RuntimeError('geen JSON-LD-events en geen teller op de agendapagina (structuur gewijzigd?)')

    events = []
    for d in found:
        start, end = str(d['startDate']), str(d.get('endDate') or d['startDate'])
        if end[:10] < TODAY:
            continue
        title = clean(d.get('name'), 200)
        ev = {'title': title, 'date': start[:10], 'time': start[11:16] if start[11:16] not in ('', '00:00') else None,
              'venue': VENUE, 'city': 'Leek', 'province': 'Groningen', 'url': d.get('url') or LIST_URL, 'source': SOURCE,
              'subtitle': clean(d.get('description'))}
        if end[:10] != start[:10]:
            ev['date_end'] = end[:10]
        if re.search(r'\bexpositie\b|\btentoonstelling\b', title or '', re.I):
            ev['cats'] = ['expositie']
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
            end_txt = f" t/m {ev['date_end']}" if ev.get('date_end') else ''
            print(f"    [{ev['date']}{end_txt} {ev['time'] or '?'}] {ev['title']}  {ev.get('cats', '')}")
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
