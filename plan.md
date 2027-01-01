# Plan — wat staat er open

Levend document, **alleen wat nog open staat** (aangescherpt 2026-11-29, Michiel). Is iets af, dan wordt het vastgelegd in `decisions.md`
(en waar nodig `ARCHITECTURE.md` / `SCRAPERS.md`) en **verdwijnt het hier**. Keuzes waar Michiel iets over moet beslissen staan in `overleg.md`.
De volledige oude tekst (sessiesecties 2026-08 t/m 2026-11-28, ~170 afgevinkte punten) staat in git: `git show bf885a3:plan.md`.

## Laatste sessie: 2026-12-01 t/m 2026-12-13
2026-12-31 en 2027-01-01: Gmail-alarmen nagelopen (Effenaar, Het Hogeland en De Fryske Marren herbouwd op gewijzigde sites, RTV Noord-kaart leeg na het seizoen, 013 was een uitschieter), theaterfestival.info als nieuwe bron (Festivalderaa e.a., Overijssel erbij) en Hongerige Wolf rechtgezet; zie decisions.md 2026-12-31 en 2027-01-01. Daarvoor:
Alarmen 11-13 dec nagelopen (Grand Café Zuidlaren herbouwd op nieuwe markup, Effenaar queryKey-lijst, Fries Scheepvaartmuseum zonder activiteitenblok), Tivoli-nachtblokkade opgelost (ontbrekende TLS-extensie in de eigen SSL-context; een losse dagtaak bleek na de fix overbodig en is weer verwijderd), museumdrachten (MOVE) op de alarm-negeerlijst (besluit Michiel 2026-12-13, was overleg 41). Daarvoor (2026-12-01 t/m 07): modus Musea (60 musea met beschrijving, afstand, sorteren en Nu open; `musea.py`, `test_musea.py`) en modus Bioscopen (25 bioscopen, programma per dag uit BiosAgenda.nl; `bioscopen.py`, `scrape_biosagenda.py`, `test_bioscopen.py`), beide in decisions.md 2026-12-07, quarantaine pas na twee nachten achter elkaar (`quarantine.py`, overleg 38 besloten), Kamp Westerbork en Machinefabriek teruggezet. Nog eerder (2026-11-29/30): spookrijen opgelost, alarmen SPOOK/DIP, `delete_stale`, 17+ scrapers zonder Playwright, Paradiso 404 events, Expo Hal Assen, De Bonte Wever, 33 museumscrapers, Rotterdams Philharmonisch Orkest als alternatief voor De Doelen. Details: `decisions.md`.

## Open

**Wacht op Michiel**
- [ ] `git rm -f fix_effenaar.py fix_gem_hethogeland.py fix_gem_defryskemarren.py fix_rtvnoord_kerstmarkten.py` (de sandbox kan ze niet verwijderen; de gerepareerde `scrape_*.py` staan ernaast) en daarna committen. Nachtelijke run van 2 jan nakijken op `effenaar`, `gem_hethogeland`, `gem_defryskemarren` en `theaterfestival` in `refresh_log.txt`
- [ ] Telling bekijken: Cloudflare-dashboard -> Workers & Pages -> uitjesagenda -> Metrics -> Web Analytics (aan sinds 2026-11-29; data na de eerstvolgende deployment). Je eigen bezoeken tellen mee
- [ ] Eigen logboek van vier weken (n=1): per weekend noteren wat je koos en deed, en of het via de agenda kwam (visie.md §6)

**Ik kan oppakken**
- [ ] Musea zonder agenda-scraper (alleen in de gids): heropening afwachten en dan bouwen (Museum aan de A, Veenpark, Museum Borg Verhildersum, Musea Heiligerlee, Kollumer Museum, Visserijmuseum Zoutkamp, Museum de Wemme). De 10 op 2026-12-07 toegevoegde musea (LEGiO, Het Behouden Blik, Collectie Brands, De Tiid, Tresoar, Kazemattenmuseum, Orvelte, 't Behouden Huys, Tromp's Huys, Sorgdrager) hebben ook geen scraper; Sorgdrager, Kazemattenmuseum en 't Behouden Huys: tijden na de kerstvakantie invullen. Industrieel Smalspoor Museum (Erica): tijdelijk gesloten (Michiel 2026-12-06); de eigen site smalspoorcentrum.nl wordt door Avast als gevaarlijk geblokkeerd, dus de gids linkt naar Wikipedia; later opnieuw nakijken en dan pas de eigen site gebruiken
- [ ] **Museumgids nalopen:** tijden van Museum Hoogeveen ontbreken (op afspraak; overleg 37); beschrijvingen zijn goedgekeurd door Michiel (2026-12-07); seizoenswissel april 2027: `gecontroleerd` en `uren_geldig_tot` nalopen (zie ARCHITECTURE.md §Modus Musea)
- [ ] Museumscrapers hebben geen unittests (testniveau 'ran'); de alarmen SPOOK/DIP/NUL vangen sitewijzigingen
- [ ] `delete_stale` ook voor de andere bronnen met een volledige lijst (nu 9): bij aggregators met meerdere scripts (drenthe.nl, friesland.nl, visitgroningen) eerst per script een eigen sleutel bedenken, en kijken hoeveel verouderde rijen er nog in de database staan (verhuisde of hernoemde evenementen)
- [ ] Paradiso: de sitemap is sinds 2026-12-05 helemaal gecontroleerd (0 id's over, ~414 events, run binnen de tijd). Luxtura (14 jan 2027, door RA genoemd) staat er niet in: op 14 jan staat alleen 'Qlas'. Waarschijnlijk geen publieke route voor dat event; laten liggen tenzij Michiel het mist
- [ ] Rotterdams Philharmonisch Orkest dekt alleen de eigen concerten in De Doelen; de rest van De Doelen blijft geblokkeerd (hertest maandelijks)
- [ ] **Bioscopen aanvullen:** Cine Sneek is gesloten (31 mei 2026), dus valt weg. Wel nog te bouwen: Filmhuis Sneek (elke dinsdag, eigen site `filmhuis-sneek.nl`, programmapagina's `/programma/<film>/`, tijdelijk in Poort) en Filmhuis Stiens (tweewekelijks maandagavond, MFC De Skalm, max 50 plaatsen); Franeker (Koornbeurs), Buinen en Schiermonnikoog niet gevonden of niet onderzocht. Ontwerpvraag: deze kleine zalen in `bioscopen.json` laten meekomen (twee bronnen) of als gewone events; wacht op overleg 39. Nachtelijke run met `scrape_biosagenda.py` nakijken (`refresh_log.txt`, regel 'biosagenda')
- [ ] Uit Drachten (uitdrachten.com) meldde onder Iduna tourdata van andere zalen; nagaan of dat ook voor andere zalen geldt (De Lawei, kleinere locaties): vergelijk een steekproef met de eigen sites
- [ ] Resterende events zonder tijd: gemeten 2026-12-07, 478 van 3369 (14,2%) in de komende 60 dagen. Per bron: friesland.nl 91 en drenthe.nl 76 (lijstpagina's zonder tijd; de detailpagina's hebben misschien een tijd: ~170 extra verzoeken, nog uit te zoeken), Ahoy 33 (oude rijen van de eenmalige import van 2026-07-05 met afwijkende titels; de Ticketmaster-scraper heeft de tijden wel; de rest vraagt Ahoy's eigen site, die JavaScript nodig heeft), Tivoli 24, visitgroningen 23, gemeentekalenders (hardenberg 22, heerenveen 17: vergunningenlijsten, de bron heeft geen tijden, niets aan te doen)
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
