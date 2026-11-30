"""
scrape_natuurmuseumfryslan.py — Natuurmuseum Fryslân (Leeuwarden): activiteiten en tijdelijke exposities

Gebruik:
    python scrape_natuurmuseumfryslan.py              # scrape, sla op in DB
    python scrape_natuurmuseumfryslan.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. WordPress; één verzoek: `/programma/` toont per item (custom post type `nmf_programma`) titel, link en een
periode-veld (`wpcf-periode`). robots.txt vraagt `Crawl-delay: 10`; met één verzoek per run is dat vanzelf gerespecteerd.

Items met een volledige datum ('12 december 2026', '19 dec. 2026 t/m 5 jan. 2027') worden events. Overgeslagen: vaste
presentaties en 'Hele jaar'. Een tijdelijke expositie (zoals Mummie Mysteries, inmiddels afgelopen) komt vanzelf mee als hij een
periode met jaartal krijgt; die krijgt cats ['expositie'].

Candlelight-concerten: de lijst geeft alleen 'november, december, januari'. Bij zo'n lijst met alleen maandnamen halen we de
detailpagina op (na 10,5 s wegens Crawl-delay 10) en lezen de programmaregels '*Vivaldi's Vier Jaargetijden: 13 november, 27 november
en 8 januari'. Elke datum wordt een event 'Candlelight: <programma>'.

jaar afgeleid: de bron noemt voor die concerten geen jaar en geen weekdag. Het jaar is het eerste jaar waarin de datum op of na vandaag
min 14 dagen valt, en niet verder dan 12 maanden vooruit (besluit Michiel 2026-11-30). Eén verfijning: de datums in een regel staan
op volgorde, dus alleen de LAATSTE datum wordt zo afgeleid en elke eerdere is het laatste voorkomen vóór de volgende datum. Zonder
dat sprong '13 november' (17 dagen geleden, net buiten de 14 dagen) naar 13 november 2027 en kreeg elk concert een spookdatum een jaar
vooruit. Verlopen concerten (voor vandaag) vallen daarna af. Past er geen jaar bij de laatste datum, dan slaan we de regel over en
melden dat.
Let op: de detailpagina van de microscopiemiddag noemt 'Wanneer: 12 december 2027' terwijl de lijst en de kop 2026 zeggen
(typefout in de bron); de lijst telt.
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

SOURCE   = 'natuurmuseumfryslan'
START    = 'https://natuurmuseumfryslan.nl/programma/'
VENUE    = 'Natuurmuseum Fryslân, Leeuwarden'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY_D  = date.today()
TODAY    = TODAY_D.isoformat()
GRACE    = timedelta(days=14)
HORIZON  = timedelta(days=365)
PAUSE_S  = 10.5  # robots.txt: Crawl-delay 10
MONTHS = {'jan': 1, 'feb': 2, 'mrt': 3, 'maa': 3, 'apr': 4, 'mei': 5, 'jun': 6, 'jul': 7, 'aug': 8, 'sep': 9, 'okt': 10,
          'nov': 11, 'dec': 12}
DATE_RE = r'(\d{1,2}) ([a-z]{3,9})\.? (\d{4})'
PROGRAM_RE = re.compile(r'\*\s*(.+?):\s*(\d{1,2} [a-z]+(?:, \d{1,2} [a-z]+)*(?: en \d{1,2} [a-z]+)?)', re.I)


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


def is_month_list(period: str) -> bool:
    """'november, december, januari': alleen maandnamen, dus een reeks zonder jaar waarvan de datums op de detailpagina staan."""
    parts = [p.strip().lower() for p in period.split(',')]
    return all(p.isalpha() and p[:3] in MONTHS for p in parts)


def derive_dates(day_months: list[tuple[int, int]]) -> list[date] | None:
    """Datums (dag, maand) op volgorde -> datums met afgeleid jaar, of None als de laatste datum geen jaar krijgt (zie docstring)."""
    last_day, last_month = day_months[-1]
    last = None
    for year in range(TODAY_D.year - 1, TODAY_D.year + 2):
        try:
            candidate = date(year, last_month, last_day)
        except ValueError:
            continue
        if candidate >= TODAY_D - GRACE:
            last = candidate
            break
    if last is None or last > TODAY_D + HORIZON:
        return None
    dates = [last]
    for day, month in reversed(day_months[:-1]):
        try:
            earlier = date(dates[0].year, month, day)
            dates.insert(0, earlier if earlier < dates[0] else date(dates[0].year - 1, month, day))
        except ValueError:
            return None
    return dates


def parse_program(page: str) -> list[tuple[str, list[tuple[int, int]]]]:
    """Programmaregels '*Naam: 13 november, 27 november en 8 januari' -> [(naam, [(13, 11), (27, 11), (8, 1)])]."""
    text = htmllib.unescape(re.sub(r'<[^>]+>', '', re.sub(r'<(?:br|/p)\b[^>]*>', '\n', page)))
    program = []
    for line in text.split('\n'):
        m = PROGRAM_RE.fullmatch(line.strip())
        if not m:
            continue
        pairs = re.findall(r'(\d{1,2}) ([a-z]+)', m.group(2).lower())
        if all(month[:3] in MONTHS for _, month in pairs):
            program.append((m.group(1).strip(), [(int(day), MONTHS[month[:3]]) for day, month in pairs]))
    return program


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


def fetch_candlelight(item: dict) -> tuple[list[dict], list[str]]:
    """Eén event per concertdatum uit de programmaregels op de detailpagina van een item met alleen maandnamen."""
    time.sleep(PAUSE_S)
    events, skipped = [], []
    for name, day_months in parse_program(http(item['url'])):
        dates = derive_dates(day_months)
        if not dates:
            skipped.append(f"{name}: geen jaar af te leiden voor de laatste datum van {day_months}")
            continue
        title = name if name.lower().startswith('candlelight') else f"Candlelight: {name}"
        for d in dates:
            if d >= TODAY_D:
                events.append({'title': title, 'date': d.isoformat(), 'venue': VENUE, 'city': 'Leeuwarden',
                               'province': 'Friesland', 'url': item['url'], 'source': SOURCE})
        print(f"  jaar afgeleid: '{name}: {', '.join(f'{d}/{m}' for d, m in day_months)}' -> "
              f"{', '.join(d.isoformat() for d in dates)}")
    return events, skipped


def fetch_events() -> tuple[list[dict], list[str]]:
    items = parse_items(http(START))
    if not items:
        raise RuntimeError('geen programma-items op /programma/ (structuur gewijzigd?)')
    events, skipped = [], []
    for item in items:
        if is_month_list(item['period']):
            more, more_skipped = fetch_candlelight(item)
            events += more
            skipped += more_skipped
            continue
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
    return sorted(events, key=lambda e: (e['date'], e['title'])), skipped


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
