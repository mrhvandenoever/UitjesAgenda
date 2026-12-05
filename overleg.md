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

### 37. Museumgids: 'vandaag naar een museum — welke zijn er in de buurt, wat is er te zien, zijn ze open?' (nieuw 2026-12-01)
**Aanleiding.** Michiel: 'als ik denk "ik wil wel naar een museum vandaag", hoe vind ik dat dan makkelijk terug?' en 'het is ook fijn als je kan zien waar de vaste collectie uit bestaat; soms zit dat in de naam (Scheepvaartmuseum), soms niet'. Drie vragen dus: (1) welke musea zijn er in de buurt, (2) wat is er te zien, (3) zijn ze open.

**Wat er al is (gebouwd 2026-12-01, zie decisions.md).** Een knop 🏛️ Musea in de toolbar van Uitjes en Exposities (`musea.py`, 37 bronnen, 173 items). Hij lost alleen het *terugvinden* van events op. Hij beantwoordt de drie vragen **niet**, om drie redenen:
- De site toont alleen *events* (exposities, activiteiten). Een museum zonder lopende expositie of activiteit staat er niet op, ook al is het vandaag open.
- Er staan geen openingstijden en geen beschrijving van de vaste collectie in onze data.
- De museumlijst volgt de scrapers, niet de werkelijkheid: musea zonder agenda (Eise Eisinga Planetarium, Fries Verzetsmuseum, Woudagemaal, Museum Hoogeveen, MOCTA, Museum de Proefkolonie, Speelgoedmuseum Roden, Stedelijk Museum Coevorden) en tijdelijk gesloten musea (Museum aan de A, Veenpark, Borg Verhildersum, Musea Heiligerlee, Kollumer Museum, Museum de Wemme) ontbreken volledig, terwijl een gids ze juist zou moeten tonen (met 'gesloten tot ...').

**Voorstel: een aparte museumgids als eigen gegevensbestand, los van de events.** Eén rij per museum, handmatig/eenmalig samengesteld en onderhouden, met:
| veld | inhoud | bron |
|---|---|---|
| naam, plaats, provincie, lat/lon, website | basis | musea.py + geocoding |
| `collectie` | 2-3 zinnen: waar bestaat de vaste collectie uit ('keramiek uit Azië en Europa, Escher-werk; de Friese zilverschat'), plus thema-tags (kunst, geschiedenis, natuur, schepen, kinderen, oorlog, streekcultuur) | één keer per museum uit de eigen 'collectie'-pagina samengevat (eenmalig AI-gebruik, past bij decisions.md), door Michiel na te lopen |
| `open` | wekelijkse openingstijden (maandag t/m zondag), uitzonderingen (feestdagen, seizoen, 'gesloten van x tot y') | zie opties hieronder |
| `tags` | museumkaart ja/nee, kindvriendelijk, toegankelijkheid, binnen/buiten | museumsite |
| `gecontroleerd_op` | datum van de laatste controle + bron-url | bij elke wijziging |

**Hoe laat de site het zien?** Een museumlijst (nieuwe modus of een tab in Exposities), gesorteerd op afstand vanaf het adres uit het Waar-filter; per kaart: naam, afstand, 'open vandaag tot 17:00' of 'vandaag gesloten' of 'gesloten tot 1 april 2027', collectie in een korte regel, en daaronder de lopende expositie en de eerstvolgende activiteit uit onze events. Toggle 'Alleen nu open'. Voor 'wat is er te zien' combineert dit twee soorten: vast (collectie, uit het gegevensbestand) en tijdelijk (exposities, uit de scrapers).

**Het lastigste punt: openingstijden.** Een museum dat de site als 'open' toont terwijl het dicht is, is erger dan niets tonen. Opties:
- **A. Alleen een link, geen tijden.** Elke kaart krijgt 'Openingstijden op de museumsite' met de directe link. Eerlijk, geen onderhoud, maar de vraag 'zijn ze open?' blijft handwerk. Kosten: klein (een uur).
- **B. Eenmalig invullen + steekproef (mijn voorstel).** De wekelijkse tijden en seizoensgrenzen eenmalig uit de museumsites halen (eenmalig AI-/handwerk, geen structurele AI) en in het gegevensbestand zetten; de bestaande maandelijkse steekproef (`coverage_sample.py`) uitbreiden met een controle van de pagina met openingstijden op wijziging (hash, zoals `page_cache.unchanged`); verandert de pagina, dan komt er een alarm 'openingstijden museum X mogelijk gewijzigd' en geeft de site tot nu toe 'volgens museumsite op <datum>'. Kosten: ca. een dag voor ca. 50 musea, daarna een paar minuten per alarm.
- **C. Automatisch scrapen van openingstijden.** Per museum een eigen scraper (schema.org `openingHoursSpecification` in JSON-LD waar het bestaat, anders HTML). Breekt bij elke sitewijziging en mag volgens de eigen regels geen AI per run. Alleen zinvol voor musea die JSON-LD hebben. Kosten: groot, kwetsbaar.
- **D. Externe bron.** OpenStreetMap heeft `opening_hours` per museum (open licentie, ODbL, gratis te lezen via Overpass; vaak verouderd). Google Places is betaald en de voorwaarden verbieden opslag: niet gebruiken. Eventueel OSM als *controle* naast B, niet als waarheid.

**Mijn aanbeveling:** B, met A als terugval per museum waar de tijden te ingewikkeld zijn (alleen op afspraak, wisselend per maand). 'Open vandaag' alleen tonen als de tijden minder dan ca. 90 dagen oud zijn gecontroleerd, anders 'controleer op de museumsite'. Tijden nooit raden.

**Beslissingen die ik van Michiel nodig heb:**
1. **Scope:** alleen de 37 musea die we al scrapen, of álle musea in Groningen, Drenthe en Friesland (naar schatting 100-150, inclusief de agenda-loze en gesloten musea hierboven)? Mijn voorstel: eerst de 37 + de ~14 hierboven genoemde (= wat we al onderzocht hebben), daarna uitbreiden.
2. **Waar in de site:** eigen modus 'Musea' naast Uitjes/Sport/Exposities, of een tab binnen Exposities? Mijn voorstel: eigen modus (de vragen zijn anders dan bij een uitje: afstand en open-nu staan voorop, niet de datum).
3. **Openingstijden:** optie A, B, C of D (aanbeveling B)? En: hoe vers moeten ze zijn (90 dagen)?
4. **Collectietekst:** wil je de samenvattingen van de vaste collectie zelf nalopen (aanbevolen, het zijn feitelijke claims over een museum) of laat je ze op mijn eenmalige samenvatting staan?
5. **Eigen kenmerken:** welke tags zijn nuttig voor jou (Museumkaart, kinderen, regenproof, rolstoel, honden toegestaan)?
6. **Vaste collectie zonder website-tekst:** voor musea die niets over hun collectie zeggen (kleine streekmusea) schrijf ik niets; de kaart toont dan alleen 'geen collectiebeschrijving beschikbaar'. Akkoord?

**Wat ik zonder jouw antwoord niet doe:** bouwen van het gegevensbestand, het scrapen van openingstijden, of een nieuwe modus. De knop 🏛️ Musea staat er al en is los daarvan bruikbaar.

### 38. Quarantaine na één slechte nacht is te streng (nieuw 2026-12-06)
- **Wat er gebeurde (nachtlog 2-5 december):** `scrape_kampwesterbork.py` kreeg 2 december 03:08 tweemaal HTTP 404 en werd hernoemd; `scrape_machinefabriek.py` kreeg 5 december tweemaal een time-out (podiuminfo.nl) en werd hernoemd; Tivoli geeft elke nacht (1, 3, 4, 5 december) een 403 terwijl dezelfde aanvraag overdag werkt. Beide hernoemde scrapers werkten bij een dry-run overdag zonder fouten en zijn teruggezet. Eén tijdelijke fout laat een bron dus dagenlang uit de agenda vallen (Kamp Westerbork vier nachten) en geeft een alarmmail.
- **Voorstel:** een scraper pas hernoemen na **twee opeenvolgende nachten** met een harde fout; de eerste nacht alleen een alarm 'FOUT (1e nacht)' zonder rename. Onderhoud: een klein bestand met de datum van de laatste harde fout per scraper. Dit verandert de afspraak uit overleg 24 (herkansing na 20 s binnen dezelfde nacht blijft).
- **Tivoli 403 's nachts:** sinds 2026-12-06 print de scraper bij een 403 een diagnoseregel (server, cf-ray, body-begin, tijdstip), zodat het nachtlog laat zien wat blokkeert. Niets wordt omzeild. Is het een bot-controle of tijdslot aan hun kant, dan is een latere starttijd voor alleen deze scraper het eerlijke alternatief (taakplanner-wijziging: alleen op jouw verzoek).
- **Vraag:** akkoord met 'twee nachten'? En mag ik de diagnose van Tivoli een paar nachten laten lopen voordat we iets aan de starttijd doen?

## Status

Laatste sessie: 2026-11-29. Samenvatting en de actuele open lijst: `plan.md`. Sessie-voor-sessie-geschiedenis: `decisions.md` (op datum) en git.
