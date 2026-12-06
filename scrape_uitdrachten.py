"""
scrape_uitdrachten.py — Uit Drachten (uitdrachten.com/events/): lokale evenementen-aggregator

Gebruik:
    python scrape_uitdrachten.py              # scrape, sla op in DB
    python scrape_uitdrachten.py --dry-run    # toon events zonder op te slaan

Toegevoegd 2026-11-29 (tip Michiel) als tweede aggregator voor De Lawei en Drachten in het
algemeen: de eigen site van De Lawei zit achter een JS-challenge die we niet omzeilen
(scrape_lawei.py leest theater.nl, dat de komende ~10 dagen deels mist).

Toegestaan volgens robots.txt: alleen de HTML-pagina's `/events/?pagina=N`. De iCal-feed
(`?ical=`) en `/feed/` staan daar op Disallow en worden NIET gebruikt.

Structuur: `<article class="event-card">` met titel (h3), stempel met de datum ('29 nov',
'12–13 dec', '14 nov–4 dec · Gratis'), een tag 'zo · Hele dag' of 'zo · 14:00' (de weekdag
geeft het jaar, zoals bij OntdekPoort) en `event-card-loc` ('Schouwburg De Lawei · Drachten').
Eén kaart per speeldatum. Pagina 1 t/m N; de 'Volgende →'-link wordt gevolgd.

Eigenaardigheden van de bron (de site importeert uit meerdere feeds):
- dezelfde voorstelling staat vaak tweemaal: één kaart 'Hele dag' en één met tijd, met de
  titelwoorden omgedraaid ('Plan-d – Bout' / 'Bout – Plan-D'). Binnen de bron houden we de
  kaart MET tijd (gelijke woordenset, zelfde dag).
- de locatie is vrije tekst ('Iduna', 'Poppoadium Iduna', 'Laweiplein 1 · Drachten');
  zonder plaats in de tekst nemen we Drachten (de site gaat alleen over Drachten e.o.).
"""

import argparse
import html as htmllib
import re
import time
import urllib.request
from datetime import date
from urllib.parse import urljoin

from events_db import get_conn, insert_event, log_scrape, init_db
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE    = 'uitdrachten'
START_URL = 'https://uitdrachten.com/events/'
UA        = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
PROVINCE  = 'Friesland'
DEFAULT_CITY = 'Drachten'
MAX_PAGES = 12
PAUSE_S   = 2        # kleine lokale site: rustig aan

TODAY = date.today()
DAYS = ['ma', 'di', 'wo', 'do', 'vr', 'za', 'zo']
MONTHS = {'jan': 1, 'feb': 2, 'mrt': 3, 'apr': 4, 'mei': 5, 'jun': 6, 'jul': 7, 'aug': 8,
          'sep': 9, 'okt': 10, 'nov': 11, 'dec': 12}
TAG_TO_CAT = {'theater': 'theater', 'cabaret': 'cabaret', 'familie-kids': 'kinderen',
              'dans': 'dans', 'klassiek': 'klassiek', 'jazz': 'jazz', 'musical': 'musical'}

# De bibliotheek e.d. meldt dienstverlening (spreekuren, taalhuis, schuldhulp): geen uitjes.
SKIP_TITLE = re.compile(r'spreekuur|taalhuis|schuldhulp|werkcentrum|taalcaf[eé]|praatgroep|inloop', re.I)
# Iduna heeft sinds 2026-12-07 een eigen scraper (scrape_iduna.py). Deze aggregator meldde onder Iduna ook tourdata van andere
# zalen (Evil Invaders 14/20/27 feb, John Corabi 2 dec) en gaf geen aanvangstijd.
SKIP_VENUE = re.compile(r'iduna|oliemolenstraat 16', re.I)  # ook het adres: een paar events noemen alleen dat
CARD_PAT  = re.compile(r'<article class="event-card.*?</article>', re.S)
STAMP_PAT = re.compile(r'(\d{1,2})(?:\s+([a-z]{3}))?\s*(?:[–-]\s*(\d{1,2})\s+([a-z]{3}))?')
WEEKDAY_PAT = re.compile(r'^(ma|di|wo|do|vr|za|zo)(?![a-z])')
NEXT_PAT  = re.compile(r'<a[^>]*href="([^"]+)"[^>]*>\s*Volgende', re.I)


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def text_of(fragment: str) -> str:
    return htmllib.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', fragment))).strip()


def year_for(day: int, month: int, weekday: int | None) -> int | None:
    """Jaar waarin day/month op de gegeven weekdag valt, vanaf 2 dagen geleden."""
    for year in (TODAY.year - 1, TODAY.year, TODAY.year + 1, TODAY.year + 2):
        try:
            d = date(year, month, day)
        except ValueError:
            continue
        if (d - TODAY).days >= -2 and (weekday is None or d.weekday() == weekday):
            return year
    return None


def parse_card(card: str) -> dict | None:
    title = text_of(re.search(r'<h3[^>]*>(.*?)</h3>', card, re.S).group(1)) if '<h3' in card else ''
    stamp = re.search(r'class="stamp[^"]*">(.*?)</span>', card, re.S)
    meta = re.search(r'class="event-card-meta">(.*)', card, re.S)
    tags = [text_of(t) for t in re.split(r'<span class="event-tag">', meta.group(1))[1:]] if meta else []
    link = re.search(r'class="event-card-link" href="([^"]+)"', card)
    loc = re.search(r'class="event-card-loc">(.*?)</div>', card, re.S)
    if not (title and stamp):
        return None

    stamp_txt = text_of(stamp.group(1)).split('·')[0].strip().lower()
    m = STAMP_PAT.match(stamp_txt)
    if not m:
        return None
    day1, mon1, day2, mon2 = int(m.group(1)), m.group(2), m.group(3), m.group(4)
    month_end = MONTHS.get(mon2 or mon1 or '')
    month_start = MONTHS.get(mon1 or '') or month_end     # '12–13 dec': maand staat alleen achteraan
    if not month_start:
        return None

    # tag 'zo · 14:00' / 'za–zo · Hele dag' / 'zo · Hele dag'
    when_tag = next((t for t in tags if WEEKDAY_PAT.match(t)), '')    # niet 'ma' uit 'markt-eten'
    wd = WEEKDAY_PAT.match(when_tag)
    weekday = DAYS.index(wd.group(1)) if wd else None
    tm = re.search(r'(\d{1,2}):(\d{2})', when_tag)
    time_ = f"{int(tm.group(1)):02d}:{tm.group(2)}" if tm else None

    year = year_for(day1, month_start, weekday)
    if not year:
        return None
    start = date(year, month_start, day1)
    end = None
    if day2 and month_end:
        end_year = year + (1 if month_end < month_start else 0)
        try:
            end = date(end_year, month_end, int(day2))
        except ValueError:
            end = None
        if end and end <= start:
            end = None

    loc_txt = text_of(loc.group(1)) if loc else ''
    venue, _, place = (p.strip() for p in loc_txt.partition('·'))
    city = place if place and place.lower() != 'smallingerland' else DEFAULT_CITY
    cat_tags = [t.lower() for t in tags if t.lower() in TAG_TO_CAT]
    return {
        'title': title, 'start': start, 'end': end, 'time': time_,
        'venue': venue or None, 'city': city, 'url': link.group(1) if link else START_URL,
        'cats': sorted({TAG_TO_CAT[t] for t in cat_tags}),
    }


STOP_WORDS = {'in', 'de', 'het', 'een', 'en', 'met', 'at', 'drachten', 'live', 'tour', 'support', 'ism', 'te'}


def title_words(title: str) -> frozenset:
    return frozenset(w for w in re.findall(r'\w{2,}', title.lower()) if w not in STOP_WORDS)


def venue_key(venue: str | None) -> str:
    v = (venue or '').lower()
    for name in ('iduna', 'lawei'):           # 'Poppoadium Iduna', 'Schouwburg de Lawei, Hopper', 'Laweiplein 1'...
        if name in v:
            return name
    return v


def is_same_event(a: frozenset, b: frozenset) -> bool:
    """Zelfde dag + zelfde zaal + de ene titel (hele woorden) in de andere: dezelfde voorstelling.
    De site importeert uit meerdere feeds ('John Corabi & Friends' staat 4x onder een andere
    titelvariant)."""
    small, big = (a, b) if len(a) <= len(b) else (b, a)
    return bool(small) and small <= big and len(''.join(small)) >= 4


GENERIC_NAME_WORDS = STOP_WORDS | {'iduna', 'lawei', 'poppodium', 'poppoadium', 'schouwburg', 'the', 'van', 'der', 'den',
                                   'night', 'band', 'show', 'party', 'concert', 'festival', 'special', 'support'}


def shares_name_word(a: dict, b: dict) -> bool:
    """Bij Iduna en De Lawei (één event per avond) gelden twee kaarten op dezelfde dag en zaal die een
    naamwoord van >= 3 letters delen als hetzelfde event: 'Týr • Twilight Force' / 'Týr, Dragonland in
    Drachten', 'Rick de Leeuw Tröckener Kecks' / 'Rick de Leeuw – Iduna'. Cijfers (jaartallen) tellen niet."""
    if venue_key(a['venue']) not in ('iduna', 'lawei'):
        return False

    def names(t):
        return {w for w in re.findall(r'[^\W\d_]{3,}', t.lower()) if w not in GENERIC_NAME_WORDS}
    return bool(names(a['title']) & names(b['title']))


def build_events(items: list[dict]) -> list[dict]:
    """Eén kaart per dag/zaal/voorstelling: de kaart met tijd wint, dan de kortste titel."""
    upcoming = [it for it in items if (it['end'] or it['start']) >= TODAY and not SKIP_TITLE.search(it['title']) and not SKIP_VENUE.search(it['venue'] or '')]
    upcoming.sort(key=lambda it: (it['time'] is None, len(it['title'])))
    kept = []
    for it in upcoming:
        words = title_words(it['title'])
        if any(k['start'] == it['start'] and venue_key(k['venue']) == venue_key(it['venue'])
               and (is_same_event(k['words'], words) or shares_name_word(k, it)) for k in kept):
            continue
        kept.append({**it, 'words': words})
    events = []
    for it in kept:
        ev = {
            'title': it['title'], 'date': it['start'].isoformat(), 'time': it['time'],
            'venue': it['venue'], 'city': it['city'], 'province': PROVINCE,
            'url': it['url'], 'source': SOURCE, 'subtitle': 'Uit Drachten',
        }
        if it['end']:
            ev['date_end'] = it['end'].isoformat()
        if it['cats']:
            ev['cats'] = it['cats']
        events.append(ev)
    return events


def fetch_all() -> list[dict]:
    items, url, seen = [], START_URL, set()
    for _ in range(MAX_PAGES):
        if url in seen:
            break
        seen.add(url)
        page = fetch(url)
        cards = CARD_PAT.findall(page)
        items += [c for c in map(parse_card, cards) if c]
        nxt = NEXT_PAT.search(page)
        if not nxt:
            break
        url = urljoin(url, htmllib.unescape(nxt.group(1)))
        time.sleep(PAUSE_S)
    if not items:
        raise RuntimeError('geen events gevonden (site-structuur gewijzigd?)')
    return items


def delete_stale(events: list[dict]) -> int:
    """Verwijder toekomstige rijen van DEZE bron die de site nu niet meer meldt (een titelvariant die de site inmiddels
    samenvoegde of corrigeerde, of een geannuleerd event; een scraper wist anders nooit iets). Een verdwenen kaart is dus
    meestal juist een reden om hem weg te halen, maar nooit stil (visie.md §5): elke verwijderde rij staat in de uitvoer.
    Veiligheid: niets verwijderen bij een gedeeltelijke run (minder dan de helft van wat er stond) of als er opeens veel
    tegelijk verdwijnt (meer dan 10 en meer dan 20% van de rijen): dan is de bron waarschijnlijk kapot, geen annulering."""
    conn = get_conn()
    rows = conn.execute('SELECT id, title, date FROM events WHERE source=? AND date>=?',
                        (SOURCE, TODAY.isoformat())).fetchall()
    keep = {(e['title'].strip(), e['date']) for e in events}
    stale = [r for r in rows if (r['title'].strip(), r['date']) not in keep]
    if not rows or len(events) < 0.5 * len(rows) or not stale:
        conn.close()
        return 0
    if len(stale) > 10 and len(stale) > 0.2 * len(rows):
        print(f"  WAARSCHUWING: {len(stale)} van {len(rows)} rijen verdwenen tegelijk; niets verwijderd (bron kapot of gewijzigd?)")
        conn.close()
        return 0
    for r in stale:
        print(f"  verdwenen uit de bron, verwijderd: {r['date']} {r['title']}")
    conn.executemany('DELETE FROM events WHERE id=?', [(r['id'],) for r in stale])
    conn.commit()
    conn.close()
    return len(stale)


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    try:
        all_events = build_events(fetch_all())
    except Exception as e:
        print(f"  FOUT: {e}")
        return 0, 0

    found = len(all_events)
    if dry_run:
        for ev in sorted(all_events, key=lambda e: (e['date'], e['time'] or '')):
            end_txt = f" t/m {ev['date_end']}" if ev.get('date_end') else ''
            print(f"    [{ev['date']}{end_txt} {ev['time'] or '?'}] {ev['title']} @ {ev['venue'] or '-'} ({ev['city']})")
        print(f"\nDry-run: {found} events gevonden (niets opgeslagen)")
        return found, 0

    if unchanged(SOURCE, all_events):
        log_scrape(SOURCE, found, 0, notes='ongewijzigd sinds vorige run, geskipt')
        print(f"✓ Klaar: {found} gevonden, geen wijzigingen sinds vorige run (geskipt)")
        return found, 0

    added = sum(1 for ev in all_events if insert_event(ev))
    stale = delete_stale(all_events)
    if stale:
        print(f"  {stale} verouderde rijen van deze bron verwijderd (de site meldt ze niet meer)")
    log_scrape(SOURCE, found, added)
    print(f"✓ Klaar: {found} gevonden, {added} nieuw in DB")
    return found, added


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--dry-run', action='store_true')
    scrape(dry_run=parser.parse_args().dry_run)
