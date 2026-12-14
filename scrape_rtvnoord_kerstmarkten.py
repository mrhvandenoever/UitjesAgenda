"""
scrape_rtvnoord_kerstmarkten.py — kerstmarkten & winterfairs rond Groningen
(kaarten.rtvnoord.nl/kerstmarkten, "Kerstmarktenkaart" van RTV Noord)

Gebruik:
    python scrape_rtvnoord_kerstmarkten.py              # scrape, sla op in DB
    python scrape_rtvnoord_kerstmarkten.py --dry-run    # toon events zonder op te slaan

Gevraagd door Michiel (2026-11-28). Geen Playwright nodig: de pagina is een
Next.js-app die de volledige lijst server-side meegeeft in de flight-payload
(`self.__next_f.push([1,"..."])`) als `"markten":[{naam, plaats, adres,
positie:{lat,lng}, dagen:[{datum,van,tot}], beschrijving, website}]`. Dat is
dezelfde techniek als bij scrape_ldodk.py (Nuxt-payload); de payload-structuur
is een intern detail van de site -- breekt hij, dan faalt `fetch_markten()`
hard (geen "Klaar:"-regel) en zet run_weekly_refresh.py het script in
quarantaine i.p.v. stilletjes 0 events te melden.

Keuzes (geen aannames, zie ook decisions.md 2026-11-28):
  - Per markt wordt de lijst `dagen` opgesplitst in reeksen van aaneengesloten
    dagen: 11+12 dec = 1 event (date + date_end), maar Bourtange (5/6, 12/13,
    19/20 dec) = 3 events. Eén event van 5 t/m 20 dec zou tijdens de dagen
    ertussen ten onrechte onder "Nu lopend" vallen.
  - Markten die al via een andere bron in de database staan (zelfde plaats,
    overlappende dagen, vergelijkbare titel -- bv. WinterStad Groningen of
    Winter Wereld Markt Onnen via visitgroningen) worden overgeslagen i.p.v.
    dubbel getoond.
  - Genre: `cats=['kerstmarkt']` (-> 'festival' in gen_uitjes.classify).
"""

import argparse
import json
import re
import urllib.request
from datetime import date, timedelta
from difflib import SequenceMatcher

from events_db import get_conn, insert_event, log_scrape, init_db
from page_cache import unchanged
from ssl_fix import create_context

SSL_CTX = create_context()

SOURCE   = 'rtvnoord_kerstmarkten'
PAGE_URL = 'https://kaarten.rtvnoord.nl/kerstmarkten'
PROVINCE = 'Groningen'
TODAY    = date.today().isoformat()

NL_DAYS   = ['ma', 'di', 'wo', 'do', 'vr', 'za', 'zo']
NL_MONTHS = ['jan', 'feb', 'mrt', 'apr', 'mei', 'jun', 'jul', 'aug', 'sep', 'okt', 'nov', 'dec']

# Titelwoorden die bijna elke markt bevat; zonder deze vergelijken we de
# plaatsnaam/eigennaam ("Kerstmarkt Leek" vs "Leek Kerstmarkt 2026").
_GENERIC = re.compile(r'\b(kerstmarkt(en)?|kerst|winter(fair|markt)?|fair|markt|2026)\b')


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={
        'User-Agent': 'Mozilla/5.0 (compatible; uitjesagenda-bot/1.0)',
        'Accept-Language': 'nl-NL,nl;q=0.9',
    })
    with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def parse_markten(html: str) -> list[dict]:
    """Pak de `markten`-array uit de Next.js flight-payload. Faalt hard (ValueError)."""
    chunks = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', html, re.S)
    if not chunks:
        raise ValueError('geen __next_f-payload gevonden (site-structuur gewijzigd?)')
    payload = json.loads('"' + ''.join(chunks) + '"')
    start = payload.find('"markten":[')
    if start < 0:
        raise ValueError('"markten" niet in payload (site-structuur gewijzigd?)')
    markten, _ = json.JSONDecoder().raw_decode(payload[start + len('"markten":'):])
    if not isinstance(markten, list) or not markten:
        raise ValueError('lege "markten"-lijst')
    return markten


def split_runs(dates: list[str]) -> list[list[str]]:
    """['2026-12-05','2026-12-06','2026-12-12'] -> [[05,06],[12]]"""
    runs: list[list[str]] = []
    for iso in sorted(set(dates)):
        d = date.fromisoformat(iso)
        if runs and date.fromisoformat(runs[-1][-1]) + timedelta(days=1) == d:
            runs[-1].append(iso)
        else:
            runs.append([iso])
    return runs


def build_hours(dagen: list[dict], run: list[str]) -> tuple[str | None, str]:
    """-> (starttijd voor het time-veld, leesbare openingstijden voor subtitle).

    Meerdere slots op één dag (bv. 09-17 én 18-23) worden bewaard. Eén vast
    tijdvak voor de hele reeks -> "10:00–17:00 uur"; wisselende tijden ->
    "vr 11 dec 16:00–21:00 · za 12 dec 10:00–17:00".
    """
    per_day: dict[str, list[str]] = {}
    for dag in dagen:
        if dag['datum'] in run and dag.get('van'):
            slot = f"{dag['van']}–{dag['tot']}" if dag.get('tot') else dag['van']
            per_day.setdefault(dag['datum'], []).append(slot)
    if not per_day:
        return None, ''
    first_slot = per_day[min(per_day)][0]
    start_time = first_slot.split('–')[0]
    if len({tuple(v) for v in per_day.values()}) == 1 and len(per_day) == len(run):
        return start_time, ' + '.join(next(iter(per_day.values()))) + ' uur'
    parts = []
    for iso, slots in sorted(per_day.items()):
        d = date.fromisoformat(iso)
        parts.append(f"{NL_DAYS[d.weekday()]} {d.day} {NL_MONTHS[d.month - 1]} {' + '.join(slots)}")
    return start_time, ' · '.join(parts)


def _shorten(text: str | None, limit: int = 160) -> str:
    """Regeleinden weg, en afkappen op een woordgrens (met …) i.p.v. midden in een woord."""
    text = ' '.join((text or '').split())
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(' ', 1)[0].rstrip(',.;:') + '…'


def build_events(markten: list[dict]) -> list[dict]:
    events = []
    for m in markten:
        dagen = [d for d in m.get('dagen', []) if d.get('datum')]
        if not dagen:
            continue
        pos = m.get('positie') or {}
        for run in split_runs([d['datum'] for d in dagen]):
            if run[-1] < TODAY:
                continue
            start_time, hours = build_hours(dagen, run)
            subtitle = ' · '.join(p for p in (_shorten(m.get('beschrijving')), hours) if p) or None
            ev = {
                'title':    re.sub(r'\s+', ' ', m['naam']).strip(),
                'date':     run[0],
                'city':     (m.get('plaats') or '').strip() or None,
                'province': PROVINCE,
                'venue':    (m.get('adres') or '').strip() or None,
                'source':   SOURCE,
                'url':      (m.get('website') or '').strip() or PAGE_URL,
                'cats':     ['kerstmarkt'],
                'time':     start_time,
                'subtitle': subtitle,
                'lat':      pos.get('lat'),
                'lon':      pos.get('lng'),
            }
            if len(run) > 1:
                ev['date_end'] = run[-1]
            events.append(ev)
    return events


def merge_same_city_day(events: list[dict]) -> list[dict]:
    """Twee marktrijen voor dezelfde plaats en startdag die een zeldzaam woord delen
    ('Winterkerstfair & Dickens Festival' en 'Winterkerstfair Veendam', 2026-11-29) zijn één markt
    die RTV Noord uit twee bronnen haalt. Houd de rij met starttijd (anders de langste titel).
    Woorden >= 10 tekens die niet algemeen zijn; één kerstmarkt per plaats per dag is hier de aanname."""
    def rare_words(title):
        return {w for w in re.findall(r'[a-z0-9]{10,}', title.lower()) if not _GENERIC.search(w)}

    keep = []
    for ev in sorted(events, key=lambda e: (not e['time'], -len(e['title']))):
        twin = next((k for k in keep if k['city'] and k['city'].lower() == (ev['city'] or '').lower()
                     and k['date'] == ev['date'] and rare_words(k['title']) & rare_words(ev['title'])), None)
        if twin:
            continue
        keep.append(ev)
    return keep


def _core(title: str) -> str:
    t = _GENERIC.sub(' ', title.lower())
    return re.sub(r'[^a-z0-9]+', '', t)


def find_known_elsewhere(ev: dict) -> str | None:
    """Titel van een bestaand event van een ándere bron dat dit event al dekt."""
    start, end = ev['date'], ev.get('date_end') or ev['date']
    conn = get_conn()
    rows = conn.execute(
        """SELECT title FROM events
           WHERE source != ? AND lower(city) = lower(?)
             AND date <= ? AND COALESCE(date_end, date) >= ?""",
        (SOURCE, ev['city'] or '', end, start)).fetchall()
    conn.close()
    mine_full, mine = ev['title'].lower(), _core(ev['title'])
    for r in rows:
        other = r['title']
        theirs = _core(other)
        if mine and theirs and (mine in theirs or theirs in mine):
            return other
        if SequenceMatcher(None, mine_full, other.lower()).ratio() >= 0.8:
            return other
    return None


def continue_own_run(ev: dict) -> bool:
    """True als dit event de voortzetting is van een eigen rij die al loopt (en dan is die rij bijgewerkt).

    De bron laat verstreken dagen weg, dus een lopende markt (Winterstad: 27 nov t/m 3 jan) begint in elke
    nachtelijke run op 'vandaag'. Zonder deze stap werd dat elke nacht een nieuwe rij (UNIQUE(title_norm, date))
    en stonden er 17 overlappende Winterstad-vermeldingen.
    """
    day_before = (date.fromisoformat(ev['date']) - timedelta(days=1)).isoformat()
    conn = get_conn()
    row = conn.execute(
        """SELECT id, COALESCE(date_end, date) AS last FROM events
           WHERE source = ? AND lower(title) = lower(?) AND lower(city) = lower(?)
             AND date < ? AND COALESCE(date_end, date) >= ?
           ORDER BY date LIMIT 1""",
        (SOURCE, ev['title'], ev['city'] or '', ev['date'], day_before)).fetchone()
    if row and (ev.get('date_end') or ev['date']) > row['last']:
        conn.execute('UPDATE events SET date_end = ? WHERE id = ?', (ev.get('date_end') or ev['date'], row['id']))
        conn.commit()
    conn.close()
    return row is not None


def scrape(dry_run: bool = False) -> tuple[int, int]:
    init_db()
    # Faalt hard bij netwerk-/structuurfout: bewust niet afgevangen (zie docstring).
    markten = parse_markten(fetch(PAGE_URL))
    all_events = merge_same_city_day(build_events(markten))
    found = len(all_events)

    if dry_run:
        for ev in sorted(all_events, key=lambda e: e['date']):
            end_txt = f" t/m {ev['date_end']}" if ev.get('date_end') else ''
            dup = find_known_elsewhere(ev)
            flag = f"   [bestaat al: {dup}]" if dup else ''
            print(f"  [{ev['date']}{end_txt}] {ev['time'] or '     '} {ev['title']} ({ev['city']}){flag}")
            if ev['subtitle']:
                print(f"      {ev['subtitle']}")
        print(f"\nDry-run: {found} events uit {len(markten)} markten (niets opgeslagen)")
        return found, 0

    if unchanged(SOURCE, all_events):
        log_scrape(SOURCE, found, 0, notes='ongewijzigd sinds vorige run, geskipt')
        print(f"✓ Klaar: {found} gevonden, geen wijzigingen sinds vorige run (geskipt)")
        return found, 0

    added = skipped = 0
    for ev in all_events:
        if find_known_elsewhere(ev):
            skipped += 1
            continue
        if continue_own_run(ev):
            continue
        if insert_event(ev):
            added += 1
    log_scrape(SOURCE, found, added)
    print(f"✓ Klaar: {found} gevonden, {added} nieuw in DB, {skipped} al via andere bron bekend")
    return found, added


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()

    print(f"Scraping kaarten.rtvnoord.nl/kerstmarkten [{'dry-run' if args.dry_run else 'live'}]...")
    scrape(dry_run=args.dry_run)
