"""test_rtvdrenthe_kerstmarkten.py — datums en tijden uit vrije tekst, coördinaten en plaatsnamen van de RTV Drenthe-kaart  (python test_rtvdrenthe_kerstmarkten.py)"""
import sys
from datetime import date

from scrape_rtvdrenthe_kerstmarkten import build_events, city_of, first_time, lat_lon, parse_dates, split_runs

FAILED = []
TODAY = date(2026, 12, 9)


def check(name, got, expected):
    ok = got == expected
    print(f"{'OK  ' if ok else 'FAIL'} {name}" + ('' if ok else f"\n       verwacht {expected!r}, kreeg {got!r}"))
    if not ok:
        FAILED.append(name)


def dec(*days):
    return [date(2026, 12, d) for d in days]


# --- datums zoals ze in de sheet staan ---
check('één dag', parse_dates('9 december', TODAY), dec(9))
check('drie dagen met een maand achteraan', parse_dates('8, 9 en 10 december', TODAY), dec(8, 9, 10))
check('komma zonder spatie', parse_dates('11,12 en 13 december', TODAY), dec(11, 12, 13))
check('twee dagen met komma', parse_dates('12, 13 december', TODAY), dec(12, 13))
check('maand bij elke dag', parse_dates('19 december en 20 december', TODAY), dec(19, 20))
check('drie keer maand', parse_dates('18 december, 19 december en 20 december', TODAY), dec(18, 19, 20))
check('niet-aaneengesloten dagen', parse_dates('11 december en 20 december', TODAY), dec(11, 20))
check('januari na december is volgend jaar', parse_dates('2 januari', TODAY), [date(2027, 1, 2)])
check('onleesbaar geeft niets', parse_dates('zie website', TODAY), [])
check('ongeldige dag wordt overgeslagen', parse_dates('31 november', TODAY), [])

# --- tijden ---
check('tijd met punt', first_time('08.30-17.00 uur'), '08:30')
check('tijd met dubbele punt', first_time('14:00 uur - 18:00 uur'), '14:00')
check('vanaf-tijd', first_time('Vanaf 15.00 uur'), '15:00')
check('dagomschrijving: eerste tijd', first_time('Vrijdag van 16.00 uur - 22.00 uur, zaterdag van 11.00 uur'), '16:00')
check('geen tijd', first_time('de hele dag'), None)

# --- plaats, coördinaten, reeksen ---
check('plaats zonder toevoeging', city_of('Vries'), 'Vries')
check('haakjes weg', city_of('Assen (ziekenhuis)'), 'Assen')
check('typfout in de bron hersteld', city_of('Emmer-Compacuum'), 'Emmer-Compascuum')
check('twee plaatsen: de eerste', city_of('Meppel en Nijeveen'), 'Meppel')
check('omgewisselde kolommen: breedte eerst herkend', lat_lon('52.9835214', '6.5621557'), (52.9835214, 6.5621557))
check('juiste volgorde blijft kloppen', lat_lon('6.5621557', '52.9835214'), (52.9835214, 6.5621557))
check('coördinaten buiten Drenthe geweigerd', lat_lon('51.0', '4.0'), (None, None))
check('reeksen: 11-13 en 20 is twee reeksen', [[d.day for d in r] for r in split_runs(dec(11, 12, 13, 20))], [[11, 12, 13], [20]])

# --- een volledige rij ---
rows = [['Assen (ziekenhuis)', '52.98', '6.56', '8, 9 en 10 december', '08.30-17.00 uur', 'Kerstmarkt in de hal.'],
        ['Vries', '53.07', '6.57', 'zie website', '', ''],
        ['Voorbij', '52.9', '6.5', '1 december', '10.00 uur', '']]
ev = build_events(rows, TODAY)
check('rij met onleesbare datum wordt overgeslagen; verleden ook', [e['title'] for e in ev], ['Kerstmarkt Assen (ziekenhuis)'])
check('reeks krijgt einddatum, tijd en plaats', (ev[0]['date'], ev[0]['date_end'], ev[0]['time'], ev[0]['city']),
      ('2026-12-08', '2026-12-10', '08:30', 'Assen'))
check('beschrijving en openingstijden in de subtitle', ev[0]['subtitle'], 'Kerstmarkt in de hal. · 08.30-17.00 uur')

if FAILED:
    print(f"\n{len(FAILED)} mislukt")
    sys.exit(1)
print("\nalles OK")
