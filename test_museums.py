"""test_museums.py — museums.py en de scrapers lopen niet uit elkaar  (python test_museums.py)"""
import os
import sys

from museums import MUSEUMS

HERE = os.path.dirname(os.path.abspath(__file__))
FAILED = []


def check(name, got, expected):
    ok = got == expected
    print(f"{'OK  ' if ok else 'FAIL'} {name}" + ('' if ok else f"\n       verwacht {expected!r}, kreeg {got!r}"))
    if not ok:
        FAILED.append(name)


files = {f[len('scrape_'):-3] for f in os.listdir(HERE) if f.startswith('scrape_') and f.endswith('.py')}
check('elke museumsleutel heeft een scrape_<sleutel>.py', sorted(k for k in MUSEUMS if k not in files), [])
check('elke scrape_*museum*.py staat in museums.py', sorted(k for k in files if 'museum' in k and k not in MUSEUMS), [])
check('provincie is Groningen, Drenthe of Friesland', sorted({p for _, p in MUSEUMS.values()}), ['Drenthe', 'Friesland', 'Groningen'])

if FAILED:
    print(f"\n{len(FAILED)} mislukt")
    sys.exit(1)
print("\nalles OK")
