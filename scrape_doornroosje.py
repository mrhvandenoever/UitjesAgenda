"""
scrape_doornroosje.py — Doornroosje (Nijmegen) via headless browser (Playwright)

Gebruik:
    python scrape_doornroosje.py              # scrape, sla op in DB
    python scrape_doornroosje.py --dry-run    # toon events zonder op te slaan

Stond als "AI/Chrome nodig" in SCRAPERS.md ("WordPress bevestigd, geen
bruikbaar events-type via REST"). De programma-pagina zelf rendert een
`c-program__item`-lijst zodra Playwright de JS uitvoert — geen browser-
onafhankelijke API gevonden, dus toch een Playwright-scraper (zevende).

Meerdere shows op dezelfde dag delen één datum-blok: het eerste item van
die dag heeft de datum, de volgende (`c-program__item--samedate`) hebben
een leeg datum-blok — de laatst geziene datum wordt dan hergebruikt.
"""

import re
import html as html_lib
import argparse
from datetime import date
from playwright.sync_api import sync_playwright
from events_db import insert_event, log_scrape, init_db
from page_cache import unchanged

SOURCE = 'doornroosje'
URL    = 'https://www.doornroosje.nl/programma'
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


def fetch_rendered_html() -> str:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(user_agent=(
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
            '(KHTML, like Gecko) Chrome/120.0 Safari/537.36'
        ))
        page.goto(URL, timeout=30000, wait_until='networkidle')
        # Wachten tot de programma-items er echt staan i.p.v. een vaste pauze
        # (2026-11-28, overleg punt 27): in een volledige run draaien 3 Playwright-
        # scrapers + ~20 andere scripts tegelijk, waardoor de pagina soms trager
        # rendert dan 2 s -> 'content()' zonder items -> 0 events (181 om 11:29,
        # 0 om 11:38, daarna weer 181 bij losse runs).
        try:
            page.wait_for_selector('a.c-program__item', timeout=25000)
        except Exception:
            pass   # geen items binnen 25 s: laat de parser '0' melden (alarm vangt dat op)
        page.wait_for_timeout(500)
        html = page.content()
        browser.close()
        return html


def parse_date(day: int, month_str: str) -> str | None:
    month = NL_MONTHS.get(month_str.lower())
    if not month:
        return None
    today = date.today()
    try:
        d = date(today.year, month, day)
    except ValueError:
        return None
    # Een evenement dat net voorbij is, blijft een paar dagen op de lijst staan: dat hoort bij dit jaar (export toont alleen toekomst), niet bij volgend jaar
    if (today - d).days > 30:
        try:
            d = date(today.year + 1, month, day)
        except ValueError:
            return None
    return d.isoformat()


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    try:
        html_text = fetch_rendered_html()
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    # Per item eerst de hele <a>-kaart pakken, dan de velden eruit halen: nodig om
    # de zaal per event te kennen (het programma mengt Doornroosje en Merleyn).
    matches = []   # (url, date_html, main, small, is_merleyn)
    for m in ITEM_SPLIT.finditer(html_text):
        url, body = m.groups()
        parts = BODY_PATTERN.search(body)
        if not parts:
            continue
        infos = [t.strip() for t in INFO_PATTERN.findall(body)]
        matches.append((url, parts.group(1), parts.group(2), parts.group(3), 'Merleyn' in infos))
    print(f"  {len(matches)} events op de gerenderde programma-pagina")

    found = added = 0
    all_events = []
    last_date = None
    for url, date_html, main, small, is_merleyn in matches:
        spans = DATE_SPAN_PATTERN.findall(date_html)
        if len(spans) >= 3:
            iso_date = parse_date(int(spans[1]), spans[2])
            last_date = iso_date
        else:
            iso_date = last_date  # "samedate"-item, deelt de vorige datum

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

    print(f"Scraping Doornroosje (Playwright, headless) [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
