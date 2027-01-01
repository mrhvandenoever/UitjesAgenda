"""
scrape_effenaar.py — Effenaar (Eindhoven) via de server-gerenderde agenda, zonder browser

Gebruik:
    python scrape_effenaar.py              # scrape, sla op in DB
    python scrape_effenaar.py --dry-run    # toon events zonder op te slaan

GEREPAREERD 2026-12-31 (sleutel agenda-collection-nl, index "agenda"). HERBOUWD 2026-11-30 na het derde blind-experiment. `https://www.effenaar.nl/agenda` is een Next.js-pagina: de server-gerenderde HTML bevat in
`<script id="__NEXT_DATA__">` de volledige lijst (Algolia-serverState, `hitsPerPage` 1000, dus geen paginering) met datum-timestamp (12:00 UTC op
de dag zelf: het jaar komt dus uit de bron), titel, zaal, slug en status ('sold_out', 'cancelled'). Eén verzoek per run, eerlijke UA, geen
API-sleutel. Playwright was niet nodig.

Status: geannuleerd en niet-gepubliceerd worden overgeslagen, uitverkocht komt als '(UITVERKOCHT)' achter de titel. Events bij een andere zaal
dan de eigen zalen (Altstadt, Café Wilhelmina, POPEI, Café The Jack) krijgen die zaal als venue.
De aanvangstijd staat alleen op de detailpagina (1,8 MB per pagina, 70+ stuks); die halen we hier bewust NIET op: `enrich_times.py` vult de
tijden aan (max 400 pagina's per nacht, met cache). De blinde versie haalde ze zelf op met een eigen cache en 74 verzoeken per koude run.
De lijst wordt gecontroleerd op volledigheid: `nbHits` moet het aantal ontvangen hits zijn en er mag maar één pagina zijn.
"""

import argparse
import json
import re
import urllib.request
from datetime import date, datetime, timezone

from events_db import delete_stale, init_db, insert_event, log_scrape
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE   = 'effenaar'
BASE_URL = 'https://www.effenaar.nl'
URL      = f'{BASE_URL}/agenda'
VENUE    = 'Effenaar, Eindhoven'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today()
OWN_HALLS = {'Grote zaal', 'Kleine Zaal', 'Restaurant', 'Meerdere locaties'}


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def parse_hits(page: str) -> list[dict]:
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', page, re.S)
    if not m:
        raise RuntimeError('geen __NEXT_DATA__ in de pagina (bot-controle of gewijzigde site); gestopt, niet omzeild')
    queries = json.loads(m.group(1))['props']['pageProps']['dehydrated']['queries']
    # De sleutel was een string, werd op 2026-12-10 een lijst (['events-collection-nl']) en heet sinds ~2026-12-22 'agenda-collection-nl'
    # (en 'production_events' is 'agenda' geworden, onder pageData.serverState i.p.v. pageData.algolia.serverState): alle vormen accepteren.
    names = ('events-collection-nl', 'agenda-collection-nl')
    collection = next((q for q in queries if any(n in (q['queryKey'] if isinstance(q['queryKey'], list) else [q['queryKey']]) for n in names)), None)
    if collection is None:
        raise RuntimeError(f"query {names} niet gevonden; aanwezig: {[q['queryKey'] for q in queries]}")
    page_data = collection['state']['data']['pageData']
    server_state = (page_data.get('algolia') or page_data)['serverState']
    index_results = next(iter(server_state['initialResults'].values()))  # indexnaam (production_events / agenda) wisselt
    result = index_results['results'][0]
    hits = result['hits']
    if result['nbPages'] != 1 or result['nbHits'] != len(hits):
        raise RuntimeError(f"lijst onvolledig: nbHits={result['nbHits']} hits={len(hits)} nbPages={result['nbPages']}")
    return hits


def build_events(hits: list[dict]) -> list[dict]:
    events = []
    for h in hits:
        if not h.get('published', True) or h.get('state') == 'cancelled':
            continue
        day = datetime.fromtimestamp(h['date'], timezone.utc).date()
        if day < TODAY:
            continue
        halls = [loc['title'] for loc in h.get('locations', [])]
        venue = VENUE if not halls or all(x in OWN_HALLS for x in halls) else f'{halls[0].strip()}, Eindhoven'
        events.append({
            'title': h['title'].strip() + (' (UITVERKOCHT)' if h.get('state') == 'sold_out' else ''),
            'date': day.isoformat(), 'venue': venue, 'url': BASE_URL + h['slug'], 'source': SOURCE,
        })
    return events


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    try:
        all_events = build_events(parse_hits(fetch(URL)))
        if not all_events:
            raise RuntimeError('geen events gevonden (site-structuur gewijzigd?)')
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in all_events:
            print(f"    [{ev['date']}] {ev['title']} @ {ev['venue']}")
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

    print(f"Scraping Effenaar (plain urllib) [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
