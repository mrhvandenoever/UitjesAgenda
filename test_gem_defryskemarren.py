"""test_gem_defryskemarren.py — de kalender van De Fryske Marren in de oude (5 kolommen) en nieuwe opmaak (Datum | Evenement | Locatie per maandblok)  (python test_gem_defryskemarren.py)"""
import sys

from scrape_gem_defryskemarren import parse, parse_when

FAILED = []


def check(name, got, expected):
    ok = got == expected
    print(f"{'OK  ' if ok else 'FAIL'} {name}" + ('' if ok else f"\n       verwacht {expected!r}, kreeg {got!r}"))
    if not ok:
        FAILED.append(name)


def block(head, *rows):
    body = ''.join(f'<tr><td>{a}</td><td>{b}</td><td>{c}</td></tr>' for a, b, c in rows)
    return (f'<div class="yard-blocks-collapse-item"><div class="yard-blocks-collapse-item__header"><button class="yard-blocks-collapse-item__button" '
            f'type="button">{head}</button></div><table><thead><tr><th>Datum</th><th>Evenement</th><th>Locatie</th></tr></thead><tbody>{body}</tbody></table></div>')


NIEUW = (block('December 2026', ('31 december t/m 1 januari 2027', 'Ald en Nij Echtenerbrug', 'Echtenerbrug'))
         + block('Februari', ('26 t/m 28 februari', 'Glazen huis project', 'Haskeplein, Balk'))
         + block('Juni', ('24 t/m 27 juni', 'Dorpsfeest Harich', 'Korfbalveld KC Harich, Harichsterdyk 3A te Harich'))
         + block('December', ('1 t/m 31 december', 'Winterevent', 'Midstraat en de Merk, Joure')))
rows = parse(NIEUW)
check('nieuwe opmaak: vier rijen, kopregel telt niet mee', [r['title'] for r in rows], ['Ald en Nij Echtenerbrug', 'Glazen huis project', 'Dorpsfeest Harich', 'Winterevent'])
check('jaarwisseling staat al in de datum: ongewijzigd', rows[0]['when'], '31 december t/m 1 januari 2027')
check('februari na december 2026 is 2027', rows[1]['when'], '26 t/m 28 februari 2027')
check('juni 2027', parse_when(rows[2]['when'])[:2], ('2027-06-24', '2027-06-27'))
check('december na november/juni blijft 2027', parse_when(rows[3]['when'])[:2], ('2027-12-01', '2027-12-31'))
check('plaats uit de locatie (laatste deel eerst)', rows[1]['places'][0], 'Balk')
check('plaats na ` te `', rows[2]['places'][0], 'Harich')

OUD = '<table><tr><td>Sint Maarten</td><td>Joure</td><td>Centrum</td><td>11-11-2026</td><td>11-11-2026</td></tr></table>'
check('oude opmaak (5 kolommen) blijft werken', [(r['title'], r['places']) for r in parse(OUD)], [('Sint Maarten', ['Joure'])])
check('lege pagina geeft niets', parse('<html></html>'), [])

if FAILED:
    print(f"\n{len(FAILED)} mislukt")
    sys.exit(1)
print("\nalles OK")
