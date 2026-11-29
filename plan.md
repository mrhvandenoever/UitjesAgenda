# Plan — wat staat er open

Levend document, **alleen wat nog open staat** (aangescherpt 2026-11-29, Michiel). Is iets af, dan wordt het vastgelegd in `decisions.md`
(en waar nodig `ARCHITECTURE.md` / `SCRAPERS.md`) en **verdwijnt het hier**. Keuzes waar Michiel iets over moet beslissen staan in `overleg.md`.
De volledige oude tekst (sessiesecties 2026-08 t/m 2026-11-28, ~170 afgevinkte punten) staat in git: `git show bf885a3:plan.md`.

## Laatste sessie: 2026-11-29
Gemeentelijke evenementenkalenders als bron (10 gemeenten), Uit Drachten (Iduna/De Lawei), ontdubbelen uitgebreid (omgekeerde titels, zelfde bron,
provincie, rangorde gemeten), maandelijkse hertest van geblokkeerde bronnen, Posthuis compleet + elke 2 weken een geplande Claude-taak
(`manual_refresh.md`), starttijden aangevuld (`enrich_times.py`: 69% -> 16% zonder tijd), EM2 TOP2000, plaatsnamen opgeschoond, indeling koren/Concertgebouw,
Oldambt uitgezocht, beleid scrapen/Chrome/Playwright/AI vastgelegd. Details: `decisions.md` 2026-11-29. Stand: 92/92 scrapers OK, geen alarmen, 4 testbestanden groen.

## Open

**Wacht op Michiel**
- [ ] Na 1 dec: is de geplande Posthuis-ververs gelukt? Klik in de app bij de taak (`posthuis-agenda-verversen`) één keer op 'Run now' om toestemmingen vooraf goed te keuren
- [ ] Kiezen welk museum in Drenthe/Friesland als eerste een scraper krijgt (overleg 13)
- [ ] Telling bekijken: Cloudflare-dashboard -> Workers & Pages -> uitjesagenda -> Metrics -> Web Analytics (aan sinds 2026-11-29; data na de eerstvolgende deployment). Je eigen bezoeken tellen mee
- [ ] **Betere routes uit het blind-experiment overnemen in productie** (elk een eigen kleine scraper, bewezen door de agent-uitvoer in de scratchpad): Hunebedcentrum (POST `mec_list_load_more`, nu maar 3 van 19), Rotown (volledige lijst + titels schoonmaken + Crawl-delay 10 naleven), De Nieuwe Kolk (hele maandketen i.p.v. 84 van 351; eerst kiezen of film/bieb meetellen), OntdekPoort (één verzoek `Programma_Items`), Uit Drachten (`/wp-json/tribe/events/v1/events`; spreekuren/taalcafé buiten de agenda houden), Vera (GET `admin-ajax.php?action=renderProgramme` zonder Playwright), Doornroosje (jaar uit de maandkop)
- [ ] Jaar bij evenementen > 12 maanden vooruit: scrapers met alleen dag+maand geven het verkeerde jaar (Doornroosje december 2027). Jaar uit de maandkop of JSON-LD halen waar de bron dat geeft
- [ ] Reparatietest van het blind-experiment (visie.md §4 stap 4) nog niet gedaan; kosten in euro's nog niet gemeten. Keuze voor Michiel in overleg 35
- [ ] Alarm voor spookrijen overwegen: een bron met >= 5 rijen die op D+1 zijn aangemaakt met datum D+365 (nu alleen afgedekt door `test_year_rollover.py` op de broncode)
- [ ] Eigen logboek van vier weken (n=1): per weekend noteren wat je koos en deed, en of het via de agenda kwam (visie.md §6)

**Ik kan oppakken**
- [ ] **Bioscopen als bron** (Michiel 2026-11-29: 'mooie toevoeging, goede categorie bij de uitjes'; een bioscoop is iets anders dan een eenmalige film in een dorpshuis): de categorie `film` bestaat nu (Film / Bioscoop, filterknop 🎬). Zoeken welke bioscopen in Groningen/Drenthe/Friesland/Overijssel scrapebaar zijn (bv. Pathé, Euroscoop/Kinepolis, Slieker Film, Cinema Winschoten via Visit Groningen); ontwerpvraag: één rij per film per dag met meerdere tijden i.p.v. elke voorstelling apart
- [ ] **Musea Drenthe/Friesland** (overleg 13): scrapers voor Museum Belvédère (Oranjewoud; datumbereiken staan in de tekst, bv. '9 October 2026 – 17 January 2027', paginas `/en/current/<zaal>/`), Drents Museum (pagina van 600 KB zonder JSON-LD of datum-patroon: waarschijnlijk Playwright/JSON-endpoint zoeken; zelfde Craft CMS als het Groninger Museum), Fries Museum, Museum Havezate Mensinge (Roden, 'Pronken met Porselein' t/m 2 mei 2027), Keramisch Museum Goedewaagen (Nieuw-Buinen), Museum Indruk (Meppel), Fries Scheepvaartmuseum (Sneek), Natuurmuseum Fryslân (Leeuwarden). `museum.nl` is geen bron (geen einddata)
- [ ] Alarm op een **gedeeltelijke lijst** (Hardenberg gaf 17 van 68 zonder alarm): per bron het verwachte aantal uit de pagina lezen ('pagina 1 van 18', 'N resultaten') en een dip-alarm op de mediaan van de afgelopen 30 dagen (let op: `drenthe.nl` deelt een bronnaam met drie scripts, gebruik het maximum per run-batch)
- [ ] **Status per event bewaren** (geannuleerd / uitverkocht / wachtlijst / kaarten): Posthuis toont het per event, we slaan nu geannuleerde events over en negeren de rest
- [ ] `scrape_uitdrachten.py`: `delete_stale()` heroverwegen (een verdwenen kaart kan een annulering zijn; nu wissen we met een 50%-rem), zie visie.md §5
- [ ] Uit Drachten: John Corabi staat op 2 én 3 dec (de bron meldt beide; niet geraden); 'Evil Invaders' op 14, 20 en 27 feb en 5 mrt: tourdata van andere zalen onder Iduna? nagaan
- [ ] Resterende events zonder tijd (komende week 16%): friesland.nl/drenthe.nl markten en hele-dag-events, vera 16, forum.nl 14, grand theatre 13: per bron nagaan of de detailpagina toch een tijd heeft
- [ ] Volledigheidssteekproef maandelijks herhalen (`python coverage_sample.py`, trend in `coverage_log.md`); eerste nulmeting 2026-11-29: Eventbrite Groningen 5%, Visit Leeuwarden 59% (per laag lezen). Echte gaten om te onderzoeken: Leeuwarden-stadsevenementen, de expat-/gemeenschapslaag, Slieker Film (bioscoop)
- [ ] Gemeente-scrapers (10) hebben geen eigen unittests (testniveau 'ran'); bij een sitewijziging vangt de alarmcontrole dat
- [ ] Design-suggesties nog niet geprioriteerd met Michiel: zoekveld, datumfilter, filterbalk -> toolbar+popover, kleurstrategie, mobiele touch-targets, filterstate in URL/localStorage, sorteren voor Uitjes, aria-pressed/role=group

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
