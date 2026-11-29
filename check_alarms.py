"""
check_alarms.py — meld bronnen die stilletjes zijn gaan falen

Gebruik:
    python check_alarms.py                   # toon alarmen, schrijf alarm.txt, meld nieuwe op GitHub
    python check_alarms.py --quiet           # idem, maar alleen uitvoer als er alarmen zijn
    python check_alarms.py --test-delivery   # maak een test-issue op GitHub

Aanleiding (overleg.md punt 27, 2026-11-28): op één dag bleken zeven scrapers
stil kapot -- script draait zonder fout, vindt 0 events, de site toont er wel.
De run-samenvatting meldde '0 resultaten', maar niemand las dat. Dit script
maakt van "gisteren >0, nu 0" een expliciet alarm.

Regels, alles uit `scrape_log` (en voor SPOOK uit `events`) (elke scraper logt zijn aantal per run):
  1. NUL         de laatste run van een bron vond 0 events, terwijl een eerdere
                 run in de afgelopen 90 dagen er wel vond.
  2. QUARANTAINE een script staat als fix_<naam>.py (harde fout, zie
                 run_weekly_refresh.py) en draait dus niet meer.
  3. STIL        een bron heeft al > 3 dagen geen run gelogd, terwijl het script
                 bestaat (draait niet, of crasht voor het loggen).

  4. SPOOK       (2026-11-29) een bron maakte in 36 uur 5+ events aan die precies een jaar vooruit liggen (jaar-afleiding).
  5. DIP         (2026-11-29) de laatste dag vond < 50% van de mediaan van de 30 dagen ervoor (gedeeltelijke lijst).

Bekende/legitieme gevallen (geblokkeerd, seizoensgebonden, voorbij) staan in
`alarm_ignore.txt` (`bron | reden`), zodat een alarm altijd iets NIEUWS is.

Afleveren (keuze Michiel 2026-11-28, overleg.md punt 28): `alarm.txt` (genegeerd
door git), 'ALARM:'-regels in de uitvoer (-> refresh_log.txt) EN een GitHub-issue
via `gh`, waarna GitHub mailt. Het issue wordt alleen aangemaakt/aangevuld bij een
NIEUW alarm (sleutel = soort + bron, dus niet elke nacht opnieuw bij een alarm
dat blijft staan) en gesloten zodra alle alarmen weg zijn. Mislukt `gh` (niet
ingelogd, geen netwerk), dan staat dat in de uitvoer en wordt het de volgende
run opnieuw geprobeerd; de run zelf gaat nooit stuk.
"""

import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta

from events_db import get_conn

SCRIPT_DIR  = os.path.dirname(os.path.abspath(__file__))
ALARM_FILE  = os.path.join(SCRIPT_DIR, 'alarm.txt')
IGNORE_FILE = os.path.join(SCRIPT_DIR, 'alarm_ignore.txt')
STATE_FILE  = os.path.join(SCRIPT_DIR, '.alarm_state.json')   # gitignored; welke alarmen al gemeld zijn
ISSUE_TITLE = 'Alarm: bronnen die stilvallen (uitjesagenda)'
BLOCKED_FILE = os.path.join(SCRIPT_DIR, 'blocked_sources.txt')
BLOCKED_STATE = os.path.join(SCRIPT_DIR, '.blocked_state.json')   # gitignored; wanneer voor het laatst getest
BLOCKED_RETEST_DAYS = 28
HONEST_UA = 'uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)'

ZERO_LOOKBACK_DAYS = 90
SILENT_AFTER_DAYS  = 3
NOT_SCRAPERS = {'fix_gen.py', 'fix_gen2.py'}   # oude scratchbestanden, geen quarantaine


def load_ignored() -> dict[str, str]:
    ignored = {}
    try:
        with open(IGNORE_FILE, encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                name, _, reason = line.partition('|')
                ignored[name.strip()] = reason.strip()
    except FileNotFoundError:
        pass
    return ignored


def find_unblocked(now: datetime) -> list[str]:
    """Test de bronnen uit blocked_sources.txt hooguit 1x per BLOCKED_RETEST_DAYS dagen.
    Een bron geldt als weer open bij een 200 zonder challenge-tekst. Dat ZEGT niets over
    een bruikbare agenda; het is het signaal om opnieuw te onderzoeken (OntdekPoort liet
    zien dat 403's kunnen verdwijnen). We omzeilen nooit een challenge."""
    import urllib.request
    try:
        with open(BLOCKED_STATE, encoding='utf-8') as f:
            last = datetime.fromisoformat(json.load(f)['last_run'])
        if now - last < timedelta(days=BLOCKED_RETEST_DAYS):
            return []
    except Exception:
        pass
    alarms = []
    try:
        with open(BLOCKED_FILE, encoding='utf-8') as f:
            lines = [l.strip() for l in f if l.strip() and not l.startswith('#')]
    except OSError:
        return []
    for line in lines:
        name, _, url = (part.strip() for part in line.partition('|'))
        try:
            req = urllib.request.Request(url, headers={'User-Agent': HONEST_UA})
            with urllib.request.urlopen(req, timeout=25) as r:
                body = r.read(300000).decode('utf-8', 'replace').lower()
                status = r.status
        except Exception:
            continue
        if status == 200 and 'enable javascript' not in body and 'secure connection' not in body:
            alarms.append(f"HERTEST: {name} is weer bereikbaar zonder challenge ({url}); opnieuw onderzoeken of er een scraper gebouwd kan worden, daarna uit blocked_sources.txt halen")
    try:
        with open(BLOCKED_STATE, 'w', encoding='utf-8') as f:
            json.dump({'last_run': now.isoformat(timespec='seconds')}, f)
    except OSError:
        pass
    return alarms


LIVE_URL = 'https://uitjesagenda.pages.dev'
LIVE_MAX_AGE_HOURS = 36        # de run is dagelijks 03:00; de check draait vóór de push, dus ~24 uur oud is normaal
_NL_MONTHS = {'januari': 1, 'februari': 2, 'maart': 3, 'april': 4, 'mei': 5, 'juni': 6, 'juli': 7,
              'augustus': 8, 'september': 9, 'oktober': 10, 'november': 11, 'december': 12}
_STAMP_PAT = re.compile(r'Bijgewerkt:\s*(\d{1,2})\s+([A-Za-z]+)\s+(\d{4}),\s*(\d{1,2}):(\d{2})')


def parse_live_stamp(page: str):
    """'Bijgewerkt: 29 November 2026, 13:29' -> datetime, of None als de stempel ontbreekt."""
    m = _STAMP_PAT.search(page)
    if not m or m.group(2).lower() not in _NL_MONTHS:
        return None
    return datetime(int(m.group(3)), _NL_MONTHS[m.group(2).lower()], int(m.group(1)), int(m.group(4)), int(m.group(5)))


def _fetch_live() -> str:
    import urllib.request
    req = urllib.request.Request(LIVE_URL, headers={'User-Agent': HONEST_UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read(600_000).decode('utf-8', errors='replace')     # de stempel staat bovenaan de pagina


def find_live_stale(now: datetime, fetch=_fetch_live) -> list[str]:
    """Alarm als de LIVE site een oude stand toont. Aanleiding (2026-11-29, tegenlezing OpenAI op visie.md): de site stond
    5 weken stil (Cloudflare<->GitHub-koppeling, decisions.md 2026-10-18) terwijl elke push slaagde en geen enkele
    scraper-alarm afging. Netwerkfout of ontbrekende stempel geeft GEEN alarm (liever stil dan een vals alarm)."""
    try:
        stamp = parse_live_stamp(fetch())
    except Exception:
        return []
    if stamp is None:
        return []
    age_h = (now - stamp).total_seconds() / 3600
    if age_h > LIVE_MAX_AGE_HOURS:
        return [f"LIVE: de live site toont stand {stamp:%Y-%m-%d %H:%M} ({age_h:.0f} uur oud, norm {LIVE_MAX_AGE_HOURS}); "
                f"controleer de Cloudflare<->GitHub-koppeling en of de laatste push is gebouwd"]
    return []


def _supabase_ping() -> int:
    """GET op de favorites-tabel met de publieke sleutel uit gen_uitjes.py (één bron voor URL en sleutel). 200 = project actief."""
    import urllib.request
    src = open(os.path.join(SCRIPT_DIR, 'gen_uitjes.py'), encoding='utf-8').read()
    url = re.search(r"SUPABASE_URL='([^']+)'", src).group(1)
    key = re.search(r"SUPABASE_ANON_KEY='([^']+)'", src).group(1)
    req = urllib.request.Request(f'{url}/rest/v1/favorites?select=id&limit=1', headers={'apikey': key, 'Authorization': f'Bearer {key}'})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.status


def find_supabase_down(ping=_supabase_ping, retry_wait: float = 5.0) -> list[str]:
    """Nachtelijke aanroep van het Supabase-project: houdt het actief en alarmeert als het niet antwoordt. Aanleiding (2026-11-29):
    het gratis project was na inactiviteit GEPAUZEERD (adres loste niet meer op) en Favorieten werkte onopgemerkt niet meer.
    Twee pogingen, zodat een netwerkhapering geen vals alarm geeft. Of een aanroep de pauzeklok ook echt reset, is niet door ons
    geverifieerd; het alarm vangt het in elk geval binnen een dag."""
    import time
    last = None
    for attempt in range(2):
        try:
            status = ping()
            if status == 200:
                return []
            last = f'HTTP {status}'
        except Exception as e:
            last = str(e)[:80]
        if attempt == 0 and retry_wait:
            time.sleep(retry_wait)
    return [f"SUPABASE: het project (Favorieten) antwoordt niet ({last}); waarschijnlijk gepauzeerd na inactiviteit: "
            f"open het Supabase-dashboard en kies 'Resume project' (herstelbaar tot de datum die het dashboard noemt)"]


def find_year_ghosts(now: datetime, min_rows: int = 5, conn=None) -> list[str]:
    """SPOOK: een bron die in de laatste 36 uur minstens `min_rows` events aanmaakte met een datum die 355 tot 366 dagen
    na de aanmaakdag ligt. Dat is het kenmerk van een jaar-afleiding die een net voorbije datum een jaar vooruit schuift
    (2026-11-29: Neushoorn 80, Vera 61, Paradiso 22 spookrijen). Een bron die écht een jaar vooruit aankondigt, doet dat zelden
    voor 5+ events in één nacht."""
    since = (now - timedelta(hours=36)).strftime('%Y-%m-%d %H:%M:%S')
    own = conn is None
    conn = conn or get_conn()
    rows = conn.execute(
        "SELECT source, COUNT(*) AS n, MIN(date) AS first FROM events WHERE created_at>=? "
        "AND julianday(date)-julianday(substr(created_at,1,10)) BETWEEN 355 AND 366 GROUP BY source HAVING n>=?",
        (since, min_rows)).fetchall()
    if own:
        conn.close()
    return [f"SPOOK: {r['source']} maakte {r['n']} events aan die precies een jaar vooruit liggen (vanaf {r['first']}); "
            f"waarschijnlijk een jaar-afleiding die voorbije datums naar volgend jaar schuift (zie ARCHITECTURE.md, jaar bij dag+maand-bronnen)"
            for r in rows]


def find_dips(now: datetime, history_days: int = 30, min_median: int = 10, min_days: int = 7, ratio: float = 0.5, conn=None) -> list[str]:
    """DIP: de laatste dag van een bron vond minder dan `ratio` van de mediaan van de dagen ervoor (een gedeeltelijke lijst:
    Hardenberg gaf 17 van 68 zonder dat een alarm afging, want 17 is niet 0). Per dag het maximum van events_found, zodat
    bronnen met meerdere scripts of meerdere runs per dag niet vals dippen. Bronnen in alarm_ignore.txt overgeslagen."""
    ignored = load_ignored()
    since = (now - timedelta(days=history_days)).strftime('%Y-%m-%d')
    own = conn is None
    conn = conn or get_conn()
    per_day: dict[str, dict[str, int]] = {}
    for r in conn.execute("SELECT source, substr(scraped_at,1,10) AS day, MAX(events_found) AS n FROM scrape_log "
                          "WHERE scraped_at>=? GROUP BY source, day", (since,)):
        per_day.setdefault(r['source'], {})[r['day']] = r['n']
    if own:
        conn.close()
    alarms = []
    for source, days in sorted(per_day.items()):
        if source in ignored or len(days) < min_days + 1:
            continue
        ordered = sorted(days)
        last_day, history = ordered[-1], sorted(days[d] for d in ordered[:-1])
        median = history[len(history) // 2]
        if median >= min_median and days[last_day] < median * ratio and days[last_day] > 0:
            alarms.append(f"DIP: {source} vond op {last_day} maar {days[last_day]} events tegen een mediaan van {median} "
                          f"de afgelopen {history_days} dagen; waarschijnlijk een gedeeltelijke lijst")
    return alarms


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
        # Meerdere scripts delen één bronnaam (drenthe.nl: scrape_drenthe + handmatig +
        # naarzuidlaren). Dan is de allerlaatste rij niet per se de hoofdscraper: neem
        # het maximum over de laatste run-batch, anders geeft 3 < 1098 een vals 'dip'.
        # Bewust KORT venster (3 min; een run duurt ~90 s): met 6 uur, en later 15 min bij
        # twee runs 13 min na elkaar, verborg dit het flapperen van Doornroosje -- 2026-11-28.
        batch_start = (datetime.strptime(last['scraped_at'], '%Y-%m-%d %H:%M:%S')
                       - timedelta(minutes=3)).strftime('%Y-%m-%d %H:%M:%S')
        batch_max = conn.execute(
            'SELECT MAX(events_found) FROM scrape_log WHERE source=? AND scraped_at>=?',
            (source, batch_start)).fetchone()[0]

        # 1. NUL
        if batch_max == 0:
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
    alarms += find_unblocked(now)
    alarms += find_live_stale(now)
    alarms += find_supabase_down()
    alarms += find_year_ghosts(now)
    alarms += find_dips(now)
    return alarms


def _script_exists(source: str) -> bool:
    """Bron-naam -> script: 'gekehoogstins.nl' -> scrape_gekehoogstins.py, 'friesland.nl' -> scrape_friesland.py."""
    base = source.split('.')[0].replace('-', '_')
    return os.path.exists(os.path.join(SCRIPT_DIR, f'scrape_{base}.py'))


# ---------------------------------------------------------------- aflevering

def alarm_key(alarm: str) -> str:
    """'NUL: doornroosje vond 0 events (laatste run ...)' -> 'NUL: doornroosje'.
    Stabiel over runs heen; de rest van de regel bevat tijdstippen."""
    m = re.match(r'(\w+):\s+(\S+)', alarm)
    return m.group(0) if m else alarm


def _gh(args: list[str]) -> str:
    gh = shutil.which('gh') or r'C:\Program Files\GitHub CLI\gh.exe'
    r = subprocess.run([gh] + args, cwd=SCRIPT_DIR, capture_output=True, text=True,
                       encoding='utf-8', errors='replace', timeout=90)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[:300] or f'gh exitcode {r.returncode}')
    return r.stdout.strip()


def _load_state() -> dict:
    try:
        with open(STATE_FILE, encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, ValueError):
        return {}


def notify_github(alarms: list[str]) -> None:
    """Maak/vul/sluit één doorlopend issue; GitHub mailt bij een nieuw issue of comment."""
    state = _load_state()
    issue = state.get('issue')
    notified = set(state.get('notified', []))
    keys = {alarm_key(a) for a in alarms}
    new = [a for a in alarms if alarm_key(a) not in notified]
    stamp = datetime.now().strftime('%Y-%m-%d %H:%M')

    if issue:   # nog open? (Michiel kan het handmatig gesloten hebben)
        if _gh(['issue', 'view', str(issue), '--json', 'state', '--jq', '.state']) != 'OPEN':
            issue = None

    if new:
        lines = '\n'.join(f'- {a}' for a in new)
        if issue:
            _gh(['issue', 'comment', str(issue), '--body', f'Nieuwe alarmen ({stamp}):\n\n{lines}'])
        else:
            full = '\n'.join(f'- {a}' for a in alarms)
            body = (f'Automatisch aangemaakt door `check_alarms.py` ({stamp}) na de nachtelijke refresh.\n\n'
                    f'{full}\n\nBekende/legitieme gevallen horen in `alarm_ignore.txt`. '
                    f'Dit issue sluit zichzelf zodra alle alarmen weg zijn.')
            url = _gh(['issue', 'create', '--title', ISSUE_TITLE, '--body', body])
            issue = int(url.rstrip('/').split('/')[-1])
    elif not keys and issue:
        _gh(['issue', 'close', str(issue), '--comment', f'Alle alarmen zijn opgelost ({stamp}).'])
        issue = None

    with open(STATE_FILE, 'w', encoding='utf-8') as f:
        json.dump({'issue': issue, 'notified': sorted(keys)}, f)


def deliver(alarms: list[str]) -> None:
    """alarm.txt + GitHub-issue (zie docstring)."""
    if alarms:
        stamp = datetime.now().strftime('%Y-%m-%d %H:%M')
        with open(ALARM_FILE, 'w', encoding='utf-8') as f:
            f.write(f"Alarmen {stamp}\n" + '\n'.join(f"- {a}" for a in alarms) + '\n')
    elif os.path.exists(ALARM_FILE):
        os.remove(ALARM_FILE)
    try:
        notify_github(alarms)
    except Exception as e:
        print(f"ALARM-MELDING via GitHub mislukt (volgende run opnieuw): {e}")


def test_delivery() -> None:
    """Maakt een los test-issue (raakt de alarm-state niet aan)."""
    url = _gh(['issue', 'create', '--title', 'Alarm-test (mag gesloten worden)', '--body',
               'Test van de alarm-aflevering van `check_alarms.py`. Krijg je hier een mail van, '
               'dan werkt het kanaal. Je mag dit issue sluiten.'])
    print(f"Test-issue aangemaakt: {url}")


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
    parser.add_argument('--test-delivery', action='store_true', help='maak een test-issue op GitHub')
    args = parser.parse_args()
    if args.test_delivery:
        test_delivery()
    else:
        main(quiet=args.quiet)
