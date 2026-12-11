# Overleg — UitjesAgenda

Werkdocument voor het plan-overleg: **alleen de nog openstaande keuzes** waar een besluit van Michiel voor nodig is.

**Structuur (aangescherpt 2026-11-29, Michiel)**: een punt dat is afgerond verdwijnt hier. De onderbouwing van het besluit staat dan
in `decisions.md` (op datum), de to-do in `plan.md`. Punt-nummers worden niet hergebruikt; code-comments en `decisions.md` verwijzen
nog op nummer naar afgeronde punten (bv. 'punt 13'): zoek dat nummer in `decisions.md`. De volledige oude tekst van overleg.md (inclusief het archief
van de punten 1-31) staat in git: `git show bf885a3:overleg.md`.

## Open vragen / te bespreken

### 20. Account-systeem (Supabase) verder trekken? — LATER (Michiel 2026-11-29)
- Supabase draait (Auth + `favorites`-tabel met RLS) voor Favorieten. Nog niet besloten: komt er ooit OAuth ('inloggen met Google'), en wordt het accountsysteem breder getrokken dan Favorieten (instellingen, of Admin, zie punt 11)? Open aanbeveling uit de advisor: 'Leaked Password Protection' in Supabase zelf aanzetten.

### 11. Admin-scherm — LATER (Michiel 2026-11-29; richting bepaald 2026-08-15, nog niet gebouwd)
- Scope: alleen een lokale/read-only weergave (scraper-status, event-aantallen per bron, laatste refresh), geen backend en geen bewerken via de site. Open: exacte inhoud en vormgeving, en hoe 'lokaal-only' technisch werkt (alleen localhost, een niet-gelinkte URL, of een los lokaal script). Supabase (punt 20) zou later een echte beheerdersweergave mogelijk maken; niet besloten.

### 6. Landelijke uitbreiding — LATER (Michiel 2026-11-29)
- Ambitie: de tool op termijn landelijk maken (nu vooral Noord-Nederland + landelijke podia). Nader te bepalen: schaal, of de scraper-architectuur dat aankan, prioritering t.o.v. de rest. Zie ook punt 13 (dezelfde 'hoe ver breiden we uit'-vraag, concreet voor Exposities).

### 37. Museumgids: extra musea (gebouwd 2026-12-07)
De modus Musea staat er (decisions.md 2026-12-07). Wat nog van jou nodig is:
1. ~~**Beschrijvingen lezen**~~ (goedgekeurd door Michiel 2026-12-07) (`musea.py`, veld `beschrijving`, 60 stuks; de 10 nieuwe van 2026-12-07 zijn nog niet gelezen): het zijn feitelijke claims over een museum, geschreven uit de site-teksten en algemene kennis. Klopt iets niet of mis je iets, zeg het dan.
2. **Ontbrekende tijden:** 6 musea zijn op 2026-12-07 ingevuld uit hun eigen site, GRID staat als gesloten en 8 zijn dicht tot heropening (zie decisions.md). Nog één zonder tijden: Museum Hoogeveen (alleen op afspraak, dus dat blijft zo). De Buitenplaats is gecorrigeerd (verkeerde site, Michiel gaf de juiste).
3. **Meer musea?** Nu 60. Nog niet in de gids: Musea Heiligerlee, Museum De Wemme (gesloten), de overige Amelander Musea, Schiermonnikoog en andere Wadden-musea. Het Arkmuseum is bewust weggelaten (varend schip, geen vaste plek; nu Rotterdam, vaardata onbekend).

### 39. BiosAgenda.nl als bron voor de bioscoopmodus (nieuw 2026-12-07)
De modus Bioscopen haalt het programma elke nacht bij BiosAgenda.nl (17 paginaverzoeken, eerlijke UA, 2 s pauze). Hun `robots.txt` staat dat toe (`Allow: /`), en hun Content-Signal zegt `search=yes, ai-train=no`; wij tonen alleen titel en tijd met een link terug. Het blijft een bron van een derde die dit niet voor ons doet. Keuzes:
1. **Zo laten** (mijn voorstel voor een hobbyproject), of een bericht aan BiosAgenda sturen om het te melden?
2. **Eigen scrapers per bioscoop** (Pathé, Kinepolis, Vue, Luxor, enz.) als je niet van BiosAgenda wilt afhangen: 25 sites, meer onderhoud.
3. **Ontbrekende zalen:** Cine Sneek is gesloten (31 mei 2026). Wel mogelijk: Filmhuis Sneek (elke dinsdag, eigen site) en Filmhuis Stiens (tweewekelijks). Wil je die erbij? Dan komen ze via een eigen scraper in de bioscopenmodus (ontwerp: twee bronnen in `bioscopen.json`). Franeker, Buinen en Schiermonnikoog: geen bioscoop of filmhuis gevonden.

### 41. TivoliVredenburg: 's nachts een Cloudflare-challenge (nieuw 2026-12-11)
Sinds 2026-11-30 haalt de nachtelijke run 0 events uit Tivoli: om 03:02 antwoordt Cloudflare met `cf-mitigated: challenge` ('Just a moment...'). Overdag geeft dezelfde aanvraag (eerlijke UA, geen trucs) gewoon `200`; met de hand gedraaid gaf dat 733 events. Ik omzeil niets en probeer niets anders dan een gewone aanvraag.
1. **Eigen starttijd voor alleen Tivoli** (mijn voorstel): een aparte taak in de taakplanner overdag, bijvoorbeeld 14:00, die `scrape_tivolivredenburg.py` draait en de uitkomst commit. Dat is een systeemwijziging, dus alleen op jouw uitdrukkelijke verzoek.
2. **Af en toe met de hand draaien** (zoals nu): Tivoli blijft dan tot de volgende keer op de laatste stand staan.
3. **Laten vallen** en alleen de bestaande rijen laten verlopen.

## Status

Laatste sessie: 2026-12-11. Samenvatting en de actuele open lijst: `plan.md`. Sessie-voor-sessie-geschiedenis: `decisions.md` (op datum) en git.
