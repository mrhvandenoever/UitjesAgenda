"""
scrape_frieslandbouwmuseum.py — Fries Landbouwmuseum (Leeuwarden): tijdelijke exposities en activiteiten

Gebruik:
    python scrape_frieslandbouwmuseum.py              # scrape, sla op in DB
    python scrape_frieslandbouwmuseum.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. Drupal-site (landbouwmuseumfriesland.nl), robots.txt sluit alleen /core/, /profiles/ e.d. uit. Twee
verzoeken, 1,1 s pauze:
- `/exposities`: kaarten met titel en een datumregel; vaste exposities hebben geen datum (of alleen een publicatiedatum) en
  vallen af. Tijdelijke exposities staan als '04 oktober t/m 01 juni 2027': alleen het einde heeft een jaar. Het startjaar is
  dan het jaar van het einde, of een jaar eerder als de start (maand/dag) na het einde valt, en het geheel mag niet langer dan
  een jaar duren; anders slaan we hem over. Voor 'Food for Thought' bevestigt het Rabobank-bericht van 8 oktober 2026 deze lezing.
- `/activiteiten`: kaarten met één volledige datum ('05 december 2026'), plus onder 'Binnenkort op de agenda' een lijst
  '13 januari 2027 – Geurworkshop, door ...' (zonder eigen pagina; die krijgen de link naar /activiteiten).
De pagina's zijn deels niet UTF-8 (cp1252), vandaar de eigen decodering.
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

SOURCE   = 'frieslandbouwmuseum'
BASE_URL = 'https://landbouwmuseumfriesland.nl'
VENUE    = 'Fries Landbouwmuseum, Leeuwarden'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()
PAUSE_S  = 1.1
MONTHS = {'januari': 1, 'februari': 2, 'maart': 3, 'april': 4, 'mei': 5, 'juni': 6, 'juli': 7, 'augustus': 8,
          'september': 9, 'oktober': 10, 'november': 11, 'december': 12}
DAY_MONTH = r'(\d{1,2}) (' + '|'.join(MONTHS) + ')'
FULL_DATE = DAY_MONTH + r' (\d{4})'


def http(path: str) -> str:
    req = urllib.request.Request(BASE_URL + path, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        raw = r.read()
    try:
        return raw.decode('utf-8')
    except UnicodeDecodeError:
        return raw.decode('cp1252', errors='replace')


def toIso(day: str, month: str, year: int) -> str | None:
    try:
        return date(year, MONTHS[month], int(day)).isoformat()
    except ValueError:
        return None


def parse_period(text: str) -> tuple[str, str | None] | None:
    """'05 december 2026' -> (start, None); '04 oktober t/m 01 juni 2027' -> (start, end); anders None."""
    text = text.lower().strip()
    m = re.fullmatch(FULL_DATE, text)
    if m:
        return toIso(m.group(1), m.group(2), int(m.group(3))), None
    m = re.fullmatch(DAY_MONTH + r'(?: (\d{4}))? t/m ' + FULL_DATE, text)
    if not m:
        return None
    end = toIso(m.group(4), m.group(5), int(m.group(6)))
    if m.group(3):
        start = toIso(m.group(1), m.group(2), int(m.group(3)))
    else:
        start = toIso(m.group(1), m.group(2), int(m.group(6)))
        if start and end and start > end:
            start = toIso(m.group(1), m.group(2), int(m.group(6)) - 1)
    if not start or not end or (date.fromisoformat(end) - date.fromisoformat(start)).days > 366:
        return None
    return start, end


def parse_cards(page: str) -> list[dict]:
    """Elke kaart met h3-titel en datumspan; de link hoeft niet onder /activiteiten te staan (Mama Mascha: /kookworkshops-winter-...)."""
    out = []
    for m in re.finditer(r'<a [^>]*href="(/[^"]+)"[^>]*>(.*?)</a>', page, re.S):
        title = re.search(r'<h3[^>]*>(.*?)</h3>', m.group(2), re.S)
        spans = re.findall(r'<span class="relative[^>]*>(.*?)</span>', m.group(2), re.S)
        if title and spans:
            out.append({'path': m.group(1), 'title': htmllib.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', title.group(1)))).strip(),
                        'period': parse_period(htmllib.unescape(re.sub(r'\s+', ' ', spans[0])).strip())})
    return out


def parse_upcoming(page: str) -> list[dict]:
    out = []
    for item in re.findall(r'<li><span>(.*?)</span></li>', page, re.S):
        m = re.match(r'^' + FULL_DATE + r'\s*\W\s*(.+)$', htmllib.unescape(re.sub(r'<[^>]+>', '', item)).strip(), re.I)
        if m:
            out.append({'start': toIso(m.group(1), m.group(2).lower(), int(m.group(3))), 'title': m.group(4).strip()})
    return out


def fetch_events() -> list[dict]:
    expos = parse_cards(http('/exposities'))
    time.sleep(PAUSE_S)
    activities_page = http('/activiteiten')
    activities = parse_cards(activities_page)
    if not expos or not activities:
        raise RuntimeError('geen kaarten op /exposities of /activiteiten (structuur gewijzigd?)')

    def event(title: str, start: str, end: str | None, url: str, is_exhibition: bool) -> dict | None:
        if (end or start) < TODAY:
            return None
        ev = {'title': title, 'date': start, 'venue': VENUE, 'city': 'Leeuwarden', 'province': 'Friesland', 'url': url,
              'source': SOURCE}
        if end and end != start:
            ev['date_end'] = end
        if is_exhibition:
            ev['cats'] = ['expositie']
        return ev

    events = [event(c['title'], c['period'][0], c['period'][1], BASE_URL + c['path'], True)
              for c in expos if c['period'] and c['period'][1]]
    events += [event(c['title'], c['period'][0], c['period'][1], BASE_URL + c['path'], False)
               for c in activities if c['period'] and not c['period'][1]]
    events += [event(u['title'], u['start'], None, BASE_URL + '/activiteiten', False) for u in parse_upcoming(activities_page)
               if u['start']]
    return sorted((e for e in events if e), key=lambda e: e['date'])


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
