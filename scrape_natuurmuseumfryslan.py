"""
scrape_natuurmuseumfryslan.py — Natuurmuseum Fryslân (Leeuwarden): activiteiten en tijdelijke exposities

Gebruik:
    python scrape_natuurmuseumfryslan.py              # scrape, sla op in DB
    python scrape_natuurmuseumfryslan.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. WordPress; één verzoek: `/programma/` toont per item (custom post type `nmf_programma`) titel, link en een
periode-veld (`wpcf-periode`). robots.txt vraagt `Crawl-delay: 10`; met één verzoek per run is dat vanzelf gerespecteerd.

Alleen items met een volledige datum ('12 december 2026', '19 dec. 2026 t/m 5 jan. 2027') worden events. Overgeslagen: vaste
presentaties, 'Hele jaar' en jaarloze perioden ('november, december, januari'); de Candlelight-concerten staan op hun detailpagina
met dag+maand zonder jaar ('13 november, 27 november en 8 januari'), dus daar verzinnen we geen jaar voor. Een tijdelijke expositie
(zoals Mummie Mysteries, inmiddels afgelopen) komt vanzelf mee als hij een periode met jaartal krijgt; die krijgt cats ['expositie'].
Let op: de detailpagina van de microscopiemiddag noemt 'Wanneer: 12 december 2027' terwijl de lijst en de kop 2026 zeggen
(typefout in de bron); de lijst telt.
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

SOURCE   = 'natuurmuseumfryslan'
START    = 'https://natuurmuseumfryslan.nl/programma/'
VENUE    = 'Natuurmuseum Fryslân, Leeuwarden'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()
MONTHS = {'jan': 1, 'feb': 2, 'mrt': 3, 'maa': 3, 'apr': 4, 'mei': 5, 'jun': 6, 'jul': 7, 'aug': 8, 'sep': 9, 'okt': 10,
          'nov': 11, 'dec': 12}
DATE_RE = r'(\d{1,2}) ([a-z]{3,9})\.? (\d{4})'


def http(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def parse_period(text: str) -> tuple[str, str | None] | None:
    """'19 dec. 2026 t/m 5 jan. 2027' -> ('2026-12-19', '2027-01-05'); '12 december 2026' -> ('2026-12-12', None); anders None."""
    found = []
    for day, month, year in re.findall(DATE_RE, text.lower()):
        if month[:3] not in MONTHS:
            return None
        found.append(date(int(year), MONTHS[month[:3]], int(day)).isoformat())
    if len(found) == 1 and not re.search(r't/m|tot en met', text.lower()):
        return found[0], None
    if len(found) == 2 and re.search(r't/m|tot en met', text.lower()):
        return found[0], found[1]
    return None


def parse_items(page: str) -> list[dict]:
    items = []
    for block in re.findall(r'<article class="[^"]*nmf_programma[^"]*".*?</article>', page, re.S):
        link = re.search(r'<a href="([^"]+)" class="w-grid-item-anchor" aria-label="([^"]*)"', block)
        period = re.search(r'wpcf-periode[^>]*><span class="w-post-elm-value">(.*?)</span>', block, re.S)
        if not link or not period:
            continue
        items.append({'url': link.group(1), 'title': htmllib.unescape(link.group(2)).strip(),
                      'period': htmllib.unescape(re.sub(r'<[^>]+>', '', period.group(1))).strip(),
                      'is_activity': 'programma-categorie-activiteiten' in block})
    return items


def fetch_events() -> list[dict]:
    items = parse_items(http(START))
    if not items:
        raise RuntimeError('geen programma-items op /programma/ (structuur gewijzigd?)')
    events = []
    for item in items:
        parsed = parse_period(item['period'])
        if not parsed or (parsed[1] or parsed[0]) < TODAY:
            continue
        ev = {'title': item['title'], 'date': parsed[0], 'venue': VENUE, 'city': 'Leeuwarden', 'province': 'Friesland',
              'url': item['url'], 'source': SOURCE}
        if parsed[1]:
            ev['date_end'] = parsed[1]
        if re.search(r'tentoonstelling|expositie', item['title'], re.I):
            ev['cats'] = ['expositie']
        events.append(ev)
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
