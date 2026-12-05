# Plan — wat staat er open

Levend document, **alleen wat nog open staat** (aangescherpt 2026-11-29, Michiel). Is iets af, dan wordt het vastgelegd in `decisions.md`
(en waar nodig `ARCHITECTURE.md` / `SCRAPERS.md`) en **verdwijnt het hier**. Keuzes waar Michiel iets over moet beslissen staan in `overleg.md`.
De volledige oude tekst (sessiesecties 2026-08 t/m 2026-11-28, ~170 afgevinkte punten) staat in git: `git show bf885a3:plan.md`.

## Laatste sessie: 2026-11-29 / 2026-11-30
Spookrijen (jaar+1) gevonden en opgelost, alarmen SPOOK/DIP, status per event (uitverkocht-badge), `delete_stale` (hernoemde events opruimen), 17+ scrapers zonder Playwright herbouwd (o.a. Paradiso 404 events, Concertgebouw, GelreDome, Effenaar, Princessehof), Expo Hal Assen, De Bonte Wever, 33 museumscrapers, alternatief voor De Doelen (Rotterdams Philharmonisch Orkest), jaar via weekdag bij aggregators, reparatietest 5/5. Details: `decisions.md` 2026-11-29 en 2026-11-30. Stand: 128 scrapers (127/128 in de laatste volledige run; Paradiso kwam in quarantaine door de 600 s-limiet en is hersteld met een tijdbudget), 9 testbestanden groen.

## Open

**Wacht op Michiel**
- [ ] Na 1 dec: is de geplande Posthuis-ververs gelukt? Klik in de app bij de taak (`posthuis-agenda-verversen`) één keer op 'Run now' om toestemmingen vooraf goed te keuren
- [ ] Telling bekijken: Cloudflare-dashboard -> Workers & Pages -> uitjesagenda -> Metrics -> Web Analytics (aan sinds 2026-11-29; data na de eerstvolgende deployment). Je eigen bezoeken tellen mee
- [ ] Eigen logboek van vier weken (n=1): per weekend noteren wat je koos en deed, en of het via de agenda kwam (visie.md §6)

**Ik kan oppakken**
- [ ] Musea die nog niet gescrapet zijn: heropening afwachten en dan bouwen (Museum aan de A, Veenpark, Museum Borg Verhildersum, Musea Heiligerlee, Kollumer Museum, Visserijmuseum Zoutkamp, Museum de Wemme); niet onderzocht: Arkmuseum Franeker, Museum De Tiid Bolsward, Tresoar, Kazemattenmuseum, Waddeneilanden-musea, Het Behouden Blik, Legio Museum (SSL-fout), Orvelte, Museum Collectie Brands, Smalspoormuseum
- [ ] **Tivoli 403 's nachts:** de diagnoseregel (tijd, headers, body) staat sinds 2026-12-06 in het nachtlog; lees na een paar nachten wat de 403 is en beslis dan (met Michiel) over een latere starttijd voor alleen Tivoli. Controleer ook of Kamp Westerbork en Machinefabriek weer meedraaien en of 'nacht 1 van 2' in het log voorkomt (`grep "nacht 1 van" refresh_log.txt`)
- [ ] **Museumgids (overleg 37):** vaste collectie ('wat is er te zien') en openingstijden ('zijn ze open'), ook voor musea zonder agenda of tijdelijk gesloten; wacht op Michiels keuzes (scope, modus, optie A-D voor openingstijden, collectietekst). De knop 🏛️ Musea is al klaar.
- [ ] Museumscrapers hebben geen unittests (testniveau 'ran'); de alarmen SPOOK/DIP/NUL vangen sitewijzigingen
- [ ] `delete_stale` ook voor de andere bronnen met een volledige lijst (nu 9): bij aggregators met meerdere scripts (drenthe.nl, friesland.nl, visitgroningen) eerst per script een eigen sleutel bedenken, en kijken hoeveel verouderde rijen er nog in de database staan (verhuisde of hernoemde evenementen)
- [ ] Paradiso: nog ~185 sitemap-id's te controleren (ongeveer 3 nachten, tijdbudget 400 s); daarna kijken of Luxtura (14 jan 2027, door RA genoemd) erin staat en of de run binnen de 600 s blijft
- [ ] Rotterdams Philharmonisch Orkest dekt alleen de eigen concerten in De Doelen; de rest van De Doelen blijft geblokkeerd (hertest maandelijks)
- [ ] Tivoli gaf 2 nachten op rij 403 om 02:00 (overdag wel 200) en Princessehof gaf 1 nacht 0: morgenochtend controleren; herhaalt het zich, dan een late herpoging voor bronnen die 's nachts 0 geven overwegen (planningswijziging: eerst vragen)
- [ ] **Bioscopen als bron** (Michiel 2026-11-29: 'mooie toevoeging, goede categorie bij de uitjes'; een bioscoop is iets anders dan een eenmalige film in een dorpshuis): de categorie `film` bestaat nu (Film / Bioscoop, filterknop 🎬). Zoeken welke bioscopen in Groningen/Drenthe/Friesland/Overijssel scrapebaar zijn (bv. Pathé, Euroscoop/Kinepolis, Slieker Film, Cinema Winschoten via Visit Groningen); ontwerpvraag: één rij per film per dag met meerdere tijden i.p.v. elke voorstelling apart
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
| GRID Grafisch Museum (Groningen) | heeft sinds 2023 geen eigen gebouw; toont in andere musea (nu 'Puin Hoop' in het Universiteitsmuseum t/m 31-1-2027) | n.v.t. | 2026-11-30 |
| Nederlands Stripmuseum (Groningen) | definitief gesloten sinds 2019 | geen; Storyworld (Forum) is de opvolger | 2026-11-30 |
| Veenpark (Barger-Compascuum) | dicht voor renovatie | medio 2027 | 2026-11-30 |
| Museum Borg Verhildersum (Leens) | seizoensmuseum, dicht | 1 april 2027 ('programma 2027 volgt') | 2026-11-30 |
| Musea Heiligerlee (Klokkengieterij, Slag bij Heiligerlee) | dicht; website had een verlopen certificaat | 1 april 2027 | 2026-11-30 |
| Kollumer Museum | dicht sinds 1 november 2026 | medio 2027, met een nieuwe expositie | 2026-11-30 |
| Museum De Sukerei (Friesland) | website heeft een certificaatprobleem; events alleen via friesland.nl | onbekend | 2026-11-30 |

**Ideeën / groter** (geen haast; keuzes in overleg.md; Michiel 2026-11-29: later)
- [ ] Admin-scherm (overleg 11), landelijke uitbreiding (overleg 6), accountsysteem breder (overleg 20)
- [ ] Gedeelde browser-instance voor Playwright (opstarttijd ~7 s per scraper) — laag
