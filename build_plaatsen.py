"""
build_plaatsen.py — plaatsnaam -> gemeente + provincie (+ coördinaten), via PDOK

Gebruik:
    python build_plaatsen.py            # vul plaatsen.json aan voor nieuwe plaatsnamen
    python build_plaatsen.py --all      # alles opnieuw opvragen

Aanleiding (2026-11-28, Michiel: 'kunnen we events ook op provincie- of gemeente-
niveau bekijken?'): 30 events stonden op provincie 'Onbekend' (de scrapers van
Uitzinnig en Kunstpunt schreven dat letterlijk als provincie weg, terwijl er wel een
plaats bij staat, bv. Balkbrug), en 63% van alle events heeft geen `city`. Voor een
betrouwbare provincie én een eventuele gemeente-weergave is een tabel nodig van
plaatsnaam -> gemeente/provincie.

Bron: de Locatieserver van PDOK (publiek, gratis, officiële BAG/CBS-gegevens):
    https://api.pdok.nl/bzk/locatieserver/search/v3_1/free?q=<plaats>&fq=type:woonplaats

Dubbele plaatsnamen zijn echt: 'Zuidwolde' ligt in Drenthe én Groningen, 'Spijk' in
drie gemeenten, 'Haren' in Noord-Brabant en 'Haren Gn' (PDOK-toevoeging voor Groningen).
Daarom bewaart plaatsen.json per naam ALLE kandidaten, en kiest `resolve()` er alleen
één als dat eenduidig kan (één kandidaat, of de meegegeven provincie-aanwijzing laat er
precies één over). Anders None: liever 'onbekend' dan een verkeerde gemeente.

Uitvoer: plaatsen.json
    {"Balkbrug": [{"gemeente": "Hardenberg", "provincie": "Overijssel", "lat": .., "lon": ..}], ...}
wordt door gen_uitjes.py gelezen en elke nacht bijgewerkt door run_weekly_refresh.py
(een mislukte lookup is nooit fataal). PDOK schrijft 'Fryslân'; wij gebruiken overal
'Friesland' (PROVINCE_NORM).
"""

import argparse
import json
import os
import re
import sqlite3
import sys
import urllib.parse
import urllib.request

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH    = os.path.join(SCRIPT_DIR, 'events.db')
OUT_PATH   = os.path.join(SCRIPT_DIR, 'plaatsen.json')
API        = 'https://api.pdok.nl/bzk/locatieserver/search/v3_1/free'
UA         = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
PROVINCE_NORM = {'Fryslân': 'Friesland'}


def load_cache() -> dict:
    try:
        with open(OUT_PATH, encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, ValueError):
        return {}


PROVINCE_WORDS = {'friesland': 'Friesland', 'fryslân': 'Friesland', 'groningen provincie': 'Groningen',
                  'drenthe': 'Drenthe', 'overijssel': 'Overijssel', 'heel friesland': 'Friesland',
                  'heel drenthe': 'Drenthe', 'heel overijssel': 'Overijssel', 'nederland': None}
_known_lower: dict | None = None


def _known() -> dict:
    global _known_lower
    if _known_lower is None:
        _known_lower = {k.lower(): k for k in load_cache()}
    return _known_lower


def clean_city(name: str):
    """-> (plaats of None, provincie-aanwijzing of None).

    Schoont vervuilde plaatsnamen van de scrapers op (2026-11-29, Michiel: 'plaatsnamen opruimen'):
    een postcode ervoor ('7811 Ed Emmen'), een toelichting tussen haakjes ('Oudega (Small.)',
    'Nes (Nef)'), voorloop-punten, 'Gemeente X' en een provincie- of regionaam als plaats ('Friesland',
    'Heel Friesland': dan geen plaats, wel een provincie-aanwijzing). Een typefout ('Leeuwardend')
    wordt alleen hersteld bij >= 8 tekens, zelf onbekend en (>= 0.9) bijna gelijk aan een bekende plaats."""
    c = re.sub(r'\s+', ' ', (name or '')).strip(' .,;')
    c = re.sub(r'^\d{4}\s?[A-Za-z]{2}\s+', '', c)                 # postcode ervoor
    c = re.sub(r'\s*\([^)]*\)\s*$', '', c).strip()                # '(Small.)'
    if not c:
        return None, None
    low = c.lower()
    if low in PROVINCE_WORDS:
        return None, PROVINCE_WORDS[low]
    if low.startswith('gemeente '):
        return None, None
    known = _known()
    if low not in known and len(c) >= 8:                          # korte namen niet: 'Haaren' is niet 'Haren'
        close = [k for k in known if abs(len(k) - len(low)) <= 1 and _one_edit_apart(k, low)]
        if len(close) == 1:
            c = known[close[0]]
    return c, None


def _one_edit_apart(a: str, b: str) -> bool:
    """Precies één teken ingevoegd, weggelaten of vervangen (een typfout; een andere schrijfwijze
    als 'Sint-' tegenover 'St.-' is dat niet)."""
    if a == b:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    short, long_ = (a, b) if len(a) < len(b) else (b, a)
    return any(long_[:i] + long_[i + 1:] == short for i in range(len(long_)))


def city_names() -> list[str]:
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute("SELECT DISTINCT city FROM events WHERE city IS NOT NULL AND TRIM(city) != ''").fetchall()
    conn.close()
    return sorted({r[0].strip() for r in rows})


def lookup(name: str) -> list[dict]:
    """Alle woonplaatsen die bij `name` horen (exacte naam, of naam + korte PDOK-toevoeging)."""
    url = API + '?' + urllib.parse.urlencode(
        {'q': name, 'fq': 'type:woonplaats', 'rows': '12',
         'fl': 'woonplaatsnaam,gemeentenaam,provincienaam,centroide_ll'}, quote_via=urllib.parse.quote)
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        docs = json.loads(r.read().decode('utf-8'))['response']['docs']
    low = name.lower()
    out, seen = [], set()
    for d in docs:
        wn = d.get('woonplaatsnaam', '').lower()
        rest = wn[len(low):].strip() if wn.startswith(low) else None
        if wn != low and not (rest and len(rest) <= 3 and wn.startswith(low + ' ')):
            continue                                   # 'Haren Gn' mag mee, 'Harenermolen' niet
        prov = PROVINCE_NORM.get(d.get('provincienaam'), d.get('provincienaam'))
        key = (d.get('gemeentenaam'), prov)
        if key in seen:
            continue
        seen.add(key)
        m = re.match(r'POINT\(([\d.\-]+) ([\d.\-]+)\)', d.get('centroide_ll', ''))
        item = {'gemeente': d.get('gemeentenaam'), 'provincie': prov}
        if m:
            item['lat'], item['lon'] = round(float(m.group(2)), 5), round(float(m.group(1)), 5)
        out.append(item)
    return out


def resolve(cache: dict, city: str, province_hint: str | None = None) -> dict | None:
    """Eén eenduidige {gemeente, provincie, ...} voor deze plaats, of None."""
    cands = cache.get((city or '').strip())
    if not isinstance(cands, list) or not cands:
        return None
    if province_hint:
        cands = [c for c in cands if c['provincie'] == province_hint]
    return cands[0] if len(cands) == 1 else None


def update(refresh_all: bool = False) -> tuple[int, int, int]:
    """-> (plaatsen in cache, nieuw opgezocht, niet gevonden)"""
    cache = {} if refresh_all else load_cache()
    not_found = cache.get('_niet_gevonden', {}) if not refresh_all else {}
    new = 0
    for name in city_names():
        if name in cache or name in not_found:
            continue
        try:
            cands = lookup(name)
        except Exception as e:
            print(f"  {name}: lookup mislukt ({e}) -- volgende keer opnieuw", file=sys.stderr)
            continue
        if cands:
            cache[name] = cands
            new += 1
        else:
            not_found[name] = True
    cache['_niet_gevonden'] = not_found
    with open(OUT_PATH, 'w', encoding='utf-8') as f:
        json.dump(cache, f, ensure_ascii=False, indent=1, sort_keys=True)
    return len([k for k in cache if not k.startswith('_')]), new, len(not_found)


if __name__ == '__main__':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
    parser = argparse.ArgumentParser()
    parser.add_argument('--all', action='store_true', help='alles opnieuw opvragen')
    args = parser.parse_args()
    total, new, missing = update(args.all)
    print(f"plaatsen.json: {total} plaatsen ({new} nieuw opgezocht, {missing} niet gevonden)")
