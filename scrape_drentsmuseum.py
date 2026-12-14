"""
scrape_drentsmuseum.py — Drents Museum (Assen): tentoonstellingen en losse activiteiten

Gebruik:
    python scrape_drentsmuseum.py              # scrape, sla op in DB
    python scrape_drentsmuseum.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. Eerder stond deze bron als 'moeilijk' (pagina van 600 KB, geen JSON-LD). De pagina's zijn Vue-apps die
hun gegevens van de eigen publieke site-API halen (zelfde Craft-CMS-patroon als het Groninger Museum; `/api/` staat niet in robots.txt):

  /api/v1/exhibitions?type=now|upcoming   lijst met tekstdatum: "t/m 9 mei 2027", "17 april t/m 19 september 2027" of "Doorlopend"
  /api/v1/events?start=&end=              dag-voor-dag-agenda: per datum de lopende tentoonstellingen en de activiteiten met tijd

De tekstdatum noemt bij lopende tentoonstellingen alleen de einddatum. De startdatum halen we uit de agenda: de eerste dag waarop de
tentoonstelling daar voorkomt (Angkor 2026-10-17 en Shivangi Kalra 2026-11-28 kloppen met de museumtekst). Komt ze al op de eerste dag van
het opgevraagde venster voor, dan is de start onbekend en proberen we 'van D maand JJJJ tot en met' op de detailpagina; lukt dat niet,
dan slaan we de tentoonstelling over (geen startdatum verzinnen, zelfde regel als bij De Buitenplaats).

Bewust overgeslagen: 'Doorlopend' (vaste presentaties als Labyrinthia en het Poppenhuis, online-tentoonstellingen) en activiteiten die op
meer dan MAX_DAYS_PER_ACTIVITY dagen terugkeren (dagelijkse speurtochten, wekelijkse lezingen: vaste programmering, past niet in het
datummodel). De tentoonstellingen van Drents Museum De Buitenplaats (Eelde) komen uit dezelfde API, maar horen bij scrape_debuitenplaats.py.
"""

import argparse
import html as htmllib
import json
import re
import time
import urllib.request
from datetime import date, timedelta

from events_db import delete_stale, insert_event, log_scrape, init_db
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE   = 'drentsmuseum'
BASE_URL = 'https://drentsmuseum.nl'
API      = BASE_URL + '/api/v1'
VENUE    = 'Drents Museum, Assen'
SITE_GROUP = 'Drents Museum'     # siteGroup.name van Assen; 'De Buitenplaats' is het andere museum
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today()
PAUSE_S  = 1.1
LOOKBACK_DAYS = 150              # zo ver terug zoeken we de eerste dag waarop een tentoonstelling in de agenda staat
MAX_DAYS_PER_ACTIVITY = 10

MONTHS_NL = {'januari': 1, 'februari': 2, 'maart': 3, 'april': 4, 'mei': 5, 'juni': 6, 'juli': 7,
             'augustus': 8, 'september': 9, 'oktober': 10, 'november': 11, 'december': 12}
MONTH_PAT = '|'.join(MONTHS_NL)
DATE_PAT = rf'(\d{{1,2}})\s+({MONTH_PAT})(?:\s+(\d{{4}}))?'
RANGE_RE = re.compile(rf'^{DATE_PAT}\s+t/m\s+{DATE_PAT}$')
END_ONLY_RE = re.compile(rf'^t/m\s+{DATE_PAT}$')
DETAIL_RANGE_RE = re.compile(rf'van\s+{DATE_PAT}\s+tot en met\s+{DATE_PAT}', re.I)

_last_request = 0.0


def fetch_text(url: str) -> str:
    global _last_request
    wait = PAUSE_S - (time.time() - _last_request)
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        body = r.read().decode('utf-8', errors='replace')
    _last_request = time.time()
    return body


def fetch_api(path: str) -> dict:
    return json.loads(fetch_text(API + path))


def clean(text: str, limit: int = 180) -> str | None:
    t = htmllib.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', text or ''))).replace('­', '').strip()
    if not t:
        return None
    return t if len(t) <= limit else t[:limit].rsplit(' ', 1)[0].rstrip(',.;:') + '…'


def toDate(day: str, month: str, year: int) -> date:
    return date(year, MONTHS_NL[month], int(day))


def parse_period(text: str) -> tuple[date | None, date] | None:
    """Tekstdatum van de lijst -> (start of None, einde). None bij 'Doorlopend' of onbekend formaat."""
    text = clean(text) or ''
    m = END_ONLY_RE.match(text)
    if m:
        d, mo, y = m.groups()
        return None, toDate(d, mo, int(y)) if y else None
    m = RANGE_RE.match(text)
    if m:
        d1, mo1, y1, d2, mo2, y2 = m.groups()
        if not y2:
            return None
        end = toDate(d2, mo2, int(y2))
        # start zonder jaartal ligt in het jaar van het einde, of een jaar eerder als hij dan na het einde zou vallen
        start = toDate(d1, mo1, int(y1) if y1 else end.year)
        if not y1 and start > end:
            start = toDate(d1, mo1, end.year - 1)
        return start, end
    return None


def fetch_exhibition_list() -> list[dict]:
    items = []
    for kind in ('now', 'upcoming'):
        page = 1
        while True:
            reply = fetch_api(f'/exhibitions?type={kind}&page={page}')
            items += reply['data']
            if page >= reply['meta']['pagination']['totalPages']:
                break
            page += 1
    return [e for e in items if e['siteGroup']['name'] == SITE_GROUP and 'Online' not in e.get('labels', [])]


def fetch_agenda(start: date, end: date) -> tuple[dict, str]:
    """Agenda {datum: {locatie: [items]}} voor het bereik, plus de laatste datum die de site toont."""
    days, page, max_date = {}, 1, end.isoformat()
    while True:
        reply = fetch_api(f'/events?start={start.isoformat()}&end={end.isoformat()}&page={page}')
        days.update(reply['data'])
        max_date = reply['meta'].get('maxDate') or max_date
        if page >= reply['meta']['pagination']['totalPages']:
            return days, max_date
        page += 1


def find_first_day(agenda: dict, title: str, window_start: date) -> date | None:
    """Eerste dag waarop de tentoonstelling in de agenda staat; None als dat de eerste dag van het venster is (start onbekend)."""
    for day in sorted(agenda):
        for items in agenda[day].values():
            if any(i['type'] == 'exhibition' and i['title'] == title for i in items):
                first = date.fromisoformat(day)
                return None if first <= window_start else first
    return None


def fetch_detail_start(url: str, end: date) -> date | None:
    """'van 17 oktober 2026 tot en met 9 mei' in de lopende tekst van de detailpagina."""
    page = clean(fetch_text(url), limit=10**7) or ''
    m = DETAIL_RANGE_RE.search(page)
    if not m:
        return None
    d1, mo1, y1, d2, mo2, y2 = m.groups()
    if not y1:
        return None
    if toDate(d2, mo2, int(y2) if y2 else end.year) != end:
        return None
    return toDate(d1, mo1, int(y1))


def build_exhibitions(listing: list[dict], agenda: dict, window_start: date) -> list[dict]:
    events = []
    for e in listing:
        period = parse_period(e['date'])
        if not period:
            print(f"  overgeslagen (geen datumbereik: {e['date']!r}): {e['title']}")
            continue
        start, end = period
        if end is None or end < TODAY:
            continue
        if start is None:
            start = find_first_day(agenda, e['title'], window_start) or fetch_detail_start(e['url'], end)
        if start is None:
            print(f"  overgeslagen (startdatum onbekend, t/m {end}): {e['title']}")
            continue
        events.append({
            'title': clean(e['title']), 'date': start.isoformat(), 'venue': VENUE, 'city': 'Assen', 'province': 'Drenthe',
            'url': e['url'], 'source': SOURCE, 'cats': ['expositie'], 'subtitle': clean(e.get('introText')),
            **({'date_end': end.isoformat()} if end > start else {}),
        })
    return events


def parse_time(text: str | None) -> str | None:
    m = re.match(r'(\d{1,2})[.:](\d{2})', text or '')
    return f'{int(m.group(1)):02d}:{m.group(2)}' if m else None


def build_activities(agenda: dict) -> list[dict]:
    """Losse activiteiten in Assen: één event per titel en dag (vroegste tijd), zonder dagelijks terugkerende programmering."""
    found: dict[tuple[str, str], dict] = {}
    days_per_title: dict[str, set] = {}
    for day, locations in agenda.items():
        for location, items in locations.items():
            if 'Assen' not in location:
                continue
            for i in items:
                if i['type'] != 'activity' or day < TODAY.isoformat():
                    continue
                title = clean(i['title'])
                days_per_title.setdefault(title, set()).add(day)
                t = parse_time(i.get('time'))
                prev = found.get((title, day))
                if prev is None or (t and (prev['time'] is None or t < prev['time'])):
                    found[(title, day)] = {'title': title, 'date': day, 'time': t, 'venue': VENUE, 'city': 'Assen',
                                           'province': 'Drenthe', 'url': i.get('url') or BASE_URL + '/agenda', 'source': SOURCE}
    return [ev for (title, _), ev in sorted(found.items(), key=lambda kv: kv[1]['date'])
            if len(days_per_title[title]) <= MAX_DAYS_PER_ACTIVITY]


def scrape(dry_run: bool = False) -> tuple[int, int]:
    window_start = TODAY - timedelta(days=LOOKBACK_DAYS)
    try:
        listing = fetch_exhibition_list()
        past_agenda, _ = fetch_agenda(window_start, TODAY)
        _, max_date = fetch_agenda(TODAY, TODAY)
        future_agenda, _ = fetch_agenda(TODAY, date.fromisoformat(max_date))
        all_events = build_exhibitions(listing, past_agenda, window_start) + build_activities(future_agenda)
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in sorted(all_events, key=lambda e: e['date']):
            end_txt = f" t/m {ev['date_end']}" if ev.get('date_end') else ''
            print(f"    [{ev['date']}{end_txt} {ev.get('time') or '?'}] {ev['title']}  {ev.get('cats', '')}")
        print(f"\nDry-run: {found} events gevonden (niets opgeslagen)")
        return found, 0

    init_db()
    # Complete lijst of een harde fout hierboven: rijen die de bron niet meer noemt vervallen, o.a. de oude rij na een gewijzigde
    # startdatum (Hoera, het is vakantie!: 17 -> 24 april 2027, 2026-12-14).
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
    scrape(dry_run=parser.parse_args().dry_run)
