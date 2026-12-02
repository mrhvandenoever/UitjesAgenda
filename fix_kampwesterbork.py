"""
scrape_kampwesterbork.py — Herinneringscentrum Kamp Westerbork (Hooghalen): tentoonstellingen, rondleidingen en lezingen

Gebruik:
    python scrape_kampwesterbork.py              # scrape, sla op in DB
    python scrape_kampwesterbork.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. Geen JSON-LD en geen lijst met alle activiteiten: `/zien-en-doen` toont maar een selectie. De sitemap noemt
alle detailpagina's onder `/zien-en-doen/` (26 stuks, ook afgelopen); die lopen we langs. Elke detailpagina heeft een regel
'Datum ...' met altijd dag, maand en jaar:
  - 'D maand JJJJ tot en met D maand JJJJ'  -> één event met datumbereik
  - 'D maand JJJJ D maand JJJJ ...'         -> losse datums, elk een eigen event (themarondleidingen)
  - 'Dagelijks' / 'Elke laatste zondag van de maand' -> geen concrete datum, overgeslagen (de losse ooggetuigenlezingen hebben wel
    een eigen pagina per maand zodra die bekend is)
Tentoonstellingen (cats expositie) zijn de pagina's die ook op `/museum` staan (wisseltentoonstelling en Port-a-cabin).
robots.txt: alleen /studio/ en /api/ verboden.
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

SOURCE   = 'kampwesterbork'
BASE_URL = 'https://www.kampwesterbork.nl'
VENUE    = 'Herinneringscentrum Kamp Westerbork, Hooghalen'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()
PAUSE_S  = 1.1

MONTHS_NL = {'januari': 1, 'februari': 2, 'maart': 3, 'april': 4, 'mei': 5, 'juni': 6, 'juli': 7,
             'augustus': 8, 'september': 9, 'oktober': 10, 'november': 11, 'december': 12}
DATE_RE = re.compile(r'(\d{1,2})\s+(' + '|'.join(MONTHS_NL) + r')\s+(\d{4})')

_last_request = 0.0


def fetch(url: str) -> str:
    global _last_request
    wait = PAUSE_S - (time.time() - _last_request)
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        body = r.read().decode('utf-8', errors='replace')
    _last_request = time.time()
    return body


def toText(page: str) -> str:
    page = re.sub(r'<(script|style)[^>]*>.*?</\1>', ' ', page, flags=re.S)
    return htmllib.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', page))).strip()


def toIso(match: tuple[str, str, str]) -> str:
    day, month, year = match
    return date(int(year), MONTHS_NL[month], int(day)).isoformat()


def find_detail_urls() -> list[str]:
    sitemap = fetch(BASE_URL + '/sitemap.xml')
    return [u for u in re.findall(r'<loc>([^<]+)</loc>', sitemap) if '/zien-en-doen/' in u and '/en/' not in u]


def find_exhibition_urls() -> set[str]:
    museum = fetch(BASE_URL + '/museum')
    return {BASE_URL + p for p in re.findall(r'href="(/zien-en-doen/[^"#]+)"', museum)}


def parse_page(url: str, page: str, exhibitions: set[str]) -> list[dict]:
    title_m = re.search(r'<title>(.*?)</title>', page, re.S)
    text = toText(page)
    datum_m = re.search(r'\bDatum (.*?) Locatie\b', text)
    if not title_m or not datum_m:
        return []
    title = re.sub(r'\s*-\s*Kamp Westerbork\s*$', '', htmllib.unescape(title_m.group(1)).strip())
    dates = [toIso(m) for m in DATE_RE.findall(datum_m.group(1))]
    base = {'title': title, 'venue': VENUE, 'city': 'Hooghalen', 'province': 'Drenthe', 'url': url, 'source': SOURCE}
    if url in exhibitions:
        base['cats'] = ['expositie']
    if 'tot en met' in datum_m.group(1) and len(dates) == 2:
        return [{**base, 'date': dates[0], 'date_end': dates[1]}] if dates[1] >= TODAY else []
    return [{**base, 'date': d} for d in dates if d >= TODAY]


def scrape(dry_run: bool = False) -> tuple[int, int]:
    try:
        exhibitions = find_exhibition_urls()
        all_events = []
        for url in find_detail_urls():
            all_events += parse_page(url, fetch(url), exhibitions)
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in sorted(all_events, key=lambda e: e['date']):
            end_txt = f" t/m {ev['date_end']}" if ev.get('date_end') else ''
            print(f"    [{ev['date']}{end_txt}] {ev['title']}  {ev.get('cats', '')}")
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
