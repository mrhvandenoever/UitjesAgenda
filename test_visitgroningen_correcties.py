"""test_visitgroningen_correcties.py — bekende onjuiste datums uit visitgroningen.nl (zelfverlopend)  (python test_visitgroningen_correcties.py)"""
import sqlite3
import sys
import tempfile
import os

import events_db
import scrape_visitgroningen as vg

FAILED = []


def check(name, got, expected):
    ok = got == expected
    print(f"{'OK  ' if ok else 'FAIL'} {name}" + ('' if ok else f"\n       verwacht {expected!r}, kreeg {got!r}"))
    if not ok:
        FAILED.append(name)


wrong = {'title': 'Festival Hongerige Wolf', 'date': '2027-07-27', 'source': 'visitgroningen'}
right = {'title': 'Festival Hongerige Wolf', 'date': '2027-07-09', 'source': 'visitgroningen'}
other = {'title': 'Noorderzon', 'date': '2027-07-27', 'source': 'visitgroningen'}

kept, dropped = vg.drop_known_wrong([wrong, right, other])
check('bekend onjuiste rij valt eruit', [e['date'] for e in dropped], ['2027-07-27'])
check('goede datum en andere events blijven', [(e['title'], e['date']) for e in kept], [('Festival Hongerige Wolf', '2027-07-09'), ('Noorderzon', '2027-07-27')])
check('hoofdletters maken niet uit', len(vg.drop_known_wrong([dict(wrong, title='FESTIVAL HONGERIGE WOLF')])[1]), 1)
check('bron zet de datum goed -> niets gedropt', vg.drop_known_wrong([right])[1], [])

# database: de eerder opgeslagen onjuiste rij wordt verwijderd, de rest niet
with tempfile.TemporaryDirectory() as d:
    events_db.DB_PATH = os.path.join(d, 'e.db')
    events_db.init_db()
    events_db.insert_event(dict(wrong, city='Finsterwolde', province='Groningen', genre='Festival'))
    events_db.insert_event(dict(other, province='Groningen', genre='Festival'))
    check('oude rij uit de database, ook als de bron hem niet meer meldt', vg.remove_known_wrong_from_db(), 1)
    check('tweede keer: niets meer te verwijderen (idempotent)', vg.remove_known_wrong_from_db(), 0)
    left = [r[0] for r in sqlite3.connect(events_db.DB_PATH).execute('SELECT title FROM events')]
    check('andere rij blijft staan', left, ['Noorderzon'])

if FAILED:
    print(f"\n{len(FAILED)} mislukt")
    sys.exit(1)
print("\nalles OK")
