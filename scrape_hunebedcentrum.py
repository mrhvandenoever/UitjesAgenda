"""
scrape_hunebedcentrum.py — Hunebedcentrum (Borger, Drenthe): evenementen en exposities

Gebruik:
    python scrape_hunebedcentrum.py              # scrape, sla op in DB
    python scrape_hunebedcentrum.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-29. Eerder stond deze bron als 'bot-bescherming, 403' (notitie van 2026-08-13); een hertest met de eerlijke
User-Agent gaf 200 (zelfde patroon als OntdekPoort). Zie decisions.md 2026-11-29.

WordPress + Modern Events Calendar ('list'-skin). `/events/` toont maar de eerste 12 voorkomens; de rest laadt de site zelf met de
'Meer laden'-knop = POST `admin-ajax.php` met `action=mec_list_load_more` (niet verboden door robots.txt). Dat ontdekte het
blind-nabouwexperiment (2026-11-29): onze eerste versie las alleen die eerste 12 en miste daardoor 16 van de 19 events ('pagina 2 is
leeg' was een conclusie zonder controle van een totaal). De startwaarden voor de POST staan in het `mecListView({...})`-blok van de
eerste pagina; elk antwoord geeft `end_date`, `offset`, `current_month_divider` en `has_more_event` voor het volgende verzoek.

Elk voorkomen (dag) heeft een JSON-LD `Event`. Opeenvolgende dagen van hetzelfde event worden samengevoegd tot één event met datumbereik:
zonder tijd (expositie met sluitingsdagen) mag er maximaal een week tussen zitten, met tijd (weekend) alleen aansluitende dagen. Anders
blijft elke datum een eigen event, zoals de maandelijkse audiowandeling. Die herhaalt oneindig (de site toont tot 2034): we houden een
horizon van een jaar aan.
"""

import argparse
import html as htmllib
import json
import re
import time
import urllib.parse
import urllib.request
from datetime import date, timedelta

from events_db import delete_stale, init_db, insert_event, log_scrape
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE   = 'hunebedcentrum'
BASE_URL = 'https://www.hunebedcentrum.eu'
START    = BASE_URL + '/events/'
AJAX     = BASE_URL + '/wp-admin/admin-ajax.php'
VENUE    = 'Hunebedcentrum, Borger'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()
HORIZON  = (date.today() + timedelta(days=366)).isoformat()
MAX_REQUESTS = 40
PAUSE_S  = 1.1


def http(url: str, data: bytes | None = None) -> str:
    req = urllib.request.Request(url, data=data, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def clean(text: str, limit: int = 180) -> str | None:
    t = htmllib.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', text or ''))).strip()
    if not t:
        return None
    return t if len(t) <= limit else t[:limit].rsplit(' ', 1)[0].rstrip(',.;:') + '…'


def parse_occurrences(fragment: str) -> list[dict]:
    out = []
    for block in re.findall(r'<script[^>]*ld\+json[^>]*>(.*?)</script>', fragment, re.S | re.I):
        try:
            d = json.loads(block)
        except ValueError:
            continue
        if not (isinstance(d, dict) and 'Event' in str(d.get('@type', '')) and d.get('startDate')):
            continue
        start = str(d['startDate'])
        offers = d.get('offers') or {}
        out.append({
            'title': htmllib.unescape(d.get('name', '')).strip(),
            'date': start[:10],
            'time': start[11:16] if len(start) >= 16 and start[11:16] != '00:00' else None,
            'url': ((d.get('url') or offers.get('url') or BASE_URL + '/events/').split('?')[0]),
            'subtitle': clean(d.get('description')),
            'price': offers.get('price'),
        })
    return out


def fetch_occurrences() -> list[dict]:
    """Eerste pagina plus alle 'Meer laden'-verzoeken tot de site zegt dat er niets meer is."""
    page = http(START)
    occ = parse_occurrences(page)
    cfg = re.search(r'mecListView\(\s*\{(.*?)\}\s*\);', page, re.S)
    if not occ or not cfg:
        raise RuntimeError('geen JSON-LD-events of mecListView-blok op /events/ (structuur gewijzigd?)')

    def setting(key: str) -> str:
        return re.search(key + r': "([^"]*)"', cfg.group(1)).group(1)

    end_date, offset, month = setting('end_date'), setting('offset'), setting('current_month_divider')
    atts = urllib.parse.unquote(setting('atts'))
    for _ in range(MAX_REQUESTS - 1):
        time.sleep(PAUSE_S)
        data = urllib.parse.urlencode({
            'action': 'mec_list_load_more', 'mec_start_date': end_date, 'mec_offset': offset,
            'atts': atts, 'current_month_divider': month, 'apply_sf_date': '0'}).encode()
        reply = json.loads(http(AJAX, data))
        occ += parse_occurrences(reply.get('html', ''))
        if not reply.get('has_more_event') or not reply.get('count'):
            break
        end_date, offset, month = reply['end_date'], reply['offset'], reply['current_month_divider']
    return occ


def build_events(occ: list[dict]) -> list[dict]:
    """Voorkomens (komende, binnen de horizon) samenvoegen tot events met datumbereik."""
    seen, uniq = set(), []
    for o in occ:
        key = (o['url'], o['title'], o['date'], o['time'])
        if o['date'] >= TODAY and o['date'] <= HORIZON and o['title'] and key not in seen:
            seen.add(key)
            uniq.append(o)
    uniq.sort(key=lambda o: (o['date'], o['time'] or ''))
    events, open_run = [], {}
    for o in uniq:
        run = open_run.get(o['url'])
        if run:
            gap = (date.fromisoformat(o['date']) - date.fromisoformat(run['_last'])).days
            if gap <= (7 if o['time'] is None and run['time'] is None else 1):
                run['_last'] = o['date']
                run['date_end'] = o['date']
                continue
        ev = {
            'title': o['title'], 'date': o['date'], 'time': o['time'], 'venue': VENUE, 'city': 'Borger',
            'province': 'Drenthe', 'url': o['url'], 'source': SOURCE, 'subtitle': o['subtitle'], '_last': o['date'],
        }
        if o['price'] not in (None, '', '0', 0):
            ev['price'] = f"€ {o['price']}"
        if re.search(r'\bexpositie\b|\btentoonstelling\b', o['title'], re.I):
            ev['cats'] = ['expositie']
        events.append(ev)
        open_run[o['url']] = ev
    for ev in events:
        ev.pop('_last')
    return events


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    try:
        all_events = build_events(fetch_occurrences())
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in sorted(all_events, key=lambda e: e['date']):
            end_txt = f" t/m {ev['date_end']}" if ev.get('date_end') else ''
            print(f"    [{ev['date']}{end_txt} {ev['time'] or '?'}] {ev['title']}  {ev.get('cats', '')}")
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
    scrape(dry_run=parser.parse_args().dry_run)
