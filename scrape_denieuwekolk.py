"""
scrape_denieuwekolk.py — De Nieuwe Kolk (Assen): theater, plus eenmalige films en bieb-activiteiten

Gebruik:
    python scrape_denieuwekolk.py              # scrape, sla op in DB
    python scrape_denieuwekolk.py --dry-run    # toon events zonder op te slaan

De agenda is server-gerenderd HTML (Phoenix/HTMX), domein denieuwekolk.nl (NIET nieuwekolk.nl). De eerste pagina toont alles tot eind
december; daarna volgt een 'meer laden'-fragment (`hx-get` / `data-load-url`) dat naar het volgende verwijst, tot die link ontbreekt. Per
dag-groep (`id="day-YYYY-MM-DD"`) staat per productie een `<article>`. Geen detailpagina's nodig (~14 verzoeken, eerlijke UA volstaat).

Eerdere versie haalde per maand alleen het eerste fragment (`?load_from=`) en kreeg 84 van ~350 events; het blind-nabouwexperiment
(2026-11-29) volgde de keten en vond alles. Tijd staat in de aria-label van de bestelknop ('Bestel tickets voor X, zondag 29 november 13:10').

Scope (Michiel 2026-11-29): theater altijd. Film (/bios/) alleen als een titel precies één keer vertoond wordt (een film als eenmalig
evenement); het gewone bioscoopprogramma komt later in een eigen bioscoop-overzicht. Bieb (/bieb/) alleen activiteiten: geen
dienstverlening (taalcafé, adviesplein, digitaal spreekuur, oefentafel) en geen wekelijks terugkerend aanbod (titel meer dan twee keer).
"""

import argparse
import html as htmllib
import re
import time
import urllib.request
from datetime import date, timedelta

from events_db import delete_stale, init_db, insert_event, log_scrape
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE   = 'denieuwekolk.nl'
DOMAIN   = 'https://denieuwekolk.nl'
START    = '/agenda'
VENUE    = 'De Nieuwe Kolk, Assen'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
MAX_REQUESTS = 40
PAUSE_S  = 1.1
TODAY    = date.today().isoformat()

# Dienstverlening van de bibliotheek: geen uitje, ook niet als de titel maar één keer voorkomt
BIEB_SERVICE = re.compile(r'taalcaf|adviesplein|spreekuur|taalhuis|oefentafel|praathuis|digi(?:handig|veiliger|vitaler|d)|klik\s*&\s*tik|'
                          r'basisvaardigheden|schrijfcaf|inloop|schuldhulp|cursus', re.I)
BIEB_MAX_REPEATS = 2


def fetch(path: str) -> str:
    req = urllib.request.Request(DOMAIN + path, headers={'User-Agent': UA, 'HX-Request': 'true'})
    with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def parse_articles(page: str) -> list[tuple]:
    """(dag, url-pad, titel, [tijden]) uit één pagina."""
    rows = []
    parts = re.split(r'<div id="day-(\d{4}-\d\d-\d\d)"', page)
    for i in range(1, len(parts), 2):
        day, body = parts[i], parts[i + 1]
        for art in re.findall(r'<article.*?</article>', body, flags=re.S):
            link = re.search(r'href="(/(?:bios|theater|bieb)/agenda/[^"/#]+)"', art)
            title = re.search(r'<h3[^>]*>(.*?)</h3>', art, flags=re.S)
            if not (link and title):
                continue
            times = re.findall(r'aria-label="Bestel tickets voor [^"]*? (\d{1,2}:\d\d)"', art)
            rows.append((day, link.group(1), htmllib.unescape(re.sub(r'<[^>]+>', ' ', title.group(1))).strip(), sorted(set(times))))
    return rows


def fetch_rows() -> list[tuple]:
    rows, path, seen_paths = [], START, set()
    while path and path not in seen_paths and len(seen_paths) < MAX_REQUESTS:
        if seen_paths:
            time.sleep(PAUSE_S)
        seen_paths.add(path)
        page = fetch(path)
        rows += parse_articles(page)
        nxt = re.search(r'(?:data-load-url|hx-get)="(/agenda\?_dnk_fragment=agenda[^"]*)"', page)
        path = htmllib.unescape(nxt.group(1)) if nxt else None
    if not rows:
        raise RuntimeError('geen events gevonden (site-structuur gewijzigd?)')
    return rows


def is_wanted(section: str, title: str, days_of_title: int) -> bool:
    if section == 'theater':
        return True
    if section == 'bios':
        return days_of_title == 1                       # een film als eenmalig evenement
    return not BIEB_SERVICE.search(title) and days_of_title <= BIEB_MAX_REPEATS


def build_events(rows: list[tuple]) -> list[dict]:
    """Eén event per (url, dag), met vroegste tijd; aaneengesloten dagen zonder tijd (expositie) samengevoegd tot een bereik."""
    per = {}
    for day, path, title, times in rows:
        if day >= TODAY and (path, day) not in per:
            per[(path, day)] = {'section': path.split('/')[1], 'title': title, 'date': day,
                                'time': times[0] if times else None, 'path': path}
    days_of = {}
    for (path, day) in per:
        days_of.setdefault(path, set()).add(day)

    events, last = [], {}
    for e in sorted(per.values(), key=lambda e: (e['date'], e['time'] or '', e['title'])):
        if not is_wanted(e['section'], e['title'], len(days_of[e['path']])):
            continue
        prev = last.get(e['path'])
        if e['time'] is None and prev and prev['time'] is None and \
                date.fromisoformat(e['date']) - date.fromisoformat(prev.get('date_end', prev['date'])) == timedelta(days=1):
            prev['date_end'] = e['date']
            continue
        ev = {'title': e['title'], 'date': e['date'], 'time': e['time'], 'venue': VENUE,
              'url': DOMAIN + e['path'], 'source': SOURCE}
        if e['section'] == 'bios':
            ev['cats'] = ['film']
        events.append(ev)
        last[e['path']] = ev
    return events


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    try:
        all_events = build_events(fetch_rows())
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in all_events:
            end_txt = f" t/m {ev['date_end']}" if ev.get('date_end') else ''
            print(f"    [{ev['date']}{end_txt} {ev['time'] or '?'}] {ev['title']}  ({ev['url'].split('/')[3]})")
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

    print(f"Scraping De Nieuwe Kolk [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
