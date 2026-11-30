"""
scrape_museumhindeloopen.py — Museum Hindeloopen: winterprogramma (lezingen, rondleidingen, workshops, kinderactiviteiten)

Gebruik:
    python scrape_museumhindeloopen.py              # scrape, sla op in DB
    python scrape_museumhindeloopen.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. Drupal-site. robots.txt vraagt `Crawl-delay: 15`; we doen één verzoek per run (`/content/agenda`), dus dat
is vanzelf gerespecteerd. De agenda is één vrije-tekst-tabel onder de kop 'November 2026 t/m maart 2027'; elke regel is
'07 nov (za) 14.00 Kindermiddag ...'. Er staat dus geen jaar bij de datum. Dat jaar halen we NIET uit dag+maand, maar uit de
jaren van de kop en de weekdag tussen haakjes: alleen als precies één van die jaren op die dag de opgegeven weekdag heeft,
nemen we de regel mee (7 nov 2026 is een zaterdag, 7 nov 2027 niet). Klopt de weekdag in geen enkel jaar, dan slaan we de regel over.
Afgelopen regels staan in de bron doorgestreept; die vallen af op datum. De pagina is niet in UTF-8 (cp1252).
Niet meegenomen: 'Expositie Madelief van de Beek' (`/content/expositie-madelief-van-de-beek`: geen datums, 'nog een poosje').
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

SOURCE   = 'museumhindeloopen'
URL      = 'https://www.museumhindeloopen.nl/content/agenda'
VENUE    = 'Museum Hindeloopen, Hindeloopen'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()
MONTHS = {'jan': 1, 'feb': 2, 'mrt': 3, 'apr': 4, 'mei': 5, 'jun': 6, 'jul': 7, 'aug': 8, 'sep': 9, 'okt': 10,
          'nov': 11, 'dec': 12}
WEEKDAYS = {'ma': 0, 'di': 1, 'wo': 2, 'do': 3, 'vr': 4, 'za': 5, 'zo': 6}
ROW_RE = re.compile(r'^(\d{1,2}) ([a-z]{3})[a-z]*\.? ?\((ma|di|wo|do|vr|za|zo)\) ?(?:(\d{1,2})[.:](\d{2}))? ?(.*)$')


def http(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        raw = r.read()
    try:
        return raw.decode('utf-8')
    except UnicodeDecodeError:
        return raw.decode('cp1252', errors='replace')


def toLines(page: str) -> list[str]:
    page = re.sub(r'<(script|style)\b.*?</\1>', '', page, flags=re.S)
    page = re.sub(r'<(?:br|/p|/div|/li|/tr|/td|/h\d)\b[^>]*>', '\n', page)
    page = re.sub(r'<[^>]+>', '', page)
    return [re.sub(r'[\s �]+', ' ', htmllib.unescape(l)).strip() for l in page.split('\n') if l.strip('  �')]


def parse_years(lines: list[str]) -> list[int]:
    """Jaren uit de kop 'November 2026 t/m maart 2027' (alle jaren van het eerste tot het laatste genoemde jaar)."""
    for line in lines:
        m = re.search(r'\b(\d{4}) t/m [a-z]+ (\d{4})\b', line, re.I)
        if m:
            return list(range(int(m.group(1)), int(m.group(2)) + 1))
    return []


def parse_rows(lines: list[str], years: list[int]) -> list[dict]:
    rows = []
    for k, line in enumerate(lines):
        m = ROW_RE.match(line.lower()) if re.match(r'^\d', line) else None
        if not m or m.group(2) not in MONTHS:
            continue
        day, month, weekday = int(m.group(1)), MONTHS[m.group(2)], WEEKDAYS[m.group(3)]
        matching = []
        for year in years:
            try:
                if date(year, month, day).weekday() == weekday:
                    matching.append(year)
            except ValueError:
                continue
        if len(matching) != 1:
            continue
        original = ROW_RE.match(line)  # titel in originele hoofdletters
        text = (original.group(6) if original else m.group(6)).strip() or (lines[k + 1] if k + 1 < len(lines) else '')
        rows.append({'date': date(matching[0], month, day).isoformat(),
                     'time': f"{int(m.group(4)):02d}:{m.group(5)}" if m.group(4) else None, 'text': text})
    return rows


def build_event(row: dict) -> dict:
    title, _, rest = (' ' + row['text']).partition(' door ')
    ev = {'title': title.strip(' |:'), 'date': row['date'], 'time': row['time'], 'venue': VENUE, 'city': 'Hindeloopen',
          'province': 'Friesland', 'url': URL, 'source': SOURCE}
    if rest:
        ev['subtitle'] = 'door ' + rest.strip(' |')
    return ev


def fetch_events() -> list[dict]:
    lines = toLines(http(URL))
    years = parse_years(lines)
    if not years:
        raise RuntimeError("geen kop 'November 2026 t/m maart 2027' op de agenda (structuur gewijzigd?)")
    rows = [r for r in parse_rows(lines, years) if r['date'] >= TODAY]
    return sorted((build_event(r) for r in rows), key=lambda e: (e['date'], e['time'] or ''))


def scrape(dry_run: bool = False) -> tuple[int, int]:
    try:
        all_events = fetch_events()
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in all_events:
            print(f"    [{ev['date']} {ev['time'] or '?'}] {ev['title']}  {ev.get('subtitle', '')}")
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
