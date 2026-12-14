"""test_insert_runs.py — een lopende reeks wordt niet elke nacht een nieuwe rij  (python test_insert_runs.py)"""
import os
import sys
import tempfile
from datetime import date, timedelta

import events_db

FAILED = []
TODAY = date.today()


def check(name, got, expected):
    ok = got == expected
    print(f"{'OK  ' if ok else 'FAIL'} {name}" + ('' if ok else f"\n       verwacht {expected!r}, kreeg {got!r}"))
    if not ok:
        FAILED.append(name)


def day(offset):
    return (TODAY + timedelta(days=offset)).isoformat()


def event(start, end, title='Winterstad Groningen', source='bron_a', city='Groningen', time=None):
    return {'title': title, 'date': start, 'date_end': end, 'city': city, 'source': source, 'time': time}


def rows():
    conn = events_db.get_conn()
    out = [(r['date'], r['date_end']) for r in conn.execute("SELECT date, date_end FROM events ORDER BY date")]
    conn.close()
    return out


def fresh(tmp, name):
    events_db.DB_PATH = os.path.join(tmp, name)
    events_db.init_db()


with tempfile.TemporaryDirectory() as tmp:
    # --- insert_event: de bron laat verstreken dagen weg, dus het begin schuift mee naar 'vandaag'
    fresh(tmp, 'a.db')
    check('eerste nacht: nieuwe rij', events_db.insert_event(event(day(-16), day(13))), True)
    check('volgende nacht: begin op vandaag, later einde = bijgewerkt', events_db.insert_event(event(day(0), day(14))), True)
    check('...en geen tweede rij, einde verlengd', rows(), [(day(-16), day(14))])
    check('zelfde nacht nog eens: ongewijzigd', events_db.insert_event(event(day(0), day(14))), False)
    check('korter einde verkort niets', events_db.insert_event(event(day(0), day(10))), False)
    check('einde blijft', rows(), [(day(-16), day(14))])

    # --- wat NIET samensmelt
    fresh(tmp, 'b.db')
    events_db.insert_event(event(day(-2), day(5)))
    events_db.insert_event(event(day(6), day(12)))                     # aansluitend, niet overlappend: wekelijkse reeks
    events_db.insert_event(event(day(3), day(5), source='bron_b'))     # andere bron
    events_db.insert_event(event(day(0), day(5), city='Assen'))        # andere plaats
    events_db.insert_event(event(day(1), None))                        # losse dag zonder einddatum
    check('aansluitend, andere bron, andere plaats en losse dag blijven eigen rijen', len(rows()), 5)

    fresh(tmp, 'c.db')
    events_db.insert_event(event(day(-2), day(5), time='16:00'))
    events_db.insert_event(event(day(0), day(5), time='11:00'))
    check('verschillende begintijden blijven twee rijen', len(rows()), 2)

    fresh(tmp, 'd.db')
    events_db.insert_event(event(day(2), day(30)))
    events_db.insert_event(event(day(9), day(30)))
    check('begin in de toekomst (bron wijzigt datum) smelt niet samen', len(rows()), 2)

    # --- find_overlapping_runs: dezelfde regel op bestaande rijen
    fresh(tmp, 'e.db')
    conn = events_db.get_conn()
    cols = "(title, title_norm, date, date_end, city, source, genre, created_at)"
    def put(start, end, created):
        conn.execute(f"INSERT INTO events {cols} VALUES ('Nieuw Talent', 'nieuwtalent', ?, ?, 'Heerenveen', 'uitzinnig', 'overig', ?)",
                     (start, end, created + ' 02:00:00'))
    put(day(-20), day(10), day(-20))
    put(day(-5), day(10), day(-5))   # rolling: aangemaakt op zijn begin
    put(day(5), day(10), day(-1))    # door de bron zelf genoemde dag in de toekomst: blijft staan
    conn.commit()
    merges = events_db.find_overlapping_runs(conn, today=day(0))
    conn.close()
    check('één reeks, één vervallen rij', [(m[0]['date'], [r['date'] for r in m[1]]) for m in merges], [(day(-20), [day(-5)])])

sys.exit(1 if FAILED else 0)
