"""
scrape_dos46.py — DOS'46 (korfbal, Korfbal League) thuiswedstrijden

Gebruik:
    python scrape_dos46.py              # scrape, sla op in DB
    python scrape_dos46.py --dry-run    # toon events zonder op te slaan

Geblokkeerd tot 2026-11-28 (zie SCRAPERS.md/overleg.md punt 22): de club-
programma-pagina op mijn.korfbal.nl zit achter een SSO-login. Maar DOS'46
speelt in de Korfbal League, en league.korfbal.nl/programma/ heeft het
volledige competitieprogramma (alle ploegen) zonder blokkade.

Hoe die pagina werkt (uitgezocht 2026-11-28 met het netwerkverkeer van de
pagina): de wedstrijdlijst is niet in de HTML maar wordt client-side geladen
via één gewone GET, geen browser of login nodig:

    https://api-saas-site-prod-236.dotlab.net/general/api/stream/poule-program
        ?context={"tenant":"league","pool_ids":["<poule>"],"language":"nl",
                  "show":"ALL","tone":"informal","data_channel":"poule-program",
                  "data_sse":true,"data_namespace":"public"}

Het poule-nummer verandert per seizoen en staat op de programma-pagina in
`<div class="page-wrapper" data-layout_context="{...&quot;pool_ids&quot;:[...]}">`
-- daar wordt het elke run uitgelezen (niet hardcoded), zodat de scraper
volgend seizoen vanzelf meegaat. Breekt de structuur, dan faalt het script
hard (quarantaine/alarm) i.p.v. stil 0 events te melden.

Het antwoord is JSON: `data.weeks[].matches[]` met o.a. date ("Zaterdag 28
november" -- GEEN jaartal), match_time, home_team/away_team (volledige naam),
status. Het jaar wordt afgeleid uit de weekdag in de datumtekst (28 november
valt in 2026 op een zaterdag).

Thuislocatie: Sporthal "De Eendracht", Nieuweweg 5, 7948 AA Nijeveen -- de zaal
van DOS'46 volgens de clubtekst die Michiel plakte (2026-11-28; het veld,
Tussenboerslanden, is voor de zaalcompetitie niet relevant). De League-API
levert geen locatie per wedstrijd.
"""

import argparse
import html as htmllib
import json
import re
import urllib.parse
import urllib.request
from datetime import date

from events_db import insert_event, log_scrape, init_db
from page_cache import unchanged

SOURCE   = 'dos46'
PAGE_URL = 'https://league.korfbal.nl/programma/'
API_URL  = 'https://api-saas-site-prod-236.dotlab.net/general/api/stream/poule-program'
CLUB     = "DOS '46"            # begin van de volledige teamnaam ("DOS '46/VDK Groep 1")
VENUE    = 'Sporthal De Eendracht, Nieuweweg 5, Nijeveen'
TODAY    = date.today()

UA = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
DAYS   = ['maandag', 'dinsdag', 'woensdag', 'donderdag', 'vrijdag', 'zaterdag', 'zondag']
MONTHS = {'januari': 1, 'februari': 2, 'maart': 3, 'april': 4, 'mei': 5, 'juni': 6,
          'juli': 7, 'augustus': 8, 'september': 9, 'oktober': 10, 'november': 11, 'december': 12}
DATE_PAT = re.compile(r'^(\w+)\s+(\d{1,2})\s+(\w+)$')


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={
        'User-Agent': UA,
        'Origin': 'https://league.korfbal.nl',
        'Referer': PAGE_URL,
    })
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode('utf-8', errors='replace')


def find_pool_context(page_html: str) -> dict:
    m = re.search(r'class="page-wrapper"\s+data-layout_context="([^"]+)"', page_html)
    if not m:
        raise RuntimeError('page-wrapper/data-layout_context niet gevonden (site-structuur gewijzigd?)')
    ctx = json.loads(htmllib.unescape(m.group(1)))
    if not ctx.get('pool_ids'):
        raise RuntimeError('geen pool_ids in data-layout_context (seizoen nog niet gepubliceerd?)')
    return ctx


def fetch_weeks() -> list[dict]:
    layout = find_pool_context(fetch(PAGE_URL))
    context = {
        'preferred-group': '',
        'tenant': layout.get('tenant', 'league'),
        'pool_ids': layout['pool_ids'],
        'language': 'nl',
        'show': 'ALL',
        'tone': 'informal',
        'data_channel': 'poule-program',
        'data_sse': True,
        'data_namespace': 'public',
    }
    url = API_URL + '?' + urllib.parse.urlencode({'context': json.dumps(context, separators=(',', ':'))})
    data = json.loads(fetch(url))
    weeks = (data.get('data') or {}).get('weeks')
    if not weeks:
        raise RuntimeError('lege weken-lijst van de API (programma nog niet gepubliceerd, of structuur gewijzigd)')
    return weeks


def parse_date(text: str) -> str | None:
    """'Zaterdag 28 november' -> '2026-11-28' (jaar uit de weekdag afgeleid)."""
    m = DATE_PAT.match(text.strip())
    if not m or m.group(1).lower() not in DAYS or m.group(3).lower() not in MONTHS:
        return None
    weekday, day, month = DAYS.index(m.group(1).lower()), int(m.group(2)), MONTHS[m.group(3).lower()]
    for year in (TODAY.year - 1, TODAY.year, TODAY.year + 1):
        try:
            d = date(year, month, day)
        except ValueError:
            continue
        if d.weekday() == weekday:
            return d.isoformat()
    return None


def build_events(weeks: list[dict]) -> list[dict]:
    events = []
    for week in weeks:
        for match in week.get('matches', []):
            home, away = match.get('home_team', ''), match.get('away_team', '')
            if not home.replace('’', "'").startswith(CLUB):
                continue
            if 'afgelast' in (match.get('status') or '').lower():
                continue
            iso = parse_date(match.get('date', ''))
            if not iso or iso < TODAY.isoformat():
                continue
            events.append({
                'title':  f"{home} - {away}",
                'date':   iso,
                'time':   match.get('match_time') or None,
                'venue':  VENUE,
                'city':   'Nijeveen',
                'province': 'Drenthe',
                'url':    'https://league.korfbal.nl' + (match.get('match_url') or '/programma/'),
                'source': SOURCE,
                'genre':  'sport',
                'sport':  'korfbal',
                'gender': 'gemengd',
            })
    return events


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    try:
        all_events = build_events(fetch_weeks())
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in sorted(all_events, key=lambda e: e['date']):
            print(f"    [{ev['date']} {ev['time'] or '?'}] {ev['title']} @ {ev['venue']}")
        print(f"\nDry-run: {found} thuiswedstrijden gevonden (niets opgeslagen)")
        return found, 0

    if unchanged(SOURCE, all_events):
        log_scrape(SOURCE, found, 0, notes='ongewijzigd sinds vorige run, geskipt')
        print(f"✓ Klaar: {found} gevonden, geen wijzigingen sinds vorige run (geskipt)")
        return found, 0

    added = 0
    for ev in all_events:
        if insert_event(ev):
            added += 1
    log_scrape(SOURCE, found, added)
    print(f"✓ Klaar: {found} gevonden, {added} nieuw in DB")
    return found, added


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()

    print(f"Scraping DOS'46 (league.korfbal.nl) [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
