"""
scrape_museumdrachten.py — Museum Dr8888 (Drachten): komende tentoonstellingen

Gebruik:
    python scrape_museumdrachten.py              # scrape, sla op in DB
    python scrape_museumdrachten.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. WordPress op `museumdrachten.nl` (het `www.`-adres stuurt door). robots.txt staat alles toe, geen Crawl-delay.
`/agenda/` toont kaarten met een label ('Doorlopend' of 'te zien vanaf 12 december'); per kaart met datum halen we de detailpagina
op voor de locatie, want het gebouw aan het Museumplein is tijdelijk gesloten en de expositie hangt in de Goddelijke Verlosserkerk.
Doorlopende kaarten (Van Doesburg-Rinsemahuis, Dada-monument) hebben geen datum en vallen af.

jaar afgeleid: de bron noemt geen jaar ('te zien vanaf 12 december'). Het jaar is het eerste jaar waarin de datum op of na
vandaag min 14 dagen valt, en niet verder dan 12 maanden vooruit (besluit Michiel 2026-11-30). Staat er een weekdag bij, dan moet die
kloppen, anders slaan we het over en melden dat. Heeft de bron een begin- én einddatum ('12 december t/m 28 februari'), dan telt de
EINDdatum voor het jaar (anders zou een lopende expositie een jaar vooruit springen). Een kaart met alleen 't/m <datum>' blijft
overgeslagen. Zonder einddatum krijgt het event geen cats ['expositie'], want een expositie zonder date_end blijft altijd zichtbaar.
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

SOURCE   = 'museumdrachten'
BASE_URL = 'https://museumdrachten.nl'
START    = BASE_URL + '/agenda/'
VENUE    = 'Museum Dr8888, Drachten'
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
LABEL_RE = re.compile(rf'(?:vanaf |van )?(\d{{1,2}}) ({MONTH_RE})(?: t/m (\d{{1,2}}) ({MONTH_RE}))?', re.I)
WEEKDAY_RE = re.compile(rf'\b({"|".join(WEEKDAYS)})\s+(\d{{1,2}})\s+({MONTH_RE})\b', re.I)


def http(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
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
    """True als de tekst een weekdag bij de begindatum noemt ('zaterdag 12 december') die niet klopt."""
    for weekday, day, month in WEEKDAY_RE.findall(text):
        if (int(day), MONTHS[month.lower()]) == (start.day, start.month):
            return WEEKDAYS[weekday.lower()] != start.weekday()
    return False


def parse_cards(page: str) -> list[dict]:
    cards = []
    for chunk in re.split(r'<div class="main-post-card', page)[1:]:
        link = re.search(r'href="([^"]+)" class="link-cover"', chunk)
        title = re.search(r'<h3 class="bold-h3">(.*?)</h3>', chunk, re.S)
        labels = [toText(l) for l in re.findall(r'<label class="[a-z]+-label">(.*?)</label>', chunk, re.S)]
        if link and title:
            cards.append({'url': link.group(1), 'title': toText(title.group(1)), 'labels': labels})
    return cards


def parse_location(page: str) -> str | None:
    """'Vanaf 12 december te zien in de Goddelijke Verlosserkerk' -> 'Goddelijke Verlosserkerk'."""
    for line in re.sub(r'<[^>]+>', '\n', page).split('\n'):
        m = re.fullmatch(r'\s*Vanaf \d{1,2} \w+ te zien in (?:de |het )?(.{3,60}?)\s*', htmllib.unescape(line))
        if m:
            return m.group(1)
    return None


def fetch_events() -> tuple[list[dict], list[str]]:
    cards = parse_cards(http(START))
    if not cards:
        raise RuntimeError('geen kaarten op /agenda/ (structuur gewijzigd?)')
    events, skipped = [], []
    for card in cards:
        label = next((l for l in card['labels'] if 'te zien' in l.lower()), None)
        if not label:
            continue  # 'Doorlopend': geen datum
        m = LABEL_RE.search(label)
        if not m:
            skipped.append(f"{card['title']}: label '{label}' zonder begindatum")
            continue
        end_dm = (int(m.group(3)), MONTHS[m.group(4).lower()]) if m.group(3) else None
        derived = derive_dates((int(m.group(1)), MONTHS[m.group(2).lower()]), end_dm)
        if not derived:
            skipped.append(f"{card['title']}: geen jaar af te leiden uit '{label}'")
            continue
        start, end = derived
        if has_wrong_weekday(label, start):
            skipped.append(f"{card['title']}: weekdag in '{label}' klopt niet met {start.isoformat()}")
            continue
        if (end or start) < TODAY_D:
            continue
        time.sleep(PAUSE_S)
        location = parse_location(http(card['url']))
        ev = {'title': card['title'], 'date': start.isoformat(), 'city': 'Drachten', 'province': 'Friesland', 'url': card['url'],
              'source': SOURCE, 'venue': f'{location} (Museum Dr8888), Drachten' if location else VENUE}
        if end:
            ev['date_end'] = end.isoformat()
            ev['cats'] = ['expositie']
        events.append(ev)
        print(f"  jaar afgeleid: '{label}' -> {ev['date']}")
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
            print(f"    [{ev['date']}{end_txt}] {ev['title']}  @ {ev['venue']}  {ev.get('cats', '')}  {ev['url']}")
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
