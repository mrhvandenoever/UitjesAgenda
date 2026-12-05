"""test_quarantine.py — hernoemen pas na meerdere nachten harde fout  (python test_quarantine.py)"""
import sys

from quarantine import should_quarantine, update_streak

FAILED = []


def check(name, got, expected):
    ok = got == expected
    print(f"{'OK  ' if ok else 'FAIL'} {name}" + ('' if ok else f"\n       verwacht {expected!r}, kreeg {got!r}"))
    if not ok:
        FAILED.append(name)


s = {}
check('eerste mislukte nacht telt 1', update_streak(s, 'a.py', False, '2026-12-05'), 1)
check('1 nacht is nog geen quarantaine', should_quarantine(1), False)
check('tweede run dezelfde dag telt niet dubbel', update_streak(s, 'a.py', False, '2026-12-05'), 1)
check('tweede nacht telt 2', update_streak(s, 'a.py', False, '2026-12-06'), 2)
check('2 nachten is quarantaine', should_quarantine(2), True)
check('succes wist de teller', update_streak(s, 'a.py', True, '2026-12-07'), 0)
check('na succes begint de teller opnieuw', update_streak(s, 'a.py', False, '2026-12-08'), 1)
check('scripts tellen apart', update_streak(s, 'b.py', False, '2026-12-08'), 1)
check('drempel van een week', should_quarantine(6, threshold=7), False)

if FAILED:
    print(f"\n{len(FAILED)} mislukt")
    sys.exit(1)
print("\nalles OK")
