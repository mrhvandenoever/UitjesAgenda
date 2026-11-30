"""
scrape_jopiehuismanmuseum.py — Jopie Huisman Museum (Workum): tentoonstellingen

Gebruik:
    python scrape_jopiehuismanmuseum.py              # scrape, sla op in DB
    python scrape_jopiehuismanmuseum.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. robots.txt: 200 zonder beperkingen voor deze pagina's. `/tentoonstellingen` is server-rendered en deelt
op in 'Nu te zien', 'Wordt verwacht' en 'Geweest'; per tentoonstelling een titel, een periode ('20 november 2026 t/m 29 maart
2027') en een 'bekijk'-link. Alleen de eerste twee blokken tellen mee, en alleen met een periode met jaartallen: de verwachte
tentoonstelling 'Alles' staat nu op 'Vanaf medio april 2027' (geen dag), dus die komt pas mee zodra de site een datum noemt.
(De oude domeinen jopiehuisman.nl geven 'verbinding geweigerd'; het museum zit op jopiehuismanmuseum.nl.)
"""

import argparse
import html as htmllib
import re
import urllib.request
from datetime import date

from events_db import insert_event, log_scrape, init_db
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE   = 'jopiehuismanmuseum'
BASE_URL = 'https://www.jopiehuismanmuseum.nl'
VENUE    = 'Jopie Huisman Museum, Workum'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()
MONTHS = {'januari': 1, 'februari': 2, 'maart': 3, 'april': 4, 'mei': 5, 'juni': 6, 'juli': 7, 'augustus': 8,
          'september': 9, 'oktober': 10, 'november': 11, 'december': 12}
DATE_RE = r'(\d{1,2}) (' + '|'.join(MONTHS) + r') (\d{4})'
PERIOD_RE = re.compile(r'^' + DATE_RE + r' t/m ' + DATE_RE + r'$', re.I)


def http(path: str) -> str:
    req = urllib.request.Request(BASE_URL + path, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def toLines(page: str) -> list[str]:
    page = re.sub(r'<(script|style|nav|header|footer)\b.*?</\1>', '', page, flags=re.S)
    page = re.sub(r'<(?:br|/p|/div|/li|/h\d|/span|/a)\b[^>]*>', '\n', page)
    page = re.sub(r'<[^>]+>', '', page)
    return [re.sub(r'\s+', ' ', htmllib.unescape(l)).strip() for l in page.split('\n') if l.strip()]


def toIso(day: str, month: str, year: str) -> str:
    return date(int(year), MONTHS[month.lower()], int(day)).isoformat()


def parse_items(lines: list[str]) -> list[dict]:
    """Per tentoonstelling: titel, regel met periode (of tekst), sectie ('Nu te zien', 'Wordt verwacht' of 'Geweest')."""
    section, items = None, []
    for k, line in enumerate(lines):
        if line in ('Nu te zien', 'Wordt verwacht', 'Geweest'):
            section = line
        elif line == 'bekijk' and section and k >= 3:
            items.append({'section': section, 'title': lines[k - 3], 'period': lines[k - 2]})
    return items


def fetch_events() -> list[dict]:
    page = http('/tentoonstellingen')
    items = parse_items(toLines(page))
    links = re.findall(r'<a [^>]*href="(/tentoonstellingen/[^"#?]+)"', page)
    if not items:
        raise RuntimeError('geen tentoonstellingen gevonden (structuur gewijzigd?)')
    events = []
    for item in items:
        if item['section'] == 'Geweest':
            continue
        m = PERIOD_RE.match(item['period'])
        if not m:
            continue
        end = toIso(*m.group(4, 5, 6))
        if end < TODAY:
            continue
        slug = re.sub(r'[^a-z0-9]+', '-', item['title'].lower()).strip('-')
        url = next((link for link in links if link.endswith('/' + slug)), BASE_URL + '/tentoonstellingen')
        events.append({'title': item['title'], 'date': toIso(*m.group(1, 2, 3)), 'date_end': end, 'venue': VENUE,
                       'city': 'Workum', 'province': 'Friesland', 'url': BASE_URL + url if url.startswith('/') else url,
                       'source': SOURCE, 'cats': ['expositie']})
    return sorted(events, key=lambda e: e['date'])


def scrape(dry_run: bool = False) -> tuple[int, int]:
    try:
        all_events = fetch_events()
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in all_events:
            print(f"    [{ev['date']} t/m {ev['date_end']}] {ev['title']}  {ev.get('cats', '')}  {ev['url']}")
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
