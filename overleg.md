# Overleg — UitjesAgenda

Werkdocument voor het plan-overleg: **alleen de nog openstaande keuzes** waar een besluit van Michiel voor nodig is.

**Structuur (aangescherpt 2026-11-29, Michiel)**: een punt dat is afgerond verdwijnt hier. De onderbouwing van het besluit staat dan
in `decisions.md` (op datum), de to-do in `plan.md`. Punt-nummers worden niet hergebruikt; code-comments en `decisions.md` verwijzen
nog op nummer naar afgeronde punten (bv. 'punt 13'): zoek dat nummer in `decisions.md`. De volledige oude tekst van overleg.md (inclusief het archief
van de punten 1-31) staat in git: `git show bf885a3:overleg.md`.

## Open vragen / te bespreken

### 20. Account-systeem (Supabase) verder trekken? — LATER (Michiel 2026-11-29)
- Supabase draait (Auth + `favorites`-tabel met RLS) voor Favorieten. Nog niet besloten: komt er ooit OAuth ('inloggen met Google'), en wordt het accountsysteem breder getrokken dan Favorieten (instellingen, of Admin, zie punt 11)? Open aanbeveling uit de advisor: 'Leaked Password Protection' in Supabase zelf aanzetten.

### 36. Musea zonder jaartal in de bron: jaar afleiden of overslaan? (nieuw 2026-11-30)
- Een paar musea noemen alleen 'vanaf 12 september' of 't/m 28 februari' zonder jaartal (Fries Scheepvaartmuseum Sneek, Museum Dr8888/museumdrachten.nl, Candlelight-concerten Natuurmuseum Fryslân, Museum Martena 'Menonitas'). De agenten hebben die overgeslagen omdat jij zei: jaar uit de bron halen, niet raden. Keuze: (a) overslaan (nu), (b) het jaar afleiden uit de eerstvolgende datum binnen 12 maanden met een duidelijke aantekening in de scraper, (c) per museum aan het museum vragen het jaartal erbij te zetten.

### 11. Admin-scherm — LATER (Michiel 2026-11-29; richting bepaald 2026-08-15, nog niet gebouwd)
- Scope: alleen een lokale/read-only weergave (scraper-status, event-aantallen per bron, laatste refresh), geen backend en geen bewerken via de site. Open: exacte inhoud en vormgeving, en hoe 'lokaal-only' technisch werkt (alleen localhost, een niet-gelinkte URL, of een los lokaal script). Supabase (punt 20) zou later een echte beheerdersweergave mogelijk maken; niet besloten.

### 6. Landelijke uitbreiding — LATER (Michiel 2026-11-29)
- Ambitie: de tool op termijn landelijk maken (nu vooral Noord-Nederland + landelijke podia). Nader te bepalen: schaal, of de scraper-architectuur dat aankan, prioritering t.o.v. de rest. Zie ook punt 13 (dezelfde 'hoe ver breiden we uit'-vraag, concreet voor Exposities).

## Status

Laatste sessie: 2026-11-29. Samenvatting en de actuele open lijst: `plan.md`. Sessie-voor-sessie-geschiedenis: `decisions.md` (op datum) en git.
