"""test_delete_stale.py — events_db.delete_stale ruimt verouderde rijen op, met veiligheidsgrenzen  (python test_delete_stale.py)"""
import sqlite3
import sys

from events_db import delete_stale

FAILED = []


def check(name, got, expected):
    ok = got == expected
    print(f"{'OK  ' if ok else 'FAIL'} {name}" + ('' if ok else f"\n       verwacht {expected!r}, kreeg {got!r}"))
    if not ok:
        FAILED.append(name)


def make(rows):
    c = sqlite3.connect(':memory:')
    c.row_factory = sqlite3.Row
    c.execute('CREATE TABLE events (id INTEGER PRIMARY KEY, title TEXT, date TEXT, date_end TEXT, source TEXT)')
    c.executemany("INSERT INTO events (title, date, date_end, source) VALUES (?,?,?,?)", rows)
    return c


def titles(c, source='x'):
    return sorted(r['title'] for r in c.execute('SELECT title FROM events WHERE source=?', (source,)))


TODAY = '2026-11-30'
# 20 rijen; de bron hernoemt er één ('Oud' -> 'Nieuw'); andere bron en verleden blijven staan
rows = [(f'Concert {i}', '2026-12-10', None, 'x') for i in range(19)] + [('Oud', '2026-12-11', None, 'x'),
        ('Verleden', '2026-11-01', None, 'x'), ('Andere bron', '2026-12-12', None, 'y')]
c = make(rows)
events = [{'title': f'Concert {i}', 'date': '2026-12-10'} for i in range(19)] + [{'title': 'Nieuw', 'date': '2026-12-11'}]
check("Hernoemd concert: de oude rij wordt verwijderd", delete_stale('x', events, TODAY, c, quiet=True), 1)
check("Alleen de verouderde rij is weg; verleden en andere bron blijven", ('Oud' in titles(c), 'Verleden' in titles(c), titles(c, 'y')), (False, True, ['Andere bron']))

c = make(rows)
check("Gedeeltelijke lijst (5 van 20): niets verwijderd", delete_stale('x', events[:5], TODAY, c, quiet=True), 0)

c = make([(f'A{i}', '2026-12-10', None, 'x') for i in range(20)])
events = [{'title': f'B{i}', 'date': '2026-12-10'} for i in range(20)]
check("Alles tegelijk anders (kapotte bron): niets verwijderd", delete_stale('x', events, TODAY, c, quiet=True), 0)

c = make([('Show (UITVERKOCHT)', '2026-12-10', None, 'x')] + [(f'C{i}', '2026-12-10', None, 'x') for i in range(9)])
events = [{'title': 'Show', 'date': '2026-12-10'}] + [{'title': f'C{i}', 'date': '2026-12-10'} for i in range(9)]
check("Statusmarkering telt niet mee voor identiteit: niets stale", delete_stale('x', events, TODAY, c, quiet=True), 0)

c = make([('Expo', '2026-11-20', '2027-01-10', 'x')] + [(f'D{i}', '2026-12-10', None, 'x') for i in range(9)])
events = [{'title': f'D{i}', 'date': '2026-12-10'} for i in range(9)]
check("Doorlopende expositie die niet meer in de lijst staat telt mee", delete_stale('x', events, TODAY, c, quiet=True), 1)

print()
if FAILED:
    print(f"{len(FAILED)} test(s) gefaald")
    sys.exit(1)
print("Alle delete_stale-tests geslaagd.")
