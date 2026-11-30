# Plan — wat staat er open

Levend document, **alleen wat nog open staat** (aangescherpt 2026-11-29, Michiel). Is iets af, dan wordt het vastgelegd in `decisions.md`
(en waar nodig `ARCHITECTURE.md` / `SCRAPERS.md`) en **verdwijnt het hier**. Keuzes waar Michiel iets over moet beslissen staan in `overleg.md`.
De volledige oude tekst (sessiesecties 2026-08 t/m 2026-11-28, ~170 afgevinkte punten) staat in git: `git show bf885a3:plan.md`.

## Laatste sessie: 2026-11-29
Gemeentelijke evenementenkalenders (10 gemeenten), Uit Drachten, ontdubbelen uitgebreid, enrich_times (69% -> 16% zonder tijd), Posthuis elke 2 weken, Supabase hervat + alarm, Cloudflare-telling,
`visie.md` (BHAG, moonshots), **blind-nabouwexperiment** (5/10 streng, rest door onvolledige referentie), **reparatietest 5/5**, **fout gevonden en opgelost: 248 spookrijen een jaar vooruit** (`test_year_rollover.py`),
Vera/Doornroosje/OntdekPoort/Hunebedcentrum/De Nieuwe Kolk herbouwd. Details: `decisions.md` 2026-11-29. Stand: 93/93 scrapers OK, geen alarmen, 6 testbestanden groen.

## Open

**Wacht op Michiel**
- [ ] Na 1 dec: is de geplande Posthuis-ververs gelukt? Klik in de app bij de taak (`posthuis-agenda-verversen`) één keer op 'Run now' om toestemmingen vooraf goed te keuren
- [ ] Kiezen welk museum in Drenthe/Friesland als eerste een scraper krijgt (overleg 13)
- [ ] Telling bekijken: Cloudflare-dashboard -> Workers & Pages -> uitjesagenda -> Metrics -> Web Analytics (aan sinds 2026-11-29; data na de eerstvolgende deployment). Je eigen bezoeken tellen mee
- [ ] Eigen logboek van vier weken (n=1): per weekend noteren wat je koos en deed, en of het via de agenda kwam (visie.md §6)

**Ik kan oppakken**
- [ ] Jaar bij dag+maand-bronnen die het jaar nog raden: Paradiso, Concertgebouw, Grand Theatre, Visit Groningen, Drenthe/Friesland (een evenement > 12 maanden vooruit krijgt daar het verkeerde jaar). Neushoorn, Koornbeurs, Vera, Doornroosje, OntdekPoort zijn omgebouwd
- [ ] Concertgebouw: de server-gerenderde lijst mist 24 echte concerten (zie decisions.md 2026-11-29 nacht); uitzoeken waarom (vereist de browserlijst een extra filter, of een andere route) en dan pas Playwright vervangen. Productie laat ook nog verplaatste en geannuleerde concerten staan (Ben Folds 29 nov is verplaatst naar 2028): de status staat in de voettekst van de kaart
- [ ] Derde blind-experiment op de resterende Playwright-scrapers (Effenaar, GelreDome, Princessehof, De Doelen, In Natura); dit keer altijd de verschillen met productie per stuk nalopen
- [ ] Tivoli gaf 2 nachten op rij 403 om 02:00 (overdag wel 200) en Princessehof gaf 1 nacht 0: morgenochtend controleren; herhaalt het zich, dan een late herpoging voor bronnen die 's nachts 0 geven overwegen (planningswijziging: eerst vragen)
- [ ] **Bioscopen als bron** (Michiel 2026-11-29: 'mooie toevoeging, goede categorie bij de uitjes'; een bioscoop is iets anders dan een eenmalige film in een dorpshuis): de categorie `film` bestaat nu (Film / Bioscoop, filterknop 🎬). Zoeken welke bioscopen in Groningen/Drenthe/Friesland/Overijssel scrapebaar zijn (bv. Pathé, Euroscoop/Kinepolis, Slieker Film, Cinema Winschoten via Visit Groningen); ontwerpvraag: één rij per film per dag met meerdere tijden i.p.v. elke voorstelling apart
- [ ] **Musea Drenthe/Friesland** (overleg 13): scrapers voor Museum Belvédère (Oranjewoud; datumbereiken staan in de tekst, bv. '9 October 2026 – 17 January 2027', paginas `/en/current/<zaal>/`), Drents Museum (pagina van 600 KB zonder JSON-LD of datum-patroon: waarschijnlijk Playwright/JSON-endpoint zoeken; zelfde Craft CMS als het Groninger Museum), Fries Museum, Museum Havezate Mensinge (Roden, 'Pronken met Porselein' t/m 2 mei 2027), Keramisch Museum Goedewaagen (Nieuw-Buinen), Museum Indruk (Meppel), Fries Scheepvaartmuseum (Sneek), Natuurmuseum Fryslân (Leeuwarden). `museum.nl` is geen bron (geen einddata)
- [ ] Bioscoop-overzicht bouwen (Michiel 2026-11-29: 'later'): eigen weergave voor het gewone filmprogramma van bioscopen, los van de uitjes; hoort bij 'Bioscopen als bron' hierboven. De Nieuwe Kolk neemt nu alleen eenmalige films mee
- [ ] Uit Drachten: John Corabi staat op 2 én 3 dec (de bron meldt beide; niet geraden); 'Evil Invaders' op 14, 20 en 27 feb en 5 mrt: tourdata van andere zalen onder Iduna? nagaan
- [ ] Resterende events zonder tijd (15% van de komende 60 dagen; onderzocht, zie decisions.md 2026-11-29 autonoom): nog te doen is Ahoy (scraper laat de tijd weg, geen url) en per bron nagaan of de lijstpagina een tijd heeft
- [ ] De maandelijkse volledigheidssteekproef draait vanzelf; de uitkomst in `coverage_log.md` lezen (per laag) en echte gaten onderzoeken: Leeuwarden-stadsevenementen, de expat-/gemeenschapslaag, Slieker Film
- [ ] Kleurstrategie van de site (smaakkwestie; de rest van de design-suggesties bleek al gebouwd)
- [ ] Gemeente-scrapers (10) hebben geen eigen unittests (testniveau 'ran'); bij een sitewijziging vangt de alarmcontrole dat

**Wachten op de tijd**
- [ ] Maandelijkse hertest geblokkeerde bronnen draait zelf (`HERTEST:`-alarm): De Doelen, Paard, Lawei, Posthuis (eigen site), 10 gemeenten (Assen, Borne, Coevorden, Dalfsen, Emmen, Enschede, Losser, Raalte, Zwolle, Oldambt). De overige ~55 gemeenten hebben geen publieke kalender; opnieuw proberen bij een hertest. Laatste volledige hertest: 2026-11-29 (alle 14 nog 403)
- [ ] Hullabaloo 2027 en Summer Stage (Stadspark Groningen): line-up nog niet gepubliceerd; blijf volgen (Michiel 2026-11-29), eigen bron zoeken zodra bekend, revisit zomer 2027
- [ ] Lycurgus/Sudosa/Friso: tweede seizoenshelft volleybal nog niet gepubliceerd (herscrapen loopt vanzelf mee)

**Gesloten venues — heropening volgen** (Michiel 2026-11-29: 'hou bij wat gesloten is en heropend wordt'; bijwerken bij elke controle, datum erbij)

| Venue | Stand | Verwacht | Bron / gecontroleerd |
|---|---|---|---|
| Museum aan de A (Groningen, voorheen Noordelijk Scheepvaartmuseum) | dicht voor verbouwing | heropent medio 2027 | museumaandea.nl, 2026-08-17 |
| Museum Belvédère (Oranjewoud) | open; uitbreiding 'De Voltooiing' gepland | bouw vanaf begin/midden 2027 (afhankelijk van financiering), openingstentoonstelling najaar 2027; zomer 2027 een Friese-kunstshow in Museum Heerenveen | museumbelvedere.nl, Volkskrant apr 2026; 2026-11-29 |
| Drents Museum (Assen) | open; collecties Archeologie, Geschiedenis van Drenthe en Hedendaags Realisme tijdelijk niet te zien | nieuwe presentatie 'Geschiedenis van Drenthe' in voorbereiding, geen datum | drentsmuseum.nl, 2026-11-29 (let op: de zoekresultaten waren gedeeltelijk van agenda-sites; datum nog bevestigen bij het museum) |
| GRID Grafisch Museum (Groningen) | (tijdelijk?) gesloten | onbekend | 2026-08-21 |

**Ideeën / groter** (geen haast; keuzes in overleg.md; Michiel 2026-11-29: later)
- [ ] Admin-scherm (overleg 11), landelijke uitbreiding (overleg 6), accountsysteem breder (overleg 20)
- [ ] Gedeelde browser-instance voor Playwright (opstarttijd ~7 s per scraper) — laag
