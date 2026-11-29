# Onboarding — voor wie UitjesAgenda gaat beheren

Praktische gids om dit project over te nemen of mee te draaien. Voor de technische opzet zie [ARCHITECTURE.md](ARCHITECTURE.md); voor de tool zelf zie [README.md](README.md).

## Wat je nodig hebt

- **GitHub-toegang**: repo is [mrhvandenoever/UitjesAgenda](https://github.com/mrhvandenoever/UitjesAgenda). Push-rechten nodig om updates live te zetten.
- **Cloudflare-toegang**: account met het Pages-project `uitjesagenda` (dash.cloudflare.com → Workers & Pages). Alleen nodig om build-instellingen of domeinen te wijzigen — de gewone workflow (push → auto-build) heeft dit niet nodig.
- **Python 3** lokaal geïnstalleerd (voor de scrapers en `gen_uitjes.py`). De meeste scrapers zijn pure stdlib; sinds 2026-08-15 is er ook `playwright` nodig voor een paar headless-browser-scrapers — `pip install -r requirements.txt && playwright install chromium` (eenmalig).
- **Git** lokaal geïnstalleerd.

## De nachtelijke cyclus (stand 2026-11-29)

De Windows Taakplanner-taak `uitjes-agenda-refresh` draait **elke dag om 03:00** op `C:\dev\uitjesagenda` (alleen als `mrhva` is ingelogd;
een gemiste run wordt ingehaald zodra de laptop weer aan staat) en start `weekly_refresh.ps1`. Dat doet, in `run_weekly_refresh.py`:

```
alle scrape_*.py (parallel)  ->  plaatsentabel  ->  enrich_times.py (starttijden)  ->  events_db.py export  ->  gen_uitjes.py
->  check_alarms.py (alarm via GitHub-issue)  ->  git add / commit / push   (Cloudflare bouwt daarna zelf, ~30-60 s)
```

**Cloudflare draait zelf nooit de scrapers** — die draaien altijd lokaal. Staat de laptop uit, dan staat de site stil tot de volgende run.
Meer detail (volgorde, taakinstellingen, valkuilen): [ARCHITECTURE.md](ARCHITECTURE.md) §Wekelijkse refresh.

Twee dingen buiten de run: de **hertest van geblokkeerde bronnen** zit in `check_alarms.py` (1x per 28 dagen, `blocked_sources.txt`), en de
**Posthuis-agenda** wordt elke 2 weken door een geplande Claude-taak in Michiels Chrome ververst ([manual_refresh.md](manual_refresh.md)).

## Tests draaien

Na een wijziging aan ontdubbelen, tijden, plaatsnamen of de indeling:

```
python test_dedupe.py
python test_enrich_times.py
python test_clean_city.py
python test_classify.py
python test_check_alarms.py
```

Elk geeft exitcode 1 bij een mislukte test. Draai bij een nieuwe aggregator ook de verwijderde paren door (zie ARCHITECTURE.md §Nieuwe bron toevoegen).

## Zelf een keer handmatig draaien

Alleen scrapen + exporteren + genereren, zonder commit/push: `python run_weekly_refresh.py`. De volledige run zoals de Taakplanner hem draait (inclusief commit + push): `powershell.exe -NoProfile -ExecutionPolicy Bypass -File weekly_refresh.ps1`. Eén bron: `python scrape_<bron>.py --dry-run` (toont wat er zou komen) en daarna zonder `--dry-run`, gevolgd door `python events_db.py export` en `python gen_uitjes.py`. Controleer altijd eerst `git diff` / `git status` voordat je handmatig commit+pusht — dat is de live site.

## Als er iets misgaat

- **`gen_uitjes.py` corrupt na een edit**: bestand is ~661 regels; editors die op regel ~500 afkappen breken het. Altijd via `open().read()` → `str.replace()` → `open('w').write()`, en verifiëren met `ast.parse()` voor je commit.
- **`events_categorized.json` corrupt**: zelfde aanpak, verifiëren met `json.load()`.
- **Scraper geeft geen/rare data**: check `scraping_recipes.json` voor de laatst bekende werkende methode per bron (`render_type`, `scrape_code`, `last_verified`).
- **Git lock-bestanden vastgelopen** (`.git/index.lock`, `.git/HEAD.lock`): zie de "Git-quirks" sectie in ARCHITECTURE.md.

## Nieuwe bron of sportclub toevoegen

Stappenplan staat in ARCHITECTURE.md onder "Nieuwe bron toevoegen" / "Sport club toevoegen".

## Contact

Rechthebbenden / aanpassingen: chielemans@hotmail.com
