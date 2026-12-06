# Plan — wat staat er open

Levend document, **alleen wat nog open staat** (aangescherpt 2026-11-29, Michiel). Is iets af, dan wordt het vastgelegd in `decisions.md`
(en waar nodig `ARCHITECTURE.md` / `SCRAPERS.md`) en **verdwijnt het hier**. Keuzes waar Michiel iets over moet beslissen staan in `overleg.md`.
De volledige oude tekst (sessiesecties 2026-08 t/m 2026-11-28, ~170 afgevinkte punten) staat in git: `git show bf885a3:plan.md`.

## Laatste sessie: 2026-12-01 t/m 2026-12-06
Knop 🏛️ Musea (`musea.py`, `test_musea.py`), museumgids uitgewerkt in overleg 37, Tivoli-scraper stopt netjes bij een 403 (nu ook met diagnoseregel), quarantaine pas na twee nachten achter elkaar (`quarantine.py`, overleg 38 besloten), Kamp Westerbork en Machinefabriek teruggezet. Daarvoor (2026-11-29/30): spookrijen opgelost, alarmen SPOOK/DIP, `delete_stale`, 17+ scrapers zonder Playwright, Paradiso 404 events, Expo Hal Assen, De Bonte Wever, 33 museumscrapers, Rotterdams Philharmonisch Orkest als alternatief voor De Doelen. Details: `decisions.md`.

## Voortgang nacht 6-7 december (Michiel slaapt; hervat-taak 07-12 04:35 `uitjesagenda-nachtwerk-hervatten`)
Opdracht Michiel: (1) nieuwe modus **Musea** tussen Exposities en Wandelingen/tochten: statische lijst uit `musea.py` (Museum-dataclass met beschrijving, link, coördinaten, **openingstijden**), filter op afstand/provincie, sorteren op afstand/naam, filter **Nu open** (op de dag zelf); de oude toolbar-knop 🏛️ Musea (data-museum) komt te vervallen. (2) daarna **Bioscopen**: knop na Wandelingen/tochten, vóór Favorieten (Favorieten altijd laatst); in kaart brengen welke bioscopen er zijn en welke films er draaien.
- **Musea-modus is af** (zie decisions.md 2026-12-07, getest en gecommit). Verder met Bioscopen.
- Bioscopen: inventaris via zoekopdrachten gedaan (Pathé Groningen/Leeuwarden, Kinepolis Groningen/Emmen, Vue Hoogezand/Hoogeveen, Smoky Stadskanaal, RKZbios, Forum, De Nieuwe Kolk, Astra Klazienaveen, Geliekvloers Buinen, Slieker Film, De Bios Drachten/Heerenveen, Cine Sneek, filmhuizen Stiens/Kollum/Schiermonnikoog/Winschoten De Klinker/Van Beresteyn Veendam); `biosagenda.nl` heeft per stad een server-gerenderde pagina met alle films en tijden (robots: Allow /; geen ai-train) en is de voorgestelde bron voor het programma.

## Open

**Wacht op Michiel**
- [ ] Na 1 dec: is de geplande Posthuis-ververs gelukt? Klik in de app bij de taak (`posthuis-agenda-verversen`) één keer op 'Run now' om toestemmingen vooraf goed te keuren
- [ ] Telling bekijken: Cloudflare-dashboard -> Workers & Pages -> uitjesagenda -> Metrics -> Web Analytics (aan sinds 2026-11-29; data na de eerstvolgende deployment). Je eigen bezoeken tellen mee
- [ ] Eigen logboek van vier weken (n=1): per weekend noteren wat je koos en deed, en of het via de agenda kwam (visie.md §6)

**Ik kan oppakken**
- [ ] Musea die nog niet gescrapet zijn: heropening afwachten en dan bouwen (Museum aan de A, Veenpark, Museum Borg Verhildersum, Musea Heiligerlee, Kollumer Museum, Visserijmuseum Zoutkamp, Museum de Wemme); niet onderzocht: Arkmuseum Franeker, Museum De Tiid Bolsward, Tresoar, Kazemattenmuseum, Waddeneilanden-musea, Het Behouden Blik, Legio Museum (SSL-fout), Orvelte, Museum Collectie Brands, Smalspoormuseum
- [ ] **Tivoli 403 's nachts:** de diagnoseregel (tijd, headers, body) staat sinds 2026-12-06 in het nachtlog; lees na een paar nachten wat de 403 is en beslis dan (met Michiel) over een latere starttijd voor alleen Tivoli. Controleer ook of Kamp Westerbork en Machinefabriek weer meedraaien en of 'nacht 1 van 2' in het log voorkomt (`grep "nacht 1 van" refresh_log.txt`)
- [ ] **Museumgids nalopen:** tijden van 17 musea ontbreken en de beschrijvingen zijn niet door Michiel gelezen (overleg 37); seizoenswissel april 2027: `gecontroleerd` en `uren_geldig_tot` nalopen (zie ARCHITECTURE.md §Modus Musea)
- [ ] Museumscrapers hebben geen unittests (testniveau 'ran'); de alarmen SPOOK/DIP/NUL vangen sitewijzigingen
- [ ] `delete_stale` ook voor de andere bronnen met een volledige lijst (nu 9): bij aggregators met meerdere scripts (drenthe.nl, friesland.nl, visitgroningen) eerst per script een eigen sleutel bedenken, en kijken hoeveel verouderde rijen er nog in de database staan (verhuisde of hernoemde evenementen)
- [ ] Paradiso: de sitemap is sinds 2026-12-05 helemaal gecontroleerd (0 id's over, ~414 events, run binnen de tijd). Luxtura (14 jan 2027, door RA genoemd) staat er niet in: op 14 jan staat alleen 'Qlas'. Waarschijnlijk geen publieke route voor dat event; laten liggen tenzij Michiel het mist
- [ ] Rotterdams Philharmonisch Orkest dekt alleen de eigen concerten in De Doelen; de rest van De Doelen blijft geblokkeerd (hertest maandelijks)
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
