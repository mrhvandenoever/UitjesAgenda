"""
scrape_gridgroningen.py — GRID Grafisch Museum Groningen: exposities en programma op wisselende locaties

Gebruik:
    python scrape_gridgroningen.py              # scrape, sla op in DB
    python scrape_gridgroningen.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. GRID heeft sinds 2023 geen eigen gebouw meer en toont zijn exposities in andere musea (nu: 'Puin Hoop' in het
Universiteitsmuseum, 'De Best Verzorgde Boeken' in het Groninger Museum). Dat maakt GRID de enige bron met de volledige looptijd van
'Puin Hoop' (15 augustus 2026 tot en met 31 januari 2027); rug.nl noemt alleen 'T/m' (zie SCRAPERS.md, scrape_universiteitsmuseum).
Squarespace-site, server-rendered. Twee pagina's:
  `/alle-exposities`  per expositie: periode ('Van 15 augustus 2026 tot en met 31 januari 2027'), titel, locatie ('Universiteitsmuseum,
                      Groningen'); nieuwste bovenaan, oudere (tot 2024) eronder en die vallen af op einddatum;
  `/agenda`           koppen met daaronder een datumregel ('12 december 2026, 14.00 - 15.00, in het Universiteitsmuseum Groningen.').
Bewust overgeslagen: 'Elk weekend, tot en met ...' (terugkerend, geen begindatum) en regels zonder jaar. De Stadswandelingen noemen
'10 en 24 januari 2026' terwijl 'Puin Hoop' tot 31 januari 2027 loopt: waarschijnlijk een tikfout voor 2027, maar het jaar komt uit de
bron en staat dus in het verleden, dus overgeslagen (niet raden). Als GRID het corrigeert verschijnen ze vanzelf.
robots.txt: Squarespace-standaard (/config, /search, /api/ en query-parameters verboden: niet gebruikt), geen Crawl-delay.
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

SOURCE    = 'gridgroningen'
BASE_URL  = 'https://www.gridgroningen.nl'
EXPOS_URL = BASE_URL + '/alle-exposities'
AGENDA_URL = BASE_URL + '/agenda'
DEFAULT_VENUE = 'GRID Grafisch Museum, Groningen'
UA        = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY     = date.today().isoformat()
PAUSE_S   = 1.1

MONTHS = {m: i for i, m in enumerate(
    ['januari', 'februari', 'maart', 'april', 'mei', 'juni', 'juli', 'augustus', 'september', 'oktober', 'november',
     'december'], 1)}
WEEKDAY = r'(?:(?:maan|dins|woens|donder|vrij|zater|zon)dag\s+)?'
RANGE_RE = re.compile(r'(?:van\s+)?' + WEEKDAY + r'(\d{1,2})\s+([a-z]+)(?:\s+(\d{4}))?\s+tot en met\s+' + WEEKDAY
                      + r'(\d{1,2})\s+([a-z]+)\s+(\d{4})')
TWO_DAYS_RE = re.compile(r'(\d{1,2}) en (\d{1,2})\s+([a-z]+)\s+(\d{4})')
SINGLE_RE = re.compile(WEEKDAY + r'(\d{1,2})\s+([a-z]+)\s+(\d{4})')


def http(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def to_text(page: str) -> str:
    page = re.sub(r'<(script|style|svg|noscript)[^>]*>.*?</\1>', '', page, flags=re.S | re.I)
    t = htmllib.unescape(re.sub(r'<[^>]+>', '\n', page))
    return re.sub(r'\n\s*\n+', '\n', re.sub(r'[ \t]+', ' ', t))


def iso(day: str, month: str, year: str) -> str | None:
    m = MONTHS.get(month)
    return date(int(year), m, int(day)).isoformat() if m else None


def parse_dates(line: str) -> list[tuple[str, str | None]]:
    """Datumregel -> lijst (begin, einde of None). Leeg als er geen volledige datum met jaar in staat."""
    t = line.lower().strip()
    if t.startswith('elk '):
        return []
    m = RANGE_RE.match(t)
    if m:
        end = iso(m.group(4), m.group(5), m.group(6))
        start = iso(m.group(1), m.group(2), m.group(3) or m.group(6))
        return [(start, end)] if start and end else []
    m = TWO_DAYS_RE.match(t)
    if m:
        return [(iso(m.group(i), m.group(3), m.group(4)), None) for i in (1, 2)]
    m = SINGLE_RE.match(t)
    if m and iso(m.group(1), m.group(2), m.group(3)):
        return [(iso(m.group(1), m.group(2), m.group(3)), None)]
    return []


def find_venue(line: str) -> str | None:
    """'... in het Universiteitsmuseum Groningen.' -> 'Universiteitsmuseum, Groningen' (venue-vorm 'Naam, Plaats')."""
    m = re.search(r'(?<!\w)in (?:het |de )?([A-Z][^.,]*?)\.?\s*$', line.strip())
    if not m:
        return None
    name = m.group(1)
    return re.sub(r'\s+Groningen$', ', Groningen', name) if name.endswith(' Groningen') else name + ', Groningen'


def build(title: str, start: str, end: str | None, time_txt: str | None, venue: str | None, url: str, is_expo: bool) -> dict:
    ev = {'title': title, 'date': start, 'time': time_txt, 'venue': venue or DEFAULT_VENUE, 'city': 'Groningen',
          'province': 'Groningen', 'url': url, 'source': SOURCE}
    if end and end != start:
        ev['date_end'] = end
        if is_expo:
            ev['cats'] = ['expositie']
    return ev


def fetch_exhibitions() -> list[dict]:
    lines = [l.strip() for l in to_text(http(EXPOS_URL)).split('\n') if l.strip()]
    events = []
    for k, line in enumerate(lines[:-2]):
        dates = parse_dates(line)
        if len(dates) != 1 or not dates[0][1] or dates[0][1] < TODAY:
            continue
        place = lines[k + 2]
        events.append(build(lines[k + 1], dates[0][0], dates[0][1], None, place if ',' in place and len(place) < 60 else None,
                            EXPOS_URL, True))
    return events


def fetch_agenda() -> list[dict]:
    parts = re.split(r'<h[1-4][^>]*>(.*?)</h[1-4]>', http(AGENDA_URL), flags=re.S)
    events = []
    for k in range(1, len(parts) - 1, 2):
        title = re.sub(r'\s+', ' ', htmllib.unescape(re.sub(r'<[^>]+>', '', parts[k]))).strip()
        body = [l for l in to_text(parts[k + 1]).split('\n') if l.strip()]
        if title.lower() == 'agenda' or not body:
            continue
        t = re.search(r'(\d{1,2})\.(\d{2})', body[0])
        for start, end in parse_dates(body[0]):
            if (end or start) >= TODAY:
                events.append(build(title, start, end, f'{int(t.group(1)):02d}:{t.group(2)}' if t else None,
                                    find_venue(body[0]), AGENDA_URL, False))
    return events


def fetch_events() -> list[dict]:
    expos = fetch_exhibitions()
    time.sleep(PAUSE_S)
    seen, events = set(), []
    for ev in expos + fetch_agenda():       # exposities eerst: dezelfde expositie in de agenda valt dan weg
        key = (re.sub(r'\W+', '', ev['title'].lower()), ev['date'])
        if key not in seen:
            seen.add(key)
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
            print(f"    [{ev['date']}{end_txt} {ev['time'] or '?'}] {ev['title']} @ {ev['venue']}  {ev.get('cats', '')}")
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
