"""
scrape_biosagenda.py — bioscoopprogramma (films en tijden) voor de modus Bioscopen

Gebruik:
    python scrape_biosagenda.py              # ververs bioscopen.json
    python scrape_biosagenda.py --dry-run    # toon samenvatting, schrijf niets

Toegevoegd 2026-12-07. Bron: biosagenda.nl, per stad een server-gerenderde pagina met alle films die er draaien; elk filmblok
heeft schema.org `ScreeningEvent` (itemprop name/description/duration, location met bioscoopnaam en -adres, en per voorstelling een
`startDate` met ISO-datum+tijd, vaak met kaartjeslink naar de eigen site van de bioscoop). robots.txt: `Allow: /` voor alle
user-agents behalve genoemde AI-trainingscrawlers; Content-Signal `search=yes, ai-train=no`. Wij trainen niets en tonen alleen
feiten (titel, tijd) met een link terug. Eén verzoek per stad met 2 s pauze (17 steden).

Geen events in `events.db`: films hebben een eigen modus en een eigen databestand (`bioscopen.json`, door `gen_uitjes.py` gelezen).
Faalt een stad, dan blijft het vorige programma van die stad staan (verouderde datums filtert de site weg). Faalt alles, dan is
dat een harde fout. Welke bioscopen er zijn (en op welke stadspagina) staat in `bioscopen.py`.
"""

import argparse
import html as htmllib
import json
import os
import re
import sys
import time
import urllib.request
from datetime import datetime

from bioscopen import BIOSCOPEN, STAD_URLS
from events_db import init_db, log_scrape
from ssl_fix import create_context

SSL_CTX = create_context()
SOURCE = 'biosagenda'
UA = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'bioscopen.json')
PAUZE = 2.0


def http(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
    with urllib.request.urlopen(req, timeout=40, context=SSL_CTX) as r:
        return r.read().decode('utf-8', errors='replace')


def plain(s: str) -> str:
    return ' '.join(htmllib.unescape(re.sub(r'<[^>]+>', ' ', s)).split())


def parse_city(page: str) -> dict[str, list[dict]]:
    """Stadspagina -> {bioscoop-id: [film, ...]}; film = {id, titel, meta, beschrijving, duur, url, shows: [[iso, kaartjeslink], ...]}."""
    out: dict[str, list[dict]] = {}
    for blok in page.split('class="filterByFilm"')[1:]:
        loc = re.search(r'itemprop="location".*?<meta itemprop="url" content="[^"]*?_(\d+)\.html"', blok, re.S)
        titel = re.search(r'<h3[^>]*itemprop="name">\s*(.*?)\s*(?:<span|</h3>)', blok, re.S)
        film_id = re.search(r'data-filmID="(\d+)"', blok)
        if not (loc and titel and film_id):
            continue
        meta = re.search(r'<div class="float_left[^>]*>.*?</div>([^<]*)<br />', blok, re.S)
        beschr = re.search(r'itemprop="description">(.*?)</span>', blok, re.S)
        duur = re.search(r'itemprop="duration" content="PT(\d+)M"', blok)
        url = re.search(r'itemprop="url" href="([^"]+/film_[^"]+)"', blok)
        shows = []
        for m in re.finditer(r'<span class="agenda" itemprop="startDate" content="([\d\-T:]+)">(.*?)</span>', blok, re.S):
            link = re.search(r'href="([^"]+)"', m.group(2))
            shows.append([m.group(1), htmllib.unescape(link.group(1)) if link else ''])
        if not shows:
            continue
        out.setdefault(loc.group(1), []).append({
            'id': film_id.group(1), 'titel': plain(titel.group(1)), 'meta': plain(meta.group(1)) if meta else '',
            'beschrijving': plain(beschr.group(1)) if beschr else '', 'duur': int(duur.group(1)) if duur else 0,
            'url': url.group(1) if url else '', 'shows': shows})
    return out


def main(dry_run: bool) -> None:
    try:
        old = json.load(open(OUT, encoding='utf-8')).get('programma', {})
    except (OSError, ValueError):
        old = {}
    programma: dict[str, list[dict]] = {}
    failed = []
    for i, url in enumerate(STAD_URLS):
        if i:
            time.sleep(PAUZE)
        cinemas = [b.key for b in BIOSCOPEN.values() if b.stad_url == url]
        try:
            per_cinema = parse_city(http(url))
        except Exception as e:  # netwerk/HTTP: deze stad overslaan, vorige stand houden
            print(f'  WAARSCHUWING {url}: {type(e).__name__}: {e}')
            failed.append(url)
            for key in cinemas:
                if key in old:
                    programma[key] = old[key]
            continue
        unknown = set(per_cinema) - set(BIOSCOPEN)
        if unknown:
            print(f'  WAARSCHUWING onbekende bioscoop-id op {url}: {sorted(unknown)} (toevoegen aan bioscopen.py?)')
        for key in cinemas:
            programma[key] = per_cinema.get(key, [])
    if len(failed) == len(STAD_URLS):
        raise RuntimeError('geen enkele stadspagina op te halen')
    films = sum(len(v) for v in programma.values())
    shows = sum(len(f['shows']) for v in programma.values() for f in v)
    active = sum(1 for v in programma.values() if v)
    print(f"  {films} films, {shows} voorstellingen, {active} van {len(BIOSCOPEN)} bioscopen met programma, {len(failed)} steden mislukt")
    if not dry_run:
        data = {'bron': 'https://www.biosagenda.nl', 'opgehaald': datetime.now().strftime('%Y-%m-%dT%H:%M'), 'programma': programma}
        with open(OUT, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
        init_db()
        log_scrape(SOURCE, shows, 0, notes=f'{films} films in {active} bioscopen, {len(failed)} steden mislukt')  # voor de alarmen NUL/STIL/DIP
    print(f"{'Dry-run' if dry_run else '✓ Klaar'}: {films} films, {shows} voorstellingen in {active} bioscopen"
          + ('' if dry_run else ' (bioscopen.json)'))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    main(ap.parse_args().dry_run)
