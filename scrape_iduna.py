"""
scrape_iduna.py — Iduna (Drachten), poppodium: eigen site iduna.nl

Gebruik:
    python scrape_iduna.py              # scrape, sla op in DB
    python scrape_iduna.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-12-07. Aanleiding: uitdrachten.com ("automatisch samengesteld uit openbare bronnen") meldde onder
'Iduna' ook tourdata van andere zalen (Evil Invaders op 14, 20 en 27 feb en 5 mrt, terwijl Iduna alleen 5 mrt heeft;
John Corabi op 2 én 3 dec) en gaf geen aanvangstijden. De eigen site heeft die wel.

Bron: de WordPress-REST-API van iduna.nl (`/wp-json/wp/v2/agenda`, een publiek berichttype; robots.txt: alleen
`Crawl-delay: 1`) voor de lijst, en per event de detailpagina voor datum, aanvang en prijs (die staan niet in de API).
De datum van het bericht is de aankondigingsdatum, niet de speeldatum: we lezen daarom alle berichten van de laatste
LOOKBACK_DAYS dagen en filteren op speeldatum. NIET gebruikt: iduna.stager.co (ticketshop; robots.txt verbiedt alle
bots behalve Google) en de homepage (de agenda-paginering loopt via JavaScript, alleen de eerste 6 staan in de HTML).
Bekende beperking: een event dat langer dan LOOKBACK_DAYS vóór de speeldatum is aangekondigd ontbreekt.
"""

import argparse
import html as htmllib
import json
import re
import time
import urllib.request
from datetime import date, datetime, timedelta

from events_db import delete_stale, init_db, insert_event, log_scrape
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE = 'iduna'
API_URL = 'https://iduna.nl/wp-json/wp/v2/agenda'
UA = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
VENUE = 'Iduna, Drachten'
CITY = 'Drachten'
PROVINCE = 'Friesland'
PAUSE_S = 1.0          # robots.txt: Crawl-delay: 1
LOOKBACK_DAYS = 400
MAX_FAIL_SHARE = 0.25  # meer dan dit deel mislukte detailpagina's = kapotte bron
MONTHS = {'januari': 1, 'februari': 2, 'maart': 3, 'april': 4, 'mei': 5, 'juni': 6, 'juli': 7, 'augustus': 8,
          'september': 9, 'oktober': 10, 'november': 11, 'december': 12}
MONTH_PAT = '|'.join(MONTHS)
RANGE_PAT = re.compile(rf'(\d{{1,2}})\s*(?:t/m|-|–)\s*(\d{{1,2}})\s+({MONTH_PAT})\s+(\d{{4}})', re.I)
DATE_PAT = re.compile(rf'(\d{{1,2}})\s+({MONTH_PAT})\s+(\d{{4}})', re.I)
TIME_PAT = re.compile(r'Aanvang:\s*(\d{1,2}[:.]\d{2})', re.I)
DOOR_PAT = re.compile(r'Deur:\s*(\d{1,2}[:.]\d{2})', re.I)
PRICE_PAT = re.compile(r'((?:€|&euro;)[^<\n]*|gratis[^<\n]*)', re.I)
SKIP_TITLE = re.compile(r'geannuleerd|afgelast', re.I)


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def text_of(fragment: str) -> str:
    return htmllib.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', fragment))).strip()


def fetch_links() -> list[str]:
    """Adressen van alle agenda-berichten uit de laatste LOOKBACK_DAYS dagen, via de REST-API."""
    after = (date.today() - timedelta(days=LOOKBACK_DAYS)).isoformat() + 'T00:00:00'
    links, page = [], 1
    while True:
        try:
            raw = fetch(f'{API_URL}?per_page=100&page={page}&orderby=date&order=desc&after={after}&_fields=link')
        except urllib.error.HTTPError as e:
            if e.code == 400:  # voorbij de laatste pagina
                break
            raise
        batch = json.loads(raw)
        links += [x['link'] for x in batch]
        if len(batch) < 100:
            break
        page += 1
        time.sleep(PAUSE_S)
    if not links:
        raise RuntimeError('geen agenda-berichten gevonden (API gewijzigd?)')
    return links


def parse_detail(page: str, url: str) -> dict | None:
    """Detailpagina -> event; None als er geen datum op staat of het event geannuleerd is."""
    marker = page.find('event-titel-container')
    first_code = page.find('ct-code-block', marker)
    if marker < 0 or first_code < 0:
        return None
    head = page[marker:first_code]
    spans = [text_of(s) for s in re.findall(r'<span[^>]*class="ct-span"[^>]*>(.*?)</span>', head, re.S)]
    title = ' '.join(s for s in spans[:2] if s)
    subtitle = spans[2] if len(spans) > 2 else ''
    codes = re.findall(r'<div[^>]*class="ct-code-block[^"]*"[^>]*>(.*?)</div>', page[first_code - 80:], re.S)
    if not title or not codes or SKIP_TITLE.search(' '.join(spans)):
        return None
    date_txt = text_of(codes[0])
    end = None
    rng = RANGE_PAT.search(date_txt)
    if rng:
        d1, d2, mon, year = int(rng[1]), int(rng[2]), MONTHS[rng[3].lower()], int(rng[4])
        start, end = date(year, mon, d1), date(year, mon, d2)
    else:
        found = DATE_PAT.search(date_txt)
        if not found:
            return None
        start = date(int(found[3]), MONTHS[found[2].lower()], int(found[1]))
    info = codes[1] if len(codes) > 1 else ''
    when = TIME_PAT.search(info) or DOOR_PAT.search(info)
    price = PRICE_PAT.search(info.replace('<br>', '\n').replace('<br />', '\n'))
    ev = {'title': title, 'date': start.isoformat(), 'venue': VENUE, 'city': CITY, 'province': PROVINCE,
          'url': url, 'source': SOURCE}
    if end and end > start:
        ev['date_end'] = end.isoformat()
    if when:
        ev['time'] = when[1].replace('.', ':').zfill(5)
    if price:
        ev['price'] = text_of(price[1])
    if subtitle:
        ev['subtitle'] = subtitle
    return ev


def build_events() -> list[dict]:
    links = fetch_links()
    events, failed = [], 0
    today = date.today().isoformat()
    for i, url in enumerate(links):
        time.sleep(PAUSE_S)
        try:
            ev = parse_detail(fetch(url), url)
        except Exception as e:  # netwerk of HTTP: dit event overslaan, de rest gaat door
            print(f'  WAARSCHUWING {url}: {type(e).__name__}: {e}')
            failed += 1
            continue
        if ev and (ev.get('date_end') or ev['date']) >= today:
            events.append(ev)
    if failed > MAX_FAIL_SHARE * len(links):
        raise RuntimeError(f'{failed} van {len(links)} detailpagina\'s mislukt')
    return events


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    try:
        events = build_events()
    except Exception as e:
        print(f'  FOUT: {e}')
        return 0, 0
    found = len(events)
    if dry_run:
        for ev in sorted(events, key=lambda e: (e['date'], e.get('time', ''))):
            print(f"    [{ev['date']}{' t/m ' + ev['date_end'] if ev.get('date_end') else ''} {ev.get('time', '?')}] "
                  f"{ev['title']} | {ev.get('subtitle', '')} | {ev.get('price', '-')}")
        print(f'\nDry-run: {found} events gevonden (niets opgeslagen)')
        return found, 0
    if not found:
        log_scrape(SOURCE, 0, 0, status='error', notes='geen komende events gevonden')
        print('  FOUT: geen komende events gevonden; niets gewijzigd')
        return 0, 0
    delete_stale(SOURCE, events)
    if unchanged(SOURCE, events):
        log_scrape(SOURCE, found, 0, notes='ongewijzigd sinds vorige run, geskipt')
        print(f'✓ Klaar: {found} gevonden, geen wijzigingen sinds vorige run (geskipt)')
        return found, 0
    added = sum(1 for ev in events if insert_event(ev))
    log_scrape(SOURCE, found, added)
    print(f'✓ Klaar: {found} gevonden, {added} nieuw in DB')
    return found, added


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--dry-run', action='store_true')
    scrape(dry_run=parser.parse_args().dry_run)
