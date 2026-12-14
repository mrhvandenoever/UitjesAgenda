"""test_rtvnoord_kerstmarkten.py — een lopende markt wordt niet elke nacht een nieuwe rij  (python test_rtvnoord_kerstmarkten.py)"""
import os
import sys
import tempfile

import events_db
import scrape_rtvnoord_kerstmarkten as rtv

FAILED = []


def check(name, got, expected):
    ok = got == expected
    print(f"{'OK  ' if ok else 'FAIL'} {name}" + ('' if ok else f"\n       verwacht {expected!r}, kreeg {got!r}"))
    if not ok:
        FAILED.append(name)


def event(start, end, title='Winterstad Groningen'):
    return {'title': title, 'date': start, 'date_end': end, 'city': 'Groningen', 'province': 'Groningen', 'source': rtv.SOURCE}


def rows():
    conn = events_db.get_conn()
    out = [(r['date'], r['date_end']) for r in conn.execute("SELECT date, date_end FROM events ORDER BY date")]
    conn.close()
    return out


with tempfile.TemporaryDirectory() as tmp:
    events_db.DB_PATH = os.path.join(tmp, 'test.db')
    events_db.init_db()

    first = event('2026-11-28', '2026-12-27')
    check('eerste nacht: geen voorganger', rtv.continue_own_run(first), False)
    events_db.insert_event(first)

    # De volgende nachten begint de bron op 'vandaag' en eindigt hij later: dezelfde markt, geen nieuwe rij.
    check('tweede nacht is voortzetting', rtv.continue_own_run(event('2026-11-29', '2026-12-28')), True)
    check('einddatum verlengd, geen tweede rij', rows(), [('2026-11-28', '2026-12-28')])
    check('kortere einddatum verkort niets', rtv.continue_own_run(event('2026-11-30', '2026-12-20')), True)
    check('einddatum blijft', rows(), [('2026-11-28', '2026-12-28')])

    # Een echt aparte reeks (met een gat ertussen) blijft een eigen event.
    check('latere reeks met gat is geen voortzetting', rtv.continue_own_run(event('2027-01-10', '2027-01-12')), False)
    # Een andere markt in dezelfde plaats raakt hij niet.
    check('andere titel is geen voortzetting', rtv.continue_own_run(event('2026-11-29', '2026-12-28', 'Kerstmarkt Groningen')), False)

sys.exit(1 if FAILED else 0)
