"""
quarantine.py — pas hernoemen naar fix_*.py na meerdere nachten achter elkaar met een harde fout.

Waarom: één tijdelijke fout (404, time-out, 403 aan hun kant) liet een bron dagenlang uit de agenda vallen (Kamp Westerbork
4 nachten, december 2026) en gaf meteen een alarmmail; overleg.md 38. De herkansing na 20 s binnen dezelfde run blijft.
De tellers staan in `hard_fail_streak.json` (lokaal, niet in git): een geslaagde run wist de teller van dat script.
"""

import json
import os

QUARANTINE_AFTER_NIGHTS = 2          # Michiel 2026-12-06: twee nachten; 'evt. een week' kan hier worden aangepast
STREAK_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'hard_fail_streak.json')


def load_streaks(path: str = STREAK_FILE) -> dict:
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_streaks(streaks: dict, path: str = STREAK_FILE) -> None:
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(streaks, f, indent=1, sort_keys=True)


def update_streak(streaks: dict, script: str, is_ok: bool, today: str) -> int:
    """Werkt de teller van één script bij en geeft het aantal opeenvolgende nachten met een harde fout (0 bij succes).
    Twee mislukte runs op dezelfde dag tellen als één nacht."""
    if is_ok:
        streaks.pop(script, None)
        return 0
    entry = streaks.get(script, {'nights': 0, 'last': None})
    if entry['last'] != today:
        entry = {'nights': entry['nights'] + 1, 'last': today}
    streaks[script] = entry
    return entry['nights']


def should_quarantine(nights: int, threshold: int = QUARANTINE_AFTER_NIGHTS) -> bool:
    return nights >= threshold
