# UitjesAgenda: BHAG en moonshots (2026-11-29)

Uitgangspunt is wat de eigen docs en data van vandaag zeggen, geen marktplaatje.

## Vertrekpunt in cijfers

- ~7.400 toekomstige events uit 85 bronnen (93 scrapers), ~73 per dag. Eén beheerder, één laptop (taak 03:00, 'Interactive only').
- Wat de agenda per event weet (toekomstige events, `events.db`, 2026-11-29): prijs **0,6%**, afbeelding **1%**, beschrijving **14%**, plaats **40%** (venue 69%), coördinaten **1%** (afstand komt uit tabellen), starttijd **53%** van alle toekomstige events (voor de komende week sinds vandaag 84%, daarvoor 31%, dankzij `enrich_times.py`).
- **Geen gebruiksmeting**: in de gegenereerde pagina zit geen analytics. We weten niet of, door wie en hoe de site wordt gebruikt.
- Dezelfde wortel achter veel van het werk van vandaag: een event is een rij met sleutel (titel, datum). Er is geen begrip van voorstelling, zaal, artiest of reeks. Gevolgen: 363 heuristische ontdubbelingen (28 testgevallen), 2.525 events kregen alleen via een zaalterugval 'Pop / Rock' (ruim 300 onterecht), een expositie stond als tien losse dagen, en drie keer bleek een '403'-notitie verouderd.
- 14 bronnen achter een bot-controle (niet omzeild), 10 gemeenten idem, een tweewekelijkse handmatige Chrome-ververs voor het Posthuis.

## 1. BHAG (2036)

**Voor elk adres in Groningen, Friesland, Drenthe en Overijssel beantwoordt UitjesAgenda 'wat kan ik de komende 48 uur doen?' met ≥ 90% van wat er publiek te beleven is, van dorpshuis tot stadion, binnen 24 uur actueel, en geen mens onderhoudt nog scrapers.**

Het verschil met nu: het product is niet een lijst maar een beantwoorde vraag, en de dataset is infrastructuur waar anderen op kunnen leunen.

Meetbaar:
1. **Volledigheid ≥ 90%**: maandelijkse blinde steekproef van 50 events uit onafhankelijke bronnen (lokale krant, affiches, gemeenteagenda's) die in de agenda moeten staan. *Nulmeting bestaat niet; zie §4.*
2. **Versheid**: wijziging bij de bron staat binnen 24 uur in de agenda.
3. **Compleetheid per event**: starttijd, geocodeerde plaats, prijs en afbeelding bij ≥ 90% (nu 53 / 40 / 0,6 / 1%).
4. **Onderhoud**: ≤ 1 uur mens per week voor álle bronnen samen (nu: alarmen, maandelijkse hertest, 2-wekelijkse Chrome-ververs, een sessie per sitewijziging).
5. **Open laag**: ≥ 3 externe partijen (VVV, regionale media, gemeenten) halen data via een feed/API.

## 2. Moonshots (3 tot 5 jaar)

Ze bouwen op elkaar: M1 is de schaal, M2 de kwaliteit, M3 het product.

### M1. Bronnen die zichzelf ontsluiten en repareren
- **Doorbraak**: een 'bronnencompiler'. URL in, binnen minuten een geteste scraper uit: eerst detectie van JSON-LD/API/server-HTML, een model schrijft alleen de regels die nog ontbreken, met een golden fixture en een verwacht aantal. Bij een alarm stelt een reparatie-agent een patch voor (PR, jij keurt goed). AI-kosten alleen bij onboarding en reparatie, nooit per run.
- **Waarom nu onlogisch**: 93 handgeschreven bestanden met eigen regexen en **geen parsertests of fixtures** (testniveau 'ran'); de 10 gemeente-scrapers komen uit een generator die niet in de repo staat; detectie van een kapotte bron is 'NUL/STIL'-alarm; kennis veroudert (drie keer een foute '403').
- **Bewijs dat het kan**: `enrich_times.py` haalde 296 tijden uit 400 detailpagina's met één generieke JSON-LD-regel (74%), plus per-bron-regels voor 8 bronnen. Van de 17 bereikbare bronnen in mijn steekproef had 11 JSON-LD `startDate` op de detailpagina (niet representatief: alleen bronnen die tijd misten).
- **Aannames die moeten kloppen**: (a) ≥ 60 tot 70% van nieuwe bronnen heeft JSON-LD, API of nette server-HTML; (b) onboarding < € 1 en < 15 min; (c) de lange staart (dorpshuis, kerk, club) staat überhaupt scrapebaar online: grote onzekerheid, veel staat op sociale media (ommuurd, en daar omzeilen we niets); (d) uitlegbaarheid blijft overeind bij 10x zoveel bronnen.

### M2. Eén model van wat er gebeurt: voorstelling x speeldata x zaal
- **Doorbraak**: events niet langer als rij maar als Voorstelling (productie/act/reeks) met Speeldata bij een Zaal. Ontdubbelen wordt identiteitsresolutie met een zekerheidsniveau (één kaart, 'ook via'). Reeksen worden herkenbaar (Hopper Pubquiz maandelijks, expo met bereik, bioscoopprogramma), artiest/team volgbaar zonder titel-spelling-gedoe, en verrijking (prijs, afbeelding, beschrijving, geocode) per entiteit in plaats van per bron.
- **Waarom nu onlogisch**: `UNIQUE(title_norm, date)`; ontdubbelen is een stapel heuristieken met 'liever dubbel dan verloren'; indeling gaat op titelwoorden plus zaalterugval; het Posthuis verkoopt kaarten voor De Lawei; één concert staat onder drie titels; prijs is er bij 0,6%.
- **Aannames**: identiteit voorstelling+zaal is te bepalen met ≥ 99% precisie (een model mag helpen bij twijfelgevallen); bezoekers waarderen entiteitfuncties (volg een act, 'elke eerste woensdag'); prijs/afbeelding zijn te vinden zonder ticketshops te omzeilen (prijs staat vaak achter de shop).

### M3. Het donderdagvoorstel: proactief, voor gezin en groep
- **Doorbraak**: UitjesAgenda zoekt voor je. Huishoudprofiel (leeftijd kinderen, auto of niet, budget, afstand), weer (regen: plan B binnen) en eerdere keuzes; donderdagavond drie voorstellen per mail of WhatsApp, 'wie gaat mee' en een datumprikker voor groepen; leert van klik en skip.
- **Waarom nu onlogisch**: statische site zonder backend (alleen Supabase-Auth + favorieten); geen gebruiksdata; geen leeftijdsgeschiktheid, prijs 0,6%, beschrijving 14%; afstand hemelsbreed, geen reistijd.
- **Aannames**: mensen willen een duwtje en zoeken niet liever zelf; leeftijd/prijs/binnen-buiten zijn af te leiden uit data die er nu grotendeels niet is (hangt dus aan M2); gegevens over kinderen houd je klein en veilig (AVG, RLS in Supabase).

## 3. Spanningsvelden met huidige keuzes en werkwijze

| Aanname (waar vastgelegd) | Waar het schuurt | Wat loslaten of heroverwegen |
|---|---|---|
| **Statisch, geen backend** (`decisions.md` Architectuur; Admin, overleg 11) | M3 (pushes, groepen, profielen) | Alleen een dunne opt-in-laag via Supabase (bestaat al voor favorieten); anonieme bezoekers houden de statische site |
| **Eén klein scraper-bestand per bron, duplicatie is prima** (`decisions.md` 2026-08-10, `CLAUDE.md`) | M1 vraagt gedeelde extractors, fixtures en generatie | Bestand per bron blijft (veilig te editen), maar met een generieke JSON-LD-extractor, verplichte fixture per bron en generators in de repo. Deels al doorbroken (`enrich_times.py`) |
| **AI zo min mogelijk, nooit per run** (`CLAUDE.md`, Beleid 2026-11-29) | M1/M2 gebruiken AI bij onboarding, reparatie en twijfelgevallen | Past binnen 'scripts eerst' als AI alleen bouwtijd is, met een budget per bron en een rem |
| **Liever een dubbele rij dan een verloren event** (`decisions.md` 2026-11-29, `mistakes.md`) | M2 moet beslissen en samenvoegen | Van 'nooit fout samenvoegen' naar een gemeten foutmarge (≥ 99% precisie) met zichtbare 'ook via' en een undo |
| **Niet omzeilen; mail aan zalen: 'ga ik niet doen'** (overleg 33, `blocked_sources.txt`, `manual_refresh.md`) | ≥ 90% is niet haalbaar zonder medewerking: 14 geblokkeerde bronnen, 10 gemeenten, ~55 gemeenten zonder kalender, de sociale-media-staart | Kies: (a) de BHAG relativeren tot 'wat publiek scrapebaar is', (b) een lage-drempelroute (aanmeldformulier/ICS-drop, geen mailcampagne), of (c) de Chrome-assistent: schaalt niet (twee-wekelijks per bron, onbewaakt) |
| **Scrapen draait lokaal; één laptop, taak 'Interactive only'** (`ARCHITECTURE.md`, `onboarding.md`) | 'Binnen 24 uur' en 100+ bronnen met één single point of failure | Een kleine always-on host. De regel 'Cloudflare draait nooit scrapers' komt uit de sandbox-beperking, niet uit een principe |
| **Hobby, grijs gebied is uitlegbaar** (Beleid 2026-11-29) | Een API voor media/gemeenten verandert het risicoprofiel (voorwaarden, databankenrecht) | Per bron voorwaarden/robots vastleggen en een opt-out-route; 'hobby' is dan niet meer genoeg |
| **Afstand hemelsbreed** (overleg 16, geaccepteerd) | M3: 'binnen 30 minuten' | Reistijd voor de top-voorstellen, niet voor alle 7.400 events |
| **Geen meting** (niet besloten, gewoon afwezig) | Elk BHAG-cijfer is nu een gok | Privacyvriendelijke telling en een volledigheidssteekproef (zie §4) |

## 4. Eerste experiment (day-one)

**Te toetsen aanname**: een model kan een nieuwe bron zonder menselijke code ontsluiten én repareren (M1): de duurste en meest bepalende aanname, want M2 en M3 leunen op schaal en onderhoud.

**Blind nabouwen (één dag, niets in productie aangeraakt):**
1. Kies 10 bronnen met bekende goede uitvoer en verschillend type: Hunebedcentrum (JSON-LD), `gem_hardenberg` (HTML-tabel met paginering), OntdekPoort (Next.js-JSON), Visit Groningen (tegels), Vera (Playwright-scroll), Kielzog, Simplon, Uit Drachten, Doornroosje, Rotown.
2. Geef een agent alleen de URL, de regels (eerlijke UA, geen bot-controle, uitvoerschema) en laat hem in een **wegwerpmap** een scraper schrijven en dry-runnen. Niet in de repo, niet naar `events.db`, één pagina per bron per poging.
3. Vergelijk met wat de productiescraper nu levert (zelfde datumvenster): recall en precisie op (titel, datum), % met tijd en plaats, tijd tot werkende scraper, tokenkosten.
4. **Reparatietest**: sla van 5 bronnen vandaag de HTML op als fixture, wijzig die (klassenaam hernoemd, kolom verplaatst) en laat de agent herstellen zonder de oude code te zien.

**Succes**: ≥ 7 van de 10 bronnen met recall ≥ 90% en precisie ≥ 95%, elk binnen 15 minuten en < € 1; ≥ 3 van de 5 reparaties correct. **Falen** betekent dat M1 eerst gestructureerde bronnen vraagt (M2-kant) of zich beperkt tot bronnen met JSON-LD/API.

**Twee gratis nulmetingen ernaast (30 minuten elk)** zonder welke de BHAG een gok blijft:
- **Volledigheidssteekproef**: neem 30 events van één weekend uit lokale krant en affiches van één regio en tel hoeveel er in de agenda staan. Dat is het eerste echte getal voor doel 1.
- **Telling aanzetten** (Cloudflare Web Analytics, geen cookies) en twee weken laten lopen: wordt de site gebruikt, en welke filters?
