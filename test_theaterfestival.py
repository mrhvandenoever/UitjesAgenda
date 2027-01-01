"""test_theaterfestival.py — provinciekolommen, edities uit JSON-LD, titels en filters van theaterfestival.info  (python test_theaterfestival.py)"""
import json
import os
import sqlite3
import sys
import tempfile

import events_db
import scrape_theaterfestival as tf
from scrape_theaterfestival import build_events, clean_title, editions, festival_paths, find_known_elsewhere

FAILED = []
tf.TODAY = '2026-12-31'


def check(name, got, expected):
    ok = got == expected
    print(f"{'OK  ' if ok else 'FAIL'} {name}" + ('' if ok else f"\n       verwacht {expected!r}, kreeg {got!r}"))
    if not ok:
        FAILED.append(name)


def page(*nodes):
    return '<script type="application/ld+json">' + json.dumps({'@graph': list(nodes)}) + '</script>'


def festival(**kw):
    node = {'@type': 'Festival', 'name': 'Festivalderaa 2027', 'startDate': '2027-07-02', 'endDate': '2027-07-04',
            'sameAs': 'https://festivalderaa.nl',
            'location': {'@type': 'Place', 'name': 'Schipborg',
                         'address': {'addressLocality': 'Schipborg', 'addressRegion': 'Drenthe'},
                         'geo': {'latitude': 53.06618, 'longitude': 6.675986}}}
    node.update(kw)
    return node


# --- provinciekolommen in de voettekst ---
FOOTER = ('<nav class="footer-provinces" aria-label="x">'
          '<div class="footer-col"><div class="footer-col-title">Drenthe (NL)</div><ul>'
          '<li><a href="/festivalderaa"><span>Festivalderaa</span></a></li><li><a href="/oerol">x</a></li></ul></div>'
          '<div class="footer-col"><div class="footer-col-title">Flevoland (NL)</div><ul><li><a href="/2turvenhoog-festival">x</a></li></ul></div>'
          '<div class="footer-col"><div class="footer-col-title">Friesland (NL)</div><ul><li><a href="/horizontoer">x</a></li></ul></div>'
          '<div class="footer-col"><div class="footer-col-title">Overijssel (NL)</div><ul><li><a href="/deventer-op-stelten">x</a></li></ul></div>'
          '<div class="footer-col"><div class="footer-col-title">Antwerpen (BE)</div><ul><li><a href="/fete-magique">x</a></li></ul></div>'
          '</nav>')
check('Drenthe, Groningen, Friesland en Overijssel; de rest niet', festival_paths(FOOTER),
      {'/festivalderaa': 'Drenthe', '/oerol': 'Drenthe', '/horizontoer': 'Friesland', '/deventer-op-stelten': 'Overijssel'})
try:
    festival_paths('<html>geen voettekst</html>')
    check('ontbrekende voettekst faalt hard', 'geen fout', 'RuntimeError')
except RuntimeError:
    check('ontbrekende voettekst faalt hard', 'RuntimeError', 'RuntimeError')

# --- titels ---
check('jaartal aan het eind weg', clean_title('Festivalderaa 2027'), 'Festivalderaa')
check('jaartal in het midden weg', clean_title('Horizontoer 2027 – Ameland'), 'Horizontoer – Ameland')
check('entities en spaties', clean_title('Kunst &amp; Kids   2027'), 'Kunst & Kids')

# --- edities ---
ev = build_events('/festivalderaa', 'Drenthe', page(festival()))
check('één komende editie', len(ev), 1)
check('velden van de editie', (ev[0]['title'], ev[0]['date'], ev[0]['date_end'], ev[0]['city'], ev[0]['province']),
      ('Festivalderaa', '2027-07-02', '2027-07-04', 'Schipborg', 'Drenthe'))
check('link naar de eigen festivalsite', ev[0]['url'], 'https://festivalderaa.nl')
check('coördinaten uit geo', (ev[0]['lat'], ev[0]['lon']), (53.06618, 6.675986))
check('datum onder voorbehoud staat erbij', ev[0]['subtitle'], 'Datum onder voorbehoud')
check('genre via cats', ev[0]['cats'], ['festival'])
check('bron', ev[0]['source'], 'theaterfestival')

check('verleden editie wordt overgeslagen', build_events('/x', 'Drenthe', page(festival(startDate='2026-07-02', endDate='2026-07-04'))), [])
check('lopende editie blijft staan (einddatum nog niet geweest)',
      len(build_events('/x', 'Drenthe', page(festival(startDate='2026-12-30', endDate='2027-01-02')))), 1)
check('zonder startDate geen event', editions(page({'@type': 'Festival', 'name': 'Nieuw 2028'})), [])
check('eendaags: geen date_end', 'date_end' in build_events('/x', 'Drenthe', page(festival(endDate='2027-07-02')))[0], False)
check('sameAs als lijst: eerste link', build_events('/x', 'Drenthe', page(festival(sameAs=['https://a.nl', 'https://b.nl'])))[0]['url'], 'https://a.nl')
check('zonder sameAs: de pagina op theaterfestival.info',
      build_events('/festivalderaa', 'Drenthe', page(festival(sameAs=None)))[0]['url'], 'https://theaterfestival.info/festivalderaa')
check('provincie uit de voettekst als de JSON-LD die mist',
      build_events('/x', 'Friesland', page(festival(location={'@type': 'Place', 'name': 'Terschelling'})))[0]['province'], 'Friesland')
check('kapotte JSON-LD wordt overgeslagen', editions('<script type="application/ld+json">{kapot</script>'), [])

# --- al bekend via een andere bron
with tempfile.TemporaryDirectory() as d:
    events_db.DB_PATH = os.path.join(d, 'e.db')
    events_db.init_db()
    events_db.insert_event({'title': 'Festival Hongerige Wolf', 'date': '2027-07-09', 'city': 'Finsterwolde', 'source': 'visitgroningen', 'genre': 'Festival'})
    events_db.insert_event({'title': 'Noorderzon Festival of Performing Arts & Society', 'date': '2027-08-19', 'source': 'groningen_jaarplanning', 'genre': 'Festival'})
    events_db.insert_event({'title': 'Kaas', 'date': '2027-09-01', 'source': 'visitgroningen', 'genre': 'Festival'})
    conn = sqlite3.connect(events_db.DB_PATH); conn.row_factory = sqlite3.Row
    check('Hongerige Wolf: zelfde startdatum en titel erin -> bekend', find_known_elsewhere({'title': 'Hongerige Wolf', 'date': '2027-07-09'}, conn), 'Festival Hongerige Wolf')
    check('andere startdatum -> niet bekend', find_known_elsewhere({'title': 'Hongerige Wolf', 'date': '2027-07-10'}, conn), None)
    check('de gemeenteplanning telt niet mee (Noorderzon blijft)', find_known_elsewhere({'title': 'Noorderzon', 'date': '2027-08-19'}, conn), None)
    check('korte titels (< 5 tekens) matchen nooit', find_known_elsewhere({'title': 'Kaas', 'date': '2027-09-01'}, conn), None)
    check('eigen rijen tellen niet mee', find_known_elsewhere({'title': 'Festival Hongerige Wolf', 'date': '2027-07-09'}, conn) is not None, True)
    conn.close()

if FAILED:
    print(f"\n{len(FAILED)} mislukt")
    sys.exit(1)
print("\nalles OK")
