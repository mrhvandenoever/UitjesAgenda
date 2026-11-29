"""
test_classify.py — regressietests voor gen_uitjes.classify()  (python test_classify.py)

gen_uitjes.py draait bij import en schrijft index.html; daarom halen we classify() en de sets
die het nodig heeft met ast uit het bestand in plaats van te importeren.
"""
import ast
import re
import sys

src = open('gen_uitjes.py', encoding='utf-8').read()
WANT = {'MUSIC_VENUES', 'THEATER_VENUES', 'EXPO_VENUES', 'CLASSICAL_VENUES', '_kinderen_pat', '_KLASSIEK_KOOR_PAT', '_KLASSIEK_CUE_PAT', '_FILM_PAT', '_FILM_NOT_PAT', 'classify'}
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

check("Concertgebouw MET werkenlijst (cats klassiek) is klassiek", "Händels Messiah", 'concertgebouw', 'klassiek', cats=['klassiek'])
check("Concertgebouw ZONDER werkenlijst: popartiest is pop", "Ben Folds", 'concertgebouw', 'pop', cats=['niet-klassiek'])
check("Concertgebouw zonder werkenlijst: jazz blijft jazz", "Kurt Elling & Jazz Orchestra of the Concertgebouw: Swinging Holidays", 'concertgebouw', 'jazz', cats=['niet-klassiek'])
check("Concertgebouw zonder werkenlijst maar Lunchconcert: klassiek", "Gratis Lunchconcert: Koninklijk Conservatorium", 'concertgebouw', 'klassiek', cats=['niet-klassiek'])
check("Concertgebouw zonder werkenlijst maar met klassieke aanwijzing (programma nog niet bekend)", "Grote Pianisten: Grigory Sokolov", 'concertgebouw', 'klassiek', cats=['niet-klassiek'])
check("Concertgebouw zonder werkenlijst: Fleetwood Mac blijft pop", "The Music of Fleetwood Mac", 'concertgebouw', 'pop', cats=['niet-klassiek'])
check("Film uit de bron (cats film)", "Vier Minus Drei", 'visitgroningen', 'film', cats=['film'])
check("Titel met 'Film:' wordt film", "Film: Wen er maar aan", 'visitgroningen', 'film')
check("Kidsfilm wordt film (niet theater via de zaal)", "Kidsfilm: Yugly", 'theaterroden', 'film')
check("Filmmuziek-concert blijft klassiek (orkest), geen film", "Filmmuziek van John Williams met het Concertgebouworkest", 'concertgebouw', 'klassiek', cats=['klassiek'])
check("'Filmmuziek' zonder orkest raakt de film-regel niet", "Filmmuziek live", 'x', 'overig')
check("Concert met filmmuziek is geen film", "Master of Film Music: Ennio Morricone", 'x', 'overig')
check("'Films Live in Concert' is geen film", "CineMusic - Films Live in Concert", 'drenthe.nl', 'pop')
check("Tour met 'Film' in de titel is geen film", "Charli xcx - Music, Fashion, Film Tour", 'ziggodome', 'pop')
check("Concertgebouw zonder signaal (oude rij): klassiek als terugval", "Ben Folds", 'concertgebouw', 'klassiek')

# Stille valkuil (2026-11-29, drie keer gebeurd): een patch-script schreef '\b' als backspace-teken in een regex.
import glob
bad = [f for f in glob.glob('*.py') if chr(8) in open(f, encoding='utf-8', errors='replace').read()]
FAILED.extend(['geen backspace-tekens in ' + f for f in bad])
print(('OK   ' if not bad else 'FAIL ') + 'geen backspace-tekens (\x08) in .py-bestanden' + ('' if not bad else f': {bad}'))

print()
if FAILED:
    print(f'{len(FAILED)} test(s) mislukt: {FAILED}')
    sys.exit(1)
print('Alle indelings-tests geslaagd.')
