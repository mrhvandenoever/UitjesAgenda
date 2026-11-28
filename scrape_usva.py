"""
scrape_usva.py — USVA (Groningen) programma

Gebruik:
    python scrape_usva.py              # scrape, sla op in DB
    python scrape_usva.py --dry-run    # toon events zonder op te slaan

Elementor-WordPress-pagina, zonder machine-leesbare datums (geen <time>/
itemprop), maar elke agenda-kaart bevat in vaste volgorde: categorie,
datum als dd/mm/jjjj, evt. zaal, tijden, en dan de titel-link (<h2>).
Parser pakt per titel het stuk HTML sinds de vorige titel: de laatste datum
daarin is de datum van dit event (het categoriefilter bovenaan de pagina valt
zo buiten beeld, want daar staat geen datum).

HERBOUWD 2026-11-28 (overleg.md punt 24): de site toonde eerder "zaterdag
12 december" in een post-info-veld en ging de scraper onopgemerkt 0 events
geven nadat de agenda is herbouwd (nu dd/mm/jjjj + categorie). De oude regex
vond niets meer; een eenmalige 500-fout op 1 okt had het script al in
quarantaine gezet, zodat niemand het zag. Categorie 'Actualiteit' (nieuws,
geen event) wordt overgeslagen.
"""

import urllib.request
import re
import argparse
from datetime import date
from events_db import insert_event, log_scrape, init_db
from page_cache import unchanged

SOURCE   = 'usva'
BASE_URL = 'https://www.usva.nl/programma/'
VENUE    = 'USVA, Groningen'

# Categorie op de site -> genre-signaal voor gen_uitjes.classify(); de rest
# (Event/Film/Muziek/Workshop/...) laat classify() op titel-keywords beslissen.
CATS = {'comedy': ['cabaret'], 'toneel': ['toneel']}
SKIP_CATS = {'actualiteit'}

DATE_PAT  = re.compile(r'(\d{2})/(\d{2})/(\d{4})')
TIME_PAT  = re.compile(r'(?<!\d)(\d{1,2})[.:](\d{2})(?!\d)')
TITLE_PAT = re.compile(r'<h2 class="elementor-heading-title[^"]*"><a href="([^"]+)">([^<]+)</a></h2>')
TAG_PAT   = re.compile(r'<[^>]+>')


def unescape(s: str) -> str:
    return (s.replace('&#8211;', '–').replace('&amp;', '&').replace('&#039;', "'")
             .replace('&quot;', '"')).strip()


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; uitjesagenda-bot/1.0)'})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode('utf-8')


def parse_events(html: str) -> list[dict]:
    """Eén dict per agenda-kaart met titel, url, datum, (starttijd), (categorie)."""
    events = []
    prev_end = 0
    for m in TITLE_PAT.finditer(html):
        segment = TAG_PAT.sub(' ', html[prev_end:m.start()])
        prev_end = m.end()
        dates = list(DATE_PAT.finditer(segment))
        if not dates:
            continue
        dm = dates[-1]
        try:
            iso = date(int(dm.group(3)), int(dm.group(2)), int(dm.group(1))).isoformat()
        except ValueError:
            continue
        before = segment[:dm.start()].split()
        category = before[-1] if before else ''
        tm = TIME_PAT.search(segment[dm.end():])
        events.append({
            'url':      m.group(1),
            'title':    unescape(m.group(2)),
            'date':     iso,
            'time':     f"{int(tm.group(1)):02d}:{tm.group(2)}" if tm else None,
            'category': category,
        })
    return events


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    try:
        html = fetch(BASE_URL)
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    today = date.today().isoformat()
    found = added = 0
    all_events = []
    for raw in parse_events(html):
        if raw['category'].lower() in SKIP_CATS or raw['date'] < today:
            continue
        # "Open Call: ..." is een oproep aan standhouders/makers, geen
        # bezoekersevent (de datum is de plaatsingsdatum) -- bewust overgeslagen.
        if raw['title'].lower().startswith('open call'):
            continue
        found += 1
        ev = {
            'title':  raw['title'],
            'date':   raw['date'],
            'time':   raw['time'],
            'venue':  VENUE,
            'url':    raw['url'],
            'source': SOURCE,
        }
        if raw['category'].lower() in CATS:
            ev['cats'] = CATS[raw['category'].lower()]
        if dry_run:
            print(f"    [{ev['date']}] {ev['time'] or '     '} {raw['category']:<14} {ev['title']}")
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

    print(f"Scraping USVA [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
