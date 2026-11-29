"""test_status.py — status-markering uit de titel halen  (python test_status.py)"""
import sys

from events_db import split_status

FAILED = []


def check(name, got, expected):
    ok = got == expected
    print(f"{'OK  ' if ok else 'FAIL'} {name}" + ('' if ok else f"\n       verwacht {expected!r}, kreeg {got!r}"))
    if not ok:
        FAILED.append(name)


check("Suffix tussen haakjes", split_status('Najib & Roué: Alles is Comedy (UITVERKOCHT)'), ('Najib & Roué: Alles is Comedy', 'uitverkocht'))
check("Prefix met streepje (De Doelen)", split_status('uitverkocht | Sela Kerstconcert'), ('Sela Kerstconcert', 'uitverkocht'))
check("Suffix zonder haakjes (friesland.nl)", split_status('Boudewijn de Groot Project   UITVERKOCHT'), ('Boudewijn de Groot Project', 'uitverkocht'))
check("Geannuleerd met dubbele punt (Kielzog)", split_status("Geannuleerd: O'DREAMS"), ("O'DREAMS", 'geannuleerd'))
check("Geannuleerd met streepje", split_status('Geannuleerd - SYA'), ('SYA', 'geannuleerd'))
check("Titel die met 'Sold Out' begint is geen status", split_status('Sold Out Show (live)'), ('Sold Out Show (live)', None))
check("'De Uitverkochte Zaal' is geen status", split_status('De Uitverkochte Zaal'), ('De Uitverkochte Zaal', None))
check("Gewone titel blijft gelijk", split_status('Gewone titel'), ('Gewone titel', None))

print()
if FAILED:
    print(f"{len(FAILED)} test(s) gefaald")
    sys.exit(1)
print("Alle status-tests geslaagd.")
