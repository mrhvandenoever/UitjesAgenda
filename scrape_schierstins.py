"""
scrape_schierstins.py — Cultureel Historisch Centrum De Schierstins (Feanwâlden): agenda

Gebruik:
    python scrape_schierstins.py              # scrape, sla op in DB
    python scrape_schierstins.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. robots.txt: alles toegestaan. Eén verzoek: `/agenda` toont kaarten met datum `dd-mm-jjjj`, tijd, titel en link.
De wisselexposities (`/exposities/wisselexposities`) staan er jaarloos ('5 sept t/m 18 okt ...'), met het jaar alleen in lopende
tekst op de detailpagina; het torenkasteel is in het winterseizoen (na 1 november) dicht en er staat nu geen komende expositie
gepland, dus die laten we buiten beschouwing tot de site datums met jaar noemt.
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

SOURCE   = 'schierstins'
BASE_URL = 'https://www.schierstins.nl'
VENUE    = 'De Schierstins, Feanwâlden'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()


def http(path: str) -> str:
    req = urllib.request.Request(BASE_URL + path, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def parse_agenda(page: str) -> list[dict]:
    out = []
    for block in re.findall(r'<article class="post">(.*?)</article>', page, re.S):
        day = re.search(r'fa-calendar"></i>\s*(\d{2})-(\d{2})-(\d{4})', block)
        link = re.search(r'<h4 class="entry-title[^>]*><a href="([^"]+)"[^>]*>(.*?)</a>', block, re.S)
        clock = re.search(r'fa-clock"></i>\s*(\d{1,2})[.:](\d{2}) uur', block)
        if day and link:
            out.append({'date': f"{day.group(3)}-{day.group(2)}-{day.group(1)}",
                        'time': f"{int(clock.group(1)):02d}:{clock.group(2)}" if clock else None,
                        'title': htmllib.unescape(re.sub(r'<[^>]+>', '', link.group(2))).strip(), 'path': link.group(1)})
    return out


def fetch_events() -> list[dict]:
    page = http('/agenda')
    if 'entry-title' not in page and 'Agenda' not in page:
        raise RuntimeError('onverwachte agendapagina (structuur gewijzigd?)')
    return [{'title': i['title'], 'date': i['date'], 'time': i['time'], 'venue': VENUE, 'city': 'Feanwâlden',
             'province': 'Friesland', 'url': BASE_URL + i['path'], 'source': SOURCE}
            for i in parse_agenda(page) if i['date'] >= TODAY]


def scrape(dry_run: bool = False) -> tuple[int, int]:
    try:
        all_events = sorted(fetch_events(), key=lambda e: e['date'])
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in all_events:
            print(f"    [{ev['date']} {ev['time'] or '?'}] {ev['title']}  {ev['url']}")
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
