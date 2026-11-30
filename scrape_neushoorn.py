"""
scrape_neushoorn.py — Neushoorn (Leeuwarden) via de server-gerenderde programma-pagina, zonder browser

Gebruik:
    python scrape_neushoorn.py              # scrape, sla op in DB
    python scrape_neushoorn.py --dry-run    # toon events zonder op te slaan

HERBOUWD 2026-11-29 na het tweede blind-experiment. `https://neushoorn.nl/programma` is een Webflow-pagina waarvan de HTML alle komende
events bevat (geen JSON, geen paginering); Playwright was niet nodig. Per event staat alleen 'dag + datum + tijd' ('zo.' / '29 Nov' /
'15:00') zonder jaartal, met Engelse maandafkortingen ('Mar', 'May', 'Oct'). Het jaar volgt uit de WEEKDAG: het vroegste jaar vanaf
vandaag waarin die dag op die weekdag valt. Past geen jaar (een net voorbij evenement), dan wordt het event overgeslagen en gemeld.
Dat vervangt de oude raadregel die 80 spookrijen een jaar vooruit maakte (zie decisions.md 2026-11-29).

Labels op de kaart (alleen de zichtbare): 'geannuleerd' wordt overgeslagen; 'uitverkocht' komt als '(UITVERKOCHT)' achter de titel zodat de
export er een badge van maakt (events_db.split_status). Een event '@ De Harmonie' heeft die zaal. De url is de eigen pagina van het event.
Volledigheidscontrole: het aantal rijen op de pagina wordt vergeleken met het aantal /events/-adressen in sitemap.xml; een verschil wordt
gemeld. Verzoeken per run: de pagina en de sitemap, 1,1 s ertussen.
"""

import argparse
import html as html_lib
import re
import time
import urllib.request
from datetime import date

from events_db import delete_stale, init_db, insert_event, log_scrape
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE      = 'neushoorn'
BASE_URL    = 'https://neushoorn.nl'
URL         = BASE_URL + '/programma'
SITEMAP_URL = 'https://www.neushoorn.nl/sitemap.xml'
UA          = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY       = date.today()

MONTHS = {'jan': 1, 'feb': 2, 'mar': 3, 'mrt': 3, 'apr': 4, 'may': 5, 'mei': 5, 'jun': 6, 'jul': 7, 'aug': 8,
          'sep': 9, 'oct': 10, 'okt': 10, 'nov': 11, 'dec': 12}
WEEKDAYS = {'ma': 0, 'di': 1, 'wo': 2, 'do': 3, 'vr': 4, 'za': 5, 'zo': 6}


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def parse_date(day_abbr: str, date_text: str) -> date | None:
    """'zo.' + '29 Nov' -> datum; het jaar volgt uit de weekdag. None als geen jaar past."""
    m = re.match(r'\s*(\d{1,2})\s+([A-Za-z]{3})', date_text)
    weekday = WEEKDAYS.get(day_abbr.strip().rstrip('.').lower()[:2])
    month = MONTHS.get(m.group(2).lower()) if m else None
    if not m or weekday is None or month is None:
        return None
    for year in range(TODAY.year, TODAY.year + 3):
        try:
            candidate = date(year, month, int(m.group(1)))
        except ValueError:
            continue
        if candidate >= TODAY and candidate.weekday() == weekday:
            return candidate
    return None


def parse_rows(page: str) -> tuple[list[dict], list[str], int]:
    """(events, waarschuwingen, aantal rijen op de pagina)."""
    events, warnings = [], []
    rows = re.split(r'(?=<div data-program=")', page)[1:]
    for row in rows:
        title_m = re.search(r'class="program_title">([^<]*)<', row)
        link_m = re.search(r'href="(/events/[^"]+)"', row)
        date_m = re.search(r'class="program_day">([^<]*)<.*?class="program_date">([^<]*)<', row, re.S)
        if not (title_m and link_m and date_m):
            warnings.append('rij zonder titel/link/datum overgeslagen')
            continue
        title = html_lib.unescape(title_m.group(1)).strip()
        # alleen labels zonder w-condition-invisible zijn echt zichtbaar op de site
        labels = [html_lib.unescape(m.group(2)).strip().lower()
                  for m in re.finditer(r'class="(label[^"]*)"[^>]*>([^<]+)<', row)
                  if 'w-condition-invisible' not in m.group(1)]
        if 'geannuleerd' in labels:
            continue
        day = parse_date(date_m.group(1), date_m.group(2))
        if day is None:
            warnings.append(f"geen geldige toekomstige datum: {title!r} ({date_m.group(1)} {date_m.group(2)})")
            continue
        time_m = re.search(r'class="program_time">\s*(\d{1,2}):(\d{2})\s*<', row)
        harmonie = '@ de harmonie' in title.lower()
        events.append({
            'title': title + (' (UITVERKOCHT)' if 'uitverkocht' in labels else ''),
            'date': day.isoformat(),
            'time': f'{int(time_m.group(1)):02d}:{time_m.group(2)}' if time_m else None,
            'venue': 'De Harmonie, Leeuwarden' if harmonie else 'Neushoorn, Leeuwarden',
            'url': BASE_URL + link_m.group(1),
            'source': SOURCE,
        })
    return events, warnings, len(rows)


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    try:
        page = fetch(URL)
        if 'Just a moment' in page or 'captcha' in page.lower()[:5000]:
            raise RuntimeError('mogelijke bot-controle; gestopt (niet omzeild)')
        all_events, warnings, n_rows = parse_rows(page)
        if not all_events:
            raise RuntimeError('geen events gevonden (site-structuur gewijzigd?)')
        try:
            time.sleep(1.1)
            sitemap_count = len(set(re.findall(r'<loc>[^<]*/events/([^<]+)</loc>', fetch(SITEMAP_URL))))
            if sitemap_count != n_rows:
                warnings.append(f'sitemap heeft {sitemap_count} events, de pagina {n_rows} rijen')
        except Exception as e:                       # de controle is optioneel
            warnings.append(f'sitemap-controle mislukt: {e}')
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0
    for w in warnings:
        print(f"  let op: {w}")

    found = len(all_events)
    if dry_run:
        for ev in all_events:
            print(f"    [{ev['date']} {ev['time'] or '?'}] {ev['title']} @ {ev['venue']}")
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

    print(f"Scraping Neushoorn (plain urllib) [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
