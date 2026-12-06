"""test_bioscopen.py — bioscopen.py (gegevens), scrape_biosagenda.parse_city (programma uit een stadspagina) en bioscopen.json  (python test_bioscopen.py)"""
import json
import os
import sys

from bioscopen import BIOSCOPEN
from scrape_biosagenda import parse_city

HERE = os.path.dirname(os.path.abspath(__file__))
FAILED = []


def check(name, got, expected):
    ok = got == expected
    print(f"{'OK  ' if ok else 'FAIL'} {name}" + ('' if ok else f"\n       verwacht {expected!r}, kreeg {got!r}"))
    if not ok:
        FAILED.append(name)


# --- gegevens ---
check('sleutel is gelijk aan het dictsleutel', sorted(k for k, b in BIOSCOPEN.items() if b.key != k), [])
check('provincie is Groningen, Drenthe of Friesland', sorted({b.provincie for b in BIOSCOPEN.values()}), ['Drenthe', 'Friesland', 'Groningen'])
check('soort is bioscoop, filmhuis of theater', sorted({b.soort for b in BIOSCOPEN.values()}), ['bioscoop', 'filmhuis', 'theater'])
check('coördinaten liggen in Noord-Nederland', sorted(k for k, b in BIOSCOPEN.items() if not (52.6 <= b.lat <= 53.5 and 5.0 <= b.lon <= 7.3)), [])
check('elke link is https en van biosagenda.nl', sorted(k for k, b in BIOSCOPEN.items()
                                                       if not (b.url.startswith('https://www.biosagenda.nl/') and b.stad_url.startswith('https://www.biosagenda.nl/'))), [])

# --- parser op een minimale stadspagina (zelfde opbouw als biosagenda.nl) ---
PAGE = '''<div class="filterByFilm" data-filmID="1" itemscope itemtype="https://schema.org/ScreeningEvent"><div><h3 class="box_header_title" itemprop="name">
Mijn &amp; Film<span title="x" class="tc"></span></h3>
<div><a itemprop="url" href="https://www.biosagenda.nl/film_mijn-film_1.html"></a></div>
<div class="float_left top_mar_half"><img src="x.png"></div>Drama, Komedie, 2026<br />Regie: x<br />
<span itemprop="description">Een korte beschrijving.</span>
<div itemprop="location" itemscope itemtype="https://schema.org/Place"><span itemprop="name"><b>Forum Groningen</b></span>, <span itemprop="address">Nieuwe Markt 1</span><meta itemprop="url" content="https://www.biosagenda.nl/films-bioscoop_forum-groningen_127.html" /></div>
<p itemprop="duration" content="PT82M">Speelduur</p>
<span class="agenda" itemprop="startDate" content="2026-12-05T13:00">13:00</span><span class="agenda" itemprop="startDate" content="2026-12-05T18:50"><a href="https://forum.nl/x?a=1&amp;b=2" rel="nofollow">18:50</a></span>
</div></div><div class="filterByFilm" data-filmID="2"><h3 itemprop="name">Zonder tijden</h3><div itemprop="location"><meta itemprop="url" content="https://www.biosagenda.nl/films-bioscoop_x_5.html" /></div></div>'''
r = parse_city(PAGE)
check('één bioscoop gevonden, id uit de link', sorted(r), ['127'])
film = r['127'][0]
check('titel, html-entiteit en tag-spanje opgeschoond', film['titel'], 'Mijn & Film')
check('meta (genre en jaar)', film['meta'], 'Drama, Komedie, 2026')
check('beschrijving, duur en filmlink', (film['beschrijving'], film['duur'], film['url']), ('Een korte beschrijving.', 82, 'https://www.biosagenda.nl/film_mijn-film_1.html'))
check('voorstellingen met en zonder kaartjeslink', film['shows'], [['2026-12-05T13:00', ''], ['2026-12-05T18:50', 'https://forum.nl/x?a=1&b=2']])
check('een film zonder tijden telt niet mee', len(r['127']), 1)

# --- het databestand dat de site leest ---
path = os.path.join(HERE, 'bioscopen.json')
if os.path.exists(path):
    data = json.load(open(path, encoding='utf-8'))
    prog = data['programma']
    check('programma verwijst alleen naar bekende bioscopen', sorted(set(prog) - set(BIOSCOPEN)), [])
    check('elke voorstelling heeft een ISO-tijd', sorted({s[0] for v in prog.values() for f in v for s in f['shows'] if len(s[0]) != 16 or s[0][10] != 'T'}), [])
else:
    print('SKIP bioscopen.json bestaat nog niet')

if FAILED:
    print(f"\n{len(FAILED)} mislukt")
    sys.exit(1)
print("\nalles OK")
