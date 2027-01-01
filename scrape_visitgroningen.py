"""
scrape_visitgroningen.py — scrape festivals en evenementen van visitgroningen.nl

Gebruik:
    python scrape_visitgroningen.py              # scrape alle pagina's, sla op in DB
    python scrape_visitgroningen.py --dry-run    # toon events zonder op te slaan
    python scrape_visitgroningen.py --max 5      # max 5 pagina's (test)

Na afloop:
    python events_db.py export     # exporteer DB naar events_categorized.json
    python gen_uitjes.py           # genereer index.html
"""

import urllib.request
import ssl
import re
import argparse
from datetime import datetime, date, timedelta
from events_db import get_conn, insert_event, log_scrape, init_db, normalize_title
from page_cache import unchanged
from ssl_fix import create_context
from parallel_fetch import fetch_batches

SSL_CTX = create_context()

SOURCE   = 'visitgroningen'
BASE_URL = 'https://www.visitgroningen.nl/nl/doen/uitgaan'
PROVINCE = 'Groningen'
TODAY    = date.today().isoformat()

# Bekende onjuiste datums in de bron: (titel in kleine letters, datum) -> reden. Zo'n rij wordt overgeslagen en elke nacht uit de
# database gehaald (ook als de bron hem inmiddels niet meer meldt: visitgroningen heeft geen delete_stale, dus een oude rij blijft
# anders staan). Verloopt vanzelf: na de datum is er niets meer te verwijderen; de regel mag dan weg.
KNOWN_WRONG = {
    ('festival hongerige wolf', '2027-07-27'):
        'festivalsite en theaterfestival.info: 9 t/m 11 juli 2027 (besluit Michiel 2027-01-01); de goede rij komt via scrape_theaterfestival.py',
}

# Tags die we meenemen (case-insensitive, substring-match)
WANTED_TAGS = {
    'festival', 'muziekfestival', 'muziekfeest', 'cultureel festival',
    'muziek overig', 'muziek', 'concert', 'pop en rock', 'pop', 'rock',
    'jazz', 'klassieke muziek', 'elektronisch', 'folk', 'hip-hop',
    'wereldmuziek', 'r&b en soul', 'r&b',
    'cabaret', 'theater overig', 'toneel', 'jeugdtheater',
    'theatervoorstelling', 'dans', 'dance',
    'sportevenement', 'sport',
    'feest', 'popfeest', 'evenement', 'film',
    'musical',          # tag 'Musical of Show' (2026-11-29: 'Crazy Pianos' viel daardoor weg)
}

# Tags die we altijd overslaan (exact of substring)
SKIP_TAGS = {
    'rondvaart', 'excursie', 'wandeltocht', 'fietstocht', 'buitensport',
    'watersport', 'wandeling', 'braderie', 'markt', 'rondleiding',
    'open dag', 'culinair', 'varia', 'beurs', 'rommelmarkt',
    'bezinning', 'tentoonstelling', 'expositie',
    'tekenen en schilderen', 'beeldende kunst', 'mode, textiel',
    'smartlab', 'werkplaats', 'workshop', 'pubquiz',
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
    """Zet datumstring om naar (start_iso, end_iso).

    Zelfde fix als scrape_drenthe.py (2026-08-17, zie decisions.md): een
    volledig bereik ("21 t/m 23 augustus" — start- én einddag) levert nu ook
    een date_end op. "t/m N maand" zonder zichtbare startdag blijft bewust
    ongewijzigd (ambigu, zie overleg.md)."""
    s = date_str.strip().lower()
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


def parse_page(html: str) -> list[dict]:
    """
    Parse evenementkaarten van visitgroningen.nl (plaece.nl platform).
    HTML-structuur per kaart:
        <span class="description__headtext tiles__title-txt ">Titel</span>
        <a href="/nl/doen/uitgaan/ID/slug" class="link-overlay">...</a>
        <p class="description__date ...">datum\\n                , stad</p>
        <p class="tile__tag">Categorie</p>
    """
    events = []

    titles   = [unescape(t) for t in
                re.findall(r'<span class="description__headtext[^"]*">([^<]+)</span>', html)]
    date_raw = re.findall(r'<p class="description__date[^"]*">(.*?)</p>', html, re.DOTALL)
    tags     = [unescape(t).strip() for t in
                re.findall(r'<p class="tile__tag">([^<]+)</p>', html)]
    links    = re.findall(r'href="(/nl/doen/uitgaan/\d[^"]+)"', html)

    n = min(len(titles), len(date_raw), len(tags))

    for i in range(n):
        tag       = tags[i]
        tag_lower = tag.lower()

        # Filter: skip unwanted
        if any(skip in tag_lower for skip in SKIP_TAGS):
            continue
        # Filter: alleen wanted (maar lege tag = meenemen)
        if tag_lower and not any(w in tag_lower for w in WANTED_TAGS):
            continue

        # Datum: eerste regel is datumtekst, tweede (na \n + ,) is stad
        raw   = date_raw[i]
        parts = [p.strip().lstrip(',').strip() for p in raw.split('\n') if p.strip()]
        date_part = parts[0] if parts else ''
        city_part = parts[-1] if len(parts) > 1 else None

        parsed = parse_date(date_part)
        if not parsed:
            continue
        start_iso, end_iso = parsed

        title = titles[i]
        url   = ('https://www.visitgroningen.nl' + links[i]) if i < len(links) else None
        city  = city_part.title() if city_part else None

        genre = (
            'Festival' if any(w in tag_lower for w in ('festival', 'feest')) else
            'Sport'    if 'sport' in tag_lower else
            'Muziek'   if any(w in tag_lower for w in (
                'muziek', 'concert', 'jazz', 'klassiek', 'elektronisch', 'folk',
                'hip-hop', 'wereldmuziek', 'r&b', 'pop', 'rock', 'dance')) else
            'Theater'  if any(w in tag_lower for w in (
                'theater', 'cabaret', 'comedy', 'dans', 'toneel', 'jeugd')) else
            'overig'
        )

        ev = {
            'title':    title,
            'date':     start_iso,
            'city':     city,
            'province': PROVINCE,
            'genre':    genre,
            'category': tag,
            'source':   SOURCE,
            'url':      url,
        }
        if end_iso and end_iso != start_iso:
            ev['date_end'] = end_iso
        if 'film' in tag_lower:
            ev['cats'] = ['film']                # eigen genre Film / Bioscoop (2026-11-29, overleg 34)
        events.append(ev)

    return events


# Regiopagina's met een eigen uitagenda (2026-11-29, overleg 34: Michiel 'ja leuk'). De hoofdlijst `uitgaan`
# bevat niet alles: films (bioscoop) en regio-extra's staan alleen op `/nl/plekken/<regio>/uitagenda-<regio>`
# (`?page=N`). Dezelfde tegels, dus dezelfde parser en tag-filters; dubbelen op url worden weggelaten.
REGIO_SLUGS = ['oldambt', 'westerkwartier', 'eemsdelta', 'midden-groningen', 'veenkolonien', 'westerwolde']
REGIO_MAX_PAGES = 8


def fetch_regio_events(known_urls: set) -> list[dict]:
    out = []
    for slug in REGIO_SLUGS:
        seen_page_links = set()
        for page in range(1, REGIO_MAX_PAGES + 1):
            url = f"https://www.visitgroningen.nl/nl/plekken/{slug}/uitagenda-{slug}" + (f"?page={page}" if page > 1 else "")
            try:
                html = fetch(url)
            except Exception:
                break
            links = set(re.findall(r'href="(/nl/doen/uitgaan/\d+/[^"]+)"', html))
            if not links or links <= seen_page_links:
                break                      # lege pagina of niets nieuws: einde
            seen_page_links |= links
            for e in parse_page(html):
                if e.get('url') and e['url'] not in known_urls:
                    known_urls.add(e['url'])
                    out.append(e)
    return out


def drop_known_wrong(events: list[dict]) -> tuple[list[dict], list[dict]]:
    """Splits in (te bewaren, bekend onjuist) volgens KNOWN_WRONG."""
    kept, dropped = [], []
    for e in events:
        (dropped if (e['title'].strip().lower(), e['date']) in KNOWN_WRONG else kept).append(e)
    return kept, dropped


def remove_known_wrong_from_db() -> int:
    """Haal eerder opgeslagen rijen met een bekend onjuiste datum (KNOWN_WRONG) uit de database (idempotent)."""
    conn = get_conn()
    n = 0
    for title, day in KNOWN_WRONG:
        n += conn.execute('DELETE FROM events WHERE source=? AND title_norm=? AND date=?',
                          (SOURCE, normalize_title(title), day)).rowcount
    conn.commit()
    conn.close()
    return n


def scrape(max_pages: int = 0, dry_run: bool = False) -> tuple[int, int]:
    init_db()
    found = added = 0
    all_events = []
    main_urls: set = set()

    # Pagina's in batches van 5 gelijktijdig ophalen i.p.v. één voor één
    # (Niveau B, overleg.md punt 2 / decisions.md 2026-08-16). Stop-signaal
    # is het ontbreken van een "volgende pagina"-link (zelfde platform als
    # drenthe.nl — zie de les in scrape_drenthe.py/parallel_fetch.py: "0
    # events" bleek daar géén betrouwbaar eind-signaal, dit wél).
    def url_for(page: int) -> str:
        return f"{BASE_URL}?order=desc&sort=calendar&page={page}"

    def no_next_page(page: int, html: str) -> bool:
        return f'page={page + 1}' not in html

    # batch_cap: visitgroningen.nl bleek bij het bouwen (2026-08-16) ~70-79
    # echte pagina's te hebben (meer dan drenthe.nl's ~41, ondanks hetzelfde
    # platform) — ruime marge aangehouden, geen bevestigde bovengrens gemeten.
    batch_cap = max_pages if max_pages else 120
    fetched = fetch_batches(
        1, lambda p: fetch(url_for(p)), no_next_page,
        max_batches=(batch_cap // 5) + 1, stop_after_consecutive=1)

    for page, html, exc in fetched:
        if max_pages and page > max_pages:
            break
        if exc is not None:
            print(f"  Pagina {page}: FOUT: {exc}")
            continue

        events = parse_page(html)
        print(f"  Pagina {page}... {len(events)} events")

        for e in events:
            found += 1
            main_urls.add(e.get('url'))
            if not dry_run:
                all_events.append(e)
            else:
                print(f"    [{e['date']}] {e['genre']:10s} {e['title'][:50]} ({e.get('city','')})")

        if f'page={page + 1}' not in html:
            break

    regio_events = fetch_regio_events(main_urls)
    print(f"  Regiopagina's: {len(regio_events)} extra events (niet in de hoofdlijst)")
    for e in regio_events:
        found += 1
        if not dry_run:
            all_events.append(e)
        else:
            print(f"    [{e['date']}] {e['genre']:10s} {e['title'][:50]} ({e.get('city','')})  [regio]")

    all_events, dropped = drop_known_wrong(all_events)
    if not dry_run:
        removed = remove_known_wrong_from_db()
        if dropped or removed:
            print(f"  Bekend onjuiste datum: {len(dropped)} rij(en) uit de bron overgeslagen, {removed} uit de database gehaald")

    if not dry_run:
        if unchanged(SOURCE, all_events):
            log_scrape(SOURCE, found, 0, notes='ongewijzigd sinds vorige run, geskipt')
            print(f"✓ Klaar: {found} gevonden, geen wijzigingen sinds vorige run (geskipt)")
            return found, 0
        for e in all_events:
            if insert_event(e):
                added += 1
        log_scrape(SOURCE, found, added)
        print(f"\n✓ Klaar: {found} gevonden, {added} nieuw in DB")
    else:
        print(f"\nDry-run: {found} events gevonden (niets opgeslagen)")

    return found, added


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--max', type=int, default=0, metavar='N',
                        help='maximaal N paginas (0 = alles)')
    args = parser.parse_args()

    print(f"Scraping visitgroningen.nl ({'dry-run' if args.dry_run else 'live'})...")
    scrape(max_pages=args.max, dry_run=args.dry_run)
