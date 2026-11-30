"""test_aggregator_year.py — aggregators kiezen het jaar bij een datum zonder jaartal via de weekdag  (python test_aggregator_year.py)"""
import sys
from datetime import date

import scrape_drenthe
import scrape_friesland
import scrape_visitgroningen

FAILED = []


def check(name, got, expected):
    ok = got == expected
    print(f"{'OK  ' if ok else 'FAIL'} {name}" + ('' if ok else f"\n       verwacht {expected!r}, kreeg {got!r}"))
    if not ok:
        FAILED.append(name)


today = date.today()
# een datum 13 maanden vooruit, met de bijbehorende weekdag: zonder weekdag-regel kreeg die het huidige jaar
target = date(today.year + 1, today.month, 15) if today.month < 12 else date(today.year + 2, 1, 15)
if (target - today).days < 370:
    target = date(target.year + 0, target.month, 15)
dagen = ['maandag', 'dinsdag', 'woensdag', 'donderdag', 'vrijdag', 'zaterdag', 'zondag']
text = f"{dagen[target.weekday()]} 15 {['januari', 'februari', 'maart', 'april', 'mei', 'juni', 'juli', 'augustus', 'september', 'oktober', 'november', 'december'][target.month - 1]}"
# Het geteste jaar is het EERSTE vanaf 30 dagen geleden waarin die weekdag klopt; bereken dat zelf
expected = None
for y in (today.year, today.year + 1, today.year + 2):
    c = date(y, target.month, 15)
    if (today - c).days <= 30 and c.weekday() == target.weekday():
        expected = c
        break
for module in (scrape_visitgroningen, scrape_drenthe, scrape_friesland):
    got = module.parse_date(text)
    check(f"{module.__name__}: '{text}' geeft het jaar waarin de weekdag klopt", got[0] if got else None, expected.isoformat() if expected else None)

check("Een jaartal in de tekst wint", scrape_visitgroningen.parse_date('zaterdag 21 augustus 2027')[0], '2027-08-21')

print()
if FAILED:
    print(f"{len(FAILED)} test(s) gefaald")
    sys.exit(1)
print("Alle aggregator-jaartests geslaagd.")
