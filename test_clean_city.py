"""test_clean_city.py — regressietests voor build_plaatsen.clean_city()  (python test_clean_city.py)"""
import sys

from build_plaatsen import clean_city

FAILED = []


def check(name, got, expected):
    ok = got == expected
    print(f"{'OK  ' if ok else 'FAIL'} {name}" + ('' if ok else f"\n       verwacht {expected!r}, kreeg {got!r}"))
    if not ok:
        FAILED.append(name)


check("Postcode ervoor weg", clean_city('7811 Ed Emmen'), ('Emmen', None))
check("Haakjes weg", clean_city('Oudega (Small.)'), ('Oudega', None))
check("Haakjes weg (Nes (Nef))", clean_city('Nes (Nef)'), ('Nes', None))
check("Voorloop-punt weg", clean_city('.Groningen'), ('Groningen', None))
check("Provincienaam is geen plaats, wel een aanwijzing", clean_city('Friesland'), (None, 'Friesland'))
check("'Heel Friesland' idem", clean_city('Heel Friesland'), (None, 'Friesland'))
check("'Gemeente X' is geen plaats", clean_city('Gemeente Súdwest-Fryslân'), (None, None))
check("Typefout bij lange naam hersteld", clean_city('Leeuwardend'), ('Leeuwarden', None))
check("Korte naam nooit 'hersteld' ('Haaren' blijft)", clean_city('Haaren'), ('Haaren', None))
check("Onbekend maar echt dorp blijft staan", clean_city('Sint-Jacobiparochie'), ('Sint-Jacobiparochie', None))
check("Gewone plaats ongemoeid", clean_city('Groningen'), ('Groningen', None))
check("Leeg", clean_city('  '), (None, None))

print()
if FAILED:
    print(f'{len(FAILED)} test(s) mislukt: {FAILED}')
    sys.exit(1)
print('Alle plaatsnaam-tests geslaagd.')
