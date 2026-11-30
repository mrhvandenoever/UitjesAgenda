"""
scrape_mensinge.py — Museum Havezate Mensinge (Roden): tentoonstellingen en Kerst op Mensinge

Gebruik:
    python scrape_mensinge.py              # scrape, sla op in DB
    python scrape_mensinge.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. Wix-site, maar de tekst staat gewoon in de HTML (geen JS nodig). Het menu 'Nu te zien' op `/tentoonstelling`
noemt de lopende tentoonstellingen en 'Verwacht' (nu Kerst op Mensinge); die menu-items volgen we, zodat een nieuwe tentoonstelling
vanzelf meekomt. Per pagina:
  - tentoonstelling: een regel 'Tentoonstelling D maand JJJJ t/m D maand JJJJ' (met jaar), de twee tekstregels erboven zijn titel en
    ondertitel;
  - Kerst op Mensinge: 'van 18 december tot en met 3 januari' zonder jaar. Het jaar halen we uit de `lastmod` van de pagina in
    `pages-sitemap.xml` (eerste keer dat de begindatum op of na die dag valt), dus niet uit de huidige datum.
robots.txt: alles toegestaan voor andere bots dan PetalBot/AdsBot; geen Crawl-delay voor ons.
"""

import argparse
import html as htmllib
import re
import time
import urllib.request
from datetime import date

from events_db import insert_event, log_scrape, init_db
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE   = 'mensinge'
BASE_URL = 'https://www.mensinge.nl'
START    = BASE_URL + '/tentoonstelling'
SITEMAP  = BASE_URL + '/pages-sitemap.xml'
VENUE    = 'Museum Havezate Mensinge, Roden'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()
PAUSE_S  = 1.1

MONTHS_NL = {'januari': 1, 'februari': 2, 'maart': 3, 'april': 4, 'mei': 5, 'juni': 6, 'juli': 7,
             'augustus': 8, 'september': 9, 'oktober': 10, 'november': 11, 'december': 12}
MONTH_PAT = '|'.join(MONTHS_NL)
EXHIBITION_RE = re.compile(rf'Tentoonstelling\s+(\d{{1,2}}) ({MONTH_PAT}) (\d{{4}}) t/m (\d{{1,2}}) ({MONTH_PAT}) (\d{{4}})')
OPEN_RE = re.compile(rf'is van (\d{{1,2}}) ({MONTH_PAT}) tot en met (\d{{1,2}}) ({MONTH_PAT})')
RICH_TEXT_RE = re.compile(r'wixui-rich-text__text">([^<]{3,200})</span>')

_last_request = 0.0


def fetch(url: str) -> str:
    global _last_request
    wait = PAUSE_S - (time.time() - _last_request)
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        body = r.read().decode('utf-8', errors='replace')
    _last_request = time.time()
    return body


def clean(text: str) -> str:
    return htmllib.unescape(text).replace('​', '').replace('\xa0', ' ').strip()


def find_menu_urls(page: str) -> list[str]:
    """Menu-items tussen 'Nu te zien' en 'Collectie' (zonder het menu-item 'Nu te zien' zelf)."""
    anchors = [(m.group(1), re.sub(r'<[^>]+>|\s+', ' ', m.group(2)).strip())
               for m in re.finditer(r'<a [^>]*href="(https://www\.mensinge\.nl/[^"]+)"[^>]*>(.*?)</a>', page, re.S)]
    texts = [t for _, t in anchors]
    if 'Nu te zien' not in texts or 'Collectie' not in texts:
        raise RuntimeError("menu 'Nu te zien' niet gevonden (structuur gewijzigd?)")
    first = texts.index('Nu te zien') + 1
    return list(dict.fromkeys(url for url, _ in anchors[first:texts.index('Collectie')]))


def find_lastmods(sitemap: str) -> dict[str, date]:
    return {m.group(1): date.fromisoformat(m.group(2))
            for m in re.finditer(r'<loc>([^<]+)</loc>\s*<lastmod>(\d{4}-\d{2}-\d{2})', sitemap)}


def toEventDate(day: str, month: str, anchor: date) -> date:
    """Eerste voorkomen van dag+maand op of na de anchor-datum."""
    for year in (anchor.year, anchor.year + 1):
        candidate = date(year, MONTHS_NL[month], int(day))
        if candidate >= anchor:
            return candidate
    raise ValueError(f'geen datum voor {day} {month} na {anchor}')


def parse_page(url: str, page: str, lastmod: date | None) -> dict | None:
    spans = [clean(s) for s in RICH_TEXT_RE.findall(page)]
    base = {'venue': VENUE, 'city': 'Roden', 'province': 'Drenthe', 'url': url, 'source': SOURCE, 'cats': ['expositie']}
    for i, span in enumerate(spans):
        m = EXHIBITION_RE.search(span)
        if m and i >= 2:
            d1, mo1, y1, d2, mo2, y2 = m.groups()
            start = date(int(y1), MONTHS_NL[mo1], int(d1))
            end = date(int(y2), MONTHS_NL[mo2], int(d2))
            if end.isoformat() < TODAY:
                return None
            return {**base, 'title': f'{spans[i - 2]} - {spans[i - 1]}', 'date': start.isoformat(),
                    **({'date_end': end.isoformat()} if end > start else {})}
    text = clean(re.sub(r'<[^>]+>', ' ', page))
    m = OPEN_RE.search(text)
    if m and lastmod and 'Kerst op Mensinge' in text:
        d1, mo1, d2, mo2 = m.groups()
        start = toEventDate(d1, mo1, lastmod)
        end = toEventDate(d2, mo2, start)
        if end.isoformat() < TODAY:
            return None
        return {**base, 'title': 'Kerst op Mensinge', 'date': start.isoformat(), 'date_end': end.isoformat(), 'cats': []}
    return None


def scrape(dry_run: bool = False) -> tuple[int, int]:
    try:
        lastmods = find_lastmods(fetch(SITEMAP))
        all_events = []
        for url in find_menu_urls(fetch(START)):
            ev = parse_page(url, fetch(url), lastmods.get(url))
            if ev:
                all_events.append(ev)
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in sorted(all_events, key=lambda e: e['date']):
            end_txt = f" t/m {ev['date_end']}" if ev.get('date_end') else ''
            print(f"    [{ev['date']}{end_txt}] {ev['title']}  {ev.get('cats', '')}")
        print(f"\nDry-run: {found} events gevonden (niets opgeslagen)")
        return found, 0

    init_db()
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
    scrape(dry_run=parser.parse_args().dry_run)
