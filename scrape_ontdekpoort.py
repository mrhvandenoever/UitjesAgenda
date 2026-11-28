"""
scrape_ontdekpoort.py — OntdekPoort / Poort (Sneek): Bolwerk, Theater, Noorderkerk, Atrium

Gebruik:
    python scrape_ontdekpoort.py              # scrape, sla op in DB
    python scrape_ontdekpoort.py --dry-run    # toon events zonder op te slaan

Geschiedenis: tot 2026-11-28 had deze bron GEEN script. De ~216 events waren op
2026-07-05 eenmalig geladen en sindsdien niet ververst; SCRAPERS.md noemde de site
"bot-bescherming, 403 (2026-08-13)". Bij het zoeken naar een aggregator-route
(Michiel, 2026-11-28) bleek ontdekpoort.nl met een eerlijke User-Agent gewoon 200
te geven (de blokkade is weg), en `hetbolwerk.nl` verwijst naar dezelfde site. De
site noemt zichzelf inmiddels 'Poort' (locaties: Theater, Bolwerk, Atrium,
Noorderkerk). Dus geen aggregator maar rechtstreeks.

De programma-pagina (https://ontdekpoort.nl/programma/) bevat het hele programma al
in de HTML, als JSON in `<script type="application/json" id="Navbar_Search_Events">`:
    [{"id", "title", "meta": "Bolwerk - Kerkgracht 8 | za 28 november",
      "lines": ["za 28 november", "<titel>", "Bolwerk - Kerkgracht 8"], "url",
      "image", "search_text": "<datum> <titel> <beschrijving> <zaal> <genre-labels>"}]
(169 events, ~13 maanden vooruit; de paginering op de site is client-side). De datum
heeft GEEN jaartal: het jaar volgt uit de weekdag in de tekst ('za 28 november' valt in
2026 op een zaterdag). Tijd ontbreekt in dit blok; twee events hebben ook geen datum
(lines[0] leeg) en worden overgeslagen. Plain urllib, geen browser.

BELANGRIJK: die lijst bevat elke productie maar EENMAAL, met de eerste speeldatum
('The Illusionists' 2 en 3 dec staat er alleen op 2 dec). De detailpagina van elke
productie toont alle speeldata met jaartal en aanvangstijd ("wo 02 december 2026
Aanvang 20:15 tickets do 03 december 2026 Aanvang 20:15 tickets"). Daarom halen we per
productie de detailpagina (parallel, 5 tegelijk) en maken we een event per speeldatum,
met tijd. Alleen datums mét 'Aanvang HH:MM' tellen: 'gerelateerde events' lager op de
pagina hebben geen 'Aanvang' en worden zo niet meegenomen. Lukt de detailpagina niet,
dan valt dat event terug op de lijstdatum (liever één datum dan geen event).
"""

import argparse
import html as htmllib
import json
import re
import urllib.request
from datetime import date

from events_db import insert_event, log_scrape, init_db
from parallel_fetch import fetch_many
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE   = 'ontdekpoort'
PAGE_URL = 'https://ontdekpoort.nl/programma/'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today()

DAYS   = ['ma', 'di', 'wo', 'do', 'vr', 'za', 'zo']
MONTHS = {'januari': 1, 'februari': 2, 'maart': 3, 'april': 4, 'mei': 5, 'juni': 6, 'juli': 7,
          'augustus': 8, 'september': 9, 'oktober': 10, 'november': 11, 'december': 12}
DATE_PAT = re.compile(r'^(ma|di|wo|do|vr|za|zo)\s+(\d{1,2})\s+([a-z]+)$')

# genre-labels onderaan `search_text` -> cats-signaal voor gen_uitjes.classify()
TAG_TO_CAT = [('cabaret', 'cabaret'), ('comedy', 'cabaret'), ('klassiek', 'klassiek'), ('jazz', 'jazz'),
              ('musical', 'musical'), ('dans', 'dans'), ('jeugd', 'kinderen'), ('familie', 'kinderen'),
              ('pop', 'pop'), ('rock', 'pop'), ('theater', 'theater'), ('toneel', 'toneel')]


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def parse_items(page: str) -> list[dict]:
    m = re.search(r'<script type="application/json" id="Navbar_Search_Events">(.*?)</script>', page, re.S)
    if not m:
        raise RuntimeError('Navbar_Search_Events-blok niet gevonden (site-structuur gewijzigd?)')
    items = json.loads(m.group(1))
    if not items:
        raise RuntimeError('lege Navbar_Search_Events-lijst')
    return items


def parse_date(text: str) -> str | None:
    """'za 28 november' -> '2026-11-28' (jaar uit de weekdag)."""
    m = DATE_PAT.match((text or '').strip().lower())
    if not m or m.group(3) not in MONTHS:
        return None
    wd, day, month = DAYS.index(m.group(1)), int(m.group(2)), MONTHS[m.group(3)]
    for year in (TODAY.year - 1, TODAY.year, TODAY.year + 1, TODAY.year + 2):
        try:
            d = date(year, month, day)
        except ValueError:
            continue
        if d.weekday() == wd and (d - TODAY).days >= -2:
            return d.isoformat()
    return None


def cats_from_tags(item: dict) -> list[str]:
    """Genre-labels staan als staart van search_text, na de zaalnaam."""
    st = item.get('search_text', '')
    loc = (item.get('lines') or ['', '', ''])[2].lower() if len(item.get('lines', [])) > 2 else ''
    tail = st[st.rfind(loc) + len(loc):].strip() if loc and loc in st else ''
    cats = []
    for needle, cat in TAG_TO_CAT:
        if needle in tail and cat not in cats:
            cats.append(cat)
    return cats[:2]


PERF_PAT = re.compile(
    r'(?:ma|di|wo|do|vr|za|zo)\s+(\d{1,2})\s+(januari|februari|maart|april|mei|juni|juli|augustus|'
    r'september|oktober|november|december)\s+(\d{4})\s+Aanvang\s+(\d{1,2}):(\d{2})')


def parse_performances(detail_html: str) -> list[tuple[str, str]]:
    """Alle (datum, 'HH:MM') uit de detailpagina; alleen regels met 'Aanvang'."""
    text = re.sub(r'\s+', ' ', htmllib.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'<script.*?</script>|<style.*?</style>', '', detail_html, flags=re.S))))
    out = []
    for day, month, year, hh, mm in PERF_PAT.findall(text):
        try:
            iso = date(int(year), MONTHS[month], int(day)).isoformat()
        except ValueError:
            continue
        item = (iso, f'{int(hh):02d}:{mm}')
        if item not in out:
            out.append(item)
    return out


def build_events(items: list[dict]) -> tuple[list[dict], int]:
    """Eén event per speeldatum. Detailpagina's parallel; terugval op de lijstdatum."""
    urls = [it.get('url') for it in items]
    details = fetch_many([u for u in urls if u], fetch, max_workers=5)
    by_url = dict(zip([u for u in urls if u], details))
    events, undated, fallback = [], 0, 0
    for it in items:
        lines = it.get('lines') or []
        title = htmllib.unescape(it.get('title', '')).strip()
        if not title:
            continue
        loc = lines[2] if len(lines) > 2 else ''
        perfs = []
        html_, exc = by_url.get(it.get('url'), (None, None))
        if html_ and not exc:
            perfs = parse_performances(html_)
        if not perfs:
            iso = parse_date(lines[0] if lines else '')
            if not iso:
                undated += 1
                continue
            perfs, fallback = [(iso, None)], fallback + 1
        cats = cats_from_tags(it)
        for iso, time_ in perfs:
            if iso < TODAY.isoformat():
                continue
            ev = {
                'title':    title,
                'date':     iso,
                'time':     time_,
                'venue':    f'{loc}, Sneek' if loc else 'Poort, Sneek',
                'city':     'Sneek',
                'province': 'Friesland',
                'url':      it.get('url') or PAGE_URL,
                'source':   SOURCE,
            }
            if cats:
                ev['cats'] = cats
            events.append(ev)
    if fallback:
        print(f"  {fallback} producties zonder leesbare detailpagina: lijstdatum gebruikt")
    return events, undated


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    try:
        all_events, undated = build_events(parse_items(fetch(PAGE_URL)))
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0
    if undated:
        print(f"  {undated} events zonder datum in de bron overgeslagen")

    found = len(all_events)
    if dry_run:
        for ev in sorted(all_events, key=lambda e: (e['date'], e['time'] or '')):
            print(f"    [{ev['date']} {ev['time'] or '?'}] {ev['title']} @ {ev['venue']}  {ev.get('cats', '')}")
        print(f"\nDry-run: {found} events gevonden (niets opgeslagen)")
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

    print(f"Scraping OntdekPoort/Poort Sneek [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
