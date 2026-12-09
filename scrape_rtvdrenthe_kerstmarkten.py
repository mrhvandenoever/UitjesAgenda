"""
scrape_rtvdrenthe_kerstmarkten.py — kerstmarkten & winterfairs in Drenthe
(kaart in het RTV Drenthe-artikel "Deze kerstmarkten en winterfairs zijn er dit jaar in Drenthe")

Gebruik:
    python scrape_rtvdrenthe_kerstmarkten.py              # scrape, sla op in DB
    python scrape_rtvdrenthe_kerstmarkten.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-12-09 (verzoek Michiel; het Groningse tegenstuk is scrape_rtvnoord_kerstmarkten.py).
Werkt NIET hetzelfde als Groningen: het artikel zelf bevat geen lijst, alleen een ingebedde Localfocus-kaart
(localfocuswidgets.net/<widget>). Die kaart leest een Google Sheet van de redactie via
`localfocuswidgets.net/drive/getdrive/<sheet-id>`: een JSON-tabel [kop, rij, rij, ...] met kolommen
Plaats | Lengtegraad | Breedtegraad | Datum | Tijdstip | Informatie. Dat is dezelfde aanvraag die elke lezer van het
artikel doet; localfocuswidgets.net heeft geen robots.txt, rtvdrenthe.nl staat het artikel toe (Allow: /).

Eigenaardigheden van de bron:
  - Geen titel en geen adres: de titel wordt "Kerstmarkt <plaats>", de beschrijving gaat naar de subtitle.
  - De kolomkoppen Lengtegraad/Breedtegraad zijn omgewisseld (52.98 is de breedte): de coördinaten worden op
    waarde herkend, niet op naam.
  - Datum en tijd zijn vrije tekst ('11,12 en 13 december', '18 december, 19 december en 20 december'); zie
    parse_dates(). Zonder jaar: het eerstvolgende voorkomen.
  - De redactie vult de sheet door december aan en corrigeert hem; daarom delete_stale (de lijst is het hele programma).
  - Het sheet-id hoort bij het artikel van dit jaar. Volgend jaar is er een nieuw artikel/widget: dan faalt de scraper
    hard (geen "Klaar:"-regel) en zet run_weekly_refresh.py hem in quarantaine i.p.v. 0 events te melden.
"""

import argparse
import json
import re
import urllib.request
from datetime import date, timedelta
from difflib import SequenceMatcher

from events_db import delete_stale, get_conn, init_db, insert_event, log_scrape
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE = 'rtvdrenthe_kerstmarkten'
SHEET_URL = 'https://localfocuswidgets.net/drive/getdrive/1Pr51mdWDon_um0GFZZicnJICvg99fWC3Tuj8YjYYcP8'
PAGE_URL = 'https://www.rtvdrenthe.nl/nieuws/19006575/deze-kerstmarkten-en-winterfairs-zijn-er-dit-jaar-in-drenthe'
UA = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
PROVINCE = 'Drenthe'

MONTHS = {'januari': 1, 'februari': 2, 'maart': 3, 'april': 4, 'mei': 5, 'juni': 6, 'juli': 7, 'augustus': 8,
          'september': 9, 'oktober': 10, 'november': 11, 'december': 12}
DATE_PAT = re.compile(r'\b(\d{1,2})\b\s*(' + '|'.join(MONTHS) + r')?', re.I)
TIME_PAT = re.compile(r'\b(\d{1,2})[.:](\d{2})\b')
# Schrijfvarianten in de sheet -> de plaats zoals de rest van de agenda die schrijft.
CITY_FIX = {'Emmer-Compacuum': 'Emmer-Compascuum', 'Assen-Oost': 'Assen', 'Meppel en Nijeveen': 'Meppel'}
# Titelwoorden die bijna elke markt bevat (zie scrape_rtvnoord_kerstmarkten.py).
_GENERIC = re.compile(r'\b(kerstmarkt(en)?|kerst|winter(fair|markt)?|fair|markt|2026)\b')


def fetch_rows() -> list[list[str]]:
    req = urllib.request.Request(SHEET_URL, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as r:
        rows = json.loads(r.read().decode('utf-8'))
    if not isinstance(rows, list) or len(rows) < 2 or not all(isinstance(r, list) for r in rows):
        raise ValueError('onverwachte opmaak van de sheet (site gewijzigd?)')
    if [c.strip().lower() for c in rows[0][:6]] != ['plaats', 'lengtegraad', 'breedtegraad', 'datum', 'tijdstip', 'informatie']:
        raise ValueError(f'andere kolomkoppen dan verwacht: {rows[0]}')
    return rows[1:]


def parse_dates(text: str, today: date) -> list[date]:
    """'11,12 en 13 december' -> [11, 12, 13 dec]; '19 december en 20 december' -> [19, 20 dec].
    Een dagnummer zonder maand neemt de eerstvolgende maand in de tekst. Zonder jaar: het eerstvolgende voorkomen
    (een datum die al meer dan een half jaar voorbij is, hoort bij volgend jaar)."""
    found = [(int(d), m.lower() if m else None) for d, m in DATE_PAT.findall(text)]
    month = None
    resolved = []
    for day, name in reversed(found):          # van achter naar voren: 'maand' geldt voor de dagen ervoor
        month = MONTHS[name] if name else month
        resolved.append((day, month))
    dates = []
    for day, mon in reversed(resolved):
        if mon is None:
            continue
        try:
            d = date(today.year, mon, day)
        except ValueError:
            continue
        if d < today - timedelta(days=180):
            d = date(today.year + 1, mon, day)
        dates.append(d)
    return sorted(set(dates))


def first_time(text: str) -> str | None:
    m = TIME_PAT.search(text or '')
    return f'{int(m.group(1)):02d}:{m.group(2)}' if m else None


def split_runs(dates: list[date]) -> list[list[date]]:
    runs: list[list[date]] = []
    for d in sorted(set(dates)):
        if runs and runs[-1][-1] + timedelta(days=1) == d:
            runs[-1].append(d)
        else:
            runs.append([d])
    return runs


def city_of(place: str) -> str:
    place = place.strip()
    return CITY_FIX.get(place) or re.sub(r'\s*\(.*?\)\s*', '', place).strip()


def lat_lon(a: str, b: str) -> tuple[float | None, float | None]:
    """De kolommen zijn omgewisseld in de bron: de waarde rond 52-53 is de breedtegraad."""
    try:
        x, y = float(a), float(b)
    except ValueError:
        return None, None
    lat, lon = (x, y) if x > y else (y, x)
    return (lat, lon) if 52.0 <= lat <= 53.6 and 5.9 <= lon <= 7.3 else (None, None)


def shorten(text: str, limit: int = 160) -> str:
    text = ' '.join((text or '').split())
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(' ', 1)[0].rstrip(',.;:') + '…'


def build_events(rows: list[list[str]], today: date) -> list[dict]:
    events = []
    for row in rows:
        if len(row) < 6 or not row[0].strip():
            continue
        place, a, b, dates_txt, hours_txt, info = (c.strip() for c in row[:6])
        dates = parse_dates(dates_txt, today)
        if not dates:
            print(f'  WAARSCHUWING: geen datum te lezen bij {place!r}: {dates_txt!r}')
            continue
        lat, lon = lat_lon(a, b)
        hours = ' '.join(hours_txt.split())
        for run in split_runs(dates):
            if run[-1] < today:
                continue
            ev = {
                'title': f'Kerstmarkt {place}', 'date': run[0].isoformat(), 'city': city_of(place),
                'province': PROVINCE, 'source': SOURCE, 'url': PAGE_URL, 'cats': ['kerstmarkt'],
                'time': first_time(hours_txt), 'lat': lat, 'lon': lon,
                'subtitle': ' · '.join(p for p in (shorten(info), hours) if p) or None,
            }
            if len(run) > 1:
                ev['date_end'] = run[-1].isoformat()
            events.append(ev)
    return events


def _core(title: str) -> str:
    return re.sub(r'[^a-z0-9]+', '', _GENERIC.sub(' ', title.lower()))


def find_known_elsewhere(ev: dict) -> str | None:
    """Titel van een bestaand event van een ándere bron dat dit event al dekt (zelfde plaats, overlappende dagen)."""
    start, end = ev['date'], ev.get('date_end') or ev['date']
    conn = get_conn()
    rows = conn.execute(
        """SELECT title, date, COALESCE(date_end, date) AS last FROM events WHERE source != ? AND lower(city) = lower(?)
           AND date <= ? AND COALESCE(date_end, date) >= ?""", (SOURCE, ev['city'] or '', end, start)).fetchall()
    conn.close()
    # Overlap is niet genoeg: een bierfestival op alleen 12 dec is niet de driedaagse markt van 11 t/m 13 dec (Hoogeveen,
    # 2026-12-09). Zelfde begin- of einddag, of een eendaagse markt binnen een langer event.
    rows = [r for r in rows if r['date'] == start or r['last'] == end or (start == end and r['date'] <= start <= r['last'])]
    mine_full, mine = ev['title'].lower(), _core(ev['title'])
    for r in rows:
        other = r['title']
        theirs = _core(other)
        if mine and theirs and (mine in theirs or theirs in mine):
            return other
        if SequenceMatcher(None, mine_full, other.lower()).ratio() >= 0.8:
            return other
    return None


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    # Faalt hard bij netwerk- of structuurfout: bewust niet afgevangen (zie docstring).
    rows = fetch_rows()
    events = build_events(rows, date.today())
    found = len(events)

    if dry_run:
        for ev in sorted(events, key=lambda e: e['date']):
            end_txt = f" t/m {ev['date_end']}" if ev.get('date_end') else ''
            dup = find_known_elsewhere(ev)
            flag = f"   [bestaat al: {dup}]" if dup else ''
            print(f"  [{ev['date']}{end_txt}] {ev['time'] or '     '} {ev['title']} ({ev['city']}){flag}")
        print(f'\nDry-run: {found} events uit {len(rows)} rijen (niets opgeslagen)')
        return found, 0

    delete_stale(SOURCE, events)
    if unchanged(SOURCE, events):
        log_scrape(SOURCE, found, 0, notes='ongewijzigd sinds vorige run, geskipt')
        print(f'✓ Klaar: {found} gevonden, geen wijzigingen sinds vorige run (geskipt)')
        return found, 0

    added = skipped = 0
    for ev in events:
        if find_known_elsewhere(ev):
            skipped += 1
            continue
        if insert_event(ev):
            added += 1
    log_scrape(SOURCE, found, added)
    print(f'✓ Klaar: {found} gevonden, {added} nieuw in DB, {skipped} al via andere bron bekend')
    return found, added


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    print(f"Scraping RTV Drenthe-kerstmarktenkaart [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
