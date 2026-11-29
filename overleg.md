# Overleg — UitjesAgenda

Werkdocument voor het plan-overleg: **alleen de nog openstaande keuzes** waar een besluit van Michiel voor nodig is.

**Structuur (aangescherpt 2026-11-29, Michiel)**: een punt dat is afgerond verdwijnt hier. De onderbouwing van het besluit staat dan
in `decisions.md` (op datum), de to-do in `plan.md`. Punt-nummers worden niet hergebruikt; code-comments en `decisions.md` verwijzen
nog op nummer naar afgeronde punten (bv. 'punt 13'): zoek dat nummer in `decisions.md`. De volledige oude tekst van overleg.md (inclusief het archief
van de punten 1-31) staat in git: `git show bf885a3:overleg.md`.

## Open vragen / te bespreken

### 35. Richting: BHAG en moonshots (nieuw 2026-11-29, `visie.md`)
- Voorstel BHAG 2036: voor elk adres in de vier noordelijke provincies beantwoordt UitjesAgenda 'wat kan ik de komende 48 uur doen?' met >= 90% van wat publiek te beleven is, binnen 24 uur actueel, zonder dat een mens scrapers onderhoudt. Drie moonshots: M1 bronnen die zichzelf ontsluiten/repareren, M2 één model van voorstelling x speeldata x zaal, M3 het donderdagvoorstel (proactief, gezin/groep). Spanningsvelden en een eerste experiment staan in `visie.md`. **Keuze voor Michiel:** (a) is dit de richting, (b) de twee nulmetingen doen (volledigheidssteekproef + telling aanzetten), (c) het 'blind nabouwen'-experiment voor M1 laten draaien? Het staat haaks op 'ga ik niet doen' bij punt 33 voor wat betreft geblokkeerde bronnen: zie §3 van `visie.md`.
- **Tegenlezing van OpenAI verwerkt in `visie.md` §5.** Extra keuze voor Michiel: BHAG als *aanbod* (mijn versie: >= 90% dekking, 24 uur, geen scraperonderhoud), als *uitkomst* (hare: gezelschappen die een gekozen uitje ook doen, aanbod als ondergrens) of de combinatie (mijn voorstel: combinatie, maar het aantal pas vastleggen na drie maanden meting). **Besloten door Michiel (2026-11-29): de combinatie-BHAG.** Context: hobbyproject, hij is ongeveer de enige gebruiker (visie.md §6); de concierge-test met 12 gezelschappen vervalt, vervangen door een eigen logboek van vier weken. Nulmetingen gestart: volledigheid (`coverage_log.md`) en telling (Cloudflare Web Analytics aan, eerste data na de eerstvolgende deployment). **Blind-nabouwexperiment gedraaid (visie.md §4):** streng 5 van 10 geslaagd, de rest faalt door een onvolledige productie-referentie; bijvangst was een echte fout (spookrijen een jaar vooruit, opgelost). **Nog open voor Michiel:** (a) de reparatietest (5 bronnen, HTML laten muteren, agent herstelt) ook doen? (b) de betere routes uit het experiment in productie overnemen (lijst in plan.md): alles, of alleen Hunebedcentrum, Rotown, De Nieuwe Kolk en Vera? (c) hoort film/bieb van De Nieuwe Kolk en spreekuur/taalcafé van Uit Drachten in de agenda?

### 20. Account-systeem (Supabase) verder trekken? — LATER (Michiel 2026-11-29)
- Supabase draait (Auth + `favorites`-tabel met RLS) voor Favorieten. Nog niet besloten: komt er ooit OAuth ('inloggen met Google'), en wordt het accountsysteem breder getrokken dan Favorieten (instellingen, of Admin, zie punt 11)? Open aanbeveling uit de advisor: 'Leaked Password Protection' in Supabase zelf aanzetten.

### 13. Exposities: Drenthe en Friesland apart zoeken (Michiel 2026-11-29: 'ja'; in uitvoering)
- Besloten: Drenthe- en Friesland-musea/galerieën apart zoeken en bijhouden wat gesloten is en heropent (lijst met stand: `plan.md` § Gesloten venues). Eerste ronde gedaan (zie `decisions.md` 2026-11-29): `museum.nl` is geen bruikbare bron (JSON-LD geeft alleen de start van de vaste opstelling, geen einddatum); per museum een eigen scraper is nodig (open taken in plan.md: Museum Belvédère, Drents Museum, Fries Museum, Museum Havezate Mensinge, Goedewaagen). **Open vraag voor Michiel:** welke musea wil je als eerste (Belvédère heeft datumbereiken in de tekst en is het makkelijkst)?

### 11. Admin-scherm — LATER (Michiel 2026-11-29; richting bepaald 2026-08-15, nog niet gebouwd)
- Scope: alleen een lokale/read-only weergave (scraper-status, event-aantallen per bron, laatste refresh), geen backend en geen bewerken via de site. Open: exacte inhoud en vormgeving, en hoe 'lokaal-only' technisch werkt (alleen localhost, een niet-gelinkte URL, of een los lokaal script). Supabase (punt 20) zou later een echte beheerdersweergave mogelijk maken; niet besloten.

### 6. Landelijke uitbreiding — LATER (Michiel 2026-11-29)
- Ambitie: de tool op termijn landelijk maken (nu vooral Noord-Nederland + landelijke podia). Nader te bepalen: schaal, of de scraper-architectuur dat aankan, prioritering t.o.v. de rest. Zie ook punt 13 (dezelfde 'hoe ver breiden we uit'-vraag, concreet voor Exposities).

## Status

Laatste sessie: 2026-11-29. Samenvatting en de actuele open lijst: `plan.md`. Sessie-voor-sessie-geschiedenis: `decisions.md` (op datum) en git.
