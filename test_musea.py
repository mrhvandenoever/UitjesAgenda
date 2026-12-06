"""test_musea.py — musea.py: openingstijden-notatie, gegevens en koppeling met de scrapers  (python test_musea.py)"""
import os
import sys

from musea import MUSEA, format_uren, parse_uren

HERE = os.path.dirname(os.path.abspath(__file__))
FAILED = []


def check(name, got, expected):
    ok = got == expected
    print(f"{'OK  ' if ok else 'FAIL'} {name}" + ('' if ok else f"\n       verwacht {expected!r}, kreeg {got!r}"))
    if not ok:
        FAILED.append(name)


# --- notatie van openingstijden ---
week = parse_uren('di-zo 10:00-17:00')
check('di-zo 10-17: maandag dicht', week[0], ())
check('di-zo 10-17: zondag open', week[6], (('10:00', '17:00'),))
check('meerdere dagdelen', parse_uren('wo 10:00-12:00,13:00-17:00')[2], (('10:00', '12:00'), ('13:00', '17:00')))
check('losse dagen met komma', [bool(d) for d in parse_uren('ma,wo,vr 09:00-12:00')], [True, False, True, False, True, False, False])
check('latere regel wint', parse_uren('ma-zo 10:00-17:00; zo 12:00-17:00')[6], (('12:00', '17:00'),))
check('gesloten haalt een dag weg', parse_uren('ma-zo 10:00-17:00; ma gesloten')[0], ())
check('opmaak gegroepeerd', format_uren(parse_uren('di-zo 10:00-17:00')), [('ma', 'gesloten'), ('di–zo', '10:00–17:00')])
check('opmaak met twee blokken', format_uren(parse_uren('di-za 10:00-17:00; zo 12:00-17:00')),
      [('ma', 'gesloten'), ('di–za', '10:00–17:00'), ('zo', '12:00–17:00')])
for bad in ('xx 10:00-17:00', 'di 17:00-10:00', 'di 10-17', 'di'):
    try:
        parse_uren(bad)
        check(f'ongeldige invoer geweigerd: {bad}', 'geaccepteerd', 'ValueError')
    except ValueError:
        check(f'ongeldige invoer geweigerd: {bad}', 'ValueError', 'ValueError')

# --- gegevens ---
check('sleutels zijn uniek en gelijk aan de dictsleutel', sorted(k for k, m in MUSEA.items() if m.key != k), [])
check('provincie is Groningen, Drenthe of Friesland', sorted({m.provincie for m in MUSEA.values()}), ['Drenthe', 'Friesland', 'Groningen'])
check('coördinaten liggen in Noord-Nederland', sorted(k for k, m in MUSEA.items() if not (52.6 <= m.lat <= 53.6 and 5.0 <= m.lon <= 7.3)), [])
HTTP_ONLY = {'legiomuseum'}  # https van deze site geeft een certificaatfout (hostnaam komt niet overeen), gecontroleerd 2026-12-06
check('elke link is https', sorted(k for k, m in MUSEA.items() if not m.url.startswith('https://') and k not in HTTP_ONLY), [])
check('elk museum heeft een beschrijving van 20-320 tekens', sorted(k for k, m in MUSEA.items() if not 20 <= len(m.beschrijving) <= 320), [])
check('uren is leeg of een week van 7 dagen', sorted(k for k, m in MUSEA.items() if m.uren is not None and len(m.uren) != 7), [])
check('een museum met geldigheidsdatum heeft uren', sorted(k for k, m in MUSEA.items() if m.uren_geldig_tot and not m.uren), [])

# --- koppeling met de scrapers: elke scrape_*museum*.py hoort in musea.py ---
files = {f[len('scrape_'):-3] for f in os.listdir(HERE) if f.startswith('scrape_') and f.endswith('.py')}
check('elke scrape_*museum*.py staat in musea.py', sorted(k for k in files if 'museum' in k and k not in MUSEA), [])

if FAILED:
    print(f"\n{len(FAILED)} mislukt")
    sys.exit(1)
print("\nalles OK")
