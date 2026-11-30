"""
scrape_grandtheatregroningen.py — Grand Theatre Groningen via de server-gerenderde programmapagina, zonder browser

Gebruik:
    python scrape_grandtheatregroningen.py              # scrape, sla op in DB
    python scrape_grandtheatregroningen.py --dry-run    # toon events zonder op te slaan

HERBOUWD 2026-11-30 na het blinde experiment: `/nl/programma` is server-gerenderd (Kirby CMS) en bevat in één pagina alle komende
voorstellingen (geen paginering; het verleden staat onder /programma/archief). Playwright was niet nodig. Eén verzoek per run. De site
geeft HTTP 500 op robots.txt; dat is geen verbod, we halen alleen deze ene publieke pagina op.

Per voorstelling staat één of meer `<ul class="playtime">` met 'zo 29 nov' en '/18:00' (aanvangstijd). Het jaar staat NIET in de bron: het
volgt uit de WEEKDAG (het jaar vanaf dit jaar waarin dag+maand op die weekdag valt) en wordt gecontroleerd tegen het jaartal in de url-slug
als dat er is. Past er geen jaar, dan wordt het speelmoment overgeslagen en gemeld. De status staat in de tekst van het blok of op de
ticketknop: geannuleerd wordt overgeslagen, uitverkocht komt als '(UITVERKOCHT)' achter de titel (de export maakt er een badge van).
Verouderde rijen van hernoemde voorstellingen ruimt `delete_stale` op (een agent-controle liet zien dat de twee 'ontbrekende' events
gewoon onder een nieuwe titel stonden).
"""

import argparse
import html as html_lib
import re
import urllib.error
import urllib.request
from datetime import date

from events_db import delete_stale, init_db, insert_event, log_scrape
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE = 'grandtheatregroningen'
URL    = 'https://www.grandtheatregroningen.nl/nl/programma'
VENUE  = 'Grand Theatre, Groningen'
UA     = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY  = date.today()

MONTHS = {'jan': 1, 'feb': 2, 'mrt': 3, 'apr': 4, 'mei': 5, 'jun': 6, 'jul': 7, 'aug': 8, 'sep': 9, 'okt': 10, 'nov': 11, 'dec': 12}
WEEKDAYS = {'ma': 0, 'di': 1, 'wo': 2, 'do': 3, 'vr': 4, 'za': 5, 'zo': 6}
STATUS_WORDS = [('uitverkocht', 'uitverkocht'), ('sold out', 'uitverkocht'), ('geannuleerd', 'geannuleerd'),
                ('vervallen', 'geannuleerd'), ('cancelled', 'geannuleerd'), ('afgelast', 'geannuleerd')]


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def clean(s: str) -> str:
    return re.sub(r'\s+', ' ', html_lib.unescape(re.sub(r'<[^>]+>', ' ', s))).strip()


def clean_title(raw_html: str) -> str:
    text = re.sub(r'<br\s*/?>', ' - ', raw_html)
    text = html_lib.unescape(re.sub(r'<[^>]+>', '', text))
    # Een lege ondertitel gaf 'The Grand Pillow Society -': die losse streep eraf (2026-11-29)
    return re.sub(r'\s+', ' ', text).strip(' -–')


def resolve_year(weekday: int, day: int, month: int, slug_year: int | None) -> date | None:
    """Het eerste jaar (dit jaar t/m +2) waarin deze datum op de genoemde weekdag valt; None als dat jaar niet bij de url-slug past."""
    for year in range(TODAY.year, TODAY.year + 3):
        try:
            d = date(year, month, day)
        except ValueError:
            continue
        if d.weekday() == weekday:
            return d if slug_year in (None, year) else None
    return None


def parse_events(page: str) -> tuple[list[dict], list[str]]:
    events, problems = [], []
    for block in page.split('<li class="event-container')[1:]:
        link = re.search(r'href="([^"]+)" class="overlay-link"', block)
        h1 = re.search(r'<h1>(.*?)</h1>', block, re.S)
        if not (link and h1):
            problems.append('blok zonder link of titel')
            continue
        url, title = link.group(1), clean_title(h1.group(1))
        slug_year = re.search(r'(20\d\d)\b', url.rsplit('/', 1)[-1])
        slug_year = int(slug_year.group(1)) if slug_year else None
        low = block.lower()
        block_status = next((st for word, st in STATUS_WORDS if word in low), '')
        for playtime in re.split(r'<ul class="playtime', block)[1:]:
            heads = [clean(x) for x in re.findall(r'<h1>(.*?)</h1>', playtime, re.S)]
            dm = next((re.fullmatch(r'([a-z]{2}) (\d{1,2}) ([a-z]{3})', h) for h in heads if re.fullmatch(r'([a-z]{2}) (\d{1,2}) ([a-z]{3})', h)), None)
            if not dm or dm.group(1) not in WEEKDAYS or dm.group(3) not in MONTHS:
                problems.append(f'onbekend datumformaat {heads}: {url}')
                continue
            d = resolve_year(WEEKDAYS[dm.group(1)], int(dm.group(2)), MONTHS[dm.group(3)], slug_year)
            if d is None:
                problems.append(f'geen jaar past bij weekdag (of slug-jaar): {dm.group(0)} {url}')
                continue
            tm = next((re.search(r'(\d{1,2}):(\d{2})', h) for h in heads if re.search(r'\d{1,2}:\d{2}', h)), None)
            button = re.search(r'class="ticket-button">(.*?)<', playtime, re.S)
            status = block_status
            if button and clean(button.group(1)).lower() not in ('tickets', 'tickets kopen', 'koop tickets'):
                status = next((st for word, st in STATUS_WORDS if word in clean(button.group(1)).lower()), status)
            if status == 'geannuleerd' or d < TODAY:
                continue
            events.append({
                'title': title + (' (UITVERKOCHT)' if status == 'uitverkocht' else ''), 'date': d.isoformat(),
                'time': f'{int(tm.group(1)):02d}:{tm.group(2)}' if tm else None,
                'venue': VENUE, 'url': url, 'source': SOURCE,
            })
    return events, problems


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    try:
        page = fetch(URL)
        if 'Just a moment' in page or 'captcha' in page.lower()[:5000]:
            raise RuntimeError('mogelijke bot-controle; gestopt (niet omzeild)')
        all_events, problems = parse_events(page)
        if not all_events:
            raise RuntimeError('geen events gevonden (site-structuur gewijzigd?)')
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0
    for p in problems:
        print(f"  let op: {p}")

    found = len(all_events)
    if dry_run:
        for ev in all_events:
            print(f"    [{ev['date']} {ev['time'] or '?'}] {ev['title']}")
        print(f"\nDry-run: {found} events gevonden (niets opgeslagen)")
        return found, 0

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

    print(f"Scraping Grand Theatre Groningen (plain urllib) [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
