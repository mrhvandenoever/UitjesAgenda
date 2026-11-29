"""test_check_alarms.py — regressietests voor het LIVE-alarm in check_alarms.py  (python test_check_alarms.py)"""
import sys
from datetime import datetime

from check_alarms import find_dips, find_live_stale, find_supabase_down, find_year_ghosts, parse_live_stamp

FAILED = []


def check(name, got, expected):
    ok = got == expected
    print(f"{'OK  ' if ok else 'FAIL'} {name}" + ('' if ok else f"\n       verwacht {expected!r}, kreeg {got!r}"))
    if not ok:
        FAILED.append(name)


PAGE = '<div>Bijgewerkt: 29 November 2026, 13:29 &nbsp;·&nbsp; 7411 events</div>'
NOW = datetime(2026, 11, 30, 3, 5)

check("Stempel wordt gelezen", parse_live_stamp(PAGE), datetime(2026, 11, 29, 13, 29))
check("Zonder stempel: None", parse_live_stamp('<div>geen stempel</div>'), None)
check("Verse stand (~14 uur): geen alarm", find_live_stale(NOW, fetch=lambda: PAGE), [])
check("Normale dagelijkse stand (~24 uur, check vóór de push): geen alarm",
      find_live_stale(datetime(2026, 11, 30, 13, 0), fetch=lambda: PAGE), [])
stale = find_live_stale(datetime(2026, 12, 1, 3, 5), fetch=lambda: PAGE)
check("Stand van ruim 36 uur oud: alarm", len(stale) == 1 and stale[0].startswith('LIVE:'), True)


def boom():
    raise OSError('geen netwerk')


check("Netwerkfout: geen (vals) alarm", find_live_stale(NOW, fetch=boom), [])
check("Pagina zonder stempel: geen alarm", find_live_stale(NOW, fetch=lambda: '<html></html>'), [])

check("Supabase antwoordt 200: geen alarm", find_supabase_down(ping=lambda: 200, retry_wait=0), [])


def dns_fout():
    raise OSError('getaddrinfo failed')


alarm = find_supabase_down(ping=dns_fout, retry_wait=0)
check("Supabase onbereikbaar (gepauzeerd): alarm met uitleg", len(alarm) == 1 and alarm[0].startswith('SUPABASE:') and 'Resume project' in alarm[0], True)
calls = []


def eerst_fout_dan_goed():
    calls.append(1)
    if len(calls) == 1:
        raise OSError('hapering')
    return 200


check("Eén netwerkhapering geeft geen alarm (tweede poging slaagt)", find_supabase_down(ping=eerst_fout_dan_goed, retry_wait=0), [])
check("HTTP 503 twee keer: alarm", len(find_supabase_down(ping=lambda: 503, retry_wait=0)), 1)

import sqlite3
from datetime import datetime as _dt, timedelta as _td

mem = sqlite3.connect(':memory:')
mem.row_factory = sqlite3.Row
mem.execute('CREATE TABLE scrape_log (id INTEGER PRIMARY KEY, source TEXT, scraped_at TEXT, events_found INT)')
mem.execute('CREATE TABLE events (id INTEGER PRIMARY KEY, source TEXT, date TEXT, created_at TEXT)')
NOW = _dt(2026, 11, 29, 12, 0)
for i in range(1, 15):                                   # 14 dagen geschiedenis: 60 events per dag
    day = (NOW - _td(days=i)).strftime('%Y-%m-%d')
    mem.execute("INSERT INTO scrape_log (source, scraped_at, events_found) VALUES ('goed', ?, 60)", (day + ' 03:00:00',))
    mem.execute("INSERT INTO scrape_log (source, scraped_at, events_found) VALUES ('dip', ?, 60)", (day + ' 03:00:00',))
mem.execute("INSERT INTO scrape_log (source, scraped_at, events_found) VALUES ('goed', '2026-11-29 03:00:00', 58)")
mem.execute("INSERT INTO scrape_log (source, scraped_at, events_found) VALUES ('dip', '2026-11-29 03:00:00', 17)")
dips = find_dips(NOW, conn=mem)
check("DIP: 17 tegen mediaan 60 geeft alarm, 58 niet", [d.split(':')[1].split()[0] for d in dips], ['dip'])
mem.execute("INSERT INTO scrape_log (source, scraped_at, events_found) VALUES ('nieuw', '2026-11-29 03:00:00', 3)")
check("DIP: bron zonder geschiedenis geeft geen alarm", len(find_dips(NOW, conn=mem)), 1)

for k in range(6):                                       # 6 spoken: gisteren aangemaakt, datum precies een jaar later
    mem.execute("INSERT INTO events (source, date, created_at) VALUES ('spook', ?, '2026-11-29 02:00:00')", (f'2027-11-{20 + k}',))
for k in range(3):                                       # 3 legitieme: onder de drempel van 5
    mem.execute("INSERT INTO events (source, date, created_at) VALUES ('weinig', ?, '2026-11-29 02:00:00')", (f'2027-11-{20 + k}',))
for k in range(8):                                       # 8 oude rijen: niet recent aangemaakt
    mem.execute("INSERT INTO events (source, date, created_at) VALUES ('oud', ?, '2026-06-01 02:00:00')", (f'2027-05-{10 + k}',))
ghosts = find_year_ghosts(NOW, conn=mem)
check("SPOOK: alleen de bron met 6 recent aangemaakte jaar-vooruit-rijen", [g.split(':')[1].split()[0] for g in ghosts], ['spook'])

print()
if FAILED:
    print(f'{len(FAILED)} test(s) mislukt: {FAILED}')
    sys.exit(1)
print('Alle alarm-tests geslaagd.')
