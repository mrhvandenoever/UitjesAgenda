"""
scrape_fraeylemaborg.py — Museum Landgoed Fraeylemaborg (Slochteren): exposities en evenementen

Gebruik:
    python scrape_fraeylemaborg.py              # scrape, sla op in DB
    python scrape_fraeylemaborg.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. WordPress + Events Manager, server-rendered. `/zien-en-doen/agenda/` toont alle komende events als
`evenementgrid`-blokken (titel, datum mét jaar, korte tekst); `/zien-en-doen/tentoonstellingen/` toont alleen de exposities.
Een event dat op beide pagina's staat krijgt cats=['expositie']. Datumvormen: '12 september 2026 T/M 31 december 2026',
'18 december 2026 -  16:00 TOT  22:00' en '11 december 2026 T/M 20 december 2026 -  17:00 TOT  22:00'.

Overgeslagen: 'Fraeylemaborg gesloten' (winterpauze, geen uitje) en de permanente expositie ('ALTIJD TE ZIEN', geen datum).
Kunstpunt Groningen kent alleen een deel van deze exposities; het directe bron-event wint bij een botsing (AGGREGATOR_SOURCES).
robots.txt: alles toegestaan, geen Crawl-delay.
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

SOURCE   = 'fraeylemaborg'
BASE_URL = 'https://fraeylemaborg.nl'
AGENDA   = BASE_URL + '/zien-en-doen/agenda/'
EXPOS    = BASE_URL + '/zien-en-doen/tentoonstellingen/'
VENUE    = 'Fraeylemaborg, Slochteren'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()
PAUSE_S  = 1.1

MONTHS = {m: i for i, m in enumerate(
    ['januari', 'februari', 'maart', 'april', 'mei', 'juni', 'juli', 'augustus', 'september', 'oktober', 'november',
     'december'], 1)}
DATE_RE = r'(\d{1,2})\s+([a-z]+)\s+(\d{4})'


def http(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def clean(text: str, limit: int = 180) -> str | None:
    t = htmllib.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', text or ''))).strip()
    if not t:
        return None
    return t if len(t) <= limit else t[:limit].rsplit(' ', 1)[0].rstrip(',.;:') + '…'


def to_iso(day: str, month: str, year: str) -> str | None:
    m = MONTHS.get(month.lower())
    return f'{int(year):04d}-{m:02d}-{int(day):02d}' if m else None


def parse_items(page: str) -> list[dict]:
    """(url, titel, datumtekst, samenvatting) per evenementgrid-blok."""
    out = []
    for m in re.finditer(r'<h4 class=evgridtitel><a href="([^"]+)">(.*?)</a></h4><p class=evgriddatum>(.*?)</p>'
                         r'(?:<div class=evgridsamenv>(.*?)</div>)?', page, re.S):
        out.append({'url': m.group(1), 'title': clean(m.group(2), 200), 'when': m.group(3), 'summary': clean(m.group(4))})
    return out


def parse_when(when: str) -> tuple[str, str | None, str | None] | None:
    """'A T/M B - 17:00 TOT 22:00' -> (begin, einde of None, begintijd of None)."""
    dates = [to_iso(*d) for d in re.findall(DATE_RE, when.lower())]
    if not dates or None in dates:
        return None
    t = re.search(r'(\d{1,2}):(\d{2})', when)
    time_txt = f'{int(t.group(1)):02d}:{t.group(2)}' if t else None
    end = dates[1] if len(dates) > 1 and dates[1] != dates[0] else None
    return dates[0], end, time_txt


def fetch_events() -> list[dict]:
    agenda = parse_items(http(AGENDA))
    time.sleep(PAUSE_S)
    expo_urls = {i['url'] for i in parse_items(http(EXPOS))}
    if not agenda:
        raise RuntimeError('geen evenementgrid-blokken op de agenda (structuur gewijzigd?)')
    events = []
    for it in agenda:
        if not it['title'] or re.search(r'\bgesloten\b', it['title'], re.I):
            continue
        parsed = parse_when(it['when'])
        if not parsed:
            continue
        start, end, time_txt = parsed
        if (end or start) < TODAY:
            continue
        ev = {'title': it['title'], 'date': start, 'time': time_txt, 'venue': VENUE, 'city': 'Slochteren',
              'province': 'Groningen', 'url': it['url'], 'source': SOURCE, 'subtitle': it['summary']}
        if end:
            ev['date_end'] = end
        if it['url'] in expo_urls:
            ev['cats'] = ['expositie']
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
            print(f"    [{ev['date']}{end_txt} {ev['time'] or '?'}] {ev['title']}  {ev.get('cats', '')}")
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
