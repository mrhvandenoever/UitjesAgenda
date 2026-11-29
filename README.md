# UitjesAgenda

Onafhankelijke evenementenagenda voor Noord-Nederland en omgeving. Toont uitjes (theater, muziek, expo, markten, ...), sportwedstrijden en wandelingen,
filterbaar op genre, bron, provincie en afstand.

**Live:** https://uitjesagenda.pages.dev

## Hoe het werkt

Elke nacht (03:00, Windows Taakplanner) draaien ~90 kleine scrapers (`scrape_<bron>.py`), vullen ontbrekende starttijden aan, ontdubbelen over bronnen heen en
genereren `index.html`; daarna commit + push, en Cloudflare Pages bouwt automatisch bij elke push naar `main`. Cloudflare draait de scrapers zelf nooit.
Bronnen achter een bot-controle worden niet omzeild: de Posthuis-agenda wordt elke 2 weken door een Claude-sessie in Michiels eigen Chrome gelezen.

## Bestanden

- `gen_uitjes.py` — HTML-generator (leest JSON, schrijft index.html); nooit met een tool bewerken die grote bestanden afkapt, zie `CLAUDE.md`
- `events_db.py` / `events.db` — SQLite met alle events, ontdubbelen en export; `events_categorized.json` — de export (brondata voor de generator)
- `scrape_*.py` — één script per bron; `run_weekly_refresh.py` + `weekly_refresh.ps1` — de nachtelijke run; `check_alarms.py` — alarm via GitHub-issue
- `enrich_times.py`, `build_plaatsen.py`, `add_manual_events.py` — starttijden aanvullen, plaatsentabel/-opschoning, handmatig gelezen events toevoegen
- `blocked_sources.txt` — bronnen achter een bot-controle (maandelijkse hertest); `manual_refresh.md` — procedure voor de Chrome-ververs; `coverage_sample.py` / `coverage_log.md` — volledigheidssteekproef; `supabase/telling.sql` + `telling_overzicht.py` — anonieme telling (nog niet actief)
- `test_*.py` — regressietests (ontdubbelen, tijden, plaatsnamen, indeling)
- `scraping_recipes.json` — scraping-methode per bron

## Documentatie

`CLAUDE.md` (werkwijze) · `plan.md` (wat staat open) · `overleg.md` (keuzes voor Michiel) · `decisions.md` (besluiten en hun waarom) ·
`ARCHITECTURE.md` (techniek) · `SCRAPERS.md` (status per bron) · `onboarding.md` (overnemen/meedraaien) · `visie.md` (BHAG en moonshots)

## Contact

Rechthebbenden / aanpassingen: chielemans@hotmail.com
