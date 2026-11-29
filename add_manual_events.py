"""
add_manual_events.py — voeg handmatig gelezen events toe, zonder dubbelen

Gebruik:
    python add_manual_events.py events.json --source posthuistheater [--dry-run]

events.json = lijst van {"title", "date" (YYYY-MM-DD), "time" (HH:MM of null), "venue",
"subtitle" (optioneel), "price" (optioneel)}. Bedoeld voor bronnen die een script niet kan
lezen (bot-challenge) en die Claude als assistent in Michiels eigen Chrome leest, zie
decisions.md 2026-11-29 en manual_refresh.md.

Waarom dit script bestaat: de rest van de pipeline ontdubbelt alleen TUSSEN bronnen; twee
rijen van DEZELFDE bron met verschillende titelschrijfwijze ('KAMELEON Sadettin K.' en
'Kameleon - Sadettin K.') zouden blijven staan. Daarom slaan we een event over als er die
dag al een rij is (van welke bron ook) met minstens twee gedeelde titelwoorden van >= 4
letters (bij een korte titel: alle woorden). Dat is bewust ruim: liever een event missen dat
er al was dan een dubbele rij.
"""

import argparse
import json
import re
import sys

from events_db import get_conn, init_db, insert_event, log_scrape


def title_words(title: str) -> set:
    return set(re.findall(r'\w{4,}', title.lower()))


def is_known(event: dict, rows: list) -> bool:
    words = title_words(event['title'])
    if not words:
        return False
    need = min(2, len(words))
    return any(r['date'] == event['date'] and len(words & title_words(r['title'])) >= need for r in rows)


def add_missing(events: list, source: str, city: str, province: str, url: str, dry_run: bool = False):
    init_db()
    conn = get_conn()
    rows = [dict(r) for r in conn.execute("SELECT date, title FROM events WHERE date >= date('now','-1 day')")]
    conn.close()
    added, skipped = [], []
    for ev in sorted(events, key=lambda e: (e['date'], e.get('time') or '')):
        if is_known(ev, rows):
            skipped.append(ev)
            continue
        added.append(ev)
        rows.append({'date': ev['date'], 'title': ev['title']})      # ook binnen de batch ontdubbelen
        if not dry_run:
            insert_event({**ev, 'city': city, 'province': province, 'url': url, 'source': source,
                          'subtitle': ev.get('subtitle') or None})
    if not dry_run:
        log_scrape(source, len(events), len(added), notes='handmatig gelezen door Claude (Chrome)')
    return added, skipped


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('file')
    ap.add_argument('--source', required=True)
    ap.add_argument('--city', default='Heerenveen')
    ap.add_argument('--province', default='Friesland')
    ap.add_argument('--url', default='https://www.posthuistheater.nl/agenda')
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
    with open(args.file, encoding='utf-8') as f:
        events = json.load(f)
    added, skipped = add_missing(events, args.source, args.city, args.province, args.url, args.dry_run)
    for ev in added:
        print(f"  + {ev['date']} {ev.get('time') or '?'} {ev['title']} @ {ev.get('venue')}")
    print(f"\n{'Dry-run: ' if args.dry_run else ''}{len(added)} toegevoegd, {len(skipped)} al aanwezig overgeslagen")


if __name__ == '__main__':
    main()
