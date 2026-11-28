"""
scrape_vanberesteyn.py — Theater vanBeresteyn (Veendam)

Gebruik:
    python scrape_vanberesteyn.py              # scrape, sla op in DB
    python scrape_vanberesteyn.py --dry-run    # toon events zonder op te slaan

Tot 2026-11-28 had deze bron GEEN script: de 98 events zijn op 2026-07-05 eenmalig
lokaal geladen en daarna nooit ververst (nieuwe en gewijzigde voorstellingen
kwamen er dus niet bij). Opgepakt met Michiel (punt 4 van de todo-lijst).

De programma-pagina is een Vue-app (`<the-program>`); de statische HTML is leeg. De
app doet een gewone GET (uit de thema-JS gehaald, geen login/cookie nodig):

    https://www.vanberesteyn.nl/wp-admin/admin-ajax.php?action=bs_get_events&page=N

met JSON `{page, found_posts, max_num_pages, data:[{id, url, title, intro, date,
time, genres, image, ...}], filters}`. `date` is tekst zoals "Za 28 nov '26"
(jaar als 2 cijfers), `time` "20:15". 24 events per pagina, tot `max_num_pages`.
Plain urllib, geen browser.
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

SOURCE   = 'vanberesteyn'
API_URL  = 'https://www.vanberesteyn.nl/wp-admin/admin-ajax.php?action=bs_get_events&page={page}'
PAGE_URL = 'https://www.vanberesteyn.nl/programma/'
VENUE    = 'Theater vanBeresteyn'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()

MONTHS = {'jan': 1, 'feb': 2, 'mrt': 3, 'apr': 4, 'mei': 5, 'jun': 6, 'jul': 7,
          'aug': 8, 'sep': 9, 'okt': 10, 'nov': 11, 'dec': 12}
DATE_PAT = re.compile(r"(\d{1,2})\s+([A-Za-z]{3})[a-z]*\.?\s+'?(\d{2,4})")
# Sitegenres die gen_uitjes.classify() onder een andere naam kent
GENRE_ALIAS = {'comedy': 'cabaret', 'kleinkunst': 'cabaret', 'jeugd': 'kinderen', 'familie': 'kinderen'}


def fetch_json(page: int) -> dict:
    req = urllib.request.Request(API_URL.format(page=page), headers={
        'User-Agent': UA, 'Referer': PAGE_URL, 'X-Requested-With': 'XMLHttpRequest'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return json.loads(r.read().decode('utf-8', errors='replace'))


def parse_date(text: str) -> str | None:
    """"Za 28 nov '26" -> '2026-11-28'"""
    m = DATE_PAT.search(text or '')
    if not m or m.group(2).lower() not in MONTHS:
        return None
    year = int(m.group(3))
    year += 2000 if year < 100 else 0
    try:
        return date(year, MONTHS[m.group(2).lower()], int(m.group(1))).isoformat()
    except ValueError:
        return None


def build_events(items: list[dict]) -> list[dict]:
    events = []
    for it in items:
        iso = parse_date(it.get('date', ''))
        title = htmllib.unescape(it.get('title', '')).strip()
        if not iso or not title or iso < TODAY:
            continue
        ev = {
            'title':    title,
            'date':     iso,
            'time':     it.get('time') or None,
            'venue':    VENUE,
            'city':     'Veendam',
            'province': 'Groningen',
            'url':      it.get('url') or PAGE_URL,
            'source':   SOURCE,
        }
        intro = htmllib.unescape(it.get('intro', '') or '').strip()
        if intro:
            ev['subtitle'] = intro
        genres = [GENRE_ALIAS.get(g.lower(), g.lower()) for g in (it.get('genres') or []) if isinstance(g, str)]
        if genres:
            ev['cats'] = genres
        events.append(ev)
    return events


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    try:
        first = fetch_json(1)
        items = list(first.get('data') or [])
        for page in range(2, int(first.get('max_num_pages') or 1) + 1):
            items += fetch_json(page).get('data') or []
        if not items:
            raise RuntimeError('geen events in het antwoord van bs_get_events (structuur gewijzigd?)')
        all_events = build_events(items)
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in sorted(all_events, key=lambda e: (e['date'], e['time'] or '')):
            print(f"    [{ev['date']} {ev['time'] or '?'}] {ev['title']}  {ev.get('cats', '')}")
        print(f"\nDry-run: {found} events gevonden (niets opgeslagen)")
        return found, 0

    if unchanged(SOURCE, all_events):
        log_scrape(SOURCE, found, 0, notes='ongewijzigd sinds vorige run, geskipt')
        print(f"✓ Klaar: {found} gevonden, geen wijzigingen sinds vorige run (geskipt)")
        return found, 0

    added = 0
    for ev in all_events:
        if insert_event(ev):
            added += 1
    log_scrape(SOURCE, found, added)
    print(f"✓ Klaar: {found} gevonden, {added} nieuw in DB")
    return found, added


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()

    print(f"Scraping Theater vanBeresteyn [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
