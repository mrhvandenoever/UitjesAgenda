"""
telling_overzicht.py — toon de anonieme telling (aantallen per dag) uit Supabase

Gebruik:
    python telling_overzicht.py          # laatste 14 dagen
    python telling_overzicht.py 60       # laatste 60 dagen

Vereist dat supabase/telling.sql één keer is uitgevoerd. De URL en publieke sleutel staan al in gen_uitjes.py (ze zijn bedoeld
openbaar te zijn); hier lezen we ze daaruit zodat er één bron blijft. Je eigen bezoeken tellen niet mee als je de site eenmaal met
?eigen=1 hebt geopend.
"""

import collections
import json
import re
import sys
import urllib.request

src = open('gen_uitjes.py', encoding='utf-8').read()
URL = re.search(r"SUPABASE_URL='([^']+)'", src).group(1)
KEY = re.search(r"SUPABASE_ANON_KEY='([^']+)'", src).group(1)


def fetch(days: int) -> list[dict]:
    req = urllib.request.Request(f'{URL}/rest/v1/rpc/telling_overzicht', method='POST',
                                 data=json.dumps({'p_dagen': days}).encode(),
                                 headers={'apikey': KEY, 'Authorization': f'Bearer {KEY}', 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode())


def main(days: int = 14):
    try:
        rows = fetch(days)
    except Exception as e:
        print(f'Kon de telling niet lezen: {e}\n(Is supabase/telling.sql al uitgevoerd in de Supabase SQL Editor?)')
        return
    if not rows:
        print('Nog geen tellingen (of alleen eigen bezoeken, die tellen niet mee).')
        return
    kinds = ['bezoek', 'zoek', 'filter', 'uitklik', 'favoriet']
    per_day = collections.defaultdict(dict)
    for r in rows:
        per_day[r['dag']][r['soort']] = r['aantal']
    print(f"{'dag':12s}" + ''.join(f'{k:>9s}' for k in kinds))
    for dag in sorted(per_day, reverse=True):
        print(f'{dag:12s}' + ''.join(f"{per_day[dag].get(k, 0):9d}" for k in kinds))
    print(f"{'totaal':12s}" + ''.join(f"{sum(per_day[d].get(k, 0) for d in per_day):9d}" for k in kinds))


if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 14)
