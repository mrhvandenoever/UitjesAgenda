"""
scrape_friesmuseum.py — Fries Museum (Leeuwarden): tentoonstellingen en activiteiten

Gebruik:
    python scrape_friesmuseum.py              # scrape, sla op in DB
    python scrape_friesmuseum.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-30. friesland.nl slaat titels met 'expositie'/'tentoonstelling' bewust over (SKIP_TITLE_WORDS in
scrape_friesland.py), dus de museumexposities stonden niet in de database. robots.txt bestaat niet (404).

De site is een Nuxt-app, maar de data staat in de pagina zelf:
- `/te-zien-en-te-doen/tentoonstellingen` rendert de lijst pas in de browser, maar de `window.__NUXT__`-state bevat alle
  tentoonstellingen met start- en einddatum (ISO). Die staat als `function(a,b,...){...}(arg,arg,...)`: sommige datums zijn
  letterlijk, andere een variabele; `nuxt_env` zet de variabelen om naar hun waarde.
- Die lijst is NIET compleet: 'Tina Farifteh' en 'Voorbij de horizon' hebben een eigen pagina buiten de rubriek en
  ontbreken daar. Dat vonden we door de uitgelichte kaarten op de homepage en op /te-zien-en-te-doen ernaast te leggen
  (tweede route). Van die twee noemt de site alleen de einddatum ('te zien t/m 21 maart 2027'); zonder startdatum slaan we ze
  over (zelfde regel als scrape_debuitenplaats.py: geen datum verzinnen). Krijgt zo'n kaart ooit een 'D maand JJJJ t/m ...',
  dan komt hij vanzelf mee.
- `/activiteiten` is server-rendered: kaarten met titel en datum. Alleen kaarten met een volledige datum (of bereik) tellen.
Permanente zalen (einddatum 2027-12-31, begin 2013-2021) vallen af op de lengte van het bereik.
"""

import argparse
import html as htmllib
import re
import time
import urllib.parse
import urllib.request
from datetime import date

from events_db import insert_event, log_scrape, init_db
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE   = 'friesmuseum'
BASE_URL = 'https://www.friesmuseum.nl'
VENUE    = 'Fries Museum, Leeuwarden'
UA       = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
TODAY    = date.today().isoformat()
PAUSE_S  = 1.1
MAX_SPAN_DAYS = 3 * 365  # langer = permanente opstelling
MONTHS = {'januari': 1, 'februari': 2, 'maart': 3, 'april': 4, 'mei': 5, 'juni': 6, 'juli': 7, 'augustus': 8,
          'september': 9, 'oktober': 10, 'november': 11, 'december': 12}
DATE_RE = r'(\d{1,2}) (' + '|'.join(MONTHS) + r') (\d{4})'


def http(path: str) -> str:
    req = urllib.request.Request(BASE_URL + urllib.parse.quote(path, safe='/%'), headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def toIso(day: str, month: str, year: str) -> str:
    return date(int(year), MONTHS[month], int(day)).isoformat()


def parse_range(text: str) -> tuple[str | None, str | None]:
    """'5 september 2026 t/m 7 februari 2027' of '13 december 2026' -> (start, end); 'te zien t/m ...' -> (None, end)."""
    found = re.findall(DATE_RE, text.lower())
    isos = [toIso(*f) for f in found]
    if len(isos) >= 2 and re.search(r't/m|tot en met', text.lower()) and not text.lower().startswith('te zien'):
        return isos[0], isos[1]
    if len(isos) == 1 and not re.search(r't/m|tot en met', text.lower()):
        return isos[0], None
    return None, isos[-1] if isos else None


def parse_nuxt_env(page: str) -> dict:
    """De `window.__NUXT__=(function(a,b,..){..}(w1,w2,..))`-state: variabele -> letterlijke waarde."""
    params = re.search(r'window\.__NUXT__=\(function\(([^)]*)\)\{', page).group(1).split(',')
    tail = page[page.rfind('}(') + 2:]
    vals, i = [], 0
    while i < len(tail):
        if tail[i] == '"':
            j = i + 1
            while tail[j] != '"':
                j += 2 if tail[j] == '\\' else 1
            vals.append(tail[i:j + 1])
            i = j + 1
        else:
            j = i
            while tail[j] not in ',)':
                j += 1
            vals.append(tail[i:j])
            i = j
        if tail[i] != ',':
            break
        i += 1
    return dict(zip(params, vals))


def parse_listing(page: str) -> list[dict]:
    env = parse_nuxt_env(page)

    def value(token: str) -> str:
        return env.get(token, token).strip('"')[:10]

    pattern = (r'link:"te-zien-en-te-doen\\u002Ftentoonstellingen\\u002F([^"\\]+)",siteId:\w+\}\},'
               r'\{id:\w+,name:\w+,alias:\w+,type:\w+,value:("[^"]*"|\w+)\},'
               r'\{id:\w+,name:\w+,alias:\w+,type:\w+,value:("[^"]*"|\w+)\}')
    return [{'slug': m.group(1), 'start': value(m.group(2)), 'end': value(m.group(3)),
             'path': '/te-zien-en-te-doen/tentoonstellingen/' + m.group(1)}
            for m in re.finditer(pattern, page)]


def parse_cards(page: str) -> list[dict]:
    """Kaarten (`new-card__link`) met titel en datumregel; geldt voor homepage, /te-zien-en-te-doen en /activiteiten.
    Op /activiteiten staat de datum in een `figcaption`, elders in de `p` onder de titel."""
    out = []
    for m in re.finditer(r'<a href="([^"]+)"[^>]*? title="([^"]+)" class="new-card__link"(.*?)</a>', page, re.S):
        body = m.group(3)
        caption = re.search(r'<figcaption>(.*?)</figcaption>', body, re.S)
        para = re.search(r'<p[^>]*>(.*?)</p>', body, re.S)
        text = (caption or para).group(1) if (caption or para) else ''
        out.append({'path': m.group(1), 'title': htmllib.unescape(m.group(2)).strip(),
                    'text': htmllib.unescape(re.sub(r'<[^>]+>', '', text)).strip()})
    return out


def toTitle(detail: str, slug: str) -> str:
    m = re.search(r'<title>(.*?)</title>', detail, re.S)
    title = re.split(r' [-|] Fries Museum', htmllib.unescape(m.group(1)).strip())[0] if m else ''
    if not title or title.startswith('Het Fries Museum'):
        title = slug.replace('-', ' ').title()  # <title> is dan de generieke sitetitel
    return title.strip()


def build_event(title: str, start: str, end: str | None, path: str, is_exhibition: bool) -> dict | None:
    if (end or start) < TODAY:
        return None
    if end and (date.fromisoformat(end) - date.fromisoformat(start)).days > MAX_SPAN_DAYS:
        return None
    ev = {'title': title, 'date': start, 'venue': VENUE, 'city': 'Leeuwarden', 'province': 'Friesland',
          'url': path if path.startswith('http') else BASE_URL + path, 'source': SOURCE}
    if end and end != start:
        ev['date_end'] = end
    if is_exhibition:
        ev['cats'] = ['expositie']
    return ev


def fetch_events() -> list[dict]:
    events: dict[str, dict] = {}

    def add(ev: dict | None):
        if ev:
            events.setdefault(ev['url'], ev)

    listing = parse_listing(http('/te-zien-en-te-doen/tentoonstellingen'))
    if not listing:
        raise RuntimeError('geen tentoonstellingen in de __NUXT__-state (structuur gewijzigd?)')
    for item in listing:
        if (item['end'] or item['start']) < TODAY:
            continue
        time.sleep(PAUSE_S)
        title = toTitle(http(item['path']), item['slug'])
        add(build_event(title, item['start'], item['end'], item['path'], True))

    # Tweede route: uitgelichte kaarten buiten de rubriek (zie docstring).
    time.sleep(PAUSE_S)
    cards = parse_cards(http('/')) + parse_cards(http('/te-zien-en-te-doen'))
    for card in cards:
        start, end = parse_range(card['text'])
        if start and '/te-zien-en-te-doen/' not in card['path'] and card['path'].count('/') == 1:
            add(build_event(card['title'].title(), start, end, card['path'], True))

    time.sleep(PAUSE_S)
    for card in parse_cards(http('/activiteiten')):
        start, end = parse_range(card['text'])
        if start and (not end or (date.fromisoformat(end) - date.fromisoformat(start)).days < 30):
            add(build_event(card['title'][:1].upper() + card['title'][1:], start, end, card['path'], False))
    return sorted(events.values(), key=lambda e: e['date'])


def scrape(dry_run: bool = False) -> tuple[int, int]:
    try:
        all_events = fetch_events()
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in all_events:
            end_txt = f" t/m {ev['date_end']}" if ev.get('date_end') else ''
            print(f"    [{ev['date']}{end_txt}] {ev['title']}  {ev.get('cats', '')}  {ev['url']}")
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
