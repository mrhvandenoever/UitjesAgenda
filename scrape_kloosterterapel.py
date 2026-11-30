"""
scrape_kloosterterapel.py — Museum Klooster Ter Apel: tentoonstellingen en activiteiten

Gebruik:
    python scrape_kloosterterapel.py              # scrape, sla op in DB
    python scrape_kloosterterapel.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. WordPress (Cornerstone/X-theme).
Tentoonstellingen: de pagina `/tentoonstellingen/` zelf is client-side opgebouwd (leeg in de HTML), dus de lijst komt uit
`tentoonstellingen-sitemap.xml`; elke detailpagina noemt de periode ('Van 26 juni 2026 tot en met 14 maart 2027') in de JSON-LD-beschrijving van de pagina zelf
(niet in lopende tekst: die verwijst ook naar andere tentoonstellingen).
Tentoonstellingen zonder periode (de vaste presentatie 'Het kloosterleven van de Kruisheren', de wisselende Helmantel-selectie) worden
overgeslagen: geen datum verzinnen.
Activiteiten: server-rendered kaarten op `/activiteiten/` en `/activiteiten/page/N/` met een datum in tekst, altijd mét jaar:
'17 januari 2027', '6 t/m 8 april 2027', '4 en 5 september 2027', '12 december 2026'. 'diverse data' en 'open als het museum open is'
(terugkerend) worden overgeslagen. 'Middeleeuws Ter Apel' staat ook bij visitgroningen; insert_event ontdubbelt op titel+datum.
robots.txt: alles toegestaan behalve /website/wp-admin/, geen Crawl-delay.
"""

import argparse
import html as htmllib
import re
import time
import urllib.error
import urllib.request
from datetime import date

from events_db import insert_event, log_scrape, init_db
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE     = 'kloosterterapel'
BASE_URL   = 'https://kloosterterapel.nl'
SITEMAP    = BASE_URL + '/tentoonstellingen-sitemap.xml'
ACTIVITIES = BASE_URL + '/activiteiten/'
MAX_PAGES  = 5
VENUE      = 'Museum Klooster Ter Apel, Ter Apel'
UA         = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY      = date.today().isoformat()
PAUSE_S    = 1.1

MONTHS = {m: i for i, m in enumerate(
    ['januari', 'februari', 'maart', 'april', 'mei', 'juni', 'juli', 'augustus', 'september', 'oktober', 'november',
     'december'], 1)}


def http(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def clean(text: str, limit: int = 200) -> str | None:
    t = htmllib.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', text or ''))).replace('\xad', '').strip()
    if not t:
        return None
    return t if len(t) <= limit else t[:limit].rsplit(' ', 1)[0].rstrip(',.;:') + '…'


def iso(day: str, month: str, year: str) -> str | None:
    m = MONTHS.get(month)
    return date(int(year), m, int(day)).isoformat() if m else None


def parse_when(text: str) -> tuple[str | None, str | None] | None:
    """Datum(bereik) met jaar -> (begin, einde of None). Geeft None voor 'diverse data' e.d."""
    t = text.lower()
    m = re.fullmatch(r'\s*(\d{1,2})\s+([a-z]+)\s+(\d{4})\s*', t)                                  # 17 januari 2027
    if m:
        return iso(m.group(1), m.group(2), m.group(3)), None
    m = re.fullmatch(r'\s*(\d{1,2})\s*(?:t/m|en)\s*(\d{1,2})\s+([a-z]+)\s+(\d{4})\s*', t)         # 6 t/m 8 april 2027
    if m:
        return iso(m.group(1), m.group(3), m.group(4)), iso(m.group(2), m.group(3), m.group(4))
    m = re.fullmatch(r'\s*(\d{1,2})\s+([a-z]+)\s+t/m\s+(\d{1,2})\s+([a-z]+)\s+(\d{4})\s*', t)     # 30 mei t/m 1 juni 2027
    if m:
        return iso(m.group(1), m.group(2), m.group(5)), iso(m.group(3), m.group(4), m.group(5))
    m = re.fullmatch(r'\s*(\d{1,2})\s+([a-z]+)\s+(\d{4})\s+t/m\s+(\d{1,2})\s+([a-z]+)\s+(\d{4})\s*', t)  # 1 december 2026 t/m 3 januari 2027
    if m:
        return iso(m.group(1), m.group(2), m.group(3)), iso(m.group(4), m.group(5), m.group(6))
    return None


def fetch_exhibitions() -> list[dict]:
    events = []
    urls = [u for u in re.findall(r'<loc>(.*?)</loc>', http(SITEMAP)) if u.rstrip('/') != BASE_URL + '/tentoonstellingen']
    for url in urls:
        time.sleep(PAUSE_S)
        page = http(url)
        m = re.search(r'"description":"[Vv]an (\d{1,2}) ([a-z]+) (\d{4}) tot en met (\d{1,2}) ([a-z]+) (\d{4})', page)
        title = re.search(r'<h1[^>]*>(.*?)</h1>', page, re.S)
        if not (m and title):
            continue
        start, end = iso(m.group(1), m.group(2), m.group(3)), iso(m.group(4), m.group(5), m.group(6))
        if not (start and end) or end < TODAY:
            continue
        events.append({'title': clean(title.group(1)), 'date': start, 'date_end': end, 'venue': VENUE, 'city': 'Ter Apel',
                       'province': 'Groningen', 'url': url, 'source': SOURCE, 'cats': ['expositie']})
    return events


def fetch_activities() -> list[dict]:
    events, seen = [], set()
    for n in range(1, MAX_PAGES + 1):
        time.sleep(PAUSE_S)
        try:
            page = http(ACTIVITIES if n == 1 else f'{ACTIVITIES}page/{n}/')
        except urllib.error.HTTPError as e:
            if e.code == 404:        # voorbij de laatste pagina
                break
            raise
        cards = re.findall(r'<a class="x-col[^"]*" href="(https://kloosterterapel\.nl/activiteiten/[^"]+/)"[^>]*>(.*?)</a>',
                           page, re.S)
        if not cards:
            break
        for url, card in cards:
            when = re.search(r'<strong>(.*?)</strong>', card, re.S)
            title = re.search(r'<h2[^>]*>(.*?)</h2>', card, re.S)
            parsed = parse_when(clean(when.group(1)) or '') if when else None
            if not (parsed and title and url not in seen):
                continue
            seen.add(url)
            start, end = parsed
            if (end or start) < TODAY:
                continue
            ev = {'title': clean(title.group(1)), 'date': start, 'venue': VENUE, 'city': 'Ter Apel',
                  'province': 'Groningen', 'url': url, 'source': SOURCE}
            if end:
                ev['date_end'] = end
            events.append(ev)
    return events


def fetch_events() -> list[dict]:
    events = fetch_exhibitions() + fetch_activities()
    if not events:
        raise RuntimeError('geen tentoonstellingen of activiteiten gevonden (structuur gewijzigd?)')
    return events


def scrape(dry_run: bool = False) -> tuple[int, int]:
    try:
        all_events = fetch_events()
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
