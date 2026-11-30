"""
scrape_hannemahuis.py — Gemeentemuseum Het Hannemahuis (Harlingen): tentoonstellingen en agenda

Gebruik:
    python scrape_hannemahuis.py              # scrape, sla op in DB
    python scrape_hannemahuis.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. Eén verzoek: `/actueel` (server-rendered) toont links 'Tentoonstellingen' en rechts 'Agenda & events' als
kaarten met een datum in `<span class="day">24 okt.</span><span class="year">2026</span>` en een `<h1>`-titel. robots.txt:
`User-agent: *` zonder Disallow. De pagina is niet in UTF-8 (cp1252), vandaar de eigen decodering.

De tentoonstelling staat tweemaal: als `/tentoonstelling/<slug>` en als `/agendaitem/...` met dezelfde datums; we houden de
eerste (cats ['expositie']) en laten de agenda-kopie vallen. Bij een bereik met één jaartal ('24 okt. - 28 feb. 2027') hoort dat
jaar bij het einde; het startjaar is hetzelfde, of een jaar eerder als de startmaand na de eindmaand valt.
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

SOURCE   = 'hannemahuis'
BASE_URL = 'https://hannemahuis.nl'
VENUE    = 'Gemeentemuseum Het Hannemahuis, Harlingen'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()
MONTHS = {'jan': 1, 'feb': 2, 'mrt': 3, 'apr': 4, 'mei': 5, 'jun': 6, 'jul': 7, 'aug': 8, 'sep': 9, 'okt': 10,
          'nov': 11, 'dec': 12}


def http(path: str) -> str:
    req = urllib.request.Request(BASE_URL + path, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        raw = r.read()
    try:
        return raw.decode('utf-8')
    except UnicodeDecodeError:
        return raw.decode('cp1252', errors='replace')


def parse_dates(block: str) -> tuple[str, str | None] | None:
    """Dag- en jaarspans van een kaart -> (start, end); None als er geen bruikbare datum met jaar is."""
    days = re.findall(r'<span class="day">\s*(\d{1,2}) ([a-z]{3})\.?\s*</span>', block)
    years = re.findall(r'<span class="year">\s*(\d{4})\s*</span>', block)
    if not days or not years or len(days) > 2 or any(m not in MONTHS for _, m in days):
        return None
    end_year = int(years[-1])
    last_day, last_month = days[-1]
    end = date(end_year, MONTHS[last_month], int(last_day))
    if len(days) == 1:
        return end.isoformat(), None
    first_day, first_month = days[0]
    start_year = int(years[0]) if len(years) == 2 else end_year - (1 if MONTHS[first_month] > MONTHS[last_month] else 0)
    return date(start_year, MONTHS[first_month], int(first_day)).isoformat(), end.isoformat()


def parse_cards(page: str) -> list[dict]:
    out = []
    for m in re.finditer(r'<a href="(/(?:tentoonstelling|agendaitem)/[^"]+)">(.*?)</a>', page, re.S):
        title = re.search(r'<h1 class="is-small">(.*?)</h1>', m.group(2), re.S)
        dates = parse_dates(m.group(2))
        if title and dates:
            out.append({'path': m.group(1), 'title': htmllib.unescape(re.sub(r'<[^>]+>', '', title.group(1))).strip(),
                        'start': dates[0], 'end': dates[1]})
    return out


def fetch_events() -> list[dict]:
    cards = parse_cards(http('/actueel'))
    if not cards:
        raise RuntimeError('geen kaarten op /actueel (structuur gewijzigd?)')
    events: dict[tuple, dict] = {}
    for card in cards:
        if (card['end'] or card['start']) < TODAY:
            continue
        ev = {'title': card['title'], 'date': card['start'], 'venue': VENUE, 'city': 'Harlingen', 'province': 'Friesland',
              'url': BASE_URL + card['path'], 'source': SOURCE}
        if card['end'] and card['end'] != card['start']:
            ev['date_end'] = card['end']
        if card['path'].startswith('/tentoonstelling/'):
            ev['cats'] = ['expositie']
        key = (card['title'].lower(), card['start'])
        if key not in events or ('cats' in ev and 'cats' not in events[key]):
            events[key] = ev
    return sorted(events.values(), key=lambda e: e['date'])


def scrape(dry_run: bool = False) -> tuple[int, int]:
    try:
        all_events = fetch_events()
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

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
