"""test_scraper_structuur.py — parsers die op 2026-12-10/11 stilvielen door een gewijzigde bronstructuur (Zuidlaren, Effenaar, Fries Scheepvaartmuseum)  (python test_scraper_structuur.py)"""
import json
import sys

from scrape_effenaar import parse_hits
from scrape_friesscheepvaartmuseum import parse_activities
from scrape_gczuidlaren import parse_events

FAILED = []


def check(name, got, expected):
    ok = got == expected
    print(f"{'OK  ' if ok else 'FAIL'} {name}" + ('' if ok else f"\n       verwacht {expected!r}, kreeg {got!r}"))
    if not ok:
        FAILED.append(name)


def raises(name, fn, *args):
    try:
        fn(*args)
    except RuntimeError:
        print(f'OK   {name}')
    else:
        print(f'FAIL {name}\n       verwachtte een RuntimeError')
        FAILED.append(name)


# --- Grand Café Zuidlaren: eigen markup i.p.v. JSON-LD ---
ITEM = ('<ul class="smoothentree-list"><li class="smoothentree-list__item"><div class="smoothentree-list__body">'
        '<p class="smoothentree-list__meta"><time datetime="2026-12-13T16:00:00+01:00">13 december</time></p>'
        '<h3 class="smoothentree-list__title">\n<a href="https://example.nl/agenda/toosst/">Zondag 13 december: TOOSST!</a></h3>'
        '</div></li></ul>')
ev = parse_events(ITEM)
check('Zuidlaren: titel zonder weekdagvoorvoegsel', ev[0]['title'], 'TOOSST!')
check('Zuidlaren: datum, tijd en url', (ev[0]['date'], ev[0]['time'], ev[0]['url']), ('2026-12-13', '16:00', 'https://example.nl/agenda/toosst/'))
check('Zuidlaren: lege agenda is geen fout', parse_events('<ul class="smoothentree-list"></ul>'), [])
raises('Zuidlaren: onbekende pagina faalt hard', parse_events, '<html>geen agenda</html>')
raises('Zuidlaren: item zonder titel faalt hard', parse_events, '<li class="smoothentree-list__item"><time datetime="2026-12-13"></time></li>')


# --- Effenaar: queryKey als string (oud) en als lijst (sinds 2026-12-10) ---
def page(key):
    res = {'hits': [{'title': 'X'}], 'nbHits': 1, 'nbPages': 1}
    data = {'pageData': {'algolia': {'serverState': {'initialResults': {'production_events': {'results': [res]}}}}}}
    payload = {'props': {'pageProps': {'dehydrated': {'queries': [{'queryKey': key, 'state': {'data': data}}]}}}}
    return f'<script id="__NEXT_DATA__" type="application/json">{json.dumps(payload)}</script>'


check('Effenaar: queryKey als string', parse_hits(page('events-collection-nl')), [{'title': 'X'}])
check('Effenaar: queryKey als lijst', parse_hits(page(['events-collection-nl'])), [{'title': 'X'}])
raises('Effenaar: andere sleutel faalt met uitleg', parse_hits, page(['iets-anders']))

# --- Fries Scheepvaartmuseum: geen activiteitenblok is geldig zolang de pagina zelf klopt ---
check('Fries Scheepvaartmuseum: geen activiteiten, wel Wisselexposities', parse_activities('<h2>Wisselexposities</h2>'), [])
raises('Fries Scheepvaartmuseum: geen van beide faalt hard', parse_activities, '<html>iets heel anders</html>')

if FAILED:
    print(f"\n{len(FAILED)} mislukt")
    sys.exit(1)
print("\nalles OK")
