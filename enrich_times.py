"""
enrich_times.py — vul ontbrekende starttijden aan uit de detailpagina van het event

Gebruik:
    python enrich_times.py              # nachtelijk, na de scrapers en vóór de export
    python enrich_times.py --dry-run    # toon wat er ingevuld zou worden

Aanleiding (Michiel, 2026-11-29): 69% van de events van de komende week had geen tijd, bij
bijna alle grote bronnen (Tivoli, Melkweg, Forum, Concertgebouw, De Nieuwe Kolk, alle
aggregators). De lijstpagina's noemen geen tijd; de detailpagina's wel.

Per event zonder tijd (eerstvolgende WINDOW_DAYS dagen, met URL): haal de detailpagina op en
zoek de tijd, in deze volgorde:
 1. een expliciet label 'Aanvang': '20:00 Aanvang' (Tivoli) of 'Aanvang: 20.15'. Alleen als dat
    label op de pagina maar ÉÉN verschillende tijd geeft;
 2. JSON-LD `startDate` met precies de datum van het event. Let op: bij Tivoli is dit de
    INLOOP ('19:00 Deuren open, 20:00 Aanvang'), vandaar dat 'Aanvang' voorgaat.
Meerdere verschillende tijden voor dezelfde dag (twee voorstellingen), 00:00 of niets: dan
geen tijd (liever leeg dan fout).

Beleefd naar de bronnen: eerlijke UA, hooguit 2 gelijktijdige verzoeken per host, een
korte pauze, en hooguit MAX_PER_RUN pagina's per nacht (eerstvolgende datums eerst). Het
resultaat staat per (url, datum) in de tabel `detail_time_cache`: een gevonden tijd wordt
niet opnieuw opgehaald, een 'niets gevonden' pas na RETRY_NONE_DAYS dagen.

Dit vult alleen LEGE tijden; een scraper die zelf een tijd levert wint altijd.
"""

import argparse
import html as htmllib
import json
import re
import threading
import time as timelib
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from events_db import get_conn, init_db
from ssl_fix import create_context

UA = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'
WINDOW_DAYS = 60
MAX_PER_RUN = 400
RETRY_NONE_DAYS = 14
FAIL_RETRY_DAYS = 2        # mislukte opvraag (time-out, 401, ...) sneller opnieuw dan 'geen tijd gevonden'
HOST_PAUSE_S = 0.4
MAX_WORKERS = 6
READ_BYTES = 700_000

# Geen detailpagina met tijd (401 / planning / alleen 'Hele dag'): overslaan.
EXCLUDE_SOURCES = {'ahoy', 'groningen_jaarplanning', 'uitdrachten'}
EXCLUDE_PREFIXES = ('gem_',)
# Bronnen die UTC ('Z') in hun JSON-LD zetten terwijl het om lokale tijd gaat omgerekend moet.
UTC_SOURCES = {'denieuwekolk.nl'}

AMS = ZoneInfo('Europe/Amsterdam')
SSL_CTX = create_context()

AANVANG_BEFORE = re.compile(r'(?<![\d:.])(\d{1,2})[:.](\d{2})\s*(?:uur\s*)?Aanvang\b', re.I)      # '20:00 Aanvang'
# 'Aanvang: 20.15'; NIET als er 'eindtijd' achter staat (Tivoli: '20:00 Aanvang 21:20 Verwachte eindtijd')
AANVANG_AFTER = re.compile(r'\bAanvang(?:stijd)?\s*[:\-]?\s*(\d{1,2})[:.](\d{2})(?!\d)(?!\s*(?:verwachte\s+)?(?:eindtijd|einde))', re.I)
LD_BLOCK = re.compile(r'<script[^>]*ld\+json[^>]*>(.*?)</script>', re.S | re.I)
START_DATE = re.compile(r'^(\d{4}-\d{2}-\d{2})T(\d{2}):(\d{2})(?::\d{2}(?:\.\d+)?)?(Z|[+-]\d{2}:\d{2})?$')


def _walk_start_dates(node, out: list) -> None:
    if isinstance(node, dict):
        if isinstance(node.get('startDate'), str):
            out.append(node['startDate'])
        for v in node.values():
            _walk_start_dates(v, out)
    elif isinstance(node, list):
        for v in node:
            _walk_start_dates(v, out)


def _hhmm(hour: int, minute: int) -> str | None:
    if hour > 23 or minute > 59 or (hour == 0 and minute == 0):
        return None
    return f'{hour:02d}:{minute:02d}'


# Bronnen met een eigen opmaak (2026-11-29). Elk patroon geeft uur en minuut in groep 1 en 2.
# Een algemene volgorde-regel ('tijd voor het label' of 'tijd na het label') zou hier de inloop of de
# eindtijd pakken: Simplon 'Open 20:00 Start 20:45', Tivoli '19:00 Deuren open 20:00 Aanvang'.
SOURCE_RULES = {
    'simplon': [r'\bStart\s+(\d{1,2}):(\d{2})'],
    'vera': [r'\bstart:\s*(\d{1,2}):(\d{2})'],
    'grandtheatregroningen': [r'(\d{1,2}):(\d{2})\s+Start programma'],
    'melkweg': [r'\b(?:ma|di|wo|do|vr|za|zo) \d{1,2} [a-z]{3} (\d{1,2}):(\d{2})'],      # de getoonde tijd = deuren open
    'afaslive': [r'Deuren open(?: om)?\s*(\d{1,2}):(\d{2})'],                                 # alleen deuren open bekend
}
SOURCE_RULES = {k: [re.compile(p, re.I) for p in v] for k, v in SOURCE_RULES.items()}
# Bronnen waar de detailpagina de datum met de tijd erachter noemt ('Zo 29 nov 2026 16:00 - 17:00',
# '29-11-2026 10:00 uur'): de tijd direct na DE datum van het event.
DATE_TIME_SOURCES = {'kielzog', 'staatsbosbeheer', 'forum.nl'}
MONTH_NAMES = ['januari', 'februari', 'maart', 'april', 'mei', 'juni', 'juli', 'augustus', 'september',
               'oktober', 'november', 'december']


def _date_time_pattern(event_date: str):
    y, m, d = (int(x) for x in event_date.split('-'))
    name = MONTH_NAMES[m - 1]
    month = rf'(?:{name}|{name[:3]}|{m:02d}|{m})'
    return re.compile(rf'(?<!\d)0?{d}[\s-]+{month}[\s-]+(?:{y}\s+)?(\d{{1,2}}):(\d{{2}})(?!\d)', re.I)


def _unique_time(matches) -> str | None:
    found = {_hhmm(int(h), int(m)) for h, m in matches}
    found.discard(None)
    return found.pop() if len(found) == 1 else None


def extract_time(page: str, event_date: str, source: str) -> str | None:
    """-> 'HH:MM' of None. Zie de moduledocstring voor de regels."""
    visible = re.sub(r'<script.*?</script>|<style.*?</style>', ' ', page, flags=re.S | re.I)
    visible = htmllib.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', visible)))
    # Beide opmaken samen: '20:00 Aanvang' (Tivoli) en 'Aanvang 20.15'. Bij Tivoli staat NA het woord
    # de eindtijd ('20:00 Aanvang 21:20 Verwachte eindtijd'); die telt niet mee (zie AANVANG_AFTER).
    for rule in SOURCE_RULES.get(source, []):
        t = _unique_time(rule.findall(visible))
        if t:
            return t
    if source in DATE_TIME_SOURCES:
        t = _unique_time(_date_time_pattern(event_date).findall(visible))
        if t:
            return t
    aanvang = {_hhmm(int(h), int(m)) for h, m in AANVANG_BEFORE.findall(visible) + AANVANG_AFTER.findall(visible)}
    aanvang.discard(None)
    if len(aanvang) == 1:
        return aanvang.pop()

    starts: list = []
    for block in LD_BLOCK.findall(page):
        try:
            _walk_start_dates(json.loads(block), starts)
        except ValueError:
            continue
    found = set()
    for s in starts:
        m = START_DATE.match(s.strip())
        if not m:
            continue
        day, hh, mm, tz = m.group(1), int(m.group(2)), int(m.group(3)), m.group(4)
        if source in UTC_SOURCES and tz in ('Z', '+00:00'):
            local = datetime.fromisoformat(f'{day}T{hh:02d}:{mm:02d}:00').replace(tzinfo=timezone.utc).astimezone(AMS)
            day, hh, mm = local.strftime('%Y-%m-%d'), local.hour, local.minute
        if day == event_date:
            found.add(_hhmm(hh, mm))
    found.discard(None)
    return found.pop() if len(found) == 1 else None


# ---------------------------------------------------------------------------

_host_slots: dict = defaultdict(lambda: threading.Semaphore(2))


def fetch_page(url: str) -> str:
    host = urlparse(url).netloc
    with _host_slots[host]:
        req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'nl-NL,nl;q=0.9'})
        try:
            with urllib.request.urlopen(req, timeout=25, context=SSL_CTX) as r:
                return r.read(READ_BYTES).decode('utf-8', errors='replace')
        finally:
            timelib.sleep(HOST_PAUSE_S)


def init_cache(conn) -> None:
    conn.execute('CREATE TABLE IF NOT EXISTS detail_time_cache '
                 '(url TEXT, date TEXT, time TEXT, checked_at TEXT, PRIMARY KEY (url, date))')


def main(dry_run: bool = False) -> dict:
    init_db()
    conn = get_conn()
    init_cache(conn)
    today = date.today()
    rows = conn.execute(
        "SELECT id, source, url, date, date_end FROM events "
        "WHERE (time IS NULL OR time='') AND url LIKE 'http%' AND date BETWEEN ? AND ? ORDER BY date",
        (today.isoformat(), (today + timedelta(days=WINDOW_DAYS)).isoformat())).fetchall()
    rows = [r for r in rows if r['source'] not in EXCLUDE_SOURCES and not r['source'].startswith(EXCLUDE_PREFIXES)
            and not (r['date_end'] and r['date_end'] > r['date'])]

    updates = []                                  # (time, id, source)
    todo = defaultdict(set)                       # url -> {dates}
    retry_before = (today - timedelta(days=RETRY_NONE_DAYS)).isoformat()
    for r in rows:
        c = conn.execute('SELECT time, checked_at FROM detail_time_cache WHERE url=? AND date=?',
                         (r['url'], r['date'])).fetchone()
        if c and c['time']:
            updates.append((c['time'], r['id'], r['source']))
        elif not c or c['checked_at'] < retry_before:
            todo[r['url']].add(r['date'])

    urls = list(todo)[:MAX_PER_RUN]               # rows zijn op datum gesorteerd: dichtstbij eerst
    sources_of = {(r['url'], r['date']): (r['id'], r['source']) for r in rows}
    errors = 0
    with ThreadPoolExecutor(MAX_WORKERS) as ex:
        results = list(ex.map(lambda u: (u, _safe_fetch(u)), urls))
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    for url, page in results:
        if page is None:
            errors += 1
            if not dry_run:       # wel cachen, anders is deze URL elke nacht weer de eerste in de rij
                failed_at = (datetime.now() - timedelta(days=RETRY_NONE_DAYS - FAIL_RETRY_DAYS)).strftime('%Y-%m-%d %H:%M:%S')
                for d in todo[url]:
                    conn.execute('INSERT OR REPLACE INTO detail_time_cache VALUES (?,?,?,?)', (url, d, None, failed_at))
            continue
        for d in todo[url]:
            _id, src = sources_of[(url, d)]
            t = extract_time(page, d, src)
            if not dry_run:
                conn.execute('INSERT OR REPLACE INTO detail_time_cache VALUES (?,?,?,?)', (url, d, t, now))
            if t:
                updates.append((t, _id, src))
    # alle rijen met dezelfde (url, datum) krijgen de tijd (bijv. dubbele rijen van één bron)
    filled = defaultdict(int)
    for t, _id, src in updates:
        if not dry_run:
            conn.execute("UPDATE events SET time=? WHERE id=? AND (time IS NULL OR time='')", (t, _id))
        filled[src] += 1
    if not dry_run:
        conn.commit()
    conn.close()
    print(f"enrich_times: {len(rows)} events zonder tijd in de komende {WINDOW_DAYS} dagen; "
          f"{len(urls)} detailpagina's opgehaald ({errors} fout), {sum(filled.values())} tijden "
          f"{'zouden worden ' if dry_run else ''}ingevuld; nog te doen na deze run: {max(0, len(todo) - len(urls))}")
    for src, n in sorted(filled.items(), key=lambda kv: -kv[1])[:15]:
        print(f"   {src:26s} {n}")
    return dict(filled)


def _safe_fetch(url: str):
    try:
        return fetch_page(url)
    except Exception:
        return None


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--forget-none', action='store_true',
                    help="wis de cache van 'geen tijd gevonden' (draai dit na een wijziging van de regels)")
    args = ap.parse_args()
    if args.forget_none:
        init_db()
        _c = get_conn()
        init_cache(_c)
        n = _c.execute('DELETE FROM detail_time_cache WHERE time IS NULL').rowcount
        _c.commit()
        _c.close()
        print(f"{n} 'niets gevonden'-regels uit de cache gewist")
    main(dry_run=args.dry_run)
