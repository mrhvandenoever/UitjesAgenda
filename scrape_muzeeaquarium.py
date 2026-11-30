"""
scrape_muzeeaquarium.py — MuzeeAquarium Delfzijl: tentoonstellingen uit de agenda

Gebruik:
    python scrape_muzeeaquarium.py              # scrape, sla op in DB
    python scrape_muzeeaquarium.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. Wix-site, server-rendered. De pagina `/agenda` heeft onder de kop 'Agenda 2026/2027' een of meer blokken van drie
regels: `Expositie ‘Titel’`, een ondertitel en de periode ('7 november 2026 t/m 17 mei 2027', of '27 juni t/m 17 oktober 2026' met het
jaar alleen bij het einde: dan geldt dat jaar ook voor het begin). Tweede route ter controle: de homepage noemt dezelfde tentoonstelling
met dezelfde periode in het blok 'Tentoonstelling' en in het nieuwsbericht. Zonder blok (tussen twee tentoonstellingen) geeft de
scraper 0 events; dat is dan juist.
robots.txt: alles toegestaan behalve `*?lightbox=` en `/_partials*`, geen Crawl-delay.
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

SOURCE   = 'muzeeaquarium'
BASE_URL = 'https://www.muzeeaquarium.nl'
AGENDA   = BASE_URL + '/agenda'
VENUE    = 'MuzeeAquarium, Delfzijl'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()

MONTHS = {m: i for i, m in enumerate(
    ['januari', 'februari', 'maart', 'april', 'mei', 'juni', 'juli', 'augustus', 'september', 'oktober', 'november',
     'december'], 1)}
RANGE_RE = re.compile(r'^(\d{1,2})\s+([a-z]+)(?:\s+(\d{4}))?\s+t/m\s+(\d{1,2})\s+([a-z]+)\s+(\d{4})$')


def http(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def to_lines(page: str) -> list[str]:
    page = re.sub(r'<(script|style|svg|noscript)[^>]*>.*?</(?:script|style|svg|noscript)>', '', page, flags=re.S | re.I)
    text = htmllib.unescape(re.sub(r'<[^>]+>', '\n', page)).replace('\xa0', ' ')
    return [re.sub(r'\s+', ' ', l).strip() for l in text.split('\n') if l.strip()]


def parse_range(line: str) -> tuple[str, str] | None:
    m = RANGE_RE.match(line.lower())
    if not m or m.group(2) not in MONTHS or m.group(5) not in MONTHS:
        return None
    end = date(int(m.group(6)), MONTHS[m.group(5)], int(m.group(4)))
    start = date(int(m.group(3) or end.year), MONTHS[m.group(2)], int(m.group(1)))
    if not m.group(3) and start > end:
        start = start.replace(year=start.year - 1)
    return start.isoformat(), end.isoformat()


def fetch_events() -> list[dict]:
    lines = to_lines(http(AGENDA))
    heads = [k for k, l in enumerate(lines) if re.fullmatch(r'Agenda \d{4}/\d{4}', l)]
    if not heads:
        raise RuntimeError("geen kop 'Agenda jjjj/jjjj' op /agenda (structuur gewijzigd?)")
    events = []
    for k in range(heads[0] + 1, len(lines)):
        if lines[k].startswith('Muzeeaquarium Delfzijl'):      # begin van het adresblok onderaan
            break
        rng = parse_range(lines[k])
        if not rng or rng[1] < TODAY or k < heads[0] + 2:
            continue
        head, sub = lines[k - 2], lines[k - 1]
        quoted = re.search(r'[‘\'"“](.+?)[’\'"”]\s*$', head)
        title = quoted.group(1) if quoted else head
        events.append({
            'title': title.strip(), 'date': rng[0], 'date_end': rng[1], 'venue': VENUE, 'city': 'Delfzijl',
            'province': 'Groningen', 'url': AGENDA, 'source': SOURCE, 'subtitle': sub, 'cats': ['expositie'],
        })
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
            print(f"    [{ev['date']} t/m {ev['date_end']}] {ev['title']}  {ev.get('cats', '')}")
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
