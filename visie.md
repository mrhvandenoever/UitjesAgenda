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

**Uitkomst blind nabouwen (2026-11-29, 10 agenten, elk alleen een URL + regels; niets in productie of `events.db` aangeraakt):**

| bron | productie | agent | recall | precisie | oordeel |
|---|---|---|---|---|---|
| gem_hardenberg | 66 | 66 | 100% | 100% | slaagt |
| OntdekPoort | 181 | 189 | 98% | 100% | slaagt (1 verzoek: `Programma_Items` in de pagina) |
| Kielzog | 162 | 156 | 93% | 100% | slaagt (3 geannuleerd weggelaten) |
| Simplon | 55 | 53 | 96% | 98% | slaagt |
| Doornroosje | 208 | 178 | 98% | 98% | slaagt; agent had het jaar **beter** dan productie (zie hieronder) |
| Vera | 118 | 58 | 49% | 100% | referentie bevatte 61 spookrijen (zie hieronder); tegen de site: 58/58 |
| Hunebedcentrum | 3 | 19 | 100% | 15% | productie mist 16 (laadt maar 12 voorkomens); agent compleet |
| Rotown | 83 | 102 | 97% | 71% | 3 steekproeven van de 'extra' bestaan echt; productie heeft vervuilde titels |
| De Nieuwe Kolk | 84 | 351 | 98% | 23% | extra's zijn echt, maar scope (theater + film + bieb) is groter dan productie |
| Uit Drachten | 128 | 227 | 99% | 79% | extra's zijn echt, maar deels geen uitjes (spreekuren, taalcafé): scope, geen fout |

- **Streng gemeten** (de criteria hierboven, productie als maatstaf): **5 van 10** halen recall >= 90% en precisie >= 95%. **Criterium niet gehaald.** De andere vijf falen allemaal doordat de *referentie* (productie) onvolledig, vervuild of smaller is, niet doordat de agent iets miste; dat is mijn lezing en ik heb er per bron een steekproef van 3 op gedaan (rotown, denieuwekolk, uitdrachten: alle 9 bestaan), niet alles nagekeken.
- **Totaal recall** over alle bronnen: 1005/1088 (92%), inclusief de 61 Vera-spoken in de noemer.
- **Kosten/tijd:** 80 tot 113 duizend tokens per bron, 1 tot 8 minuten. Een bedrag in euro's heb ik niet gemeten, dus het criterium '< 1 euro' is **niet getoetst**.
- **Reparatietest (stap 4), gedaan 2026-11-29:** 5 van 5 bronnen hersteld met uitvoer gelijk aan de vorige goede run (criterium >= 3 van 5 gehaald), 30 tot 40 seconden en 78 tot 85 duizend tokens per bron. **Voorbehoud:** de mutaties zijn door mij gemaakt en eenvoudig (hernoemde klassen, id's en JSON-sleutels, `Event` -> `MusicEvent`); de agent zag de kapotte scraper (afwijking van 'zonder de oude code te zien'); alleen opgeslagen antwoorden, niet live. Het bewijst dat een agent een kleine, mechanische sitewijziging kan herstellen, niet dat hij een herontwerp aankan. Details in `decisions.md` 2026-11-29 (avond).
- **Gevolg voor M1:** de bouw- en reparatietest samen zijn een eerste ondersteuning dat bronnen met gestructureerde of server-gerenderde data zonder menselijke code te ontsluiten zijn; de betere routes zijn voor vijf productie-scrapers overgenomen.
- **Belangrijkste bijvangst: het experiment vond een echte productiefout.** Zie `decisions.md` 2026-11-29 'Spookrijen'.

**Twee gratis nulmetingen ernaast (30 minuten elk)** zonder welke de BHAG een gok blijft:
- **Volledigheidssteekproef**: neem 30 events van één weekend uit lokale krant en affiches van één regio en tel hoeveel er in de agenda staan. Dat is het eerste echte getal voor doel 1.
- **Telling aanzetten** (Cloudflare Web Analytics, geen cookies) en twee weken laten lopen: wordt de site gebruikt, en welke filters?

## 5. Tegenlezing (OpenAI, 2026-11-29) en wat ik ervan overneem

De tegenlezing herformuleert de BHAG naar **uitkomst** (huishoudens die een gekozen uitje ook echt doen, bevestigd achteraf, plus een test of iemand binnen twee minuten
een passende optie vindt) en houdt mijn aanbodcijfers als ondergrens. Haar feiten kloppen met onze data (7.411 events, 511 van 609 met tijd, 44 prijsvelden, 51 van 68 gemist bij Hardenberg,
vijf weken stilstand).

**Overnemen (beter dan mijn eerste versie):**
1. **Uitkomst boven catalogus.** Mijn BHAG mat het aanbod, niet of iemand er iets aan heeft. Voorstel: de uitkomstmaat erbij (gezelschappen die een gekozen uitje bevestigen), het aanbod als ondergrens.
2. **Steekproef uitsplitsen** naar provincie, stad/dorp en type aanbieder, zodat een volle theateragenda een blinde vlek bij dorpshuizen niet verhult.
3. **Bronwaarnemingen bewaren, samenvoegen omkeerbaar** (M2): een verdwenen bronkaart kan annulering of publicatiewijziging zijn. Let op: mijn eigen `scrape_uitdrachten.py` heeft `delete_stale()`, precies het patroon dat hier wordt gewaarschuwd. Het heeft een 50%-rem, maar wist wel. Heroverwegen zodra M2 start.
4. **Een gedeeltelijke lijst ziet er gezond uit** (Hardenberg gaf 17 van 68 en geen alarm). `NUL` en `STIL` vangen dat niet; nodig zijn een verwacht aantal uit de pagina ('pagina 1 van 18', 'N resultaten') en een dip-alarm.
5. **Eind-tot-eind-controle van de belofte 'binnen 24 uur'**: de site stond vijf weken stil terwijl elke push slaagde. **Gebouwd (2026-11-29): `LIVE:`-alarm** in `check_alarms.py` (leest de stempel 'Bijgewerkt: ...' van de live pagina; alarm bij > 36 uur; geen alarm bij een netwerkfout); 7 tests in `test_check_alarms.py`.
6. **Status is data die we nu weggooien**: Posthuis toont per event 'geannuleerd', 'uitverkocht', 'wachtlijst', 'kaarten'; we slaan geannuleerde events over en negeren de rest. Een `status`-veld is de basis voor 'bijsturen bij een annulering'.
7. **Een test van de vraag, niet alleen van de techniek** (concierge-test).

**Betwisten of aanvullen:**
- **100.000 huishoudens per jaar is gekozen zonder nulmeting.** We weten niet of er nu 100 of 10.000 gebruikers zijn. Leg dat getal pas vast na drie maanden meting; begin met 'gezelschappen per maand die bevestigen'. Bevestiging achteraf is zelfrapportage met lage respons en dus een ondergrens; voeg een proxy toe (klik naar tickets of route).
- **De concierge-test heeft weinig bewijskracht**: 12 gezelschappen, drempels (8 van 12, +4, 6 van 12) zonder rekenkundige onderbouwing (een verschil van 4 op 12 komt bij 12 gezelschappen grofweg 1 keer op 10 door toeval voor, berekend bij een basiskans van 50%: een signaal, geen bewijs), weer en weekend als storende factoren, werving via Michiels netwerk. Hij toetst bovendien menselijke curatie, geen automatisering: een 'ja' bewijst niet dat een algoritme het kan met prijs bij 0,6% van de events. Waardevol als eerste vraagtoets, niet als beslisbewijs.
- **Mijn eigen experiment (blind nabouwen) toetst aanbod en schaal, niet vraag.** De twee zijn complementair, geen alternatief.
- **Ontbreekt in de tegenlezing:** het schaalrisico van een API voor derden (voorwaarden, databankenrecht; 'hobby' is dan niet genoeg) en de AI-kostenregel ('scripts eerst'); ze houdt wel terecht de runs deterministisch.

**Aanbevolen volgorde (goedkoopste test eerst):**
0. Nulmetingen nu: volledigheidssteekproef + telling aanzetten (30 min elk). Zonder verkeer test je de concierge-test met 12 kennissen van een product waar niemand komt.
1. Blind nabouwen (één dag, door mij): toets of het aanbod kan schalen.
2. Concierge-test zodra Michiel de gezelschappen heeft, met vooraf vastgelegde drempels en als signaal, niet als besluit.
3. Kleine, nu al zinvolle veiligheden uit de tegenlezing: `LIVE:`-alarm (klaar), dip-alarm en verwacht-aantal-controle, `status`-veld.

## 6. Context (Michiel, 2026-11-29): hobbyproject, Michiel is ongeveer de enige gebruiker

Dit verandert de lezing van alles hierboven:
- **De BHAG is een richting, geen plan.** '100.000 huishoudens' en '>= 90% dekking in 2036' zijn geen bedrijfsdoelen; ze dienen om keuzes te sturen. Het getal 100.000 is geschrapt tot er een nulmeting is; zinvolle mijlpalen zijn relatief ('meer dan vorige maand').
- **Waarde per moonshot voor één gebruiker:** M1 (bronnen die zichzelf ontsluiten/repareren) bespaart rechtstreeks Michiels tijd en is daarom het meest zinvol; M2 (één model per voorstelling) maakt de agenda correcter voor hemzelf; M3 (donderdagvoorstel) is dan een persoonlijk voorstel voor hem, met vrienden als bonus.
- **De concierge-test met 12 gezelschappen vervalt** (er zijn geen gezelschappen). Vervangen door een **eigen logboek van vier weken (n=1)**: per weekend noteren wat gekozen en gedaan is en of dat via de agenda kwam. Komen er vrienden op de site (zie de telling), dan kan de test later alsnog.
- **De telling staat aan** voor het geval dat er vrienden komen (Michiel 2026-11-29): Cloudflare Web Analytics op het Pages-project, cookieloos, geen code in de repo; eigen bezoeken tellen mee en er zijn geen eigen gebeurtenissen (zie decisions.md). Een eerdere eigen Supabase-telling is weer verwijderd.
- **Volledigheid is de enige maat die nu al zin heeft en meteen werkt**: `coverage_sample.py` / `coverage_log.md`.
