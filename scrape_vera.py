"""
scrape_vera.py — Vera (Groningen) via de eigen admin-ajax-lijst, zonder browser

Gebruik:
    python scrape_vera.py              # scrape, sla op in DB
    python scrape_vera.py --dry-run    # toon events zonder op te slaan

Route (blind-nabouwexperiment 2026-11-29, de agent vond dit zonder onze code te zien):
de programma-pagina toont de eerste 20 events, de rest laadt de site zelf met een GET op
`admin-ajax.php?action=renderProgramme&category=all&page=N&perpage=20` (HTML-fragmenten).
Pagina's tot de eerste lege; de pagina noemt het aantal in `data-total`. Eerdere
conclusie (2026-08-15) dat dit alleen met Playwright kon, klopte niet: een GET met een
gewone User-Agent werkt. Dus plain urllib met een eerlijke UA, 3 tot 4 verzoeken.

Datum in het Engels ("Saturday 15 August"), zonder jaar. De lijst is chronologisch: het
jaar telt op zodra de maand terugspringt. Een eerste event dat net voorbij is (gisteren)
blijft dit jaar (zie ARCHITECTURE.md, jaar bij dag+maand-bronnen).
Tijd staat in `<div class="schedule">` ("doors: 19:30 | start: 20:30"): start, anders doors.
`pretitle` ("SOLD OUT", "... PRESENTS") hoort niet bij titel of datum.
"""

import argparse
import html as html_lib
import re
import time
import urllib.request
from datetime import date

from events_db import delete_stale, init_db, insert_event, log_scrape
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE = 'vera'
URL    = 'https://www.vera-groningen.nl/programma/'
AJAX   = ('https://www.vera-groningen.nl/wp/wp-admin/admin-ajax.php'
          '?action=renderProgramme&category=all&page={page}&perpage=20&search=')
VENUE  = 'Vera, Groningen'
UA     = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
MAX_PAGES = 15
TODAY  = date.today()

MONTHS = {m: i + 1 for i, m in enumerate(
    'january february march april may june july august september october november december'.split())}
MONTHS.update({m: i + 1 for i, m in enumerate(
    'januari februari maart april mei juni juli augustus september oktober november december'.split())})


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'en,nl;q=0.8'})
    with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def clean(s: str) -> str:
    return re.sub(r'\s+', ' ', html_lib.unescape(re.sub(r'<[^>]+>', ' ', s))).strip()


def parse_cards(page: str) -> list[dict]:
    cards = []
    for block in page.split('event-wrapper')[1:]:
        link = re.search(r'class="event-link[^"]*"\s+href="([^"]+)"', block)
        day = re.search(r'<div class="date">(.*?)</div>', block, re.S)
        title = (re.search(r'<h3 class="artist[^"]*">(.*?)<sup', block, re.S)
                 or re.search(r'<h3 class="artist[^"]*">(.*?)</h3>', block, re.S))
        schedule = re.search(r'<div class="schedule">(.*?)</div>', block, re.S)
        if not (link and day and title):
            continue
        cards.append({
            'url': html_lib.unescape(link.group(1)),
            'date_txt': clean(re.sub(r'<h4.*?</h4>', '', day.group(1), flags=re.S)),
            'title': clean(title.group(1)),
            'schedule': clean(schedule.group(1)) if schedule else '',
        })
    return cards


def fetch_cards() -> list[dict]:
    first = fetch(URL)
    cards = parse_cards(first)
    if not cards:
        raise RuntimeError('geen events op de programma-pagina (site-structuur gewijzigd?)')
    for page in range(2, MAX_PAGES + 1):
        time.sleep(1.1)
        more = parse_cards(fetch(AJAX.format(page=page)))
        if not more:
            break
        cards += more
    return cards


def parse_time(schedule: str) -> str | None:
    m = re.search(r'start:\s*(\d{1,2}[:.]\d{2})', schedule) or re.search(r'doors:\s*(\d{1,2}[:.]\d{2})', schedule)
    return m.group(1).replace('.', ':').zfill(5) if m else None


def build_events(cards: list[dict]) -> list[dict]:
    """Jaar uit de chronologische volgorde: begint dit jaar, telt op als de maand terugspringt."""
    events, seen, year, last_month = [], set(), TODAY.year, None
    for c in cards:
        m = re.search(r'(\d{1,2})\s+([A-Za-z]+)', c['date_txt'])
        if not m or m.group(2).lower() not in MONTHS:
            continue
        day, month = int(m.group(1)), MONTHS[m.group(2).lower()]
        if last_month is not None and month < last_month:
            year += 1
        last_month = month
        try:
            d = date(year, month, day)
        except ValueError:
            continue
        if d < TODAY or c['url'] in seen:
            continue
        seen.add(c['url'])
        ev = {'title': c['title'], 'date': d.isoformat(), 'venue': VENUE, 'url': c['url'], 'source': SOURCE}
        t = parse_time(c['schedule'])
        if t:
            ev['time'] = t
        events.append(ev)
    return events


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    try:
        all_events = build_events(fetch_cards())
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in all_events:
            print(f"    [{ev['date']} {ev.get('time', '?')}] {ev['title']}")
        print(f"\nDry-run: {found} events gevonden (niets opgeslagen)")
        return found, 0

    delete_stale(SOURCE, all_events)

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

    print(f"Scraping Vera (admin-ajax, plain urllib) [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
