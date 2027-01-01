"""test_gem_hethogeland.py — de kalender van Het Hogeland in de oude (geneste lijst) en de nieuwe (<br>) opmaak  (python test_gem_hethogeland.py)"""
import sys

from scrape_gem_hethogeland import parse

FAILED = []


def check(name, got, expected):
    ok = got == expected
    print(f"{'OK  ' if ok else 'FAIL'} {name}" + ('' if ok else f"\n       verwacht {expected!r}, kreeg {got!r}"))
    if not ok:
        FAILED.append(name)


NIEUW = ('<ul><li data-list-item-id="a">12 december 2026, 16.00 - 22.00 uur:<br>Vrolijke kerstmarkt Bedum, Bedum, Verbindingsweg 20 en 22<br>&nbsp;</li>'
         '<li data-list-item-id="b">19 december 2026:<br>Winterwelvaart, Zoutkamp, Havengebied<br>&nbsp;</li>'
         '<li data-list-item-id="c">31 december 2026, 10.00 - 01.00<br>Oudejaarsfeest, Uithuizen, Kruising Ommelandenweg/Bovenhuizen<br>&nbsp;</li></ul>')
OUD = '<ul><li>7 november 2026, 19.30 - 23.30 uur:<ul><li>Sint Maarten optocht, Pieterburen, Hoofdstraat 1</li></ul></li></ul>'

rows = parse(NIEUW)
check('nieuwe opmaak: drie rijen', [r['title'] for r in rows], ['Vrolijke kerstmarkt Bedum', 'Winterwelvaart', 'Oudejaarsfeest'])
check('nieuwe opmaak: datum en tijd blijven in `when`', rows[0]['when'], '12 december 2026, 16.00 - 22.00 uur')
check('nieuwe opmaak: plaats en adres als venue', rows[0]['venue'], 'Bedum, Verbindingsweg 20 en 22')
check('nieuwe opmaak: datum zonder tijd', rows[1]['when'], '19 december 2026')
rows = parse(OUD)
check('oude opmaak blijft werken', [(r['title'], r['when']) for r in rows], [('Sint Maarten optocht', '7 november 2026, 19.30 - 23.30 uur')])
check('lege pagina geeft niets', parse('<html></html>'), [])

if FAILED:
    print(f"\n{len(FAILED)} mislukt")
    sys.exit(1)
print("\nalles OK")
