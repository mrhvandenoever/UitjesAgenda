"""
scrape_theaterfestival.py — theater- en locatiefestivals in Drenthe, Groningen, Friesland en Overijssel (theaterfestival.info)

Gebruik:
    python scrape_theaterfestival.py              # scrape, sla op in DB
    python scrape_theaterfestival.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-12-31 (tip Michiel: FestiValderAa, Schipborg). theaterfestival.info is een onafhankelijke gids voor
theaterfestivals in NL/BE (~116 festivals). Per festival een server-gerenderde pagina met schone schema.org-JSON-LD
(`Festival`: name, startDate, endDate, location met plaats, provincie en geo, sameAs = eigen festivalsite). robots.txt
staat alles toe behalve /cms, /functions, /track.php en /stats; wij lezen alleen de homepage en de festivalpagina's.

Werkwijze: de voettekst van elke pagina (`<nav class="footer-provinces">`) groepeert alle festivals per provincie. We nemen
de lijsten Drenthe, Groningen, Friesland en Overijssel (samen ~24 pagina's, dus 25 verzoeken per run met 1 s pauze, eerlijke UA; Overijssel erbij op 2027-01-01 na keuze Michiel, overleg 42) en
lezen per pagina de komende edities. 'Meerdere regio's' en 'Overig' laten we weg.

Let op: de site meldt zelf 'data onder voorbehoud'. Daarom krijgt elk event de ondertitel 'Datum onder voorbehoud' en linkt
het naar de eigen festivalsite (sameAs) als die er is. Festivals waarvan de nieuwe editie nog geen datum heeft, hebben geen
`startDate` en worden overgeslagen. Aggregator-bron: een directe bron (visitgroningen, drenthe.nl, jaarplanning) wint
bij een botsing op titel + datum, zie events_db.AGGREGATOR_SOURCES.

Faalt hard (geen 'Klaar:'-regel -> quarantaine) als de provinciekolommen of de JSON-LD niet meer te lezen zijn.
"""

import argparse
import html as htmllib
import json
import re
import time
import urllib.request
from datetime import date

from events_db import delete_stale, get_conn, init_db, insert_event, log_scrape
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE    = 'theaterfestival'
BASE_URL  = 'https://theaterfestival.info'
UA        = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY     = date.today().isoformat()
PAUSE     = 1.0
PROVINCES = {'Drenthe (NL)': 'Drenthe', 'Groningen (NL)': 'Groningen', 'Friesland (NL)': 'Friesland', 'Overijssel (NL)': 'Overijssel'}
LD_RE     = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.S)


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def festival_paths(page: str) -> dict[str, str]:
    """{pad: provincie} uit de provinciekolommen in de voettekst. Faalt hard als de structuur ontbreekt."""
    nav = re.search(r'<nav class="footer-provinces".*?</nav>', page, re.S)
    if not nav:
        raise RuntimeError('geen footer-provinces in de homepage (site-structuur gewijzigd?)')
    paths: dict[str, str] = {}
    for col in re.split(r'<div class="footer-col-title">', nav.group(0))[1:]:
        title, _, body = col.partition('</div>')
        province = PROVINCES.get(htmllib.unescape(title).strip())
        if not province:
            continue
        for href in re.findall(r'<a href="(/[^"#?]+)"', body):
            paths.setdefault(href, province)
    if not paths:
        raise RuntimeError('geen festivals gevonden in de kolommen Drenthe/Groningen/Friesland/Overijssel')
    return paths


def _first(value):
    return value[0] if isinstance(value, list) and value else value


def editions(page: str) -> list[dict]:
    """Alle JSON-LD-knopen met een startDate (edities)."""
    found = []
    for raw in LD_RE.findall(page):
        try:
            data = json.loads(raw)
        except ValueError:
            continue
        nodes = data.get('@graph', [data]) if isinstance(data, dict) else data
        found += [n for n in nodes if isinstance(n, dict) and n.get('startDate')]
    return found


def clean_title(name: str) -> str:
    return re.sub(r'\s{2,}', ' ', re.sub(r'\s*\b20\d\d\b', '', htmllib.unescape(name or ''))).strip()   # 'Horizontoer 2027 – Ameland' -> 'Horizontoer – Ameland'


def build_events(path: str, province: str, page: str) -> list[dict]:
    events = []
    for ed in editions(page):
        start, end = str(ed['startDate'])[:10], str(ed.get('endDate') or '')[:10]
        if (end or start) < TODAY:
            continue
        place = _first(ed.get('location')) or {}
        addr = place.get('address') or {}
        geo = place.get('geo') or {}
        title = clean_title(ed.get('name', ''))
        if not title:
            continue
        link = _first(ed.get('sameAs'))
        ev = {
            'title':    title,
            'date':     start,
            'city':     addr.get('addressLocality') or place.get('name'),
            'province': addr.get('addressRegion') or province,
            'url':      link if isinstance(link, str) and link.startswith('http') else BASE_URL + path,
            'source':   SOURCE,
            'cats':     ['festival'],
            'subtitle': 'Datum onder voorbehoud',
        }
        if end and end != start:
            ev['date_end'] = end
        if geo.get('latitude') and geo.get('longitude'):
            ev['lat'], ev['lon'] = float(geo['latitude']), float(geo['longitude'])
        events.append(ev)
    return events


def _core(title: str) -> str:
    return re.sub(r'[^a-z0-9]+', '', re.sub(r'\b(festival|20\d\d)\b', '', title.lower()))


def find_known_elsewhere(ev: dict, conn=None) -> str | None:
    """Titel van een event van een ándere bron met dezelfde startdatum en een titel die deze titel bevat (of andersom).
    Gezien met Hongerige Wolf: visitgroningen meldt 'Festival Hongerige Wolf' onder plaats Finsterwolde, wij 'Hongerige Wolf' onder
    'Hongerige Wolf'; de plaatsen verschillen, dus de ontdubbeling bij het exporteren vangt dat niet. De planning van de gemeente
    (groningen_jaarplanning, bv. Noorderzon) telt niet mee: die wint bij het exporteren niet van een directe festivalgids."""
    own = conn is None
    conn = conn or get_conn()
    rows = conn.execute("SELECT title FROM events WHERE source NOT IN (?, 'groningen_jaarplanning') AND date = ?",
                        (SOURCE, ev['date'])).fetchall()
    if own:
        conn.close()
    mine = _core(ev['title'])
    for r in rows:
        theirs = _core(r['title'])
        if len(mine) >= 5 and len(theirs) >= 5 and (mine in theirs or theirs in mine):
            return r['title']
    return None


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    paths = festival_paths(fetch(BASE_URL + '/'))      # faalt hard bij structuurwijziging
    all_events, failed = [], 0
    for i, (path, province) in enumerate(paths.items()):
        if i:
            time.sleep(PAUSE)
        try:
            all_events += build_events(path, province, fetch(BASE_URL + path))
        except Exception as e:
            failed += 1
            print(f"  {path}: {e}")
    if failed == len(paths):
        raise RuntimeError('geen enkele festivalpagina te lezen')
    if not all_events:
        raise RuntimeError('geen komende edities gevonden (JSON-LD gewijzigd?)')

    seen, unique = set(), []
    for ev in all_events:
        key = (ev['title'].lower(), ev['date'])
        if key not in seen:
            seen.add(key)
            unique.append(ev)
    all_events = unique
    covered = {id(ev): find_known_elsewhere(ev) for ev in all_events}
    skipped = [ev for ev in all_events if covered[id(ev)]]
    all_events = [ev for ev in all_events if not covered[id(ev)]]
    for ev in skipped:
        print(f"  al bekend via een andere bron: {ev['title']} ({ev['date']}) = {covered[id(ev)]!r}")
    found = len(all_events)
    print(f"  {len(paths)} festivalpagina's gelezen ({failed} mislukt), {found} komende edities")

    if dry_run:
        for ev in sorted(all_events, key=lambda e: e['date']):
            end_txt = f" t/m {ev['date_end']}" if ev.get('date_end') else ''
            print(f"    [{ev['date']}{end_txt}] {ev['title']} ({ev['city']}, {ev['province']}) -> {ev['url']}")
        print(f"\nDry-run: {found} events gevonden (niets opgeslagen)")
        return found, 0

    if failed == 0:                       # de lijst is volledig: verdwenen of verplaatste edities opruimen
        delete_stale(SOURCE, all_events)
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
    args = parser.parse_args()

    print(f"Scraping theaterfestival.info (Drenthe/Groningen/Friesland/Overijssel) [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
