"""test_effenaar.py — de __NEXT_DATA__-structuur van effenaar.nl (oude en nieuwe sleutels)  (python test_effenaar.py)"""
import json
import sys

from scrape_effenaar import parse_hits

FAILED = []


def check(name, got, expected):
    ok = got == expected
    print(f"{'OK  ' if ok else 'FAIL'} {name}" + ('' if ok else f"\n       verwacht {expected!r}, kreeg {got!r}"))
    if not ok:
        FAILED.append(name)


def page(query_key, index, nested):
    results = {'nbHits': 1, 'nbPages': 1, 'hits': [{'title': 'X'}]}
    server = {'serverState': {'initialResults': {index: {'results': [results]}}}}
    page_data = {'algolia': server} if nested else server
    data = {'props': {'pageProps': {'dehydrated': {'queries': [
        {'queryKey': ['settings-nl'], 'state': {'data': {}}},
        {'queryKey': query_key, 'state': {'data': {'pageData': page_data}}}]}}}}
    return f'<script id="__NEXT_DATA__" type="application/json">{json.dumps(data)}</script>'


check('oud: string-sleutel, algolia, production_events', parse_hits(page('events-collection-nl', 'production_events', True)), [{'title': 'X'}])
check('lijst-sleutel (2026-12-10)', parse_hits(page(['events-collection-nl'], 'production_events', True)), [{'title': 'X'}])
check('nieuw (2026-12-22): agenda-collection-nl, index agenda, zonder algolia-laag', parse_hits(page(['agenda-collection-nl'], 'agenda', False)), [{'title': 'X'}])
try:
    parse_hits(page(['iets-anders'], 'agenda', False))
    check('onbekende sleutel faalt hard', 'geen fout', 'RuntimeError')
except RuntimeError:
    check('onbekende sleutel faalt hard', 'RuntimeError', 'RuntimeError')

if FAILED:
    print(f"\n{len(FAILED)} mislukt")
    sys.exit(1)
print("\nalles OK")
