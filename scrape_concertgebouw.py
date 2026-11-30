"""
scrape_concertgebouw.py — Het Concertgebouw (Amsterdam) via de server-gerenderde agenda, zonder browser

Gebruik:
    python scrape_concertgebouw.py              # scrape, sla op in DB
    python scrape_concertgebouw.py --dry-run    # toon events zonder op te slaan

HERBOUWD 2026-11-29 na het tweede blind-experiment: de agenda `/concerten-en-tickets` is server-gerenderd (Nuxt SSR), Playwright was
niet nodig. Paginering via `?page=N` (15 kaarten per pagina, ~30 pagina's; de eerste is de URL zonder parameter), 1 verzoek per
seconde, tot de eerste pagina zonder kaarten. De site meldt zelf 'N concerten gevonden': een afwijkend aantal kaarten wordt gemeld.
(Een eerste inschatting dat deze lijst 24 concerten miste was onjuist: dat waren verouderde rijen in onze database van concerten die
de site inmiddels een andere titel gaf; zie decisions.md 2026-11-30. Daarom ruimt `delete_stale` nu verouderde rijen op.)

Jaar: elke kaart heeft een label met het jaar ('wo 2 dec 2026', bij een reeks 'wo 2 dec 2026 t/m ...'); de weekdag wordt gecontroleerd.
Dat vervangt de raadregel (jaar uit dag+maand) die evenementen meer dan 12 maanden vooruit in het verkeerde jaar zette.
Status staat in de voettekst van de kaart: geannuleerd, vervallen en verplaatst worden overgeslagen (een verplaatst concert staat op zijn
nieuwe datum als eigen kaart), uitverkocht komt als '(UITVERKOCHT)' achter de titel zodat de export er een badge van maakt.

Genre-signaal (2026-11-29, overleg 32): de kaart toont voor klassieke concerten een lijst componisten/werken (`c-content-list-item`,
'met onder andere ...'); popconcerten, jazz, hommages en babyconcerten hebben die niet. Dat wordt `cats` klassiek / niet-klassiek.
"""

import argparse
import html as html_lib
import re
import time
import urllib.request
from datetime import date

from events_db import delete_stale, insert_event, log_scrape, init_db
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE   = 'concertgebouw'
BASE_URL = 'https://www.concertgebouw.nl'
LIST_URL = f'{BASE_URL}/concerten-en-tickets'
VENUE    = 'Concertgebouw, Amsterdam'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()
MAX_PAGES = 80
PAUSE_S  = 1.05

MONTHS = {'jan': 1, 'feb': 2, 'mrt': 3, 'apr': 4, 'mei': 5, 'jun': 6, 'jul': 7, 'aug': 8,
          'sep': 9, 'okt': 10, 'nov': 11, 'dec': 12}
WEEKDAYS = ['ma', 'di', 'wo', 'do', 'vr', 'za', 'zo']
LABEL_PAT = re.compile(r'\b(ma|di|wo|do|vr|za|zo)\s+(\d{1,2})\s+([a-z]{3})\w*\s+(\d{4})')
TOTAL_PAT = re.compile(r'(\d+)\s+concerten\s+gevonden', re.I)


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def text_of(fragment: str) -> str:
    return re.sub(r'\s+', ' ', html_lib.unescape(re.sub(r'<[^>]+>', ' ', fragment))).strip()


def parse_cards(page: str) -> list[dict]:
    cards = []
    for m in re.finditer(r'<article[^>]*data-component="CardEventAndSeries"[^>]*>(.*?)</article>', page, re.S):
        c = m.group(1)
        href = re.search(r'<a href="(/concerten/[^"]+)"', c)
        title = re.search(r'<h3 class="c-content__title[^>]*>(.*?)</h3>', c, re.S)
        label = re.search(r'rounded-br-3xl[^>]*>([^<]*)</span>', c)          # 'wo 2 dec 2026'
        time_el = re.search(r'<time[^>]*>(.*?)</time>', c, re.S)
        footer = re.search(r'<footer.*?</footer>', c, re.S)
        status = ' | '.join(text_of(p) for p in re.findall(r'<p class="pt-2 pb-1[^>]*>(.*?)</p>', footer.group(0), re.S)) if footer else ''
        if not (href and title):
            continue
        cards.append({'href': href.group(1), 'title': text_of(title.group(1)), 'label': label.group(1).strip() if label else '',
                      'time_text': text_of(time_el.group(1)) if time_el else '', 'status': status.lower(),
                      'has_works': 'c-content-list-item' in c})
    return cards


def parse_label(label: str) -> list[date]:
    """'wo 2 dec 2026' of 'wo 2 dec 2026 t/m do 3 dec 2026' -> datums; het jaar komt uit de bron, de weekdag wordt gecontroleerd."""
    days = []
    for weekday, day, month, year in LABEL_PAT.findall(label):
        try:
            d = date(int(year), MONTHS[month], int(day))
        except (KeyError, ValueError):
            return []
        if WEEKDAYS[d.weekday()] != weekday:
            return []
        days.append(d)
    return days


def fetch_cards() -> tuple[list[dict], int | None]:
    cards, total = [], None
    for n in range(MAX_PAGES):
        if n:
            time.sleep(PAUSE_S)
        page = fetch(LIST_URL if n == 0 else f'{LIST_URL}?page={n + 1}')
        if total is None:
            m = TOTAL_PAT.search(text_of(page))
            total = int(m.group(1)) if m else None
        batch = parse_cards(page)
        if not batch:
            break
        cards += batch
    return cards, total


def build_events(cards: list[dict]) -> list[dict]:
    # Veiligheid: zijn er (bijna) geen kaarten met een werkenlijst, dan is de opmaak vermoedelijk gewijzigd;
    # markeer dan niets als 'niet-klassiek' (classify valt terug op klassiek voor deze zaal).
    works_detection_ok = bool(cards) and sum(1 for c in cards if c['has_works']) / len(cards) >= 0.2
    if not works_detection_ok:
        print("  LET OP: bijna geen kaarten met een werkenlijst gevonden; genre-signaal uitgeschakeld")
    events = []
    for c in cards:
        days = parse_label(c['label'])
        if not days or any(w in c['status'] for w in ('geannuleerd', 'vervallen', 'verplaatst')):
            continue
        start, end = days[0], days[-1]
        if end.isoformat() < TODAY:
            continue
        tm = re.search(r'(\d{1,2}):(\d{2})', c['time_text'])
        title = c['title'] + (' (UITVERKOCHT)' if 'uitverkocht' in c['status'] else '')
        ev = {'title': title, 'date': start.isoformat(), 'time': f'{int(tm.group(1)):02d}:{tm.group(2)}' if tm else None,
              'venue': VENUE, 'url': BASE_URL + c['href'], 'source': SOURCE}
        if end != start:
            ev['date_end'] = end.isoformat()
        if c['has_works']:
            ev['cats'] = ['klassiek']
        elif works_detection_ok:
            ev['cats'] = ['niet-klassiek']       # geen werkenlijst: classify() beslist (jazz/kinderen/pop)
        events.append(ev)
    return events


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    try:
        cards, total = fetch_cards()
        if not cards:
            raise RuntimeError('geen kaarten gevonden (site-structuur gewijzigd?)')
        all_events = build_events(cards)
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0
    print(f"  {len(cards)} kaarten (de site meldt {total}), {len(all_events)} events na filteren")
    if total is not None and total != len(cards):
        print(f"  LET OP: de site meldt {total} concerten maar er zijn {len(cards)} kaarten gelezen")

    found = len(all_events)
    if dry_run:
        for ev in all_events:
            print(f"    [{ev['date']} {ev['time'] or '?'}] {ev['title']}  {ev.get('cats', '')}")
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

    print(f"Scraping Concertgebouw (plain urllib) [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
