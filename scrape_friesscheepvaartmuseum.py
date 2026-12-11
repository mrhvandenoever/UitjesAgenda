"""
scrape_friesscheepvaartmuseum.py — Fries Scheepvaart Museum (Sneek): activiteiten en wisseltentoonstelling

Gebruik:
    python scrape_friesscheepvaartmuseum.py              # scrape, sla op in DB
    python scrape_friesscheepvaartmuseum.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. Nuxt-site met server-gerenderde HTML. `www.friesscheepvaartmuseum.nl/robots.txt` geeft 404 (geen regels, geen
Crawl-delay); we doen twee verzoeken per run met 1,1 s pauze. `/actueel` heeft onder 'Activiteiten' een lijst met regels als
'vanaf 15 november: Sinterklaashuis in het museum', een artikel per uitgelicht item (daar staat bij het Sinterklaashuis 'open van 15
november t/m 4 december') en de kaart 'Vanaf 12 september te zien in het Fries Scheepvaart Museum: Sacha de Boer - SILA'. De einddatum
van die expositie ('Te zien tot en met 28 februari') staat op `/exposities`.

jaar afgeleid: de bron noemt nergens een jaar. Het jaar is het eerste jaar waarin de datum op of na vandaag min 14 dagen valt, en niet
verder dan 12 maanden vooruit (besluit Michiel 2026-11-30). Staat er een weekdag bij de begindatum ('zondag 15 november'), dan moet die
kloppen, anders slaan we het over en melden dat. Heeft de bron een begin- én einddatum, dan telt de EINDdatum voor het jaar: anders
sprong SILA ('vanaf 12 september' t/m 28 februari, nu bezig) naar 2027. Alleen 't/m <datum>' zonder begindatum blijft overgeslagen
(Open Museum Maand). Een regel met één datum zonder jaar ('20 november: Verhalenavond') krijgt dat jaar en valt weg als hij voorbij is.
Niet meegenomen: de podcast 'De prijs van verzet' (geen bezoek aan het museum). Een expositie zonder einddatum krijgt geen cats
['expositie'], want zo'n expositie blijft altijd zichtbaar (zie ARCHITECTURE.md, zichtbaarheidsregel).
"""

import argparse
import html as htmllib
import re
import time
import urllib.request
from datetime import date, timedelta

from events_db import insert_event, log_scrape, init_db
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE   = 'friesscheepvaartmuseum'
BASE_URL = 'https://www.friesscheepvaartmuseum.nl'
VENUE    = 'Fries Scheepvaart Museum, Sneek'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY_D  = date.today()
TODAY    = TODAY_D.isoformat()
GRACE    = timedelta(days=14)
HORIZON  = timedelta(days=365)
PAUSE_S  = 1.1
MONTHS = {'januari': 1, 'februari': 2, 'maart': 3, 'april': 4, 'mei': 5, 'juni': 6, 'juli': 7, 'augustus': 8,
          'september': 9, 'oktober': 10, 'november': 11, 'december': 12}
WEEKDAYS = {'maandag': 0, 'dinsdag': 1, 'woensdag': 2, 'donderdag': 3, 'vrijdag': 4, 'zaterdag': 5, 'zondag': 6}
MONTH_RE = '|'.join(MONTHS)
ACTIVITY_RE = re.compile(rf'(vanaf |t/m )?(\d{{1,2}}) ({MONTH_RE})(?: t/m (\d{{1,2}}) ({MONTH_RE}))?\s*:\s*(.+)', re.I)
RANGE_RE = re.compile(rf'(\d{{1,2}}) ({MONTH_RE}) t/m (\d{{1,2}}) ({MONTH_RE})', re.I)
WEEKDAY_RE = re.compile(rf'\b({"|".join(WEEKDAYS)})\s+(\d{{1,2}})\s+({MONTH_RE})\b', re.I)


def http(path: str) -> str:
    req = urllib.request.Request(BASE_URL + path, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def toText(fragment: str) -> str:
    return re.sub(r'\s+', ' ', htmllib.unescape(re.sub(r'<[^>]+>', ' ', fragment)).replace('\xa0', ' ')).strip()


def toDate(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def derive_dates(start_dm: tuple[int, int], end_dm: tuple[int, int] | None = None) -> tuple[date, date | None] | None:
    """(dag, maand) [, (dag, maand)] -> (start, einde) met afgeleid jaar, of None als er geen jaar past (zie docstring)."""
    for year in range(TODAY_D.year - 1, TODAY_D.year + 2):
        start = toDate(year, start_dm[1], start_dm[0])
        if start is None:
            continue
        end = None
        if end_dm:
            end = toDate(year, end_dm[1], end_dm[0])
            if end is not None and end < start:
                end = toDate(year + 1, end_dm[1], end_dm[0])
            if end is None:
                continue
        if (end or start) < TODAY_D - GRACE:
            continue
        return (start, end) if start <= TODAY_D + HORIZON else None
    return None


def has_wrong_weekday(text: str, start: date) -> bool:
    """True als de tekst een weekdag bij de begindatum noemt ('zondag 15 november') die niet klopt."""
    for weekday, day, month in WEEKDAY_RE.findall(text):
        if (int(day), MONTHS[month.lower()]) == (start.day, start.month):
            return WEEKDAYS[weekday.lower()] != start.weekday()
    return False


def parse_activities(page: str) -> list[dict]:
    """Regels uit het blok tussen 'Activiteiten' en 'Exposities' op /actueel."""
    block = re.search(r'<strong>Activiteiten</strong>(.*?)<strong>Exposities</strong>', page, re.S)
    if not block:
        # Het museum haalt het blok weg zodra er geen activiteiten zijn (2026-12-10, na het Sinterklaashuis): dat is geen
        # structuurwijziging. De kop 'Wisselexposities' op dezelfde pagina bewijst dat de pagina zelf nog klopt.
        if 'Wisselexposities' in page:
            return []
        raise RuntimeError("geen blok 'Activiteiten' en geen kop 'Wisselexposities' op /actueel (structuur gewijzigd?)")
    items = []
    for para in re.findall(r'<p>(.*?)</p>', block.group(1), re.S):
        m = ACTIVITY_RE.fullmatch(toText(para))
        if not m:
            continue
        link = re.search(r'<a href="([^"]+)"', para)
        title = re.sub(r'\s*\(.*?\)', '', m.group(6)).strip()
        title = re.sub(r' in het museum$', '', title)
        items.append({'prefix': (m.group(1) or '').strip().lower(), 'start_dm': (int(m.group(2)), MONTHS[m.group(3).lower()]),
                      'title': title, 'url': BASE_URL + '/' + link.group(1).lstrip('/') if link else BASE_URL + '/actueel'})
    return items


def parse_articles(page: str) -> list[tuple[str, str]]:
    """(titel, tekst) van de uitgelichte artikelen op /actueel; daar staat o.a. 'open van 15 november t/m 4 december'."""
    return [(toText(t), toText(d)) for t, d in
            re.findall(r'<h2 class="multi-content__title[^>]*>(.*?)</h2>\s*<div class="multi-content__description">(.*?)</div>', page, re.S)]


def parse_exhibition_start(page: str) -> tuple[str, tuple[int, int]] | None:
    """'Vanaf 12 september te zien in het Fries Scheepvaart Museum: Sacha de Boer - SILA' -> (titel, (12, 9))."""
    m = re.search(rf'<p>Vanaf (\d{{1,2}}) ({MONTH_RE}) te zien in het Fries Scheepvaart Museum: (.*?)</p>', page, re.S | re.I)
    return (toText(m.group(3)), (int(m.group(1)), MONTHS[m.group(2).lower()])) if m else None


def parse_exhibition_end(page: str, title: str) -> tuple[int, int] | None:
    """'Te zien tot en met 28 februari' uit de eerste artikeltekst van /exposities, mits die over dezelfde expositie gaat."""
    m = re.search(r'<h1 class="multi-content__title[^>]*>(.*?)</h1>\s*<div class="multi-content__description">(.*?)</div>', page, re.S)
    if not m or title.split(' - ')[-1].lower() not in toText(m.group(1) + m.group(2)).lower():
        return None
    end = re.search(rf'tot en met (\d{{1,2}}) ({MONTH_RE})', toText(m.group(2)), re.I)
    return (int(end.group(1)), MONTHS[end.group(2).lower()]) if end else None


def build_event(title: str, url: str, start: date, end: date | None, is_exhibition: bool = False) -> dict:
    ev = {'title': title, 'date': start.isoformat(), 'venue': VENUE, 'city': 'Sneek', 'province': 'Friesland', 'url': url,
          'source': SOURCE}
    if end:
        ev['date_end'] = end.isoformat()
        if is_exhibition:
            ev['cats'] = ['expositie']
    return ev


def fetch_events() -> tuple[list[dict], list[str]]:
    actueel = http('/actueel')
    articles = parse_articles(actueel)
    events, skipped = [], []

    for item in parse_activities(actueel):
        label = f"{item['prefix']} {item['start_dm'][0]}-{item['start_dm'][1]}".strip()
        if item['prefix'] == 't/m':
            skipped.append(f"{item['title']}: alleen een einddatum, geen begindatum")
            continue
        if 'podcast' in item['title'].lower():
            continue
        article = next((text for t, text in articles if item['title'].lower() in t.lower()), '')
        end_dm = None
        if item['prefix'] == 'vanaf':
            for d1, m1, d2, m2 in RANGE_RE.findall(article):
                if (int(d1), MONTHS[m1.lower()]) == item['start_dm']:
                    end_dm = (int(d2), MONTHS[m2.lower()])
                    break
        derived = derive_dates(item['start_dm'], end_dm)
        if not derived:
            skipped.append(f"{item['title']}: geen jaar af te leiden uit '{label}'")
            continue
        start, end = derived
        if has_wrong_weekday(article, start):
            skipped.append(f"{item['title']}: weekdag in de tekst klopt niet met {start.isoformat()}")
            continue
        if (end or start) >= TODAY_D:
            events.append(build_event(item['title'], item['url'], start, end))
            print(f"  jaar afgeleid: '{item['prefix']} {item['start_dm'][0]}/{item['start_dm'][1]}' ({item['title']}) -> {start}"
                  f"{f' t/m {end}' if end else ''}")

    exhibition = parse_exhibition_start(actueel)
    if exhibition:
        title, start_dm = exhibition
        time.sleep(PAUSE_S)
        end_dm = parse_exhibition_end(http('/exposities'), title)
        derived = derive_dates(start_dm, end_dm)
        if derived and (derived[1] or derived[0]) >= TODAY_D:
            events.append(build_event(title, BASE_URL + '/exposities', *derived, is_exhibition=True))
            print(f"  jaar afgeleid: 'vanaf {start_dm[0]}/{start_dm[1]} ... tot en met {end_dm[0]}/{end_dm[1]}' ({title}) -> "
                  f"{derived[0]} t/m {derived[1]}")
        elif not derived:
            skipped.append(f"{title}: geen jaar af te leiden")
    return sorted(events, key=lambda e: e['date']), skipped


def scrape(dry_run: bool = False) -> tuple[int, int]:
    try:
        all_events, skipped = fetch_events()
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    for line in skipped:
        print(f"  overgeslagen: {line}")
    found = len(all_events)
    if dry_run:
        for ev in all_events:
            end_txt = f" t/m {ev['date_end']}" if ev.get('date_end') else ''
            print(f"    [{ev['date']}{end_txt}] {ev['title']}  {ev.get('cats', '')}  {ev['url']}")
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
