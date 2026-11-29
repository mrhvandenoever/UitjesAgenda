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
- [ ] Mobiel controleren: tooltip en tijd-vóór-plaats (overleg 25)
- [ ] Na 1 dec: is de geplande Posthuis-ververs gelukt? Klik in de app bij de taak (`posthuis-agenda-verversen`) één keer op 'Run now' om toestemmingen vooraf goed te keuren
- [ ] Kiezen: Concertgebouw-artiesten (overleg 32), mail aan geblokkeerde zalen (overleg 33), Visit Groningen-regiopagina's voor films (overleg 34)

**Ik kan oppakken**
- [ ] Hunebedcentrum: de oude notitie '403' is verouderd; `hunebedcentrum.eu/events/` geeft met de eerlijke UA 200, 12 JSON-LD-events per pagina, paginering `/events/page/N/` (met `?occurrence=`): bouwen als `scrape_hunebedcentrum.py`
- [ ] Drents Museum: zelfde Craft CMS als het Groninger Museum (waarschijnlijk een `/api/exhibitions`-achtige JSON-endpoint), nog niet herchecked
- [ ] Uit Drachten: John Corabi staat op 2 én 3 dec (de bron meldt beide; niet geraden); 'Evil Invaders' op 14, 20 en 27 feb en 5 mrt: tourdata van andere zalen onder Iduna? nagaan
- [ ] Resterende events zonder tijd (komende week 16%): friesland.nl/drenthe.nl markten en hele-dag-events, vera 16, forum.nl 14, grand theatre 13: per bron nagaan of de detailpagina toch een tijd heeft
- [ ] Gemeente-scrapers (10) hebben geen eigen unittests (testniveau 'ran'); bij een sitewijziging vangt de alarmcontrole dat
- [ ] Design-suggesties nog niet geprioriteerd met Michiel: zoekveld, datumfilter, filterbalk -> toolbar+popover, kleurstrategie, mobiele touch-targets, filterstate in URL/localStorage, sorteren voor Uitjes, aria-pressed/role=group

**Wachten op de tijd**
- [ ] Maandelijkse hertest geblokkeerde bronnen draait zelf (`HERTEST:`-alarm): De Doelen, Paard, Lawei, Posthuis (eigen site), 10 gemeenten (Assen, Borne, Coevorden, Dalfsen, Emmen, Enschede, Losser, Raalte, Zwolle, Oldambt). De overige ~55 gemeenten hebben geen publieke kalender; opnieuw proberen bij een hertest
- [ ] Hullabaloo 2027 en Summer Stage (Stadspark Groningen): line-up nog niet gepubliceerd; blijf volgen (Michiel 2026-11-29), eigen bron zoeken zodra bekend, revisit zomer 2027
- [ ] Lycurgus/Sudosa/Friso: tweede seizoenshelft volleybal nog niet gepubliceerd (herscrapen loopt vanzelf mee)

**Ideeën / groter** (geen haast; keuzes in overleg.md)
- [ ] Admin-scherm (overleg 11), landelijke uitbreiding (overleg 6), Exposities-scope (overleg 13), accountsysteem breder (overleg 20)
- [ ] Gedeelde browser-instance voor Playwright (opstarttijd ~7 s per scraper) — laag
