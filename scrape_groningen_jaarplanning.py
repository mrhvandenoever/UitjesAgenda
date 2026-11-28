"""
scrape_groningen_jaarplanning.py — jaarplanning grote evenementen gemeente Groningen

Gebruik:
    python scrape_groningen_jaarplanning.py              # scrape, sla op in DB
    python scrape_groningen_jaarplanning.py --dry-run    # toon events zonder op te slaan

Tip van Michiel (2026-11-28): het college van Groningen stelt elk jaar de
planning vast van grote evenementen (> 20.000 bezoekers) en publiceert die als
besluit op lokaleregelgeving.overheid.nl, bv. CVDR762465 "Eerste ronde
jaarplanning grote evenementen 2027" (ESNS, Meikermis, Noorderzon, Hullabaloo,
Groningse 4daagse, Winterstad, ...). Officiële bron, ver vooruit (2027 stond al
in juni 2026 vast), met datum, locatie en verwacht aantal bezoekers.

Geen vaste URL: de zoekdienst van het register (SRU, `x-connection=cvdr`) levert
alle regelingen met 'jaarplanning grote evenementen' in de titel; we nemen die
van de maker 'Groningen' (nieuwe jaren en rondes worden dus vanzelf gevonden)
en lezen per regeling de tabellen (per maand: datum | naam | organisatie |
locatie | bezoekers). Plain urllib, geen browser.

Datumvormen in de tabellen (alle gezien): "13 januari 2027 t/m 16 januari 2027",
"26-mrt-27", "5 mei 2027", "23 juli 2027 en 24 juli 2027", "4 & 5 september
2027", "19-aug-2027 t/m 29- aug-2027", "20 augustus 2027 t/m 29 augustus".

Bewust overgeslagen: de rijen 'Summerstage 1..5' -- de acts staan niet in de
planning; scrape_summerstage.py haalt de bevestigde acts met naam van SPOT.
Een planning is een verwachting, geen programma: events kunnen verschuiven of
vervallen; de bron is daarom een aggregator (events_db.AGGREGATOR_SOURCES), zodat
een event dat ook direct (bv. via SPOT/visitgroningen) binnenkomt voorrang krijgt.
"""

import argparse
import html as htmllib
import re
import urllib.parse
import urllib.request
from datetime import date, timedelta
from difflib import SequenceMatcher

from events_db import get_conn, insert_event, log_scrape, init_db
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE   = 'groningen_jaarplanning'
SRU_URL  = 'https://zoekservice.overheid.nl/sru/Search'
DOC_URL  = 'https://lokaleregelgeving.overheid.nl/{cvdr}'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()

MONTHS = {
    'januari': 1, 'jan': 1, 'februari': 2, 'feb': 2, 'maart': 3, 'mrt': 3, 'april': 4, 'apr': 4,
    'mei': 5, 'juni': 6, 'jun': 6, 'juli': 7, 'jul': 7, 'augustus': 8, 'aug': 8,
    'september': 9, 'sep': 9, 'sept': 9, 'oktober': 10, 'okt': 10, 'november': 11, 'nov': 11,
    'december': 12, 'dec': 12,
}
MONTH_PAT = '|'.join(sorted(MONTHS, key=len, reverse=True))
# (?<!\d): niet '27 en 24 juli' uit '23 juli 2027 en 24 juli' (gaf start 27 juli, einde 24 juli)
PAIR_PAT  = re.compile(rf'(?<!\d)(\d{{1,2}})\s+en\s+(\d{{1,2}})\s+({MONTH_PAT})\b(?:\s+(\d{{4}}))?')
TOKEN_PAT = re.compile(rf'(\d{{1,2}})[\s-]+({MONTH_PAT})\b\.?(?:[\s-]+(\d{{4}}|\d{{2}})\b)?')


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def find_documents() -> list[tuple[str, str]]:
    """[(cvdr-id, titel)] van alle Groningse jaarplanningen grote evenementen."""
    query = 'dcterms.title="jaarplanning grote evenementen"'
    url = SRU_URL + '?' + urllib.parse.urlencode({
        'version': '1.2', 'operation': 'searchRetrieve', 'x-connection': 'cvdr',
        'query': query, 'maximumRecords': '50'}, quote_via=urllib.parse.quote)   # %20, geen '+': de SRU-dienst leest '+' letterlijk
    xml = fetch(url)
    docs = []
    for rec in re.findall(r'<(?:gzd:)?record>(.*?)</(?:gzd:)?record>', xml, re.S):
        ident = re.search(r'<dcterms:identifier[^>]*>(CVDR\d+)_\d+</dcterms:identifier>', rec)
        title = re.search(r'<dcterms:title[^>]*>(.*?)</dcterms:title>', rec)
        creator = re.search(r'<dcterms:creator[^>]*>(.*?)</dcterms:creator>', rec)
        if ident and title and creator and creator.group(1).strip() == 'Groningen':
            docs.append((ident.group(1), htmllib.unescape(title.group(1))))
    if not docs:
        raise RuntimeError('geen jaarplanning-documenten gevonden in het register (structuur gewijzigd?)')
    return docs


def parse_dates(cell: str, default_year: int) -> tuple[str, str | None] | None:
    """'6 mei 2027 t/m 16 mei 2027' -> ('2027-05-06', '2027-05-16'); None als niet te lezen."""
    t = cell.lower().replace('&', ' en ')
    t = re.sub(r'-\s+', '-', t)
    t = re.sub(r'\s+', ' ', t).strip()

    m = PAIR_PAT.search(t)                       # "4 en 5 september 2027"
    if m:
        d1, d2, mon, year = m.groups()
        y = int(year) if year else default_year
        return _iso(y, MONTHS[mon], int(d1)), _iso(y, MONTHS[mon], int(d2))

    tokens = TOKEN_PAT.findall(t)
    if not tokens:
        return None
    parsed = []
    for d, mon, y in tokens:
        year = int(y) if y else None
        if year is not None and year < 100:
            year += 2000
        parsed.append([int(d), MONTHS[mon], year])
    first, last = parsed[0], parsed[-1]
    if first[2] is None:
        first[2] = last[2] or default_year
    if last[2] is None:
        last[2] = first[2]
    start = _iso(first[2], first[1], first[0])
    if len(parsed) == 1:
        return (start, None) if start else None
    end = _iso(last[2], last[1], last[0])
    if not start or not end:
        return None
    if end < start:                              # jaarwisseling zonder jaartallen
        end = _iso(last[2] + 1, last[1], last[0])
    return start, (end if end != start else None)


def _iso(year: int, month: int, day: int) -> str | None:
    try:
        return date(year, month, day).isoformat()
    except ValueError:
        return None


def parse_document(cvdr: str, title: str, page: str) -> list[dict]:
    year_m = re.search(r'\b(20\d{2})\b', title)
    default_year = int(year_m.group(1)) if year_m else date.today().year
    url = DOC_URL.format(cvdr=cvdr)
    events = []
    for row in re.findall(r'<tr[^>]*>(.*?)</tr>', page, re.S):
        cells = [re.sub(r'\s+', ' ', htmllib.unescape(re.sub(r'<[^>]+>', ' ', c))).strip()
                 for c in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', row, re.S)]
        if len(cells) < 4 or cells[0].lower().startswith('datum'):
            continue
        when, name, organisation, location = cells[0], cells[1], cells[2], cells[3]
        visitors = cells[4] if len(cells) > 4 else ''
        if not name or name.lower().startswith('summerstage'):
            continue
        dates = parse_dates(when, default_year)
        if not dates:
            continue
        start, end = dates
        if (end or start) < TODAY:
            continue
        extra = [f'organisatie: {organisation}'] if organisation else []
        if visitors:
            extra.append(f'verwacht {visitors} bezoekers')
        ev = {
            'title':    name,
            'date':     start,
            'venue':    (location[:90].rsplit(' ', 1)[0] + '…') if len(location) > 90 else (location or 'Groningen'),
            'city':     'Groningen',
            'province': 'Groningen',
            'url':      url,
            'source':   SOURCE,
            'cats':     ['evenement'],
            'subtitle': 'Jaarplanning grote evenementen gemeente Groningen' + (f' ({"; ".join(extra)})' if extra else ''),
        }
        if end:
            ev['date_end'] = end
        events.append(ev)
    return events


_GENERIC = re.compile(r'\b(festival|markt|kermis|2026|2027|groningen|viering|van|de|het)\b')


def _core(title: str) -> str:
    return re.sub(r'[^a-z0-9]+', '', _GENERIC.sub(' ', title.lower()))


def find_known_elsewhere(ev: dict) -> str | None:
    """Titel van een event van een ándere bron met dezelfde naam rond deze datum.

    Een planning is een verwachting (Winterwelvaart stond op 18-20 dec 2026, de
    echte bronnen zeggen 11-13 dec), dus bij een overeenkomende titel binnen +-45
    dagen wint de andere bron altijd en slaan we het planningsevent over."""
    start = date.fromisoformat(ev['date']) - timedelta(days=45)
    end = date.fromisoformat(ev.get('date_end') or ev['date']) + timedelta(days=45)
    conn = get_conn()
    rows = conn.execute(
        "SELECT title FROM events WHERE source != ? AND date <= ? AND COALESCE(date_end, date) >= ?",
        (SOURCE, end.isoformat(), start.isoformat())).fetchall()
    conn.close()
    mine, mine_full = _core(ev['title']), ev['title'].lower()
    for r in rows:
        other = r['title']
        theirs = _core(other)
        if len(mine) >= 6 and len(theirs) >= 6 and (mine in theirs or theirs in mine):
            return other
        if SequenceMatcher(None, mine_full, other.lower()).ratio() >= 0.85:
            return other
    return None


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    try:
        all_events, seen = [], set()
        for cvdr, title in find_documents():
            for ev in parse_document(cvdr, title, fetch(DOC_URL.format(cvdr=cvdr))):
                key = (ev['title'].lower(), ev['date'])
                if key not in seen:
                    seen.add(key)
                    all_events.append(ev)
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    known = {}
    for ev in all_events:
        other = find_known_elsewhere(ev)
        if other:
            known[(ev['title'], ev['date'])] = other
    all_events = [ev for ev in all_events if (ev['title'], ev['date']) not in known]
    found = len(all_events)
    if dry_run:
        for ev in sorted(all_events, key=lambda e: e['date']):
            end_txt = f" t/m {ev['date_end']}" if ev.get('date_end') else ''
            print(f"    [{ev['date']}{end_txt}] {ev['title']} @ {ev['venue']}")
        for (title, d), other in sorted(known.items(), key=lambda kv: kv[0][1]):
            print(f"    (overgeslagen, al bekend als '{other}'): {title} [{d}]")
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

    print(f"Scraping jaarplanning grote evenementen Groningen [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
