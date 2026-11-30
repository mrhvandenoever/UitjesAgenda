"""
scrape_museumbelvedere.py — Museum Belvédère (Oranjewoud) en dependance Afslag BLV (Heerenveen): tentoonstellingen en agenda

Gebruik:
    python scrape_museumbelvedere.py              # scrape, sla op in DB
    python scrape_museumbelvedere.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. friesland.nl slaat 'expositie'/'tentoonstelling' over, dus deze exposities stonden niet in de database.
robots.txt bestaat niet (404). Server-rendered Django-CMS; geen JSON, dus we lezen de tekstregels.

Bronnen (één verzoek per pagina, 1,1 s pauze):
- `/nl/nu_te_zien/` linkt naar de zalen (oostvleugel, westvleugel, Afslag BLV): de subpagina's volgen we via die links zodat een
  nieuwe zaal vanzelf meekomt. Per tentoonstelling staat er een titelregel en direct daaronder een datumregel
  ('17 oktober 2026 – 17 januari 2027', '09 oktober 2026 t/m 17 januari 2027').
- `/nl/verwacht/` (komende tentoonstelling) en `/nl/activiteiten/agenda/` (alleen items met 'Binnenkort: <dag> D maand JJJJ').

Bewust overgeslagen (geen datum verzinnen, zie scrape_debuitenplaats.py): regels met alleen 'Verwacht: zomer 2027' en 'half maart'
als einddatum (de tentoonstelling krijgt dan alleen een startdatum), en 'Kamerpresentaties ... t/m 17 januari 2027' (alleen einddatum).
Een datumregel zonder jaar bij de start ('09 oktober t/m 17 januari 2026') krijgt het jaar van de einddatum, min één als de start
dan na het einde valt; de bron heeft hier een typefout (Frieda Hunziker, jaar 2026 ipv 2027), die valt daardoor in het verleden af.
De Heerenveense dependance ligt in dezelfde school als Museum Heerenveen (Minckelersstraat 11).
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

SOURCE   = 'museumbelvedere'
BASE_URL = 'https://www.museumbelvedere.nl'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()
PAUSE_S  = 1.1
VENUE_MAIN   = ('Museum Belvédère, Oranjewoud', 'Oranjewoud')
VENUE_AFSLAG = ('Afslag BLV (Museum Belvédère), Heerenveen', 'Heerenveen')
MONTHS = {'januari': 1, 'februari': 2, 'maart': 3, 'april': 4, 'mei': 5, 'juni': 6, 'juli': 7, 'augustus': 8,
          'september': 9, 'oktober': 10, 'november': 11, 'december': 12}
MONTH_RE = '|'.join(MONTHS)
DAY_MONTH = r'(\d{1,2}) (' + MONTH_RE + r')'


def http(path: str) -> str:
    req = urllib.request.Request(BASE_URL + path, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def toLines(page: str) -> list[str]:
    page = re.sub(r'<(script|style|nav|header|footer)\b.*?</\1>', '', page, flags=re.S)
    page = re.sub(r'<(?:br|/p|/h\d|/div|/li|/strong|/b|/span|/em)\b[^>]*>', '\n', page)
    page = re.sub(r'<[^>]+>', '', page)
    return [re.sub(r'\s+', ' ', htmllib.unescape(l)).strip() for l in page.split('\n') if l.strip()]


def parse_range(line: str) -> tuple[str, str | None] | None:
    """'17 oktober 2026 – 17 januari 2027' -> (start, end); '23 januari – half maart 2027' -> (start, None)."""
    m = re.match(r'^' + DAY_MONTH + r'(?: (\d{4}))? ?(?:–|-|t/m) ?(.*)$', line.strip())
    if not m:
        return None
    day, month, start_year, rest = m.group(1), m.group(2), m.group(3), m.group(4)
    end = re.match(r'^' + DAY_MONTH + r' (\d{4})$', rest)
    if end:
        end_iso = date(int(end.group(3)), MONTHS[end.group(2)], int(end.group(1))).isoformat()
        year = int(start_year) if start_year else int(end.group(3)) - (1 if MONTHS[month] > MONTHS[end.group(2)] else 0)
        return date(year, MONTHS[month], int(day)).isoformat(), end_iso
    vague = re.match(r'^(?:half|eind|begin|medio) (' + MONTH_RE + r') (\d{4})$', rest)
    if vague and not start_year:
        return date(int(vague.group(2)), MONTHS[month], int(day)).isoformat(), None
    return None


def build_exhibitions(lines: list[str], url: str, venue: tuple[str, str]) -> list[dict]:
    out, headline = [], None
    for k, line in enumerate(lines):
        if line.lower().startswith('hoofdtentoonstelling '):
            headline = line[len('hoofdtentoonstelling '):].strip()
            continue
        parsed = parse_range(line) if re.search(r'\d', line) and len(line) < 60 and k > 0 else None
        if not parsed:
            continue
        start, end = parsed
        title = headline if headline and k > 0 and lines[k - 1] in headline else lines[k - 1]
        if (end or start) < TODAY:
            continue
        ev = {'title': title, 'date': start, 'venue': venue[0], 'city': venue[1], 'province': 'Friesland', 'url': url,
              'source': SOURCE, 'cats': ['expositie']}
        if end and end != start:
            ev['date_end'] = end
        out.append(ev)
        headline = None
    return out


def build_agenda(lines: list[str], url: str) -> list[dict]:
    out = []
    for k, line in enumerate(lines):
        m = re.match(r'^Binnenkort: \w+ ' + DAY_MONTH + r' (\d{4})$', line)
        if not m or k < 2:
            continue
        iso = date(int(m.group(3)), MONTHS[m.group(2)], int(m.group(1))).isoformat()
        if iso < TODAY:
            continue
        title = lines[k - 2].rstrip(' |')
        out.append({'title': title, 'date': iso, 'venue': VENUE_MAIN[0], 'city': VENUE_MAIN[1], 'province': 'Friesland',
                    'url': url, 'source': SOURCE, 'subtitle': lines[k - 1] if lines[k - 1] != title else None})
    return out


def fetch_events() -> list[dict]:
    index = http('/nl/nu_te_zien/')
    rooms = sorted(set(re.findall(r'href="(/nl/(?:nu_te_zien|afslag-blv)/[^"#?]+)"', index)))
    rooms = [r for r in rooms if r != '/nl/nu_te_zien/']
    if not rooms:
        raise RuntimeError('geen zaalpagina\'s op /nl/nu_te_zien/ (structuur gewijzigd?)')
    events = []
    for path in rooms + ['/nl/verwacht/']:
        time.sleep(PAUSE_S)
        venue = VENUE_AFSLAG if 'afslag' in path else VENUE_MAIN
        events += build_exhibitions(toLines(http(path)), BASE_URL + path, venue)
    time.sleep(PAUSE_S)
    events += build_agenda(toLines(http('/nl/activiteiten/agenda/')), BASE_URL + '/nl/activiteiten/agenda/')
    seen, uniq = set(), []
    for ev in events:
        key = (ev['title'].lower(), ev['date'])
        if key not in seen:
            seen.add(key)
            uniq.append(ev)
    return sorted(uniq, key=lambda e: e['date'])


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
            print(f"    [{ev['date']}{end_txt}] {ev['title']}  {ev.get('cats', '')}  @ {ev['venue']}")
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
