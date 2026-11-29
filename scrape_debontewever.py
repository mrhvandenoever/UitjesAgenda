"""
scrape_debontewever.py — De Bonte Wever (Assen): theater, concerten, beurzen en festivals

Gebruik:
    python scrape_debontewever.py              # scrape, sla op in DB
    python scrape_debontewever.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-29 (tip Michiel). De lijst `https://www.debontewever.nl/nl/events` toont per evenement alleen een kaart met
titel en zaal, GEEN datum (alleen de twee uitgelichte kaarten hebben er een). De datum staat op de detailpagina in een JSON-LD
`Event` (`startDate` met of zonder tijd, soms `endDate`, `eventStatus`).

robots.txt vraagt `Crawl-delay: 20`. Dat respecteren we: 20 seconden tussen verzoeken. Een volledige ronde zou 24 detailpagina's x 20 s
= 8 minuten zijn, dicht tegen de limiet van 600 s per scraper. Daarom een cache in de tabel `bontewever_detail` (url -> start, einde,
status): per run halen we hoogstens MAX_FETCHES nieuwe of oude (> 21 dagen) pagina's op; wat nog niet in de cache staat, komt de
volgende nacht. De eerste dagen na de introductie staat dus een deel van de evenementen er nog niet bij.
"""

import argparse
import html as htmllib
import json
import re
import time
import urllib.request
from datetime import date, datetime, timedelta

from events_db import get_conn, insert_event, log_scrape, init_db
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE   = 'debontewever'
LIST_URL = 'https://www.debontewever.nl/nl/events'
VENUE    = 'De Bonte Wever, Assen'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
CRAWL_DELAY_S = 20
MAX_FETCHES   = 12
REFRESH_AFTER_DAYS = 21
TODAY    = date.today().isoformat()


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def parse_list(page: str) -> list[tuple[str, str]]:
    """(url, titel) per unieke kaart."""
    seen, out = set(), []
    for part in re.split(r'(?=<a class="event-card)', page)[1:]:
        card = part.split('</a>')[0]
        href = re.search(r'href="([^"]+/nl/events/[^"]+)"', card)
        title = re.search(r'title="([^"]*)"', card)
        if href and title and href.group(1) not in seen:
            seen.add(href.group(1))
            out.append((href.group(1), htmllib.unescape(title.group(1)).strip()))
    return out


def parse_detail(page: str) -> dict | None:
    """startDate, endDate en status uit het JSON-LD Event van een detailpagina."""
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S):
        try:
            data = json.loads(block)
        except ValueError:
            continue
        if isinstance(data, dict) and data.get('@type') == 'Event' and data.get('startDate'):
            return {'start': str(data['startDate']), 'end': str(data.get('endDate') or ''),
                    'status': str(data.get('eventStatus') or '')}
    return None


def load_cache(conn) -> dict:
    conn.execute('CREATE TABLE IF NOT EXISTS bontewever_detail (url TEXT PRIMARY KEY, payload TEXT, fetched_at TEXT)')
    return {r['url']: (json.loads(r['payload']), r['fetched_at']) for r in conn.execute('SELECT url, payload, fetched_at FROM bontewever_detail')}


def refresh_cache(urls: list[str], cache: dict, conn, fetcher=fetch, sleep=time.sleep) -> int:
    """Haal ontbrekende en verouderde detailpagina's op (hoogstens MAX_FETCHES), met Crawl-delay ertussen."""
    cutoff = (datetime.now() - timedelta(days=REFRESH_AFTER_DAYS)).strftime('%Y-%m-%d %H:%M:%S')
    todo = [u for u in urls if u not in cache] + [u for u in urls if u in cache and cache[u][1] < cutoff]
    fetched = 0
    for url in todo[:MAX_FETCHES]:
        if fetched:
            sleep(CRAWL_DELAY_S)
        try:
            detail = parse_detail(fetcher(url))
        except Exception as e:
            print(f"  {url}: {e}")
            continue
        fetched += 1
        if detail:
            now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            conn.execute('INSERT OR REPLACE INTO bontewever_detail VALUES (?,?,?)', (url, json.dumps(detail), now))
            conn.commit()
            cache[url] = (detail, now)
    return fetched


def build_events(cards: list[tuple[str, str]], cache: dict) -> list[dict]:
    events = []
    for url, title in cards:
        if url not in cache:
            continue
        detail = cache[url][0]
        if 'Cancelled' in detail['status']:
            continue
        start, _, rest = detail['start'].partition('T')
        end = detail['end'].partition('T')[0]
        if (end or start) < TODAY:
            continue
        ev = {'title': title, 'date': start, 'venue': VENUE, 'city': 'Assen', 'province': 'Drenthe', 'url': url, 'source': SOURCE}
        if rest and rest[:5] != '00:00':
            ev['time'] = rest[:5]
        if end and end > start:
            ev['date_end'] = end
        events.append(ev)
    return events


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    try:
        cards = parse_list(fetch(LIST_URL))
        if not cards:
            raise RuntimeError('geen evenementkaarten gevonden (site-structuur gewijzigd?)')
        conn = get_conn()
        cache = load_cache(conn)
        if dry_run:
            all_events = build_events(cards, cache)
        else:
            n = refresh_cache([u for u, _ in cards], cache, conn)
            print(f"  {len(cards)} kaarten, {n} detailpagina's opgehaald, {sum(1 for u, _ in cards if u in cache)} in de cache")
            all_events = build_events(cards, cache)
        conn.close()
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in all_events:
            end_txt = f" t/m {ev['date_end']}" if ev.get('date_end') else ''
            print(f"    [{ev['date']}{end_txt} {ev.get('time', '?')}] {ev['title']}")
        print(f"\nDry-run: {found} events uit de cache (niets opgehaald of opgeslagen); {len(cards)} kaarten op de site")
        return found, 0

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

    print(f"Scraping De Bonte Wever [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
