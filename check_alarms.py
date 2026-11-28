"""
check_alarms.py — meld bronnen die stilletjes zijn gaan falen

Gebruik:
    python check_alarms.py            # toon alarmen, schrijf alarm.txt
    python check_alarms.py --quiet    # alleen schrijven (aanroep vanuit run_weekly_refresh.py)

Aanleiding (overleg.md punt 27, 2026-11-28): op één dag bleken zeven scrapers
stil kapot -- script draait zonder fout, vindt 0 events, de site toont er wel.
De run-samenvatting meldde '0 resultaten', maar niemand las dat. Dit script
maakt van "gisteren >0, nu 0" een expliciet alarm.

Drie regels, alles uit `scrape_log` (elke scraper logt zijn aantal per run):
  1. NUL        de laatste run van een bron vond 0 events, terwijl een eerdere
                run in de afgelopen 90 dagen er wel vond.
  2. QUARANTAINE een script staat als fix_<naam>.py (harde fout, zie
                run_weekly_refresh.py) en draait dus niet meer.
  3. STIL       een bron heeft al > 3 dagen geen run gelogd, terwijl het script
                bestaat (draait niet, of crasht voor het loggen).

Bekende/legitieme gevallen (geblokkeerd, seizoensgebonden, voorbij) staan in
`alarm_ignore.txt` (`bron | reden`), zodat een alarm altijd iets NIEUWS is.

Afleveren: dit script schrijft `alarm.txt` (genegeerd door git) en print
'ALARM:'-regels, die via weekly_refresh.ps1 in refresh_log.txt komen. Hoe het
alarm Michiel bereikt (mail, GitHub-issue, melding) is nog een open keuze --
zie overleg.md punt 28; `deliver()` is daarvoor het enige aanpassingspunt.
"""

import argparse
import glob
import os
import sys
from datetime import datetime, timedelta

from events_db import get_conn

SCRIPT_DIR  = os.path.dirname(os.path.abspath(__file__))
ALARM_FILE  = os.path.join(SCRIPT_DIR, 'alarm.txt')
IGNORE_FILE = os.path.join(SCRIPT_DIR, 'alarm_ignore.txt')

ZERO_LOOKBACK_DAYS = 90
SILENT_AFTER_DAYS  = 3
NOT_SCRAPERS = {'fix_gen.py', 'fix_gen2.py'}   # oude scratchbestanden, geen quarantaine


def load_ignored() -> dict[str, str]:
    ignored = {}
    try:
        with open(IGNORE_FILE, encoding='utf-8') as f:
            for line in f:
                line = line.split('#', 1)[0].strip() if line.lstrip().startswith('#') else line.strip()
                if not line:
                    continue
                name, _, reason = line.partition('|')
                ignored[name.strip()] = reason.strip()
    except FileNotFoundError:
        pass
    return ignored


def find_alarms(now: datetime | None = None) -> list[str]:
    now = now or datetime.now()
    ignored = load_ignored()
    alarms: list[str] = []

    conn = get_conn()
    sources = [r['source'] for r in conn.execute('SELECT DISTINCT source FROM scrape_log')]
    for source in sorted(sources):
        if source in ignored:
            continue
        last = conn.execute(
            'SELECT scraped_at, events_found FROM scrape_log WHERE source=? ORDER BY id DESC LIMIT 1',
            (source,)).fetchone()

        # 1. NUL
        if last['events_found'] == 0:
            since = (now - timedelta(days=ZERO_LOOKBACK_DAYS)).strftime('%Y-%m-%d %H:%M:%S')
            ok = conn.execute(
                'SELECT scraped_at, events_found FROM scrape_log '
                'WHERE source=? AND events_found>0 AND scraped_at>=? ORDER BY id DESC LIMIT 1',
                (source, since)).fetchone()
            if ok:
                alarms.append(f"NUL: {source} vond 0 events (laatste run {last['scraped_at'][:16]}); "
                              f"laatste run mét events: {ok['scraped_at'][:16]} ({ok['events_found']} events)")

        # 3. STIL (alleen als het script nog bestaat; anders is het een uitgefaseerde bron)
        age = now - datetime.strptime(last['scraped_at'], '%Y-%m-%d %H:%M:%S')
        if age > timedelta(days=SILENT_AFTER_DAYS) and _script_exists(source):
            alarms.append(f"STIL: {source} heeft al {age.days} dagen geen run gelogd "
                          f"(laatste: {last['scraped_at'][:16]})")
    conn.close()

    # 2. QUARANTAINE
    for path in sorted(glob.glob(os.path.join(SCRIPT_DIR, 'fix_*.py'))):
        name = os.path.basename(path)
        if name in NOT_SCRAPERS:
            continue
        key = name[len('fix_'):-3]
        if key in ignored or any(s.startswith(key) for s in ignored):
            continue
        alarms.append(f"QUARANTAINE: {name} draait niet meer (hernoemd na een harde fout)")
    return alarms


def _script_exists(source: str) -> bool:
    """Bron-naam -> script: 'gekehoogstins.nl' -> scrape_gekehoogstins.py, 'friesland.nl' -> scrape_friesland.py."""
    base = source.split('.')[0].replace('-', '_')
    return os.path.exists(os.path.join(SCRIPT_DIR, f'scrape_{base}.py'))


def deliver(alarms: list[str]) -> None:
    """Enige aanpassingspunt voor de aflevering (overleg.md punt 28).
    Nu: alarm.txt + 'ALARM:'-regels in de uitvoer (-> refresh_log.txt)."""
    if alarms:
        stamp = datetime.now().strftime('%Y-%m-%d %H:%M')
        with open(ALARM_FILE, 'w', encoding='utf-8') as f:
            f.write(f"Alarmen {stamp}\n" + '\n'.join(f"- {a}" for a in alarms) + '\n')
    elif os.path.exists(ALARM_FILE):
        os.remove(ALARM_FILE)


def main(quiet: bool = False) -> list[str]:
    alarms = find_alarms()
    deliver(alarms)
    if not quiet or alarms:
        print(f"\n=== Alarmen: {len(alarms)} ===" if alarms else "\n=== Alarmen: geen ===")
        for a in alarms:
            print(f"ALARM: {a}")
    return alarms


if __name__ == '__main__':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
    parser = argparse.ArgumentParser()
    parser.add_argument('--quiet', action='store_true')
    main(quiet=parser.parse_args().quiet)
