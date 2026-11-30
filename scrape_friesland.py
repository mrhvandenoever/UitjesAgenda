"""
scrape_friesland.py — scrape friesland.nl/nl/plannen/evenementen/agenda

Gebruik:
    python scrape_friesland.py              # scrape, sla op in DB
    python scrape_friesland.py --dry-run    # toon events zonder op te slaan

Na afloop:
    python events_db.py export     # exporteer DB naar events_categorized.json
    python gen_uitjes.py           # genereer index.html

Noot: friesland.nl heeft ~1236 events op ~69 pagina's (?page=N).
Event-links: /nl/plannen/evenementen/agenda/ID/slug
"""

import urllib.request
import ssl
import re
import argparse
from datetime import datetime, date, timedelta
from events_db import insert_event, log_scrape, init_db
from page_cache import unchanged
from ssl_fix import create_context
from parallel_fetch import fetch_many

SSL_CTX = create_context()

SOURCE   = 'friesland.nl'
BASE_URL = 'https://www.friesland.nl/nl/plannen/evenementen/agenda'
PROVINCE = 'Friesland'
TODAY    = date.today().isoformat()
PER_PAGE = 18

# Titelwoorden → skip (activiteiten, geen evenementen)
SKIP_TITLE_WORDS = {
    'rondvaart', 'dagtocht', 'kanotocht', 'zeehondentocht', 'etmaal op de waddenzee',
    'wandeling', 'wandeltocht', 'excursie', 'rondleiding',
    'expositie', 'tentoonstelling', 'fotoexpositie', 'kunstexpositie',
    'workshop', 'cursus', 'lezing', 'meditatie', 'yoga',
    'openluchtdienst', 'kerkdienst',
    'wellness', 'sauna',
    'zeilen voor volwassenen', 'zeilmaatjes', 'zeilweekend', 'zeilreis',
    'zwaardbootles', 'zeilweek',
    'openstelling bruggen',
    'zwembad', 'zwemmen',
    'fietsweek', 'fietstocht', 'fietslan',
    'ouder-kind-dag',
    'wadlopen', 'vogelexcursie', 'vlinderexcursie',
    'seizoenswandeling', 'veenexcursie', 'wilde bloemen',
    'kayak', 'kajakken', 'sloeptocht',
    'open tuin',
    'beurtveer',
}

MONTHS_NL = {
    'januari': '01', 'februari': '02', 'maart': '03', 'april': '04',
    'mei': '05', 'juni': '06', 'juli': '07', 'augustus': '08',
    'september': '09', 'oktober': '10', 'november': '11', 'december': '12',
}


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={
        'User-Agent': 'Mozilla/5.0 (compatible; uitjesagenda-bot/1.0)',
        'Accept-Language': 'nl-NL,nl;q=0.9',
    })
    with urllib.request.urlopen(req, timeout=15, context=SSL_CTX) as r:
        return r.read().decode('utf-8')


def unescape(s: str) -> str:
    return (s.replace('&amp;', '&').replace('&#039;', "'")
             .replace('&quot;', '"').replace('&lt;', '<').replace('&gt;', '>').strip())


def parse_date(date_str: str) -> tuple[str, str | None] | None:
    """Pakt de datum uit de datumstring. Retourneert (start_iso, end_iso).

    Zelfde fix als scrape_drenthe.py (2026-08-17, zie decisions.md): een
    volledig bereik ("21 t/m 23 augustus" — start- én einddag) levert nu ook
    een date_end op. "t/m N maand" zonder zichtbare startdag blijft bewust
    ongewijzigd (ambigu, zie overleg.md)."""
    s = date_str.strip().lower()
    if any(w in s for w in ('wekelijks', 'maandelijks', 'dagelijks')):
        return None
    weekday = next((i for i, dag in enumerate(('maandag', 'dinsdag', 'woensdag', 'donderdag', 'vrijdag', 'zaterdag', 'zondag')) if dag in s), None)
    for dag in ('maandag', 'dinsdag', 'woensdag', 'donderdag',
                'vrijdag', 'zaterdag', 'zondag'):
        s = s.replace(dag, '').strip()

    year_m = re.search(r'\b(202\d)\b', s)
    year   = int(year_m.group(1)) if year_m else datetime.now().year

    def make_date(day: int, month_n: str, roll_year: bool) -> date | None:
        try:
            d = date(year, int(month_n), day)
        except ValueError:
            return None
        # Een evenement dat net voorbij is, blijft een paar dagen op de lijst staan: dat hoort bij dit jaar (export toont alleen toekomst), niet bij volgend jaar
        if roll_year and not year_m and (date.fromisoformat(TODAY) - d).days > 30:
            try:
                d = date(year + 1, int(month_n), day)
            except ValueError:
                return None
        # Geen jaartal in de bron: het jaar waarin de weekdag uit de tekst klopt (eerste jaar vanaf 30 dagen geleden); zo krijgt een
        # evenement meer dan 12 maanden vooruit niet het verkeerde jaar. Klopt de weekdag in geen enkel jaar, dan blijft de oude schatting.
        if roll_year and not year_m and weekday is not None:
            floor = date.fromisoformat(TODAY) - timedelta(days=30)
            for candidate_year in (year, year + 1, year + 2):
                try:
                    cand = date(candidate_year, int(month_n), day)
                except ValueError:
                    continue
                if cand >= floor and cand.weekday() == weekday:
                    return cand

        return d

    m_range = re.search(
        r'(\d{1,2})\s*t/m\s*(\d{1,2})\s*'
        r'(januari|februari|maart|april|mei|juni|juli|augustus|'
        r'september|oktober|november|december)',
        s
    )
    if m_range:
        start_day, end_day, month_name = m_range.groups()
        month_n = MONTHS_NL.get(month_name)
        if not month_n:
            return None
        start = make_date(int(start_day), month_n, roll_year=True)
        if not start:
            return None
        end = make_date(int(end_day), month_n, roll_year=False)
        if not end or end < start:
            end = start
        return start.isoformat(), end.isoformat()

    m = re.search(
        r'(\d{1,2})\s*(?:t/m\s*\d{1,2}\s*)?'
        r'(januari|februari|maart|april|mei|juni|juli|augustus|'
        r'september|oktober|november|december)',
        s
    )
    if not m:
        return None

    month_n = MONTHS_NL.get(m.group(2))
    if not month_n:
        return None

    d = make_date(int(m.group(1)), month_n, roll_year=True)
    if not d:
        return None

    return d.isoformat(), None


def should_include(title: str) -> bool:
    t = title.lower()
    return not any(w in t for w in SKIP_TITLE_WORDS)


def genre_from_title(title: str) -> str:
    t = title.lower()
    if any(w in t for w in ('festival', 'feest', 'ballonfeesten', 'sneekweek',
                             'lemsterwike', 'volksvermaak', 'monumentendag',
                             'marktfeest', 'havenfeest', 'straatfestival')):
        return 'Festival'
    if any(w in t for w in ('skûtsjesilen', 'skutsjesilen', 'kaatswedstrijd',
                             'fierljep', 'profronde', 'race', 'autocross',
                             'kampioenschap', 'wedstrijd', 'toernooi')):
        return 'Sport'
    if any(w in t for w in ('concert', 'muziek', 'optreden', 'livemuziek',
                             'zomerconcert', 'zangavond', 'band', 'tribute',
                             'session', 'lazy sunday')):
        return 'Muziek'
    if any(w in t for w in ('theater', 'voorstelling', 'cabaret', 'musical',
                             'opera', 'toneel', 'straattheater', 'imaginarium')):
        return 'Theater'
    if any(w in t for w in ('markt', 'braderie', 'beurs', 'vlooienmarkt')):
        return 'overig'
    return 'overig'


def parse_page(html: str) -> list[dict]:
    """Parse één pagina resultaten, geef lijst van ruwe event-dicts terug."""
    titles   = [unescape(t) for t in
                re.findall(r'<span class="description__headtext[^"]*">([^<]+)</span>', html)]
    date_raw = re.findall(r'<p class="description__date[^"]*">(.*?)</p>', html, re.DOTALL)
    cities   = re.findall(
        r'city-description__wrapper[^>]*>.*?<span class="description__text">([^<]+)</span>',
        html, re.DOTALL)
    links    = re.findall(r'href="(/nl/plannen/evenementen/agenda/\d[^"]+)"', html)
    return [
        {
            'title':    titles[i],
            'date_str': date_raw[i].strip() if i < len(date_raw) else '',
            'city':     unescape(cities[i]).title() if i < len(cities) else '',
            'url':      'https://www.friesland.nl' + links[i] if i < len(links) else '',
        }
        for i in range(len(titles))
    ]


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    found = added = 0
    all_events = []

    # Pagina 1: ook totaal aantal detecteren
    url1 = f"{BASE_URL}?page=1"
    print(f"  Ophalen {url1}...", end=' ', flush=True)
    try:
        html1 = fetch(url1)
    except Exception as e:
        print(f"FOUT: {e}")
        return 0, 0

    total_m = re.search(r'van\s+([\d.]+)\s+resultaten', html1)
    total   = int(total_m.group(1).replace('.', '')) if total_m else 1236
    n_pages = (total + PER_PAGE - 1) // PER_PAGE
    print(f"{total} events op {n_pages} pagina's")

    all_raw = parse_page(html1)

    # Pagina's 2..n_pages gelijktijdig ophalen (Niveau B, overleg.md punt 2 /
    # decisions.md 2026-08-16) i.p.v. één voor één met een sleep ertussen —
    # de concurrency-limiet in parallel_fetch.py (default 5) is zelf al de
    # snelheidsrem, dus geen aparte sleep meer nodig.
    pages = list(range(2, n_pages + 1))
    for p, (html, exc) in zip(pages, fetch_many(pages, lambda pg: fetch(f"{BASE_URL}?page={pg}"))):
        if exc is not None:
            print(f"  Pagina {p} fout: {exc}")
            continue
        all_raw.extend(parse_page(html))

    print(f"  Totaal opgehaald: {len(all_raw)} kandidaten")

    for raw in all_raw:
        title = raw['title']
        if not should_include(title):
            continue

        parsed = parse_date(raw['date_str'])
        if not parsed:
            continue
        start_iso, end_iso = parsed

        found += 1
        city  = raw['city']
        url_e = raw['url']
        genre = genre_from_title(title)

        ev = {
            'title':    title,
            'date':     start_iso,
            'city':     city,
            'province': PROVINCE,
            'genre':    genre,
            'source':   SOURCE,
            'url':      url_e,
        }
        if end_iso and end_iso != start_iso:
            ev['date_end'] = end_iso
        if not dry_run:
            all_events.append(ev)
        else:
            print(f"    [{parsed}] {genre:10s} {title[:55]} ({city})")

    if not dry_run:
        if unchanged(SOURCE, all_events):
            log_scrape(SOURCE, found, 0, notes='ongewijzigd sinds vorige run, geskipt')
            print(f"✓ Klaar: {found} gevonden, geen wijzigingen sinds vorige run (geskipt)")
            return found, 0
        for ev in all_events:
            if insert_event(ev):
                added += 1
        log_scrape(SOURCE, found, added)
        print(f"✓ Klaar: {found} gevonden, {added} nieuw in DB")
    else:
        print(f"\nDry-run: {found} events gevonden (niets opgeslagen)")

    return found, added


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()

    print(f"Scraping friesland.nl ({BASE_URL}) [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
