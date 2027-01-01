"""
scrape_gem_defryskemarren.py — evenementenkalender gemeente De Fryske Marren (Friesland)

Gebruik:
    python scrape_gem_defryskemarren.py              # scrape, sla op in DB
    python scrape_gem_defryskemarren.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-28 op verzoek van Michiel: gemeenten in Friesland, Groningen, Drenthe en
Overijssel als BRON van evenementen (niet als filter of locatie-aanduiding). Gemeenten
publiceren een evenementenkalender met alle evenementen waarvoor een vergunning of melding
is binnengekomen: ook kleine lokale events (Sint Maarten, dorpsfeesten, markten) die
aggregators vaak missen.

Bron: https://www.defryskemarren.nl/direct-regelen/vergunningen-toestemming/evenementenkalender/
Opmaak: HTML-tabellen in uitklapblokken. Oud: Evenement | Plaats | Locatie | Start datum | Eind datum. Sinds 2026-12-31: Datum | Evenement | Locatie,
  jaar uit de blokkop (zie parse()); de site-opmaak wisselt met de kalender van elk nieuw jaar
Plain urllib, geen browser. Aandachtspunten:
  - Het is een vergunningenkalender: er staan ook besloten events en niet-publieke zaken
    tussen ('Besloten Sint Maarten optocht', 'Collecte ...', verjaardagen). Die worden
    uitgefilterd (SKIP_TITLE). Twijfelgevallen blijven staan.
  - Geen beschrijving, vaak geen event-URL: de link gaat naar de kalenderpagina.
  - Laagste prioriteit bij ontdubbelen (events_db: bronnen met prefix 'gem_' = tier 2): een
    event dat ook via een venue of aggregator binnenkomt, wint altijd.
  - Plaatsnaam alleen als die eenduidig in plaatsen.json staat (build_plaatsen.resolve,
    met de provincie als aanwijzing); anders blijft `city` leeg i.p.v. een gok.
"""

import argparse
import html as htmllib
import re
import urllib.request
from datetime import date, timedelta

from build_plaatsen import load_cache, resolve
from events_db import insert_event, log_scrape, init_db
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE    = 'gem_defryskemarren'
GEMEENTE  = 'De Fryske Marren'
PROVINCE  = 'Friesland'
URL       = 'https://www.defryskemarren.nl/direct-regelen/vergunningen-toestemming/evenementenkalender/'
UA        = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY     = date.today()
PLAATSEN  = load_cache()

MONTHS = {'januari': 1, 'jan': 1, 'februari': 2, 'feb': 2, 'maart': 3, 'mrt': 3, 'april': 4, 'apr': 4,
          'mei': 5, 'juni': 6, 'jun': 6, 'juli': 7, 'jul': 7, 'augustus': 8, 'aug': 8, 'september': 9,
          'sep': 9, 'sept': 9, 'oktober': 10, 'okt': 10, 'november': 11, 'nov': 11, 'december': 12, 'dec': 12}
MON = '|'.join(sorted(MONTHS, key=len, reverse=True))
NUMERIC_PAT = re.compile(r'(?<!\d)(\d{1,2})-(\d{1,2})-(\d{4})(?!\d)')
RANGE_PAT   = re.compile(rf'(?<!\d)(\d{{1,2}})\s*(?:t/m|tot en met|tot)\s*(\d{{1,2}})\s+({MON})\b(?:\s+(\d{{4}}))?')
TOKEN_PAT   = re.compile(rf'(?<!\d)(\d{{1,2}})\s+({MON})\b(?:\s+(\d{{4}}))?')
TIME_PAT    = re.compile(r'(?<!\d)(\d{1,2})[.:](\d{2})(?!\d)')
SKIP_TITLE  = re.compile(r'\bbesloten\b|\bpriv[eé]\b|\bcollecte\b|verjaardag|bruiloft|huwelijk|receptie', re.I)


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def clean(fragment: str) -> str:
    return ' '.join(htmllib.unescape(re.sub(r'<[^>]+>', ' ', fragment)).replace('\xa0', ' ').split())


def _iso(y, m, d):
    try:
        return date(y, m, d).isoformat()
    except ValueError:
        return None


def _year_for(month: int, day: int) -> int:
    """Jaartal ontbreekt: het eerstvolgende voorkomen, met 150 dagen tolerantie voor 'net geweest'."""
    y = TODAY.year
    try:
        if date(y, month, day) < TODAY - timedelta(days=150):
            return y + 1
    except ValueError:
        pass
    return y


def parse_when(text: str):
    """'7 november 2026, 19.30 - 23.30 uur' -> ('2026-11-07', None, '19:30'); None als onleesbaar."""
    t = ' '.join(text.lower().split())
    tm = TIME_PAT.search(NUMERIC_PAT.sub(' ', t))
    time_ = f'{int(tm.group(1)):02d}:{tm.group(2)}' if tm and int(tm.group(1)) < 24 else None
    nums = NUMERIC_PAT.findall(t)
    if nums:
        start = _iso(int(nums[0][2]), int(nums[0][1]), int(nums[0][0]))
        end = _iso(int(nums[-1][2]), int(nums[-1][1]), int(nums[-1][0])) if len(nums) > 1 else None
        return (start, end if end != start else None, time_) if start else None
    m = RANGE_PAT.search(t)
    if m:
        d1, d2, mon, yr = m.groups()
        y = int(yr) if yr else _year_for(MONTHS[mon], int(d2))
        start, end = _iso(y, MONTHS[mon], int(d1)), _iso(y, MONTHS[mon], int(d2))
        return (start, end if end != start else None, time_) if start else None
    toks = TOKEN_PAT.findall(t)
    if not toks:
        return None
    parsed = [[int(d), MONTHS[mon], int(y) if y else None] for d, mon, y in toks]
    first, last = parsed[0], parsed[-1]
    if last[2] is None:
        last[2] = first[2] or _year_for(last[1], last[0])
    if first[2] is None:
        if len(parsed) > 1 and any(y for _, _, y in parsed):
            # jaartal alleen bij de einddatum ('8 september t/m 12 september 2027'): zelfde jaar,
            # of een jaar eerder bij een jaarwisseling ('19 december t/m 3 januari 2027')
            first[2] = last[2] if first[1] <= last[1] else last[2] - 1
        else:
            first[2] = _year_for(first[1], first[0])
    start = _iso(first[2], first[1], first[0])
    end = _iso(last[2], last[1], last[0]) if len(parsed) > 1 else None
    if start and end and end < start:
        end = None
    return (start, end if end != start else None, time_) if start else None


def pick_city(places):
    """Eerste (van rechts naar links) kandidaat die eenduidig in plaatsen.json staat."""
    for name in places:
        hit = resolve(PLAATSEN, name.strip(), PROVINCE)
        if hit:
            return name.strip()
    return None


def split_places(text: str):
    """'Warmoltstrjitte 113, Harkema' -> ['Harkema', 'Warmoltstrjitte 113'] (van rechts naar links)."""
    parts = [p.strip() for p in re.split(r',| - ', text) if p.strip()]
    return list(reversed(parts))


def parse(html_: str):
    """Oude opmaak: tabel Evenement | Plaats | Locatie | Start datum | Eind datum (d-m-jjjj).
    Nieuwe opmaak (gezien 2026-12-31, kalender 2027 in uitklapblokken per maand): Datum | Evenement | Locatie, de datum als vrije
    tekst zonder jaartal ('24 t/m 27 juni'). Het jaar komt dan uit de kop van het blok ('December 2026', daarna 'Februari', 'Maart'
    ...: het jaar telt op zodra de maand terugspringt)."""
    rows = []
    year, last_month = None, None
    for block in re.split(r'<div class="yard-blocks-collapse-item">', html_)[1:] or [html_]:
        head = re.search(r'yard-blocks-collapse-item__button[^>]*>(.*?)</button>', block, re.S)
        block_year = None
        if head:
            m = re.match(rf'\s*({MON})(?:\s+(20\d\d))?\s*$', clean(head.group(1)).lower())
            if m:
                month = MONTHS[m.group(1)]
                if m.group(2):
                    year = int(m.group(2))
                elif year is not None and last_month is not None and month < last_month:
                    year += 1
                last_month, block_year = month, year
        for row in re.findall(r'<tr[^>]*>(.*?)</tr>', block, re.S):
            cells = [clean(c) for c in re.findall(r'<td[^>]*>(.*?)</td>', row, re.S)]
            if len(cells) >= 5:
                rows.append({'title': cells[0], 'when': f'{cells[3]} t/m {cells[4]}', 'venue': cells[2], 'places': [cells[1]]})
            elif len(cells) == 3 and cells[1]:
                when = cells[0] if re.search(r'20\d\d', cells[0]) or not block_year else f'{cells[0]} {block_year}'
                place = [p.strip() for p in re.split(r',| te ', cells[2]) if p.strip()]
                rows.append({'title': cells[1], 'when': when, 'venue': cells[2], 'places': list(reversed(place))})
    return rows


def build_events(rows):
    events, seen = [], set()
    for r in rows:
        title = r['title'].strip(' ,-')
        if not title or SKIP_TITLE.search(title):
            continue
        when = parse_when(r['when'])
        if not when:
            continue
        start, end, time_ = when
        if (end or start) < TODAY.isoformat():
            continue
        key = (title.lower(), start, end)
        if key in seen:                      # sommige pagina's tonen elke rij twee keer (bv. Leeuwarden)
            continue
        seen.add(key)
        ev = {
            'title':    title,
            'date':     start,
            'time':     time_,
            'venue':    (r.get('venue') or '').strip() or None,
            'city':     pick_city(r.get('places') or []),
            'province': PROVINCE,
            'url':      URL,
            'source':   SOURCE,
            'cats':     ['evenement'],
            'subtitle': f'Evenementenkalender gemeente {GEMEENTE}',
        }
        if end:
            ev['date_end'] = end
        events.append(ev)
    return events


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    try:
        rows = parse(fetch(URL))
        if not rows:
            raise RuntimeError('geen events gevonden op de kalenderpagina (structuur gewijzigd?)')
        all_events = build_events(rows)
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in sorted(all_events, key=lambda e: (e['date'], e['time'] or '')):
            end_txt = f" t/m {ev['date_end']}" if ev.get('date_end') else ''
            print(f"    [{ev['date']}{end_txt} {ev['time'] or '?'}] {ev['title']} @ {ev['venue'] or '-'} ({ev['city'] or '-'})")
        print(f"\nDry-run: {found} events gevonden (niets opgeslagen)")
        return found, 0

    if unchanged(SOURCE, all_events):
        log_scrape(SOURCE, found, 0, notes='ongewijzigd sinds vorige run, geskipt')
        print(f"✓ Klaar: {found} gevonden, geen wijzigingen sinds vorige run (geskipt)")
        return found, 0

    added = 0
    for ev in all_events:
        if insert_event(ev):
            added += 1
    log_scrape(SOURCE, found, added)
    print(f"✓ Klaar: {found} gevonden, {added} nieuw in DB")
    return found, added


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()

    print(f"Scraping evenementenkalender {GEMEENTE} [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
