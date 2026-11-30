"""
scrape_paradiso.py — Paradiso (Amsterdam) via publieke routes, zonder browser en zonder de GraphQL-API

Gebruik:
    python scrape_paradiso.py              # scrape, sla op in DB
    python scrape_paradiso.py --dry-run    # toon events zonder op te slaan

HERBOUWD 2026-11-30 na het derde blind-experiment (een agent zocht een route naar het VOLLEDIGE programma zonder iets te gebruiken dat niet
voor ons bedoeld is). Voorheen: Playwright op één landingspagina met maximaal 100 concerten tot 1 februari 2027 (102 events). Nu:
  A. 22 landingspagina's (hoofdagenda, eigen zalen, genres), elk met tot 100 events als `listItems` in de Next.js-flightdata; de unie levert
     ~380 events. Locatiepagina's laten `location` weg: dan is de pagina de locatie.
  B. `sitemap.xml` -> 31 `event_N.xml` met alle event-url's (ook verleden, zonder datum). Wat niet in A zit, halen we per nacht (hoogstens
     MAX_DETAILS) op via de detailpagina (JSON-LD `startDate`; de cijfers zijn UTC met een onjuist +01:00-label, we rekenen terug naar
     Europe/Amsterdam); resultaat in de tabel `paradiso_detail`, zodat een volgende nacht alleen nieuwe id's ophaalt. Nieuwste id eerst.
NIET gebruikt: de GraphQL-API met een bearer-token uit de publieke JS-bundle (niet aan ons uitgegeven) en nl.ra.co (HTTP 403 bot-controle).
Het programma is daarmee nog niet gegarandeerd volledig (schatting: 60 tot 100 events, vooral na februari 2027, staan in sitemap-id's die
nog niet zijn opgehaald); elke nacht komt er een deel bij. Daarom GEEN `delete_stale` bij deze bron.
Jaar: chronologie binnen elke lijst met weekdag-controle (eerste jaar >= vandaag waarin de weekdag klopt), of uit JSON-LD. Status staat bij een
event in plaats van de tijd ('Uitverkocht', 'Wachtlijst', 'Afgelast', 'Uitgesteld'): geannuleerd en uitgesteld worden overgeslagen,
uitverkocht komt als '(UITVERKOCHT)' achter de titel.
"""

import argparse
import datetime
import json
import re
import time
import urllib.request
import urllib.robotparser
from zoneinfo import ZoneInfo

from events_db import get_conn, init_db, insert_event, log_scrape
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE   = 'paradiso'
BASE_URL = 'https://www.paradiso.nl'
VENUE    = 'Paradiso, Amsterdam'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
PAUSE_S  = 1.1
MAX_DETAILS = 120
TIME_BUDGET_S = 400    # de runner stopt een scraper na 600 s (quarantaine); 2026-11-30 gebeurde dat met 120 detailpagina's van enkele seconden elk
START    = time.time()
MIN_ID   = 2780000
TODAY    = datetime.date.today()

LANDING_PAGES = [
    '/landing/concertagenda-paradiso/2069817', '/landing/programma-in-tolhuistuin/689946',
    '/landing/paradiso-presenteert-in-bitterzoet/687639', '/landing/paradiso-presenteert-in-cinetol/687829',
    '/landing/paradiso-presenteert-in-de-duif/687948', '/landing/paradiso-presenteert-in-het-zonnehuis/687993',
    '/landing/paradiso-presenteert-in-de-vondelkerk/688040', '/landing/club-paradiso/689595',
    '/landing/popconcerten-in-paradiso/690539', '/landing/rock-in-paradiso/689762', '/landing/punk-noise-in-paradiso/689675',
    '/landing/elektronische-muziek-in-paradiso/1080596', '/landing/soul-jazz-funk-in-paradiso/689925',
    '/landing/afro-latin-reggae-dancehall-in-paradiso/689967', '/landing/singer-songwriters-in-paradiso/689637',
    '/landing/indie-en-alternative-concerten-van-paradiso-in-amsterdam/651876',
    '/landing/blues-country-roots-en-americana-in-paradiso/689568', '/landing/klassiek-in-paradiso/689648',
    '/landing/lgbtq-programmas-in-paradiso/689659', '/landing/programmas-voor-kinderen-in-paradiso/689540',
    '/landing/roots-in-paradiso/2519562', '/landing/swana/2926569',
]
# Pagina's van een eigen locatie: de items bevatten daar geen `location`.
PAGE_VENUES = {
    '/landing/programma-in-tolhuistuin/689946': 'Tolhuistuin', '/landing/paradiso-presenteert-in-bitterzoet/687639': 'Bitterzoet',
    '/landing/paradiso-presenteert-in-cinetol/687829': 'Cinetol', '/landing/paradiso-presenteert-in-de-duif/687948': 'De Duif',
    '/landing/paradiso-presenteert-in-het-zonnehuis/687993': 'Zonnehuis', '/landing/paradiso-presenteert-in-de-vondelkerk/688040': 'Vondelkerk',
}
MONTHS = {'jan': 1, 'feb': 2, 'mrt': 3, 'apr': 4, 'mei': 5, 'jun': 6, 'jul': 7, 'aug': 8, 'sep': 9, 'okt': 10, 'nov': 11, 'dec': 12}
WEEKDAYS = {'ma': 0, 'di': 1, 'wo': 2, 'do': 3, 'vr': 4, 'za': 5, 'zo': 6}
STATUS_BY_LABEL = {'uitverkocht': 'uitverkocht', 'wachtlijst': 'uitverkocht', 'afgelast': 'geannuleerd',
                   'uitgesteld': 'uitgesteld', 'locatie gewijzigd': 'locatie gewijzigd'}


class Http:
    """Beleefde client: robots.txt, 1 verzoek per seconde."""

    def __init__(self):
        self.last = 0.0
        self.robots = urllib.robotparser.RobotFileParser()
        self.robots.parse(self.get(BASE_URL + '/robots.txt').splitlines())

    def get(self, url: str) -> str:
        if not url.endswith('/robots.txt') and not self.robots.can_fetch(UA, url):
            raise PermissionError('robots.txt verbiedt ' + url)
        wait = PAUSE_S - (time.time() - self.last)
        if wait > 0:
            time.sleep(wait)
        req = urllib.request.Request(url, headers={'User-Agent': UA})
        with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as r:
            body = r.read().decode('utf-8', errors='replace')
        self.last = time.time()
        return body


def parse_flight(page: str) -> str:
    parts = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', page, re.S)
    return json.loads('"' + ''.join(parts) + '"')


def parse_list_items(flight: str) -> list[list[dict]]:
    decoder = json.JSONDecoder()
    return [decoder.raw_decode(flight[m.end():])[0] for m in re.finditer(r'"listItems":', flight)]


def to_date(label: str, ref: datetime.date) -> datetime.date | None:
    """'ma 30 nov' -> datum: eerste jaar >= ref waarin de weekdag klopt."""
    weekday, day, month = label.split()
    for year in (ref.year, ref.year + 1, ref.year + 2):
        try:
            candidate = datetime.date(year, MONTHS[month], int(day))
        except (ValueError, KeyError):
            continue
        if candidate >= ref and candidate.weekday() == WEEKDAYS[weekday]:
            return candidate
    return None


def parse_slice(page: str, page_venue: str = '') -> tuple[list[dict], int]:
    events, unreadable = [], 0
    for items in parse_list_items(parse_flight(page)):
        ref = TODAY
        for item in items:
            try:
                day = to_date(item['date'], ref)
            except ValueError:
                day = None
            if day is None:
                unreadable += 1
                continue
            ref = day
            location = item.get('location')
            label = str(item['startTime'])
            is_time = re.fullmatch(r'\d\d:\d\d', label) is not None
            events.append({
                'id': str(item['id']), 'title': item['title'], 'date': day.isoformat(), 'time': label if is_time else '',
                'venue': location['title'] if isinstance(location, dict) else page_venue,
                'url': f"{BASE_URL}/{item['uri']}", 'status': '' if is_time else STATUS_BY_LABEL.get(label.lower(), label.lower()),
            })
    return events, unreadable


def parse_detail(page: str) -> dict | None:
    """JSON-LD Event. De cijfers in startDate zijn UTC met een onjuist +01:00-label."""
    for m in re.finditer(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', page, re.S):
        try:
            data = json.loads(m.group(1))
        except ValueError:
            continue
        if data.get('@type') != 'Event':
            continue
        utc = datetime.datetime.fromisoformat(data['startDate'][:19]).replace(tzinfo=datetime.timezone.utc)
        local = utc.astimezone(ZoneInfo('Europe/Amsterdam'))
        status = ''
        if 'Cancelled' in data.get('eventStatus', ''):
            status = 'geannuleerd'
        elif 'Postponed' in data.get('eventStatus', ''):
            status = 'uitgesteld'
        elif 'SoldOut' in data.get('offers', {}).get('availability', ''):
            status = 'uitverkocht'
        return {'title': data['name'], 'date': local.date().isoformat(), 'time': local.strftime('%H:%M'),
                'venue': (data.get('location') or {}).get('name', ''), 'url': data['url'], 'status': status}
    return None


def fetch_sitemap_ids(http: Http) -> dict[str, str]:
    ids = {}
    index = http.get(BASE_URL + '/sitemap.xml')
    for sitemap in re.findall(r'<loc>(%s/sitemap/event_\d+\.xml)</loc>' % re.escape(BASE_URL), index):
        for url, event_id in re.findall(r'<loc>(%s/programma/[^<]+/(\d+))</loc>' % re.escape(BASE_URL), http.get(sitemap)):
            ids[event_id] = url
    return ids


def load_cache(conn) -> dict:
    conn.execute('CREATE TABLE IF NOT EXISTS paradiso_detail (id TEXT PRIMARY KEY, payload TEXT)')
    return {r['id']: json.loads(r['payload']) for r in conn.execute('SELECT id, payload FROM paradiso_detail')}


def collect_events(http: Http, cache: dict, conn, save_cache: bool) -> tuple[list[dict], int, int]:
    events, unreadable_total = {}, 0
    for path in LANDING_PAGES:
        found, unreadable = parse_slice(http.get(BASE_URL + path), PAGE_VENUES.get(path, ''))
        unreadable_total += unreadable
        for ev in found:
            known = events.setdefault(ev['id'], ev)
            if not known['venue']:
                known['venue'] = ev['venue']
    sitemap_ids = fetch_sitemap_ids(http)
    todo = sorted((i for i in sitemap_ids if i not in events and i not in cache and int(i) >= MIN_ID), key=int, reverse=True)
    fetched = 0
    for event_id in todo[:MAX_DETAILS]:
        if time.time() - START > TIME_BUDGET_S:
            break
        detail = parse_detail(http.get(sitemap_ids[event_id]))
        cache[event_id] = detail
        if save_cache:
            conn.execute('INSERT OR REPLACE INTO paradiso_detail VALUES (?,?)', (event_id, json.dumps(detail, ensure_ascii=False)))
            conn.commit()
        fetched += 1
    for event_id, detail in cache.items():
        if detail and event_id not in events:
            events[event_id] = dict(detail, id=event_id)
    for event_id, ev in events.items():
        if not ev['time'] and cache.get(event_id):
            ev['time'] = cache[event_id]['time']
    return list(events.values()), fetched, len(todo) - fetched


def build_events(raw: list[dict]) -> list[dict]:
    out = []
    for ev in raw:
        if ev['date'] < TODAY.isoformat() or ev['status'] in ('geannuleerd', 'uitgesteld'):
            continue
        venue = f"{ev['venue']}, Amsterdam" if ev['venue'] else VENUE
        out.append({'title': ev['title'].replace('\ufffd', '').strip() + (' (UITVERKOCHT)' if ev['status'] == 'uitverkocht' else ''),
                    'date': ev['date'], 'time': ev['time'] or None, 'venue': venue, 'url': ev['url'], 'source': SOURCE})
    return sorted(out, key=lambda e: (e['date'], e['time'] or '', e['title']))


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    try:
        conn = get_conn()
        cache = load_cache(conn)
        raw, fetched, unchecked = collect_events(Http(), cache, conn, save_cache=not dry_run)
        conn.close()
        all_events = build_events(raw)
        if not all_events:
            raise RuntimeError('geen events gevonden (site-structuur gewijzigd?)')
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0
    print(f"  {len(all_events)} events; {fetched} detailpagina's opgehaald, {unchecked} sitemap-id's nog niet gecontroleerd")

    found = len(all_events)
    if dry_run:
        for ev in all_events:
            print(f"    [{ev['date']} {ev['time'] or '?'}] {ev['title']} @ {ev['venue']}")
        print(f"\nDry-run: {found} events gevonden (niets opgeslagen)")
        return found, 0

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

    print(f"Scraping Paradiso (publieke routes, plain urllib) [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
