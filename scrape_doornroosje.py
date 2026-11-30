"""
scrape_doornroosje.py — Doornroosje (Nijmegen) via de server-gerenderde programma-pagina, zonder browser

Gebruik:
    python scrape_doornroosje.py              # scrape, sla op in DB
    python scrape_doornroosje.py --dry-run    # toon events zonder op te slaan

Route (blind-nabouwexperiment 2026-11-29): /programma stuurt door naar de homepage, en die
bevat het hele programma al in de HTML (`c-program__item`-lijst, gegroepeerd per maand). Een
GET met een eerlijke User-Agent volstaat; Playwright is niet nodig (eerdere aanname 2026-11-28).
Eén verzoek per run.

Jaar: elke maand heeft een kop `<h2 class="c-program__month">december 2027</h2>`. Het jaar
komt daaruit, niet uit een raadregel (die gaf evenementen meer dan 12 maanden vooruit het
verkeerde jaar: Kovacs, Tröckener Kecks en Rianne stonden op 2026 i.p.v. 2027).
Meerdere shows op dezelfde dag delen één datum-blok: het eerste item van die dag heeft de
datum, de volgende (`c-program__item--samedate`) hebben een leeg datum-blok; de laatst
geziene datum wordt hergebruikt. Afgelaste events (`c-program__status` 'Afgelast') worden
overgeslagen. Tijden vult enrich_times.py uit de detailpagina's aan.
"""

import re
import html as html_lib
import argparse
import urllib.request
from datetime import date
from events_db import delete_stale, init_db, insert_event, log_scrape
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE = 'doornroosje'
URL    = 'https://www.doornroosje.nl/programma'
UA     = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
VENUE  = 'Doornroosje, Nijmegen'
VENUE_MERLEYN = 'Merleyn, Nijmegen'

NL_MONTHS = {
    'jan': 1, 'feb': 2, 'mrt': 3, 'apr': 4, 'mei': 5, 'jun': 6,
    'jul': 7, 'aug': 8, 'sep': 9, 'okt': 10, 'nov': 11, 'dec': 12,
}
# Het programma mengt events van twee zalen van Stichting Doornroosje: Doornroosje
# zelf en Merleyn (aparte zaal, eigen domein). Geen rebrand, ondanks dat de links
# sinds eind nov wisselend naar merleyn.nl of doornroosje.nl wijzen -- bij 43 van
# 181 events staat een expliciet 'Merleyn'-label (c-program__info), dat gebruiken
# we voor de zaal. (Eerst dacht ik aan een hernoeming; dat klopte niet.)
ITEM_SPLIT = re.compile(
    # Elk domein: de site wisselt tussen www.doornroosje.nl, doornroosje.nl en merleyn.nl (alle drie gezien op
    # 2026-11-28, elk goed voor '0 events' bij het vorige patroon) -- niet op een lijst domeinen vertrouwen.
    r'<a href="(https?://[^/"]+/event/[^"]+)" class="c-program__item[^"]*">(.*?)</a>',
    re.S,
)
BODY_PATTERN = re.compile(
    r'<div class="c-program__date">(.*?)</div>'
    r'<div class="c-program__content"><h3 class="c-program__title[^"]*"><span class="c-program__title--main">([^<]+)</span>'
    r'(?:<span class="c-program__title--small">([^<]*)</span>)?',
    re.S,
)
INFO_PATTERN = re.compile(r'<div class="c-program__info[^"]*">\s*([^<]*?)\s*</div>')
DATE_SPAN_PATTERN = re.compile(r'<span>([^<]+)</span>')


def fetch_html() -> str:
    req = urllib.request.Request(URL, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


MONTH_HEADER = re.compile(r'<h2 class="c-program__month">\s*([A-Za-z]+)\s+(\d{4})\s*</h2>')
FULL_MONTHS = ['januari', 'februari', 'maart', 'april', 'mei', 'juni', 'juli', 'augustus',
               'september', 'oktober', 'november', 'december']


def parse_cards(html_text: str) -> list[tuple]:
    """(url, jaar, maand_kop_nummer, date_html, main, small, is_merleyn, status) per item, met het jaar uit de maandkop."""
    tokens = re.compile(MONTH_HEADER.pattern + '|' + ITEM_SPLIT.pattern, re.S)
    year = month = None
    cards = []
    for m in tokens.finditer(html_text):
        if m.group(1):
            if m.group(1).lower() in FULL_MONTHS:
                month, year = FULL_MONTHS.index(m.group(1).lower()) + 1, int(m.group(2))
            continue
        url, body = m.group(3), m.group(4)
        parts = BODY_PATTERN.search(body)
        if not parts:
            continue
        infos = [t.strip() for t in INFO_PATTERN.findall(body)]
        status = re.search(r'c-program__status[^"]*">([^<]*)<', body)
        cards.append((url, year, month, parts.group(1), parts.group(2), parts.group(3),
                      'Merleyn' in infos, status.group(1).strip() if status else ''))
    return cards


def to_iso(year: int | None, header_month: int | None, spans: list[str]) -> str | None:
    """Datum uit het datumblok ('<wd> <dag> <mnd>'), jaar uit de maandkop; de maand in het blok wint bij een afwijking."""
    if year is None:
        return None
    month = NL_MONTHS.get(spans[2].lower()[:3], header_month)
    try:
        return date(year, month, int(spans[1])).isoformat()
    except (ValueError, TypeError):
        return None


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    try:
        html_text = fetch_html()
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    cards = parse_cards(html_text)
    print(f"  {len(cards)} events op de programma-pagina")

    found = added = 0
    all_events = []
    last_date = None
    for url, year, header_month, date_html, main, small, is_merleyn, status in cards:
        spans = DATE_SPAN_PATTERN.findall(date_html)
        if len(spans) >= 3:
            iso_date = to_iso(year, header_month, spans)
            last_date = iso_date
        else:
            iso_date = last_date  # "samedate"-item, deelt de vorige datum
        if status.lower() == 'afgelast':
            continue

        main = html_lib.unescape(main).strip()
        small = html_lib.unescape(small).strip() if small else ''
        title = f'{main} - {small}' if small else main
        if not iso_date or not title:
            continue

        found += 1
        ev = {
            'title':  title,
            'date':   iso_date,
            'venue':  VENUE_MERLEYN if is_merleyn else VENUE,
            'url':    url,
            'source': SOURCE,
        }
        if dry_run:
            print(f"    [{ev['date']}] {ev['title']}")
        else:
            all_events.append(ev)

    if not dry_run:
        delete_stale(SOURCE, all_events)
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

    print(f"Scraping Doornroosje (plain urllib) [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
