"""
test_classify.py — regressietests voor gen_uitjes.classify()  (python test_classify.py)

gen_uitjes.py draait bij import en schrijft index.html; daarom halen we classify() en de sets
die het nodig heeft met ast uit het bestand in plaats van te importeren.
"""
import ast
import re
import sys

src = open('gen_uitjes.py', encoding='utf-8').read()
WANT = {'MUSIC_VENUES', 'THEATER_VENUES', 'EXPO_VENUES', 'CLASSICAL_VENUES', '_kinderen_pat', '_KLASSIEK_KOOR_PAT', 'classify'}
parts = []
for node in ast.parse(src).body:
    names = set()
    if isinstance(node, ast.Assign):
        names = {t.id for t in node.targets if isinstance(t, ast.Name)}
    elif isinstance(node, ast.FunctionDef):
        names = {node.name}
    if names & WANT:
        parts.append(ast.get_source_segment(src, node))
ns = {'_re': re}
exec('\n\n'.join(parts), ns)
classify = ns['classify']

FAILED = []


def check(name, title, source, expected, cats=None):
    got = classify(title, cats or [], source)
    ok = got == expected
    print(f"{'OK  ' if ok else 'FAIL'} {name}" + ('' if ok else f"\n       verwacht {expected!r}, kreeg {got!r}"))
    if not ok:
        FAILED.append(name)


check("ANÚNA (koor) bij Spot, niet via de muziekzaal-terugval pop", "Anúna On a Cold Winter's Night", 'spotgroningen.nl', 'klassiek')
check("ANÚNA zonder accent", "ANUNA", 'tivolivredenburg', 'klassiek')
check("Messiah", "Händels Messiah", 'tivolivredenburg', 'klassiek')
check("Kamerkoor", "Kerstconcert Kamerkoor Peize | Onder dezelfde sterren", 'drenthe.nl', 'klassiek')
check("Orgel", "Orgelwoensdag Concert: Jan Hogendoorn", 'tivolivredenburg', 'klassiek')
check("'Hardkoor' (punkband) blijft pop dankzij de woordgrens", "Hang Youth: Hardkoor Nachtmis", 'paradiso', 'pop')
check("Gewone popband bij een muziekzaal blijft pop", "The Skints", 'doornroosje', 'pop')
check("Concertgebouw: onbekende titel is klassiek", "Respighi & Moussa met Denève & Lamsma", 'concertgebouw', 'klassiek')
check("Concertgebouw: 'Koorconcert' (woord 'concert' is geen pop)", "Koorconcert met Schnittke & tijdgenoten", 'concertgebouw', 'klassiek')
check("Concertgebouw: Lunchconcert is klassiek", "Gratis Lunchconcert: Winnaar Dutch Classical Talent", 'concertgebouw', 'klassiek')
check("Concertgebouw: Basement Sessions is pop", "Basement Sessions: Enji", 'concertgebouw', 'pop')
check("Concertgebouw: Scherpdenkers is een praatprogramma", "Scherpdenkers: Ruben Mersch", 'concertgebouw', 'overig')
check("Concertgebouw: jazz blijft jazz", "Kurt Elling & Jazz Orchestra of the Concertgebouw", 'concertgebouw', 'jazz')
check("Concertgebouw: kinderconcert blijft kinderen", "Peuterconcert: Zes mooie ballen (en andere wiskundige speelgoed)", 'concertgebouw', 'kinderen')

print()
if FAILED:
    print(f'{len(FAILED)} test(s) mislukt: {FAILED}')
    sys.exit(1)
print('Alle indelings-tests geslaagd.')
