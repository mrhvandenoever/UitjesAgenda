"""
events_db.py — centrale SQLite-laag voor uitjesagenda

Gebruik:
    python events_db.py init          # maak/reset schema
    python events_db.py import        # importeer events_categorized.json → DB
    python events_db.py export        # exporteer DB → events_categorized.json
    python events_db.py stats         # toon statistieken per source
    python events_db.py dupes         # toon potentiële duplicaten (exacte titel+datum)
    python events_db.py cross-dupes   # toon aggregator-vs-venue duplicaten (fuzzy titel)
"""

import sqlite3
import re
import html
import json
import os
import sys
import collections
import itertools
from datetime import datetime

# BUG (gevonden 2026-09-08, decisions.md): elke scraper importeert deze
# module en print via haar functies o.a. het teken "✓" -- wanneer een
# scraper als SUBPROCESS met capture_output=True draait (zoals
# run_weekly_refresh.py doet), is stdout een pipe i.p.v. een echte
# console, en valt Python's stdout-encoding op Windows dan terug op de
# systeem-ANSI-codepage (cp1252) i.p.v. UTF-8, ongeacht of de aanroeper
# zelf een UTF-8-console gebruikt. Dat gaf een UnicodeEncodeError bij
# ELKE scraper, elke keer als de taak zonder PYTHONIOENCODING=utf-8
# draaide (o.a. de geplande Windows-taak) -- de daadwerkelijke oorzaak
# van de dagenlange "refresh-taak faalt"-episode. Hier afgedwongen zodat
# het werkt ongeacht hoe/waarmee een scraper wordt aangeroepen.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding='utf-8', errors='replace')
    except (AttributeError, ValueError):
        pass

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH    = os.path.join(SCRIPT_DIR, 'events.db')
JSON_PATH  = os.path.join(SCRIPT_DIR, 'events_categorized.json')

# Regionale agenda's die events herlisten die al rechtstreeks van de venue-site
# gescraped zijn (vaak met net iets andere titel: support-act, subtitel, landcode).
AGGREGATOR_SOURCES = {'visitgroningen', 'drenthe.nl', 'friesland.nl', 'kunstpuntgroningen', 'uitzinnig',
                      'groningen_jaarplanning', 'uitdrachten', 'rtvnoord_kerstmarkten', 'rtvdrenthe_kerstmarkten',
                      'theaterfestival'}   # planning (verwachting), directe bronnen winnen
CROSS_DUPE_MIN_CORE_LEN = 10  # kortere titels zijn te generiek om veilig te matchen

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT    NOT NULL,
    title_norm  TEXT    NOT NULL,
    date        TEXT    NOT NULL,
    date_end    TEXT,
    time        TEXT,
    location    TEXT,
    venue       TEXT,
    city        TEXT,
    province    TEXT,
    lat         REAL,
    lon         REAL,
    genre       TEXT,
    genres      TEXT,
    category    TEXT,
    cats        TEXT,
    source      TEXT    NOT NULL,
    url         TEXT,
    image       TEXT,
    price       TEXT,
    subtitle    TEXT,
    gender      TEXT,
    sport       TEXT,
    type        TEXT,
    created_at  TEXT    DEFAULT (datetime('now')),
    UNIQUE(title_norm, date)
);

CREATE TABLE IF NOT EXISTS scrape_log (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    source       TEXT    NOT NULL,
    scraped_at   TEXT    DEFAULT (datetime('now')),
    events_found INTEGER DEFAULT 0,
    events_new   INTEGER DEFAULT 0,
    status       TEXT    DEFAULT 'ok',
    notes        TEXT
);
"""


# ---------------------------------------------------------------------------
# Hulpfuncties
# ---------------------------------------------------------------------------

def normalize_title(title: str) -> str:
    """Strip alles behalve letters/cijfers voor dedup-vergelijking."""
    return re.sub(r'[^a-z0-9]', '', title.lower().strip())


def get_conn() -> sqlite3.Connection:
    # timeout=30 + PRAGMA busy_timeout: bij gelijktijdige scrapers (Niveau A,
    # zie overleg.md punt 2 / decisions.md 2026-08-16) kunnen meerdere
    # processen tegelijk willen schrijven. WAL-mode laat lezers en één
    # schrijver gelijktijdig toe; busy_timeout laat SQLite tot 30s wachten
    # op een korte schrijf-lock i.p.v. meteen "database is locked" te geven.
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA journal_mode=WAL')
    conn.execute('PRAGMA busy_timeout=30000')
    return conn


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------

def init_db():
    conn = get_conn()
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()
    print(f"✓ DB klaar: {DB_PATH}")


# ---------------------------------------------------------------------------
# Invoegen
# ---------------------------------------------------------------------------

_UPDATE_SQL = """
    UPDATE events SET
        title=:title, date_end=:date_end, time=:time, location=:location,
        venue=:venue, city=:city, province=:province, lat=:lat, lon=:lon,
        genre=:genre, genres=:genres, category=:category, cats=:cats,
        source=:source, url=:url, image=:image, price=:price,
        subtitle=:subtitle, gender=:gender, sport=:sport, type=:type
    WHERE title_norm=:title_norm AND date=:date
"""


def _event_values(event: dict, title: str, title_norm: str, date: str) -> dict:
    """Bouwt de kolom-waarden-dict voor een event -- gedeeld door INSERT en
    beide UPDATE-paden in insert_event(), was voorheen 2x losstaand herhaald."""
    return {
        'title':      title,
        'title_norm': title_norm,
        'date':       date,
        'date_end':   event.get('date_end'),
        'time':       event.get('time'),
        'location':   event.get('location'),
        'venue':      event.get('venue'),
        'city':       event.get('city'),
        'province':   event.get('province'),
        'lat':        event.get('lat'),
        'lon':        event.get('lon'),
        'genre':      event.get('genre', 'overig'),
        'genres':     json.dumps(event['genres'], ensure_ascii=False)
                      if isinstance(event.get('genres'), list) else event.get('genres'),
        'category':   event.get('category'),
        'cats':       json.dumps(event['cats'], ensure_ascii=False)
                      if isinstance(event.get('cats'), list) else event.get('cats'),
        'source':     event.get('source', 'onbekend'),
        'url':        event.get('url'),
        'image':      event.get('image'),
        'price':      event.get('price'),
        'subtitle':   event.get('subtitle'),
        'gender':     event.get('gender'),
        'sport':      event.get('sport'),
        'type':       event.get('type'),
    }


def _is_empty(v) -> bool:
    return v is None or v == '' or v == '[]'


def _merge_values(existing_row, new_values: dict) -> tuple[dict, bool]:
    """Merge nieuwe veldwaarden over een bestaande rij heen: een nieuwe
    waarde wint alleen als die niet leeg is, anders blijft de bestaande
    waarde staan. Voorkomt dat een scraper-run met een incompleet veld (bv.
    een parse-fout bij een event) een eerder wel gevulde waarde overschrijft
    -- maar laat een same-source herscrape met BETERE data (het scenario dat
    al 4x dit project misging omdat insert_event() same-source-botsingen
    voorheen altijd negeerde: forum.nl, Geke Hoogstins, TivoliVredenburg,
    SPOT Groningen -- zie decisions.md 2026-08-17) nu wel doorkomen."""
    merged, changed = {}, False
    for field, new_val in new_values.items():
        if field in ('title_norm', 'date'):
            merged[field] = new_val
            continue
        old_val = existing_row[field] if field in existing_row.keys() else None
        merged[field] = new_val if not _is_empty(new_val) else old_val
        if merged[field] != old_val:
            changed = True
    return merged, changed


def _find_running_row(conn, source: str, title_norm: str, city: str | None, date: str, date_end: str | None, time: str | None):
    """De eigen rij waarvan dit event de voortzetting is, of None.

    Een bron die verstreken dagen weglaat (RTV Noord, uitzinnig, friesland.nl) meldt een lopende reeks elke nacht met
    'vandaag' als begin. UNIQUE(title_norm, date) ziet dat als een nieuw event: Winterstad Groningen (27 nov t/m 3 jan)
    stond er 17 keer in (decisions.md 2026-12-14). Dezelfde bron, titel en plaats, beide met een einddatum en de dagen
    overlappend en het nieuwe begin is vandaag of eerder = dezelfde reeks, tenzij beide een begintijd hebben en die verschilt (Kerstmarkt Haren: za 11:00, vr 16:00).
    Bewust alleen OVERLAP (geen aansluiting): wekelijkse reeksen met dezelfde titel
    ('ma 2 t/m zo 8', 'ma 9 t/m zo 15') blijven aparte events, en rijen zonder einddatum (losse dagen) blijven ongemoeid."""
    if not date_end or date_end < date or date > datetime.now().strftime('%Y-%m-%d'):
        return None  # een begin in de toekomst is geen 'vandaag' van een bron die verstreken dagen weglaat
    return conn.execute(
        """SELECT id, date_end FROM events
           WHERE source = ? AND title_norm = ? AND lower(coalesce(city, '')) = lower(?)
             AND date < ? AND date_end IS NOT NULL AND date_end >= ?
             AND (coalesce(time, '') = '' OR coalesce(?, '') = '' OR time = ?)
           ORDER BY date LIMIT 1""",
        (source, title_norm, city or '', date, date, time, time)).fetchone()


def _extend_running_row(conn, running, date_end: str) -> bool:
    """Verleng de lopende rij tot de laatste einddatum die de bron noemt. True als de rij is veranderd."""
    if date_end <= running['date_end']:
        return False
    conn.execute('UPDATE events SET date_end = ? WHERE id = ?', (date_end, running['id']))
    conn.commit()
    return True


def find_overlapping_runs(conn=None, today: str | None = None) -> list[tuple]:
    """Bestaande rijen die door _find_running_row() niet meer zouden ontstaan: [(behouden, [vervallen rijen], nieuwe einddatum)].
    Alleen reeksen die nog lopen of komen; rijen zonder einddatum doen niet mee."""
    today = today or datetime.now().strftime('%Y-%m-%d')
    own = conn is None
    conn = conn or get_conn()
    rows = conn.execute(
        """SELECT id, source, title, title_norm, lower(coalesce(city, '')) AS city_key, city, date, date_end, time, created_at
           FROM events WHERE date_end IS NOT NULL ORDER BY source, title_norm, city_key, date""").fetchall()
    if own:
        conn.close()
    groups = collections.defaultdict(list)
    for r in rows:
        groups[(r['source'], r['title_norm'], r['city_key'])].append(r)
    result = []
    for group in groups.values():
        keepers = []  # [rij, vervallen rijen, einddatum]
        for r in group:
            # een rij die al bestond voor zijn begin is een door de bron zelf genoemde dag, geen verschuivend 'vandaag'
            is_rolling = r['date'] <= r['created_at'][:10]
            home = next((k for k in keepers if is_rolling and k[0]['date'] < r['date'] <= k[2]
                         and not (k[0]['time'] and r['time'] and k[0]['time'] != r['time'])), None)
            if home:
                home[1].append(r)
                home[2] = max(home[2], r['date_end'])
            else:
                keepers.append([r, [], r['date_end']])
        result.extend((k, dropped, end) for k, dropped, end in keepers if dropped and end >= today)
    return result


def merge_overlapping_runs(apply: bool = False) -> int:
    """Toon (en met apply=True: voer uit) het samenvoegen van overlappende eigen reeksen. Geeft het aantal vervallen rijen."""
    conn = get_conn()
    merges = find_overlapping_runs(conn)
    for keep, dropped, end in merges:
        print(f"{keep['source']}: {keep['title']} ({keep['city'] or '-'})  behoud {keep['date']} t/m {keep['date_end']}  -> t/m {end}")
        for r in dropped:
            print(f"      vervalt: {r['date']} t/m {r['date_end']}  (id {r['id']})")
        if apply:
            conn.execute('UPDATE events SET date_end = ? WHERE id = ?', (end, keep['id']))
            conn.executemany('DELETE FROM events WHERE id = ?', [(r['id'],) for r in dropped])
    if apply:
        conn.commit()
    conn.close()
    total = sum(len(d) for _, d, _ in merges)
    print(f"{len(merges)} reeksen, {total} rijen {'samengevoegd' if apply else 'zouden vervallen (dry-run; --apply om uit te voeren)'}")
    return total


def insert_event(event: dict) -> bool:
    """
    Voeg event in. Retourneert True als nieuw (of bijgewerkt), False als
    ongewijzigd duplicaat.

    UNIQUE(title_norm, date) betekent dat twee bronnen die hetzelfde event
    melden botsen op de insert. Drie botsings-gevallen:
    1. Zelfde bron herscraped hetzelfde event (title_norm, date) -- merge
       per veld (zie _merge_values): een nieuwe niet-lege waarde wint, een
       lege nieuwe waarde laat de bestaande staan. Dit was voorheen een pure
       no-op (de rij werd nooit bijgewerkt), wat 4x tot stille dataveroudering
       leidde (zie decisions.md 2026-08-17) -- nu wel opgelost, met de
       leeg-wint-nooit-regel als vangnet tegen een incomplete scraper-run.
    2. Aggregator vs. directe venue-bron -- bestaand gedrag ongewijzigd: als
       de AL BESTAANDE rij van een aggregator komt (AGGREGATOR_SOURCES) en de
       NIEUWE rij van een directe venue-bron, overschrijft de nieuwe rij de
       bestaande volledig (preciezere venue/url/cats, geen veld-voor-veld-
       merge nodig want de directe bron is altijd de betere bron).
    3. Overig (bv. aggregator na directe bron, of twee verschillende directe
       bronnen) -- genegeerd zoals voorheen, bestaande rij is al even goed of
       beter.
    Daarnaast, vóór de insert: een event met een einddatum waarvan de dagen overlappen met een eigen,
    al lopende reeks (zelfde bron, titel en plaats) is de voortzetting daarvan, geen nieuw event; zie
    _find_running_row().
    """
    # HTML-entities ('&#8211;', '&amp;') uit de titel halen VOOR het normaliseren
    # (2026-11-28): meerdere scrapers (omnisport, neushoorn, effenaar, rotown,
    # martiniplaza_sport, ...) leverden ruwe entities mee. Die stonden letterlijk
    # op de site ('Records, DJs &amp; Drinks') en gaven dubbele rijen, omdat
    # 'X &#8211; Y' en 'X - Y' een andere title_norm hebben.
    title = html.unescape((event.get('title') or '')).strip()
    if event.get('city'):
        import build_plaatsen
        event['city'], prov_hint = build_plaatsen.clean_city(event['city'])
        if prov_hint and not event.get('province'):
            event['province'] = prov_hint
    date  = (event.get('date')  or '').strip()
    if not title or not date:
        return False

    # Status-markeringen ('(UITVERKOCHT)', 'Geannuleerd:') horen niet bij de identiteit: zonder dit krijgt een event dat
    # uitverkocht raakt een tweede rij naast de eerste (2026-11-29, scrapers zetten de status in de titel).
    title_norm = normalize_title(split_status(title)[0])
    new_source = event.get('source', 'onbekend')
    values = _event_values(event, title, title_norm, date)

    conn = get_conn()
    try:
        running = _find_running_row(conn, new_source, title_norm, event.get('city'), date, values['date_end'], values['time'])
        if running is not None:
            return _extend_running_row(conn, running, values['date_end'])
        conn.execute("""
            INSERT INTO events
                (title, title_norm, date, date_end, time, location, venue, city, province,
                 lat, lon, genre, genres, category, cats, source, url, image,
                 price, subtitle, gender, sport, type)
            VALUES
                (:title, :title_norm, :date, :date_end, :time, :location, :venue, :city, :province,
                 :lat, :lon, :genre, :genres, :category, :cats, :source, :url, :image,
                 :price, :subtitle, :gender, :sport, :type)
        """, values)
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        existing = conn.execute(
            'SELECT * FROM events WHERE title_norm = ? AND date = ?',
            (title_norm, date)
        ).fetchone()
        if existing is None:
            return False
        existing_source = existing['source']

        if existing_source == new_source:
            merged, changed = _merge_values(existing, values)
            if not changed:
                return False
            conn.execute(_UPDATE_SQL, merged)
            conn.commit()
            return True
        elif existing_source in AGGREGATOR_SOURCES and new_source not in AGGREGATOR_SOURCES:
            conn.execute(_UPDATE_SQL, values)
            conn.commit()
            return True
        return False  # duplicaat, bestaande rij is al even goed of beter
    finally:
        conn.close()


def log_scrape(source: str, found: int, new: int, status: str = 'ok', notes: str = None):
    conn = get_conn()
    conn.execute("""
        INSERT INTO scrape_log (source, events_found, events_new, status, notes)
        VALUES (?, ?, ?, ?, ?)
    """, (source, found, new, status, notes))
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# Importeren vanuit JSON
# ---------------------------------------------------------------------------

def import_json(json_path: str = None) -> tuple[int, int]:
    """
    Lees events_categorized.json en importeer in DB.
    Retourneert (toegevoegd, overgeslagen).
    """
    json_path = json_path or JSON_PATH
    with open(json_path, encoding='utf-8') as f:
        events = json.load(f)

    added = skipped = 0
    for e in events:
        if insert_event(e):
            added += 1
        else:
            skipped += 1

    print(f"Import klaar: {added} nieuw, {skipped} duplicaten overgeslagen")
    return added, skipped


# ---------------------------------------------------------------------------
# Cross-source dedup (aggregator herlist een event dat al direct gescraped is)
# ---------------------------------------------------------------------------

def _cross_dupe_norm(title: str) -> str:
    t = title.lower()
    t = re.sub(r'\(.*?\)', '', t)
    t = re.sub(r'[^a-z0-9 ]', '', t)
    return re.sub(r'\s+', ' ', t).strip()


# Prioriteit per bron bij ontdubbelen (lager getal wint): 0 = directe venue-bron
# (default), 1 = aggregator, 2 = planning/verwachting (groningen_jaarplanning).
# Twee aggregators onderling: de bron die eerder in AGGREGATOR_ORDER staat wint.
# Uitgebreid 2026-11-28 (Michiel: 'goed de dubbelcheck inbouwen' bij extra
# aggregators voor Posthuis/De Lawei/OntdekPoort); voorheen alleen aggregator
# vs direct.
SOURCE_TIER_OVERRIDE = {'groningen_jaarplanning': 2}
AGGREGATOR_ORDER = ['visitgroningen', 'friesland.nl', 'drenthe.nl', 'kunstpuntgroningen', 'uitzinnig', 'uitdrachten', 'rtvnoord_kerstmarkten', 'rtvdrenthe_kerstmarkten', 'theaterfestival']


def _source_rank(src: str) -> tuple:
    if src in SOURCE_TIER_OVERRIDE:
        tier = SOURCE_TIER_OVERRIDE[src]
    elif src.startswith('gem_'):
        tier = 2        # gemeentelijke evenementenkalenders (scrape_gem_*.py): laagste prioriteit
    elif src in AGGREGATOR_SOURCES:
        tier = 1
    else:
        tier = 0
    sub = AGGREGATOR_ORDER.index(src) if src in AGGREGATOR_ORDER else 99
    return (tier, sub)


# Woorden die geen bewijs zijn dat twee events op dezelfde plek spelen.
_DUPE_STOP = {'de', 'het', 'een', 'en', 'van', 'voor', 'met', 'live', 'tour', 'show', 'concert',
              'theater', 'theatre', 'schouwburg', 'poppodium', 'zaal', 'groningen', 'friesland',
              'fryslan', 'drenthe', 'nederland', 'komt', 'naar', 'bij', 'the', 'and'}


def _dupe_tokens(*parts) -> set:
    text = _cross_dupe_norm(' '.join(str(p) for p in parts if p))
    return {t for t in text.split() if len(t) >= 4} - _DUPE_STOP


def _short_core_evidence(a, b, short_title: str) -> bool:
    """Extra bewijs dat twee events met een KORTE titelkern ('TOTO') hetzelfde zijn:
    dezelfde starttijd, of een gedeeld plaats-/venuewoord ('stadspark') dat NIET de
    titelkern zelf is en geen plaatsnaam."""
    ta, tb = (a['time'] or '')[:5], (b['time'] or '')[:5]
    if ta and tb and ta == tb:
        return True
    cities = _dupe_tokens(a['city'], b['city'])
    shared = (_dupe_tokens(a['title'], a['venue'], a['location'])
              & _dupe_tokens(b['title'], b['venue'], b['location']))
    return bool(shared - cities - set(short_title.split()))


# Algemene type-woorden: een titelkern die ALLEEN uit zulke woorden bestaat ('Kerstmarkt',
# 'Winterfair') zegt niets over welk event het is. Een match vraagt dan bewijs van dezelfde
# plek (zelfde plaats bij allebei) of dezelfde starttijd (bij allebei bekend). Aanleiding
# (2026-11-28): 'Kerstmarkt Augustinusga' / 'Kerstmarkt Hoofdvaart-West' werden weggegooid
# tegen de 'Kerstmarkt' in Siddeburen, 'Winterfair' in Garyp tegen een Winterfair in Drenthe.
_GENERIC_TITLE_WORDS = {
    'kerstmarkt', 'kerstmarkten', 'kerstfair', 'kerstmis', 'kerst', 'winterfair', 'wintermarkt', 'winter',
    'markt', 'jaarmarkt', 'boerenmarkt', 'rommelmarkt', 'braderie', 'kermis', 'fair', 'feest', 'dorpsfeest',
    'festival', 'concert', 'optocht', 'intocht', 'sinterklaas', 'sinterklaasintocht', 'workshop',
    'wandeling', 'lichtjesavond', 'lichtjestocht', 'oudejaarsfeest', 'open', 'dag', 'show', 'live',
    'sint', 'maarten', 'martens', 'zomerfair', 'najaarsmarkt', 'voorjaarsmarkt', 'expositie',
    'de', 'het', 'een', 'grote', 'groot', 'sinterklaasshow', 'kerstavond', 'kerstshow',
}


def _is_generic_core(short: str) -> bool:
    toks = short.split()
    return bool(toks) and all(t in _GENERIC_TITLE_WORDS for t in toks)


def _same_place_or_time(a, b) -> bool:
    ca, cb = (a['city'] or '').strip().lower(), (b['city'] or '').strip().lower()
    if ca and cb and ca == cb:
        return True
    ta, tb = (a['time'] or '')[:5], (b['time'] or '')[:5]
    return bool(ta and tb and ta == tb)


def _word_in(short: str, long_: str) -> bool:
    """`short` komt als HEEL WOORD (of woordreeks) voor in `long_` ('sinterklaas' zit dus
    niet in 'sinterklaasshow')."""
    return re.search(r'(?<![a-z0-9])' + re.escape(short) + r'(?![a-z0-9])', long_) is not None


def _strip_years(norm_title: str) -> str:
    return re.sub(r'\s+', ' ', re.sub(r'\b20\d{2}\b', '', norm_title)).strip()


_LEAD_TRAIL_WORDS = {'in', 'de', 'het', 'bij', 'te', 'op', 'at'}


def _shared_venue_tokens(a, b) -> set:
    """Zaalwoorden (>= 4 tekens) die BEIDE rijen in hun venue hebben: dezelfde zaal."""
    def toks(row):
        return {t for t in _cross_dupe_norm(row['venue'] or '').split() if len(t) >= 4}
    return toks(a) & toks(b)


def _drop_words(norm: str, drop: set) -> str:
    """Haal de gedeelde zaalnaam uit de titel ('Kerstdiner in De Lawei' en 'Kerstdiner - 5
    gangen' in dezelfde zaal -> 'kerstdiner'). Alleen bij een GEDEELDE zaal: anders wordt
    'Kerstavond in Het Concertgebouw' tot het algemene 'kerstavond' (valse matches)."""
    toks = norm.split()
    keep = [t for t in toks if t not in drop]
    if not drop or len(keep) == len(toks):
        return norm
    while keep and keep[-1] in _LEAD_TRAIL_WORDS:
        keep.pop()
    while keep and keep[0] in _LEAD_TRAIL_WORDS:
        keep.pop(0)
    return ' '.join(keep) or norm


def _words_in(short: str, long_: str) -> bool:
    """Alle woorden van `short` staan (in willekeurige volgorde) in `long_`: 'Lisa Ostermann -
    De Baas' = 'De Baas - Lisa Ostermann'. Alleen voor lange kernen met >= 2 woorden."""
    sw = short.split()
    return len(sw) >= 2 and set(sw) <= set(long_.split())


# Aggregators met een vaste provincie (gen_uitjes.AGGREGATOR_PROVINCE): de rij zelf heeft die
# provincie in de DB vaak niet. Alleen gebruikt als de ANDERE rij een expliciete provincie heeft.
AGGREGATOR_HOME_PROVINCE = {'drenthe.nl': 'Drenthe', 'friesland.nl': 'Friesland',
                            'visitgroningen': 'Groningen', 'kunstpuntgroningen': 'Groningen',
                            'uitdrachten': 'Friesland'}


def _col(row, key):
    """sqlite3.Row (productie) en dict (tests) hebben geen gelijke .get(); ontbrekende kolom -> ''."""
    try:
        return (row[key] or '').strip()
    except (KeyError, IndexError):
        return ''


def _province_conflict(a, b) -> bool:
    """Eén rij heeft een expliciete provincie, de ander is een aggregator van een ANDERE
    provincie: dan niet hetzelfde event ('Nieuwjaarsconcert NNO' in Hoogeveen (drenthe.nl) is
    niet dat in de Oosterpoort Groningen, ook al is de titel bijna gelijk)."""
    for x, y in ((a, b), (b, a)):
        px, hy = _col(x, 'province'), AGGREGATOR_HOME_PROVINCE.get(y['source'])
        if px and hy and not _col(y, 'province') and px != hy:
            return True
    return False


def _cross_titles_match(a, b, strict: bool = False):
    """-> kernstring bij een match, anders None.

    Altijd: hebben beide rijen een plaats en verschilt die, dan is het nooit hetzelfde
    event ('Kerstmarkt | Wezup' is niet 'Kerstmarkt' in Siddeburen).
    - kern >= CROSS_DUPE_MIN_CORE_LEN tekens: gelijk, of de korte titel staat als heel
      woord/woordreeks in de lange.
    - kortere kern (>= 4 tekens, bv. 'toto', 'kameleon'): idem, MAAR alleen met extra
      bewijs (zelfde starttijd of een gedeeld venuewoord, zie _short_core_evidence).
    - `strict` (twee aggregators onderling): alleen EXACT gelijke titels (jaartallen buiten
      beschouwing), en bij twee bekende starttijden moeten die gelijk zijn. Twee
      aggregators die elkaars titel 'bevatten' ('Nationaal Theaterweekend' en
      'Nationaal Theaterweekend 2027 - Blind date Toneel') zijn vaak verschillende events.
    """
    ca, cb = (a['city'] or '').strip().lower(), (b['city'] or '').strip().lower()
    if ca and cb and ca != cb:
        return None
    if _province_conflict(a, b):
        return None
    na, nb = _cross_dupe_norm(a['title']), _cross_dupe_norm(b['title'])
    if not na or not nb:
        return None
    if not strict:
        shared = _shared_venue_tokens(a, b)
        na, nb = _drop_words(na, shared), _drop_words(nb, shared)
    if strict:
        ta, tb = (a['time'] or '')[:5], (b['time'] or '')[:5]
        if ta and tb and ta != tb:
            return None
        sa, sb = _strip_years(na), _strip_years(nb)
        return sa if sa and sa == sb and len(sa.replace(' ', '')) >= 4 else None
    short, long_ = (na, nb) if len(na) <= len(nb) else (nb, na)
    compact = short.replace(' ', '')
    if _is_generic_core(short) and not _same_place_or_time(a, b):
        return None
    if len(compact) >= CROSS_DUPE_MIN_CORE_LEN:
        return short if (na == nb or _word_in(short, long_) or _words_in(short, long_)) else None
    if len(compact) < 4:
        return None
    if _word_in(short, long_) and _short_core_evidence(a, b, short):
        return short
    return None


def _cores_related(cores) -> bool:
    """Alle kernen die één winnaar dekt zijn varianten van dezelfde titel (de woorden van de
    ene zitten in de andere): dan is het één voorstelling die de verliezende bron onder
    twee titelvarianten meldt ('De Notenkraker' en 'De Notenkraker - Staatsopera ...').
    Echt verschillende kernen blijven dubbelzinnig."""
    sets = [set(c.split()) for c in cores]
    return all(x <= y or y <= x for i, x in enumerate(sets) for y in sets[i + 1:])


def find_cross_source_duplicates(rows) -> set:
    """
    Vind db-ids van events die een ANDERE bron met hogere prioriteit al dekt
    (directe venue-bron > aggregator > planning, zie _source_rank). Geeft de te
    VERWIJDEREN ids terug; direct-vs-direct wordt nooit aangeraakt.

    Veiligheid (zoals voorheen): als een rij meerdere inhoudelijk verschillende
    events van hogere prioriteit matcht, of een winnaar meerdere verschillende
    kernen ('Kerstconcert' + 'Kerstconcert Noord'), wordt er NIETS verwijderd.
    Uitgebreid 2026-11-28: prioriteitsniveaus ipv alleen aggregator/direct,
    aggregator-vs-aggregator (strikt), en korte titelkernen met extra bewijs
    (TOTO / Stadspark). Zie test_dedupe.py.
    """
    by_date = collections.defaultdict(list)
    for r in rows:
        by_date[r['date']].append(r)

    pairs = []  # (winnaar_id, verliezer_id, kern)
    for date, evs in by_date.items():
        for a, b in itertools.combinations(evs, 2):
            ra, rb = _source_rank(a['source']), _source_rank(b['source'])
            if ra == rb:
                continue
            winner, loser = (a, b) if ra < rb else (b, a)
            strict = (_source_rank(winner['source'])[0] == _source_rank(loser['source'])[0] and ra[0] >= 1)
            core = _cross_titles_match(winner, loser, strict=strict)
            if core:
                pairs.append((winner['id'], loser['id'], core))

    by_id = {r['id']: r for r in rows}
    loser_to_winners = collections.defaultdict(list)
    for w, l, core in pairs:
        loser_to_winners[l].append((w, core))
    # Dubbelzinnig: de verliezer matcht winnaars uit VERSCHILLENDE bronnen, of winnaars met
    # onverwante titels. Twee rijen van dezelfde bron met verwante titels (Spot meldt
    # 'Nikola Meeuwsen' en 'Nikola Meeuwsen + support: ...' voor één show) tellen als één.
    ambiguous_loser = set()
    for l, ws in loser_to_winners.items():
        if len({w for w, _ in ws}) < 2:
            continue
        one_source = len({by_id[w]['source'] for w, _ in ws}) == 1
        if not (one_source and _cores_related({c for _, c in ws})):
            ambiguous_loser.add(l)

    winner_to_cores = collections.defaultdict(set)
    for w, l, core in pairs:
        winner_to_cores[w].add(core)
    ambiguous_winner = {w for w, cores in winner_to_cores.items() if not _cores_related(cores)}

    return {l for w, l, _ in pairs if l not in ambiguous_loser and w not in ambiguous_winner}


def _times_conflict(a, b) -> bool:
    ta, tb = (a['time'] or '')[:5], (b['time'] or '')[:5]
    return bool(ta and tb and ta != tb)


def _title_is_prefix(short: str, long_: str) -> bool:
    return long_.startswith(short + ' ') and len(short.replace(' ', '')) >= 8


def find_same_source_duplicates(rows) -> set:
    """
    Ids van rijen die dezelfde bron TWEEMAAL meldt voor één event (anders dan
    find_cross_source_duplicates, dat alleen tussen bronnen ontdubbelt): zelfde bron, zelfde
    datum, zelfde url, en de ene titel is het begin van de andere ('The Grand Pillow Society -'
    die blijft staan nadat de site de ondertitel toevoegde, of 'Matt Nash' naast 'Matt Nash - +
    Kefsky'): de kortste valt weg. Nooit bij twee bekende, VERSCHILLENDE tijden, twee
    verschillende plaatsen of een algemene titel ('Kerstmarkt').

    Bewust GEEN regel 'zelfde plaats + gedeeld zeldzaam woord': 'Kinderconcert' in twee titels
    van één festival-dag zijn twee verschillende concerten. Liever een dubbele rij dan een
    verloren event (2026-11-29).
    """
    by_key = collections.defaultdict(list)
    for r in rows:
        by_key[(r['source'], r['date'])].append(r)
    gone = set()
    for evs in by_key.values():
        for a, b in itertools.combinations(evs, 2):
            if a['id'] in gone or b['id'] in gone or _times_conflict(a, b):
                continue
            if not a['url'] or a['url'] != b['url']:
                continue
            ca, cb = (a['city'] or '').strip().lower(), (b['city'] or '').strip().lower()
            if ca and cb and ca != cb:
                continue
            na, nb = _cross_dupe_norm(a['title']), _cross_dupe_norm(b['title'])
            if not na or not nb:
                continue
            short, ns, nl = (a, na, nb) if len(na) <= len(nb) else (b, nb, na)
            if _title_is_prefix(ns, nl) and not _is_generic_core(ns):
                gone.add(short['id'])
    return gone


# ---------------------------------------------------------------------------
# Exporteren naar JSON
# ---------------------------------------------------------------------------

_CANCELLED_PAT = re.compile(r'^\s*(?:geannuleerd|afgelast|cancell?ed)\b\s*[:\-–|]\s*|\s*[\(\[]\s*(?:geannuleerd|afgelast|cancell?ed)\s*[\)\]]', re.I)
_SOLDOUT_PAT = re.compile(r'^\s*(?:uitverkocht|sold[ -]?out)\b\s*[:\-–|]\s*|\s*[\(\[]\s*(?:uitverkocht|sold[ -]?out)\s*[\)\]]|\s*[-–|]?\s*\b(?:uitverkocht|sold[ -]?out)\s*$', re.I)


def split_status(title: str) -> tuple[str, str | None]:
    """Titel zonder status-markering + status ('geannuleerd' | 'uitverkocht' | None).
    Bronnen zetten dit in de titel ('Geannuleerd: X', 'X (UITVERKOCHT)', 'uitverkocht | X', 'X   UITVERKOCHT'). Eén plek (de export)
    haalt het eruit, zodat de weergave een badge kan tonen en een geannuleerd event niet in de agenda komt."""
    if _CANCELLED_PAT.search(title):
        return _CANCELLED_PAT.sub('', title).strip(' -–|:'), 'geannuleerd'
    if _SOLDOUT_PAT.search(title):
        return _SOLDOUT_PAT.sub('', title).strip(' -–|:'), 'uitverkocht'
    return title, None


def delete_stale(source: str, events: list[dict], today: str | None = None, conn=None, quiet: bool = False) -> int:
    """Verwijder toekomstige rijen van `source` die de bron in de LAATSTE VOLLEDIGE lijst niet meer meldt.
    Aanleiding (2026-11-30): een insert is een upsert op (genormaliseerde titel, datum); verandert een bron de titel van een concert
    ('Feestconcert door het Nederlands Philharmonisch' -> 'Feestconcert met Lorenzo Viotti'), dan blijft de oude rij voor altijd
    staan naast de nieuwe (Concertgebouw: 31 verouderde rijen). Alleen gebruiken voor bronnen waarvan de lijst het HELE komende
    programma is, niet voor aggregators met meerdere scripts onder één bronnaam of lijsten die per nacht gedeeltelijk zijn.
    Veiligheid: niets verwijderen als de nieuwe lijst minder dan 80% van het aantal bestaande toekomstige rijen heeft (gedeeltelijke
    run) of als er meer dan 10 en meer dan 25% van de rijen tegelijk verdwijnt (waarschijnlijk een kapotte bron). Elke verwijderde
    rij wordt gemeld. Geeft het aantal verwijderde rijen terug."""
    today = today or datetime.now().strftime('%Y-%m-%d')
    own = conn is None
    conn = conn or get_conn()
    rows = conn.execute("SELECT id, title, date FROM events WHERE source=? AND (date>=? OR (date_end IS NOT NULL AND date_end>=?))",
                        (source, today, today)).fetchall()
    keep = {(normalize_title(split_status(e['title'])[0]), e['date']) for e in events}
    stale = [r for r in rows if (normalize_title(split_status(r['title'])[0]), r['date']) not in keep]
    deleted = 0
    if rows and stale:
        if len(events) < 0.8 * len(rows):
            if not quiet:
                print(f"  delete_stale: lijst ({len(events)}) kleiner dan 80% van de {len(rows)} rijen; niets verwijderd")
        elif len(stale) > 10 and len(stale) > 0.25 * len(rows):
            if not quiet:
                print(f"  WAARSCHUWING: {len(stale)} van {len(rows)} rijen verdwenen tegelijk; niets verwijderd (bron kapot of gewijzigd?)")
        else:
            for r in stale:
                if not quiet:
                    print(f"  verdwenen uit de bron, verwijderd: {r['date']} {r['title']}")
            conn.executemany('DELETE FROM events WHERE id=?', [(r['id'],) for r in stale])
            conn.commit()
            deleted = len(stale)
    if own:
        conn.close()
    return deleted


def export_json(json_path: str = None, min_date: str = None) -> int:
    """
    Exporteer events naar events_categorized.json (compatibel met gen_uitjes.py).
    Alleen toekomstige events (>= vandaag) tenzij min_date opgegeven.

    Uitzondering (sinds de Exposities-modus, 2026-08-16): een event met een
    date_end die nog niet voorbij is, blijft mee — ook als de startdatum
    zelf al in het verleden ligt (een doorlopende expositie die al begonnen
    is maar nog loopt). Zonder deze OR-clausule zou zo'n event hier al
    wegvallen, vóórdat gen_uitjes.py's eigen expo-aware filtering
    (event_is_valid() in gen_uitjes.py, zie ARCHITECTURE.md §Exposities)
    er ooit aan toekomt. Gevonden 2026-08-17 bij het bouwen van de eerste
    echte "al begonnen, nog lopende" expositie (scrape_gekehoogstins.py).
    """
    json_path = json_path or JSON_PATH
    min_date  = min_date or datetime.now().strftime('%Y-%m-%d')

    conn  = get_conn()
    rows  = conn.execute("""
        SELECT * FROM events
        WHERE (date >= ? OR (date_end IS NOT NULL AND date_end >= ?))
          AND date <= '2027-12-31'
        ORDER BY date, title
    """, (min_date, min_date)).fetchall()
    conn.close()

    dupe_ids = find_cross_source_duplicates(rows)
    if dupe_ids:
        print(f"  Cross-source dedup: {len(dupe_ids)} aggregator-events overgeslagen (al aanwezig via directe venue-bron)")
    same_source_ids = find_same_source_duplicates(rows) - dupe_ids
    if same_source_ids:
        print(f"  Zelfde-bron dedup: {len(same_source_ids)} dubbele rijen van één bron overgeslagen")
    dupe_ids |= same_source_ids
    rows = [r for r in rows if r['id'] not in dupe_ids]

    out = []
    n_cancelled = 0
    for r in rows:
        title, status = split_status(r['title'])
        if status == 'geannuleerd':
            n_cancelled += 1
            continue
        e = {
            'title':  title,
            'date':   r['date'],
            'source': r['source'],
            'genre':  r['genre'] or 'overig',
        }
        # Optionele velden — alleen toevoegen als gevuld
        for field in ('date_end', 'time', 'location', 'venue', 'city', 'province',
                      'url', 'image', 'price', 'subtitle', 'gender', 'sport', 'type',
                      'category'):
            val = r[field]
            if val:
                e[field] = val
        if status:
            e['status'] = status
        if r['lat'] and r['lon']:
            e['lat'] = r['lat']
            e['lon'] = r['lon']
        if r['genres']:
            try:
                e['genres'] = json.loads(r['genres'])
            except Exception:
                e['genres'] = r['genres']
        if r['cats']:
            try:
                e['cats'] = json.loads(r['cats'])
            except Exception:
                e['cats'] = r['cats']
        out.append(e)

    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    if n_cancelled:
        print(f"  {n_cancelled} geannuleerde events niet geëxporteerd")
    print(f"✓ Geëxporteerd: {len(out)} events → {json_path}")
    return len(out)


# ---------------------------------------------------------------------------
# Statistieken
# ---------------------------------------------------------------------------

def stats():
    conn  = get_conn()
    total = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    print(f"\nTotaal events in DB: {total}")

    print("\nPer source:")
    for r in conn.execute(
        "SELECT source, COUNT(*) n FROM events GROUP BY source ORDER BY n DESC"
    ).fetchall():
        print(f"  {r['source']:30s} {r['n']:5d}")

    print("\nPer provincie:")
    for r in conn.execute("""
        SELECT COALESCE(province,'(onbekend)') p, COUNT(*) n
        FROM events GROUP BY p ORDER BY n DESC LIMIT 15
    """).fetchall():
        print(f"  {r['p']:30s} {r['n']:5d}")

    print("\nLaatste scrapes:")
    for r in conn.execute(
        "SELECT source, scraped_at, events_new, status FROM scrape_log ORDER BY id DESC LIMIT 10"
    ).fetchall():
        print(f"  {r['scraped_at']} | {r['source']:25s} | +{r['events_new']:4d} | {r['status']}")
    conn.close()


def dupes():
    """Toon title_norm waarden die meer dan één keer voorkomen (zouden niet mogen)."""
    conn = get_conn()
    rows = conn.execute("""
        SELECT title_norm, date, COUNT(*) n, GROUP_CONCAT(source, ', ') srcs
        FROM events
        GROUP BY title_norm, date
        HAVING n > 1
        ORDER BY n DESC
        LIMIT 20
    """).fetchall()
    conn.close()
    if not rows:
        print("Geen duplicaten gevonden.")
    else:
        print(f"{len(rows)} dubbelen:")
        for r in rows:
            print(f"  [{r['date']}] {r['title_norm'][:50]} ({r['srcs']})")


def cross_dupes():
    """Preview van find_cross_source_duplicates() zonder te exporteren."""
    conn = get_conn()
    rows = conn.execute("SELECT * FROM events WHERE date >= date('now')").fetchall()
    conn.close()
    dupe_ids = find_cross_source_duplicates(rows)
    by_id = {r['id']: r for r in rows}
    print(f"{len(dupe_ids)} aggregator-events te verwijderen bij export:")
    for i in sorted(dupe_ids, key=lambda i: by_id[i]['date']):
        r = by_id[i]
        print(f"  [{r['date']}] {r['source']:15s} {r['title'][:60]}")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'help'

    if cmd == 'init':
        init_db()
    elif cmd == 'import':
        init_db()
        import_json()
    elif cmd == 'export':
        export_json()
    elif cmd == 'stats':
        stats()
    elif cmd == 'dupes':
        dupes()
    elif cmd == 'cross-dupes':
        cross_dupes()
    elif cmd == 'merge-runs':
        merge_overlapping_runs(apply='--apply' in sys.argv)
    else:
        print(__doc__)
