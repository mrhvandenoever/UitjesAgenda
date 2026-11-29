"""test_year_rollover.py — scrapers mogen een net voorbij evenement niet naar volgend jaar schuiven  (python test_year_rollover.py)

Aanleiding (blind-nabouwexperiment, 2026-11-29): scrapers die het jaar afleiden uit dag+maand deden `als datum < vandaag: jaar + 1`.
Een evenement van gisteren dat nog op de lijst staat kreeg zo een datum een jaar vooruit en verscheen als 'spook' in de agenda
(Neushoorn 80, Vera 61, Paradiso 22 rijen). Deze test faalt zodra zo'n patroon terugkomt.
"""
import glob
import re
import sys

OLD_PATTERNS = [
    re.compile(r"if d < today:\s*\n\s*try:\s*\n\s*d = date\(today\.year \+ 1"),
    re.compile(r"if d\.isoformat\(\) < TODAY:\s*\n\s*try:\s*\n\s*d = date\(year \+ 1"),
    re.compile(r"and d\.isoformat\(\) < TODAY:\s*\n\s*try:\s*\n\s*d = date\(year \+ 1"),
]

bad = []
for path in sorted(glob.glob('scrape_*.py')):
    src = open(path, encoding='utf-8').read()
    if any(p.search(src) for p in OLD_PATTERNS):
        bad.append(path)

if bad:
    print('FAIL: jaar+1 zonder uitloop van 30 dagen in:', ', '.join(bad))
    sys.exit(1)
print(f'OK   geen scraper schuift een net voorbij evenement naar volgend jaar ({len(glob.glob("scrape_*.py"))} scrapers gecontroleerd)')
