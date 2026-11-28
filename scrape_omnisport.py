"""
scrape_omnisport.py — Omnisport Apeldoorn (evenementenagenda)

Gebruik:
    python scrape_omnisport.py              # scrape, sla op in DB
    python scrape_omnisport.py --dry-run    # toon events zonder op te slaan

Gevonden via overleg.md punt 5 ("nationale sportteams" — Michiel wees op de
oefeninterlands van de volleybal-Oranje-teams; Omnisport Apeldoorn is een
vaste VNL-speelstad). In plaats van een scraper voor de nationale bonden zelf
(bleek geen bruikbare/scrapebare bron te hebben, zie overleg.md) wordt de
VENUE gevolgd: gewoon de hele agenda van Omnisport meenemen, ongeacht sport.

HERBOUWD 2026-11-28 (overleg.md punt 26): omnisport.nl is in nov 2026
herbouwd. Twee dingen veranderden:
  1. De agenda staat nu op `/agenda/` (was `/agenda-omnisport/`, nu 404) en
     de site sluit de verbinding voor een User-Agent met 'bot' erin — vandaar
     een eerlijke UA zonder dat woord (keuze Michiel; geen browser nabootsen).
  2. Nieuwe opbouw, server-rendered, alle events in één page-load: per
     maand een `<div class="container agenda__month" id="november-2026">`,
     daarin per event `<a href=... class="event">` met `event__date`
     ("28 november"), een `<h3>`-titel en `event__txt` ("17:30 - Sportevenement").
     Een meerdaags event staat op ELKE dag opnieuw in de lijst (met een
     'Meerdere data'-dropdown); die herhalingen worden hier weer samengevoegd
     (aaneengesloten dagen -> 1 event met date_end).
"""

import urllib.request
import re
import html as htmllib
import argparse
from datetime import date, timedelta
from events_db import insert_event, log_scrape, init_db
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE      = 'omnisport'
BASE_URL    = 'https://omnisport.nl'
LISTING_URL = f'{BASE_URL}/agenda/'
VENUE       = 'Omnisport Apeldoorn'
CITY        = 'Apeldoorn'
PROVINCE    = 'Gelderland'
TODAY       = date.today().isoformat()

MONTHS_NL = {
    'januari': 1, 'februari': 2, 'maart': 3, 'april': 4, 'mei': 5, 'juni': 6,
    'juli': 7, 'augustus': 8, 'september': 9, 'oktober': 10, 'november': 11, 'december': 12,
}

MONTH_PAT = re.compile(r'<div class="container agenda__month" id="([a-z]+)-(\d{4})"')
EVENT_PAT = re.compile(
    r'<a href="([^"]+)" title="[^"]*" class="event">.*?'
    r'<span class="event__date[^"]*">\s*(\d{1,2})\s+([a-z]+)\s*</span>.*?'
    r'<h3>([^<]+)</h3>.*?'
    r'<span class="event__txt">\s*([^<]*?)\s*</span>',
    re.S,
)
TXT_PAT = re.compile(r'^(\d{1,2}:\d{2})?\s*-?\s*(.*)$')


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={
        # Eerlijke UA zonder het woord 'bot' (keuze Michiel 2026-11-28, overleg
        # punt 26): omnisport.nl sluit de verbinding voor UA's met 'bot' erin
        # (sinds 26 nov). Geen browser nabootsen -- we blijven herkenbaar.
        'User-Agent': 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)',
        'Accept-Language': 'nl-NL,nl;q=0.9',
    })
    with urllib.request.urlopen(req, timeout=20, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def parse_occurrences(html: str) -> list[dict]:
    """Eén dict per vermelding in de lijst (een meerdaags event komt meermaals voor)."""
    months = [(m.start(), int(m.group(2))) for m in MONTH_PAT.finditer(html)]
    if not months:
        raise ValueError('geen agenda__month-blokken gevonden (site-structuur gewijzigd?)')
    occurrences = []
    for m in EVENT_PAT.finditer(html):
        href, day, month_word, title, txt = m.groups()
        year = [y for pos, y in months if pos < m.start()][-1]
        month = MONTHS_NL.get(month_word.lower())
        if not month:
            continue
        try:
            iso = date(year, month, int(day)).isoformat()
        except ValueError:
            continue
        time_txt, category = TXT_PAT.match(htmllib.unescape(txt)).groups()
        occurrences.append({
            'key':      href.split('?')[0],     # zelfde event, andere dag -> zelfde pad
            'url':      href,
            'title':    htmllib.unescape(title).strip(),
            'date':     iso,
            'time':     time_txt or None,
            'category': (category or '').strip().lower(),
        })
    return occurrences


def build_events(occurrences: list[dict]) -> list[dict]:
    """Voeg herhalingen van hetzelfde event samen tot reeksen aaneengesloten dagen."""
    by_key: dict[str, list[dict]] = {}
    for occ in occurrences:
        by_key.setdefault(occ['key'], []).append(occ)

    events = []
    for occs in by_key.values():
        occs.sort(key=lambda o: o['date'])
        runs: list[list[dict]] = []
        for occ in occs:
            if runs and date.fromisoformat(runs[-1][-1]['date']) + timedelta(days=1) == date.fromisoformat(occ['date']):
                runs[-1].append(occ)
            elif runs and runs[-1][-1]['date'] == occ['date']:
                continue                         # dubbele vermelding, zelfde dag
            else:
                runs.append([occ])
        for run in runs:
            first, last = run[0], run[-1]
            if last['date'] < TODAY:
                continue
            ev = {
                'title':    first['title'],
                'date':     first['date'],
                'time':     first['time'],
                'venue':    VENUE,
                'city':     CITY,
                'province': PROVINCE,
                'source':   SOURCE,
                'url':      first['url'] if first['url'].startswith('http') else BASE_URL + first['url'],
            }
            if first['category'] in ('sportevenement', 'sport evenement', 'training'):
                ev['cats'] = ['sport']
            if last['date'] != first['date']:
                ev['date_end'] = last['date']
            events.append(ev)
    return events


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()

    try:
        html = fetch(LISTING_URL)
        all_events = build_events(parse_occurrences(html))
    except Exception as e:
        print(f"  FOUT bij listingpagina: {e}")
        return 0, 0

    found = len(all_events)

    if dry_run:
        for ev in sorted(all_events, key=lambda e: e['date']):
            end_txt = f" t/m {ev['date_end']}" if ev.get('date_end') else ''
            print(f"    [{ev['date']}{end_txt}] {ev['time'] or '     '} {ev['title']}")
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

    print(f"Scraping omnisport.nl [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
