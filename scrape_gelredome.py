"""
scrape_gelredome.py — GelreDome (Arnhem) via de server-gerenderde agenda, zonder browser

Gebruik:
    python scrape_gelredome.py              # scrape, sla op in DB
    python scrape_gelredome.py --dry-run    # toon events zonder op te slaan

HERBOUWD 2026-11-30 na het derde blind-experiment. `/agenda` is server-gerenderde Webflow-HTML met alle 24 komende evenementen op één
pagina (titel, dag, maand EN jaar, detail-url); de eerdere Playwright-versie volgde een client-side paginering en miste daardoor 10 van
de 24 (o.a. Monster Jam, Nachtwacht Rave of the Year, Oranje Fonds 25 jaar). De detailpagina geeft de aanvangstijd ('Aanvang') en de status
(rode labels 'Uitverkocht' / 'Geannuleerd' / 'Afgelast'). Eén verzoek voor de lijst plus één per evenement (~25), 1 verzoek per seconde.
Agenda is een mix van Vitesse-thuiswedstrijden en concerten/evenementen. Jaar komt uit de bron, niet uit een raadregel. Geannuleerd wordt
overgeslagen, uitverkocht komt als '(UITVERKOCHT)' achter de titel. Meerdaagse evenementen staan op de site als losse dagen.
Volledigheidscheck door de agent: alle 24 lijstitems staan in sitemap.xml, en van 34 toekomstig ogende sitemap-adressen die niet in de
lijst staan had er geen een datum vanaf vandaag.
"""

import argparse
import html as html_lib
import re
import time
import urllib.error
import urllib.request
from datetime import date

from events_db import delete_stale, init_db, insert_event, log_scrape
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE    = 'gelredome'
BASE_URL  = 'https://www.gelredome.nl'
START_URL = f'{BASE_URL}/agenda'
VENUE     = 'GelreDome, Arnhem'
UA        = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY     = date.today().isoformat()
PAUSE_S   = 1.05
MAX_DETAILS = 60

MONTHS = {'januari': 1, 'februari': 2, 'maart': 3, 'april': 4, 'mei': 5, 'juni': 6, 'juli': 7, 'augustus': 8,
          'september': 9, 'oktober': 10, 'november': 11, 'december': 12}


def fetch(url: str) -> str | None:
    """Pagina, of None bij 404. Een 403/429/503 (mogelijke bot-controle) stopt de run: niet omzeilen."""
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    try:
        with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as r:
            return r.read().decode('utf-8', errors='replace')
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def parse_date(block: str) -> str | None:
    m = re.search(r'<div class="label"><div>(\d{1,2})</div><div class="date-transl">([^<]+)</div><div>(\d{4})</div></div>', block)
    month = MONTHS.get(m.group(2).strip().lower()) if m else None
    if not m or not month:
        return None
    try:
        return date(int(m.group(3)), month, int(m.group(1))).isoformat()
    except ValueError:
        return None


def parse_list(page: str) -> list[dict]:
    cards = re.split(r'<div id="w-node-[^"]*" role="listitem" class="card-overview-item w-dyn-item">', page)[1:]
    out = []
    for c in cards:
        title = re.search(r'cards-overview-heading[^>]*>([^<]*)<', c)
        href = re.search(r'href="(/evenement/[^"]+)"', c)
        if title and href:
            out.append({'title': html_lib.unescape(title.group(1)).strip(), 'path': href.group(1), 'date': parse_date(c)})
    return out


def parse_detail(page: str) -> dict:
    """Aanvangstijd, datum en status van een detailpagina (alleen zichtbare rode labels tellen)."""
    reds = [m.group(2).strip().lower() for m in re.finditer(r'<div class="label is-red( w-condition-invisible)?"><div[^>]*>([^<]*)</div>', page) if not m.group(1)]
    status = None
    if any('geannuleerd' in t or 'afgelast' in t for t in reds):
        status = 'geannuleerd'
    elif any('uitverkocht' in t and '%' not in t for t in reds):
        status = 'uitverkocht'
    times = {}
    for m in re.finditer(r'<div class="text-weight-bold( w-condition-invisible)?">([^<]*(?:<sup>[^<]*</sup>)?)</div><div(?: class="[^"]*")?>([^<]*)</div>', page):
        label, value = re.sub(r'<[^>]+>', '', m.group(2)).strip().lower(), m.group(3).strip()
        if not m.group(1) and re.fullmatch(r'\d{1,2}:\d{2}', value):
            times[label] = value.zfill(5)
    return {'date': parse_date(page), 'time': times.get('aanvang'), 'status': status}


def build_events(items: list[dict], details: dict) -> list[dict]:
    events = []
    for item in items:
        d = details.get(item['path']) or {'date': None, 'time': None, 'status': None}
        day = item['date'] or d['date']
        if not day or day < TODAY or d['status'] == 'geannuleerd':
            continue
        events.append({
            'title': item['title'] + (' (UITVERKOCHT)' if d['status'] == 'uitverkocht' else ''), 'date': day, 'time': d['time'],
            'venue': VENUE, 'url': BASE_URL + item['path'], 'source': SOURCE,
        })
    return events


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    try:
        page = fetch(START_URL)
        if page is None:
            raise RuntimeError('agenda niet gevonden (404)')
        items = parse_list(page)
        if not items:
            raise RuntimeError('geen evenementen gevonden (site-structuur gewijzigd?)')
        details = {}
        for item in items[:MAX_DETAILS]:
            time.sleep(PAUSE_S)
            detail_page = fetch(BASE_URL + item['path'])
            if detail_page:
                details[item['path']] = parse_detail(detail_page)
        all_events = build_events(items, details)
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in all_events:
            print(f"    [{ev['date']} {ev['time'] or '?'}] {ev['title']}")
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

    print(f"Scraping GelreDome (plain urllib) [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
