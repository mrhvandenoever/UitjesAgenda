# Scrapers — overzicht per bron

Wie/wat scraped welke venue, hoe, en of daar nog AI (Chrome MCP) bij nodig is
of dat het volledig automatisch draait. Broninformatie komt uit
`scraping_recipes.json` (technische recipes) — dit bestand is de
snel-scanbare status-samenvatting daarvan, plus welke bronnen al een eigen
`.py`-script hebben.

Laatst samengesteld: 2026-08-13, bijgewerkt 2026-08-15.

## Legenda

| Status | Betekenis |
|---|---|
| ✅ Geautomatiseerd | Los `.py`-script, `python scrape_X.py` — geen AI nodig, kan in de wekelijkse refresh |
| 🔧 Kan zonder AI | Werkende scrape-code staat al in `scraping_recipes.json`, alleen nog geen los script gebouwd — rechttoe-rechtaan te automatiseren |
| 🌐 AI/Chrome nodig | Site is client-side gerenderd (JS/SPA) of blokkeert plain requests (bot-bescherming) — vereist een AI-agent met browsertoegang, tenzij er alsnog een verborgen API gevonden wordt (zoals gebeurde bij SPOT, handbal.nl, Martiniplaza — zagen er eerst uit als 🌐, bleken met wat graafwerk toch 🔧) |
| ✋ Handmatig | Vast jaarlijks event, hardcoded in `scrape_handmatig.py` — geen live bron om te scrapen |
| 📍 Eenmalig opgelost | Data staat er, ooit lokaal/via Chrome opgelost, maar geen herhaalbaar script — bij een volgende refresh moet dit opnieuw met AI |
| ❌ Geblokkeerd | Bekend probleem (404, DNS-fout, site geeft geen data) — zie notitie in `scraping_recipes.json` |
| ❓ Onbekend | Nog nooit geprobeerd |

## ✅ Geautomatiseerd (93 bronnen)

> **Stand 2026-11-29 (avond):** 93 scripts (92 in de laatste volledige run, alle OK met `weekly_refresh.ps1`; `scrape_hunebedcentrum.py` is daarna toegevoegd en draait vanaf de volgende nacht mee; 2026-11-29 avond: Vera, Doornroosje, OntdekPoort, Hunebedcentrum en De Nieuwe Kolk herbouwd na het blind-experiment, Vera en Doornroosje zonder Playwright), geen quarantaine, geen alarmen. Nieuw sinds 2026-11-28: 10 gemeentebronnen (`scrape_gem_*.py`), `scrape_uitdrachten.py` (Iduna, De Lawei, Drachten) en `enrich_times.py` (starttijden uit detailpagina's; komende week 69% -> 16% zonder tijd). Geblokkeerd/handmatig: zie `blocked_sources.txt` (maandelijkse hertest) en `manual_refresh.md` (Posthuis, elke 2 weken via een geplande Claude-taak). User-Agent: 46 scrapers `uitjesagenda-bot`, 22 een browser-UA (grijs gebied, beleid Michiel 2026-11-29: toegestaan, nooit een bot-controle passeren).

> **Stand 2026-11-28 (laat):** alle 81 scripts draaien (75 + jaarplanning, Summerstage, Van Beresteyn, EM2, De Lawei, OntdekPoort). 17 scripts waren eerder in quarantaine gezet (bijna steeds door eenmalige fouten) en zijn teruggezet; USVA, Simplon, Geke Hoogstins, Omnisport, Cambuur (+3 andere ESPN-clubs), Martiniplaza, Paradiso en Posthuis zijn herbouwd/gerepareerd (decisions.md 2026-11-28). **Bot-challenge, bewust niet omzeild:** `scrape_dedoelen.py`, `scrape_paard.py` geven 0 events (Michiel: laten staan, oplossing later); alarmen via `check_alarms.py`.

| Bron | Script |
|---|---|
| Spot (Oosterpoort/Stadsschouwburg) | `scrape_spotgroningen.py` |
| Drenthe.nl (aggregator) | `scrape_drenthe.py` |
| Friesland.nl (aggregator) | `scrape_friesland.py` |
| Visitgroningen (aggregator) | `scrape_visitgroningen.py` |
| Hurry-Up (handbal) | `scrape_handbal.py` |
| E&O (handbal) | `scrape_handbal.py` |
| FC Twente | `scrape_fctwente.py` |
| SC Cambuur | `scrape_cambuur.py` |
| Go Ahead Eagles | `scrape_goahead.py` |
| PEC Zwolle | `scrape_peczwolle.py` |
| SC Heerenveen | `scrape_heerenveen.py` |
| FC Emmen | `scrape_fcemmen.py` |
| Kielzog | `scrape_kielzog.py` |
| Forum | `scrape_forum.py` (groepeert opeenvolgende dagen per slug tot één event met `date_end` sinds 2026-08-17 — forum.nl levert doorlopende dingen als "Marilyn Expositie" anders als een losse rij per dag, zie overleg.md punt 12) |
| Geert Teis | `scrape_geertteis.py` |
| USVA | `scrape_usva.py` (HERBOUWD 2026-11-28: nieuwe agenda met dd/mm/jjjj + categorie + tijd per kaart; 'Actualiteit' en 'Open Call' overgeslagen; ~8 events) |
| Martiniplaza | `scrape_martiniplaza.py` (via theater.nl, JSON-LD, 60 events) |
| De Tamboer | `scrape_detamboer.py` |
| Posthuis | `scrape_posthuistheater.py` (eigen site achter JS-challenge sinds nov 2026 -> terugval op theater.nl-venuepagina met JSON-LD, artiest uit `performer` voor de titel; theater.nl mist de komende ~10 dagen deels, friesland.nl vult aan — zie docstring) |
| Bostheater | `scrape_bostheater.py` |
| GC Zuidlaren | `scrape_gczuidlaren.py` (HERBOUWD 2026-12-11: site stapte op 2026-12-09 van JSON-LD Events over op eigen markup `smoothentree-list__item` met `<time datetime>`; de oude scraper gaf stil 0 events tot check_alarms 'NUL' meldde. Nu eerlijke UA, `delete_stale` en hard falen bij onbekende structuur; tests: dry-run, ran) |
| Nieuwe Kolk (denieuwekolk.nl) | `scrape_denieuwekolk.py` (HERBOUWD 2026-11-29 na het blind-experiment: volgt de `hx-get`-keten van fragmenten i.p.v. alleen het eerste fragment per maand, eerlijke UA, tijd uit de aria-label van de bestelknop; 222 events i.p.v. 84. Scope Michiel: theater altijd, film (/bios/) alleen als een titel precies één keer vertoond wordt (eenmalig evenement; het gewone bioscoopprogramma komt later in een eigen bioscoop-overzicht), bieb alleen activiteiten (geen dienstverlening, niets dat meer dan twee keer terugkomt). Heuristiek, geen zekerheid) |
| Lycurgus | `scrape_lycurgus.py` |
| CRAFT Sudosa | `scrape_sudosa.py` |
| Friso Sneek | `scrape_friso.py` |
| Dorpshuis Annen | `scrape_dorpshuisannen.py` |
| Nienoord | `scrape_nienoord.py` (site-structuur gewijzigd, regex herbouwd — 3 events, kleiner dan de oude ~9) |
| Machinefabriek | `scrape_machinefabriek.py` (via podiuminfo.nl, JSON-LD, 2 events) |
| Noorderbron | `scrape_noorderbron.py` (WP Event Manager, 1 event) |
| AFAS Live | `scrape_afaslive.py` (92 events) |
| Donar (basketbal, BNXT League) | `scrape_donar.py` (via bnxtleague.com/Sportpress-API, zie decisions.md 2026-08-15 — 15 thuiswedstrijden) |
| Landstede Hammers (basketbal, BNXT League) | `scrape_landstede.py` (zelfde API/aanpak als Donar, 15 thuiswedstrijden) |
| Atlas Emmen | `scrape_atlastheater.py` (Umbraco-ticketing-API, `GetPerformances`, 192 events — was "AI/Chrome nodig") |
| Podium Zuidhaege (Assen) | `scrape_podiumzuidhaege.py` (WP REST `event_listing`-post-type + tekst-regex voor datum, 22 events — was "AI/Chrome nodig") |
| Melkweg (Amsterdam) | `scrape_melkweg.py` (server-rendered HTML, regex, 257 events — was "AI/Chrome nodig") |
| 013 Tilburg | `scrape_013.py` (server-rendered HTML, regex, 154 events — was "AI/Chrome nodig") |
| FC Groningen | `scrape_fcgroningen.py` (ESPN.nl, team-id 145 — zelfde patroon als Cambuur/FC Twente/Go Ahead/PEC Zwolle, 14 events — was "eenmalig via Chrome gehaald, geen los script") |
| Hedon (Zwolle) | `scrape_hedon.py` (eigen `/api/events`, Yesplan-backed — tip van Michiel over Hedons LinkedIn-post, 118 events — was "AI/Chrome nodig", pagina bleek lege Angular-shell) |
| TivoliVredenburg | `scrape_tivolivredenburg.py` (2026-12-12: nachtelijke 403's bleken een ontbrekende TLS-extensie (`post_handshake_auth`) in de eigen SSL-context; opgelost in de scraper, 741 events in de geplande taak (ran), zie decisions.md 2026-12-12. Oudere notitie: 2026-08-17 herzien — bleek GEEN Cloudflare-blokkade meer te hebben, zie decisions.md. Directe agenda-paginering (`/agenda/page/N/`, tot een 404), datum staat gewoon in de event-URL. Volledige agenda i.p.v. alleen Songkick's live-muziek-subset — 853 events/run, was 9) |
| Neushoorn (Leeuwarden) | `scrape_neushoorn.py` — HERBOUWD 2026-11-29 zonder Playwright (server-gerenderde Webflow-pagina, jaar uit de weekdag, status uit de labels, 86 events); was de **eerste Playwright-scraper** (headless Chromium rendert de Webflow-SPA, daarna regex op de DOM), 110 events. Zie ARCHITECTURE.md §Playwright-scrapers. |
| GelreDome (Arnhem) | `scrape_gelredome.py` (Playwright, zelfde Webflow-platform als Neushoorn, mix van Vitesse-thuiswedstrijden + concerten/evenementen, volgt paginering, 21 events) |
| Simplon (Groningen) | `scrape_simplon.py` (HERBOUWD 2026-11-28: pagina is nu server-rendered, urllib i.p.v. Playwright, 54 events; eerder: Playwright, derde scraper — Stager-platform net als Vera, maar eigen programma-pagina heeft wél een simpel regex-baar DOM-patroon zonder Vera's AJAX-paginering-probleem, 48 events) |
| Effenaar (Eindhoven) | `scrape_effenaar.py` (GEREPAREERD 2026-12-31: sleutel `agenda-collection-nl`, index `agenda`, geen `algolia`-laag meer; 114 events, `test_effenaar.py`. Sinds 2026-11-30 plain urllib op `__NEXT_DATA__`, zie docstring; 2026-12-11 gerepareerd: `queryKey` is een lijst `['events-collection-nl']` geworden i.p.v. een string, scraper accepteert beide en meldt nu de aanwezige sleutels; ran, 107 events. Oudere notitie hierna: Playwright, vierde scraper — eerdere check gebruikte de verkeerde URL `/programma` i.p.v. `/agenda`, vandaar de vroegere "CMS-metadata"-conclusie; juiste URL geeft een schoon `agenda-card`-grid, 125 events) |
| Winsinghhof (Roden) | `scrape_theaterroden.py` (geen Playwright nodig — domein verhuisd naar theaterroden.nl, oude `winsinghhof.nl` bestaat niet meer; gewoon server-rendered HTML, 68 events. podiuminfo.nl gaf hier maar 12/71 — dekt alleen concerten, niet dit vooral-theater-programma) |
| Koornbeurs (Franeker) | `scrape_koornbeurs.py` (HERBOUWD 2026-11-29 zonder Playwright: server-gerenderde pagina, jaar uit de maandkop, 109 events; eerder Playwright, vijfde scraper — geen verborgen API zoals bij Atlas Emmen ondanks vergelijkbare bestandsstructuur, wel client-side gerenderd zonder API, 117 events) |
| Grand Theatre (Groningen) | `scrape_grandtheatregroningen.py` (Playwright, zesde scraper — geen data-attributen maar wel een consistente DOM-structuur per event, meerdaagse shows worden meerdere events, 61 events) |
| Doornroosje (Nijmegen) | `scrape_doornroosje.py` (HERBOUWD 2026-11-29: de homepage (`/programma` stuurt erheen) is server-gerenderd, dus plain urllib met eerlijke UA i.p.v. Playwright, 1 verzoek, 178 events. **Jaar uit de maandkop** (`december 2027`) i.p.v. een raadregel: Kovacs, Tröckener Kecks en Rianne stonden eerder op 2026 i.p.v. 2027. Afgelaste events overgeslagen; het programma mengt Doornroosje en Merleyn (zaal uit het `Merleyn`-label); meerdere shows per dag delen één datum-blok ("samedate"-items hergebruiken de laatst geziene datum). Tijden via `enrich_times.py`) |
| De Doelen (Rotterdam) | `scrape_dedoelen.py` (Playwright, achtste scraper — verkeerde URL in eerdere sessie (`/programma` i.p.v. `/nl/agenda`), zelfde patroon als Effenaar/Winsinghhof, 49 events) |
| Ziggo Dome (Amsterdam) | `scrape_ziggodome.py` — **vervangen** van podiuminfo.nl naar de Ticketmaster Discovery API (tip Michiel): 83 events tot mei 2027, was 25 tot okt 2026. Zie `ticketmaster.py`. |
| Rotterdam Ahoy | `scrape_ahoy.py` (Ticketmaster Discovery API, 41 events — was "AI/Chrome nodig", geen API-sporen gevonden in eigen site) |
| Het Paard (Den Haag) | `scrape_paard.py` (via denhaag.com/nl/paard — tip van Michiel — geen Playwright nodig, gewone `?page=N`-paginering, 92 events; eigen site paard.nl bleef leeg zelfs met Playwright) |
| Paradiso (Amsterdam) | `scrape_paradiso.py` (HERBOUWD 2026-11-30 zonder Playwright: 22 landingspagina's met `listItems` plus de sitemap met detailpagina's (JSON-LD, UTC naar Amsterdam), 120 per nacht met cache `paradiso_detail`; ~404 events en groeiend (736 sitemap-id's nog te controleren); niet gebruikt: GraphQL-API met een token dat niet voor ons is, en nl.ra.co (403). Geen delete_stale: lijst nog niet volledig) |
| Concertgebouw (Amsterdam) | `scrape_concertgebouw.py` (HERBOUWD 2026-11-29/30 zonder Playwright: server-gerenderde Nuxt-pagina's `?page=N` (~30 pagina's, de site meldt zelf het totaal, nu 440), jaar uit het kaartlabel met weekdag-controle, status uit de voettekst (geannuleerd/verplaatst weg, uitverkocht als badge), `cats` klassiek/niet-klassiek uit de werkenlijst; `delete_stale` ruimt hernoemde concerten op; 436 events. Eerder Playwright, tiende scraper) |
| Rotown (Rotterdam) | `scrape_rotown.py` (geen Playwright nodig — de HOMEPAGE zelf bevat 139 losse JSON-LD Event-blokken, `/agenda/` als listing-URL bestond gewoon niet; gefilterd op `location.name=='Rotown'`, 97 events) |
| Vera (Groningen) | `scrape_vera.py` (HERBOUWD 2026-11-29: geen Playwright meer. De infinite-scroll laadt via een gewone GET op `admin-ajax.php?action=renderProgramme&category=all&page=N&perpage=20`; pagina's tot de eerste lege, 58 events met aanvangstijd, 3 tot 4 verzoeken. Jaar uit de chronologische volgorde (telt op als de maand terugspringt)) |
| Geke Hoogstins (Eext) | `scrape_gekehoogstins.py` (HERBOUWD 2026-11-28: nieuwe `<h5>`-paren-opmaak i.p.v. 'EXPOSITIES <jaar>'-heading; eerder 2026-08-17 — was bewust niet gebouwd zolang doorlopende exposities niet in het datamodel pasten; sinds de Exposities-modus (`date_end`) wél mogelijk. Site is vrije tekst, maar de "EXPOSITIES `<jaar>`"-sectie is gestructureerde HTML (`<p><strong>datumbereik</strong> titel</p>`) — regex-baar zonder AI. 3 events/jaar) |
| Kunstpunt Groningen (aggregator) | `scrape_kunstpuntgroningen.py` (2026-08-17, overleg.md punt 13 — dekt in één keer tientallen Groningse musea/galerieën, o.a. Museum Nienoord, Synagoge Groningen, K38, De Stadsgalerie. Server-rendered WordPress, alleen categorie "Exhibition" meegenomen, 2 pagina's. Detailpagina per expositie geeft ook precieze lat/lon + de specifiekste beschikbare link. In `AGGREGATOR_SOURCES` — venue wint bij een botsing, zelfde regel als Uitjes. `SKIP_VENUES` sluit Galerie DSG en Groninger Museum uit — die hebben inmiddels een eigen, preciezere directe scraper. 24 events/run) |
| Groninger Museum | `scrape_groningermuseum.py` (2026-08-17 — was 2026-08-15 nog "geparkeerd als moeilijk": GraphQL-endpoints gaven 404, Playwright bleef leeg. Bleek achteraf helemaal geen GraphQL nodig te hebben: een plain, publieke JSON-API (`/api/exhibitions`, `/api/activities`, beide met `?type=now\|soon\|past`) — gevonden via een Playwright-netwerkcheck die de onderliggende `fetch()`-call zag. Dekt zowel exposities (met `date`/`date_end`) als losse eenmalige activiteiten (bv. Groninger Museumnacht) — generiek-terugkerende activiteiten ("Ieder weekend") bewust overgeslagen, passen niet in het single-date-model. 9 events/run) |
| Uitzinnig.nl (aggregator, Drenthe/Groningen/Friesland) | `scrape_uitzinnig.py` (2026-08-17, overleg.md punt 13 — 3 "provincie"-pagina's die in de praktijk overlappen, dus gededupliceerd op URL. Echte start-/einddatum via ISO-meta-tags op de detailpagina (beter dan kunstinzicht.nl, dat bewust niet gebouwd is — zie hieronder). Geeft ook een eerste (deel-)win voor Hunebedcentrum zonder de bot-bescherming te omzeilen. In `AGGREGATOR_SOURCES`. 13 events/run) |
| Staatsbosbeheer (natuuractiviteiten + wandelroutes, Groningen/Drenthe/Friesland/Overijssel) | `scrape_staatsbosbeheer.py` (2026-08-18/19, overleg.md punt 15 — de listingpagina is een React-app, maar heeft een publieke, schone JSON-API (`/api/activities?perPage[]=N&page[]=N`, gevonden via een netwerkcheck), geen Playwright nodig. 1213 resultaten NL-breed, drie types: `activity` → events-DB (echte datum + coördinaten, genre `'actief'` expliciet via `cats`, ~68-71/run), `route` → **`routes.json`** (2026-08-19, geen datum dus buiten de events-DB om — voedt de 4e topniveau-modus "Wandelingen/tochten", zie ARCHITECTURE.md, 220/run), `accomodation` (kampeerterreinen, overgeslagen)) |
| Into Nature "extra activiteiten" (Roderwolde, Drenthe) | `scrape_intonature.py` (2026-08-18, overleg.md punt 15 — React-app, wél Playwright nodig. Geen per-activiteit HTML-element, alleen een platte H3(dag)/H5(titel, niet altijd aanwezig)/P(vrije tekst)-opeenvolging binnen 1 container — op-volgorde-lopende parser i.p.v. CSS-selectors. Terugkerend laagdrempelig "Boswachters met bakfiets"-inloopmoment bewust overgeslagen (titel-check, want kreeg 1x per ongeluk toch een H5). **Kleine, bewust niet-generieke bron**: 1 tentoonstelling/seizoen, volgend jaar andere URL/titel — dan opnieuw bekijken i.p.v. dit script automatisch te laten meedraaien. 11 events/run) |
| Akerk (Groningen) | `scrape_akerk.py` (2026-08-19 — React-app, maar publieke JSON-API (`events.json`, gepagineerd) gevonden via netwerkcheck, geen Playwright nodig. `eventTypes`-array als genre-signaal (`EVENTTYPE_CAT_MAP`: Expositie→expositie, Orgelconcert/Koor→klassiek, Festival→festival). Vaste locatie (1 gebouw). 11 events/run) |
| Drents Museum De Buitenplaats (Eelde) | `scrape_debuitenplaats.py` (HERBOUWD 2026-11-30: site-API `/api/v1/exhibitions` met siteGroup 'De Buitenplaats' i.p.v. de meta-description-regex die 0 gaf; Dora Hitz t/m 14-3-2027) |
| **Musea (2026-11-30, 33 scrapers, alle ran)** | Groningen: `scrape_fraeylemaborg`, `menkemaborg`, `veenkoloniaalmuseum`, `museumstadappingedam`, `museummohlmann`, `kloosterterapel`, `museumnienoord`, `gridgroningen`, `storyworld`, `muzeeaquarium`. Drenthe: `drentsmuseum` (site-API), `kampwesterbork`, `gevangenismuseum` (Events Calendar REST), `vangoghhuisdrenthe`, `museumvalsekunst`, `beeldbrengers`, `mensinge`, `museumjanning`. Friesland: `friesmuseum`, `museumbelvedere`, `natuurmuseumfryslan`, `museumheerenveen`, `hannemahuis`, `museumdokkum`, `museumjoure`, `museumhindeloopen`, `museummartena`, `jopiehuismanmuseum`, `frieslandbouwmuseum`, `schierstins`, `friesscheepvaartmuseum`, `museumdrachten` (beide met afgeleid jaar). Natuurmuseum Fryslân en Martena kregen een afgeleid-jaar-regel (docstrings). Jaar uit de bron; musea zonder jaartal overgeslagen (overleg 36); gesloten venues: plan.md |
| Theaterfestivals Drenthe/Groningen/Friesland (theaterfestival.info) | `scrape_theaterfestival.py` (2026-12-31, tip Michiel: FestiValderAa. Aggregator; schema.org-JSON-LD per festivalpagina, lijst uit de provinciekolommen in de voettekst (Drenthe, Groningen, Friesland en sinds 2027-01-01 Overijssel), 25 verzoeken per run; slaat events over die al via een andere bron bekend zijn. 17 komende edities, ondertitel 'Datum onder voorbehoud', link naar de eigen festivalsite. ran + `test_theaterfestival.py`; zie decisions.md 2026-12-31) |
| Rotterdams Philharmonisch Orkest | `scrape_rotterdamsphilharmonisch.py` (2026-11-30, alternatief voor de geblokkeerde agenda van De Doelen: `/agenda?page=N` server-gerenderd, 64 Nederlandse concerten, jaar uit de timestamp, `delete_stale`) |
| Kerstmarkten & winterfairs Drenthe (RTV Drenthe-artikel, Localfocus-kaart) | `scrape_rtvdrenthe_kerstmarkten.py` (2026-12-09, verzoek Michiel, tests+ran — werkt NIET hetzelfde als Groningen: het artikel bevat geen lijst maar een Localfocus-kaart die een Google Sheet van de redactie leest via `localfocuswidgets.net/drive/getdrive/<sheet-id>` (JSON-tabel, 40 markten, geen robots.txt). Datum en tijd zijn vrije tekst (`parse_dates`, getest), kolomkoppen lengte/breedte omgewisseld, geen titel (wordt 'Kerstmarkt <plaats>'). Sheet-id hoort bij het artikel van dit jaar: volgend jaar nieuw artikel = scraper faalt hard en gaat in quarantaine) |
| Kerstmarkten & winterfairs Groningen (RTV Noord Kerstmarktenkaart) | `scrape_rtvnoord_kerstmarkten.py` (2026-12-31: de redactie leegt de kaart na het seizoen (`markten=[]`); dat wordt nu 'Klaar: 0 gevonden (seizoen voorbij)' i.p.v. een harde fout, en de bron staat in `alarm_ignore.txt`. 2026-11-28, verzoek Michiel — geen Playwright: de Next.js-pagina geeft de hele `markten`-lijst server-side mee in de `self.__next_f.push`-payload (naam, plaats, adres, lat/lng, `dagen` met van/tot, beschrijving, website). Aaneengesloten dagen → 1 event met `date_end`, losse dagen → aparte events (Bourtange = 3). Events die al via een andere bron bekend zijn (zelfde plaats + overlappende dagen + vergelijkbare titel) worden overgeslagen. `cats=['kerstmarkt']` → genre 'festival'. 53 events/run uit 51 markten, ~48 nieuw) |
| Keramiekmuseum Princessehof (Leeuwarden) | `scrape_princessehof.py` (HERBOUWD 2026-11-30 zonder Playwright: de `window.__NUXT__`-state van de server-gerenderde Nuxt 2-pagina's met een eigen parser; 31 items i.p.v. 6; sitemap als tweede route) |
| Universiteitsmuseum Groningen (rug.nl) | `scrape_universiteitsmuseum.py` (2026-08-21, overleg.md punt 13 — eerder (2026-08-17) verkeerd ingeschat als "Playwright nodig", dat gold voor het verkeerde domein (universiteitsmuseum.nl redirect't naar UMU Utrecht). Draait op rug.nl (standaard RUG-CMS), volledig server-rendered, geen Playwright nodig. "Masterminds" (permanent, geen datum) en "Puin Hoop: herdruk van de jaren '80" (alleen "T/m"-einddatum, geen zichtbare start — mede door GRID Grafisch Museum, dezelfde skip-reden als bij punt 13's eerdere GRID-verdict) bewust overgeslagen. 2 events/run) |
| Omnisport Apeldoorn | `scrape_omnisport.py` (2026-08-22, overleg.md punt 5 — i.p.v. een scraper voor de nationale sportbonden zelf (bleek geen bruikbare bron te hebben) wordt de VENUE gevolgd: vaste VNL-volleybal-speelstad, hele agenda meegenomen. Server-rendered, `data-events-per-page="-1"` (alle events in 1 page-load, geen paginering). Datumformaat heeft altijd een jaartal, in 3 varianten (1 dag / bereik binnen 1 maand / bereik over 2 maanden). Alleen "Sport evenement"/"Training" krijgt het nieuwe `cats=['sport']`-signaal — overige categorieën (Publieksevenement, Vakbeurs) blijven `overig`. 12 events/run) |
| Landstede Sportcentrum (Zwolle) | `scrape_landstedesportcentrum.py` (2026-08-22, overleg.md punt 5 — zelfde achtergrond als Omnisport. Server-rendered "highlights"-widget (geen volledig archief, geen paginering), events staan 3x herhaald in de DOM (glide-carousel-loop) — gededupliceerd op URL. Geen jaartal in de datumtekst, huidig-jaar-aannemen-en-doorrollen (zelfde patroon als scrape_drenthe.py). "Landstede Hammers"-wedstrijden bewust overgeslagen: die komen al preciezer binnen via `scrape_landstede.py` (officiële BNXT League-API) — structurele overlap, expliciet gefilterd i.p.v. op cross-source-dedup vertrouwen. 1 event/run) |
| Martiniplaza (Groningen), categorie Sport | `scrape_martiniplaza_sport.py` (2026-08-22, overleg.md punt 5 — aanvulling op de bestaande `scrape_martiniplaza.py` (theater.nl), die sport-events categorisch mist: het TeamNL Volleybal XL Weekend (aug 2026) stond wél op martiniplaza.nl's eigen agenda maar niet op theater.nl. Bewust een aparte scraper i.p.v. de bestaande omgooien (theater.nl geeft nette ISO-datums+tijden via JSON-LD, regressierisico bij vervangen). Gebruikt martiniplaza.nl's eigen `?category=sport`-serverfilter + het AJAX-paginatie-endpoint (`/nl/mvc/event/partial`, werkt zonder sessie/cookies). Geen jaartal in de datumtekst. 2 events/run) |
| GIJS Marne Groningen (ijshockey) | `scrape_grizzlys.py` (2026-09-02 — stond geparkeerd, seizoen 2026-2027 bleek inmiddels gepubliceerd. gijsgroningen.nl zelf client-rendered, maar via Chrome MCP-netwerkverkeer een PUBLIEKE JSONP-API van derde partij "hockeydata.net" gevonden — 1 Eredivisie-schema-call dekt alle 13 clubs incl. GIJS, Flyers én OG Capitals (zie die 2 hieronder, bewust 3 losse kopieën i.p.v. een gedeelde helper). apiKey staat gewoon in de publieke frontend-JS. 12 events/run) |
| Jumbo Flyers Heerenveen (ijshockey) | `scrape_flyers.py` (2026-09-02 — zelfde hockeydata.net-bron als scrape_grizzlys.py, zie die docstring. Stond geparkeerd als "schema nog niet gepubliceerd" — unisflyers.nl zelf hoefde niet eens bezocht te worden. 12 events/run) |
| OG Capitals Leeuwarden (ijshockey) | `scrape_ogcapitals.py` (2026-09-02 — zelfde hockeydata.net-bron als scrape_grizzlys.py, zie die docstring. Stond geparkeerd als "redirect-loop op capitalsleeuwarden.com" — irrelevant geworden, die site hoeft niet meer bezocht te worden. 12 events/run) |
| LDODK (korfbal, Korfbal League) | `scrape_ldodk.py` (OMGEBOUWD 2026-11-28: League-stream-API van league.korfbal.nl i.p.v. de Nuxt-payload van ldodk.nl, die maar 1 van 7 thuiswedstrijden toonde; zie `scrape_dos46.py`) |
| DOS'46 (korfbal, Korfbal League) | `scrape_dos46.py` (2026-11-28 — was geblokkeerd (mijn.korfbal.nl SSO). Het volledige League-programma komt uit één GET naar `api-saas-site-prod-236.dotlab.net/general/api/stream/poule-program?context={tenant,pool_ids,...}`; het poule-nummer staat per seizoen op de programma-pagina (`page-wrapper` `data-layout_context`) en wordt elke run uitgelezen. Datum zonder jaar -> jaar uit de weekdag. 8 thuiswedstrijden; thuishal Sporthal De Eendracht, Nijeveen (Wikipedia, niet door de club bevestigd)) |
| Groningen jaarplanning grote evenementen (gemeente) | `scrape_groningen_jaarplanning.py` (2026-11-28, tip Michiel — SRU-zoekdienst van lokaleregelgeving.overheid.nl (`x-connection=cvdr`, titel 'jaarplanning grote evenementen', maker 'Groningen') levert de besluiten; per besluit de maandtabellen lezen. Aggregator-bron; slaat events over die al via een andere bron bekend zijn (+-45 dagen). 21 events: ESNS, Meikermis, Noorderzon, Hullabaloo, 4daagse, Winterstad, ...) |
| Summerstage (SPOT, Stadspark Groningen) | `scrape_summerstage.py` (2026-11-28, tip Michiel — `Event`-JSON-LD op de detailpagina's `/events/summerstage/programma/<act>/`; 4 acts 2027) |
| Gemeentelijke evenementenkalenders (10) | `scrape_gem_achtkarspelen.py`, `_veendam`, `_hardenberg` (gepagineerd, volgt paginalinks; 68 events), `_leeuwarden`, `_heerenveen`, `_eemsdelta`, `_hethogeland`, `_tytsjerksteradiel`, `_defryskemarren`, `_waadhoeke` (Het Hogeland 2026-12-31 herbouwd: kalender gebruikt `<br>` i.p.v. een geneste lijst, `test_gem_hethogeland.py`; De Fryske Marren 2026-12-31 herbouwd: uitklapblokken per maand met Datum | Evenement | Locatie en het jaar uit de blokkop, `test_gem_defryskemarren.py`) (2026-11-29 — HTML-kalenders van vergunde publieke evenementen, geen JS nodig; per site eigen parser; tier 2 in de ontdubbeling; ruisfilter voor privé/collecte. 9 gemeenten geblokkeerd door WAF, zie decisions.md 2026-11-29) |
| Uit Drachten (aggregator: Iduna, De Lawei, lokale Drachten-events) | `scrape_uitdrachten.py` (2026-11-29, tip Michiel — HTML `/events/?pagina=N` (robots.txt staat toe; iCal/feed Disallow, niet gebruikt); kaarten met weekdag->jaar, ontdubbeling binnen de bron, dienstverlening gefilterd; 159 events) |
| Expo Hal Assen | `scrape_expohalassen.py` (2026-11-29, tip Michiel: beurzen, motorshows en publieksevenementen; server-gerenderde agenda, 1 verzoek, 4 events, geen aanvangstijd op de kaart) |
| De Bonte Wever (Assen) | `scrape_debontewever.py` (2026-11-29, tip Michiel: de lijst heeft geen datums, die staan in het JSON-LD van de detailpagina; `Crawl-delay: 20` gerespecteerd, dus een cache en hoogstens 12 pagina's per nacht; eerste nacht 12 van 24 events) |
| Hunebedcentrum (Borger) | `scrape_hunebedcentrum.py` (2026-11-29 — stond als '403'; met de eerlijke UA gewoon 200. JSON-LD `Event` per voorkomen. HERBOUWD 2026-11-29 na het blind-experiment: `/events/` toont maar 12 voorkomens, de rest komt via POST `admin-ajax.php` `action=mec_list_load_more` ('Meer laden'); eerste versie las alleen die 12 (3 van 19 events). Opeenvolgende dagen worden samengevoegd tot een bereik, de maandelijkse audiowandeling blijft los, horizon 1 jaar. 19 events) |
| Theater vanBeresteyn (Veendam) | `scrape_vanberesteyn.py` (2026-11-28 — was eenmalig geladen, nooit ververst; JSON via `admin-ajax.php?action=bs_get_events&page=N`, 91 events) |
| EM2 Groningen | `scrape_em2groningen.py` (2026-11-28 — was eenmalig geladen met kapotte tekens; JSON-LD `ItemList` van /agenda/, events met starttijd 00:00 overgeslagen (onzekere datum), 13 events) |
| Iduna (Drachten) | `scrape_iduna.py` (2026-12-07, ran — eigen site iduna.nl: WordPress-REST `/wp-json/wp/v2/agenda` voor de lijst (berichten van de laatste 400 dagen) plus per event de detailpagina voor datum, aanvang en prijs; 1 s pauze (robots.txt Crawl-delay 1), ~2 min per run, 38 events. NIET gebruikt: iduna.stager.co (robots.txt verbiedt alle bots behalve Google) en de homepage (agenda-paginering via JavaScript). `scrape_uitdrachten.py` slaat events op Iduna (en Oliemolenstraat 16) over: die bron meldde tourdata van andere zalen) |
| De Lawei (Drachten) | `scrape_lawei.py` (2026-11-28 — eigen site achter JS-challenge, niet omzeild; theater.nl-venuepagina, artiest uit `performer` voor de titel. **Beperking:** theater.nl mist veel events in de komende weken; 119 oude rijen blijven staan) |
| OntdekPoort / Poort (Sneek: Bolwerk, Theater, Noorderkerk, Atrium) | `scrape_ontdekpoort.py` (2026-11-28 — site weer bereikbaar (oude notitie '403' achterhaald); titels/zalen/genres uit `<script id="Navbar_Search_Events">`. HERBOUWD 2026-11-29: alle speeldata en aanvangstijden komen uit `<script id="Programma_Items">` op dezelfde pagina (`date_spans` met `start_ts`, wandkloktijd als UTC), dus **1 verzoek i.p.v. ~167** detailpagina's; gelijk aan de oude route op 187 van 189 events, de overige 2 kregen nu een tijd. 189 events) |

Plus `scrape_naarzuidlaren.py` (lokale Zuidlaren-evenementen, geen eigen SRC-badge)
en `scrape_handmatig.py` (zie ✋ hieronder).

> **Tijden (2026-11-29):** lijstpagina's noemen vaak geen starttijd; `enrich_times.py` vult die elke nacht aan uit de detailpagina's (zie decisions.md). Bronnen waar dat niet lukt: AHOY (401), uitdrachten ('Hele dag'), gemeentevermeldingen.

> **Genre Film (2026-11-29):** `visitgroningen` leest ook de regiopagina's (`/nl/plekken/<regio>/uitagenda-<regio>`; films in Winschoten/Veendam) en geeft tag 'Film' door als `cats=['film']`; titelwoorden (film, kidsfilm, filmavond, filmhuis) doen hetzelfde. Bioscopen hebben een eigen modus met eigen bron (zie de Bioscopen-notitie hieronder). `concertgebouw` geeft een genre-signaal door (werkenlijst = klassiek, zie decisions.md 2026-11-29).

> **Bioscopen (2026-12-07, ran):** `scrape_biosagenda.py` haalt per stad de BiosAgenda-pagina op (17 steden, 25 bioscopen/filmhuizen in Groningen, Drenthe en Friesland) en schrijft `bioscopen.json` voor de modus Bioscopen (zie decisions.md 2026-12-07). Geen events in de database. Niet op BiosAgenda en dus niet gedekt: Filmhuis Sneek (dinsdag, `filmhuis-sneek.nl`), Filmhuis Stiens, en kleine zalen elders. Cine Sneek is gesloten (31 mei 2026).

## 🤝 Handmatig door Claude in Chrome (geplande taak)

| Bron | Aanpak |
|---|---|
| Posthuis Theater (Heerenveen) | eigen site achter BunnyCDN-challenge; elke 2 weken (1e/15e) leest Claude de agenda in Michiels Chrome en voegt ontbrekende events toe met `add_manual_events.py`; procedure en grenzen: `manual_refresh.md`. Daarnaast `scrape_posthuistheater.py` (theater.nl-terugval, nachtelijk). |

## 🌐 AI/Chrome nodig — geparkeerd als "moeilijk" (2 bronnen, stand 2026-11-29)

Michiel, 2026-08-15: "parkeren we deze even als moeilijk, pakken we stuk
voor stuk op als we zin hebben" — geen actieve vervolgstap gepland, dit is
bewust de rustplek voor bronnen waar de dag-technieken (verkeerde-URL-check,
Playwright, Ticketmaster) niet meer verder komen zonder een wezenlijk
andere aanpak (wachten op een seizoen, of een mens die door een
cookie-flow/GraphQL-schema heen gaat). Alle 25 andere bronnen die op
2026-08-15 nog "AI/Chrome nodig" waren, zijn inmiddels opgelost — zie de
`## ✅ Geautomatiseerd`-sectie hierboven en decisions.md voor de volledige
geschiedenis per bron.

**Groninger Museum alsnog opgelost (2026-08-17)** — zie decisions.md: bleek
géén GraphQL nodig te hebben, gewoon een publieke JSON-API die een
Playwright-netwerkcheck blootlegde. **Drents Museum draait op dezelfde Craft
CMS** — waarschijnlijk een vergelijkbare `/api/exhibitions`-achtige endpoint,
nog niet apart herchecked, maar een sterke kandidaat om ook op te lossen.

Let op: een notitie "403/bot-bescherming" in deze lijst is een momentopname; test hem opnieuw met de eerlijke UA voordat je hem aan iemand meldt (OntdekPoort en Hunebedcentrum bleken later gewoon bereikbaar). Echte bot-controles (BunnyCDN/Akamai/WAF) staan in `blocked_sources.txt`.

| Bron | Verwachte omvang | Notitie |
|---|---|---|
| Drents Museum | onbekend | zelfde Craft CMS als Groninger Museum (nu opgelost, zie hierboven) — waarschijnlijk een vergelijkbare `/api/exhibitions`-achtige JSON-endpoint, nog niet herchecked sinds die vondst. |
| Zummerbühne | ~25 events | Ticketwidget in iframe, geen data in ruwe HTML. Met Playwright de iframe geïdentificeerd: een widget van platform "Slinger" — bleek bij nader onderzoek een **ride-share/carpool-widget** te zijn (rides/routebeschrijving), niet de ticketverkoop zelf. Doodlopend spoor, geen Ticketmaster-match ook. |

## 🔧 Kan zonder AI — structureel lastig te automatiseren (0 bronnen)

Leeg sinds 2026-08-17 — Geke Hoogstins (de laatste in deze categorie) is
opgelost zodra de Exposities-modus doorlopende exposities kon representeren,
zie de ✅-sectie hierboven.

## ❌ Geblokkeerd (0 bronnen)

DOS'46 (korfbal) is op 2026-11-28 opgelost via de Korfbal League-API, zie `scrape_dos46.py` hierboven.

## ❓ Landelijke podia — allemaal opgelost 2026-08-15 (geschiedenis)

Bij de eerste check (2026-08-14, plain requests) bleken deze grote,
commerciële venues consistent zwaar client-rendered — geen bruikbare
JSON-LD/`__NEXT_DATA__` gevonden. Op 2026-08-15 opnieuw gecheckt met een
bredere test (tellen van datum-achtige strings in de ruwe HTML i.p.v. alleen
JSON-LD/`__NEXT_DATA__`): **Melkweg en 013 Tilburg bleken alsnog gewoon
server-rendered** (de eerdere check keek specifiek naar `__NEXT_DATA__`/
JSON-LD en miste dat de HTML zelf al complete event-lijsten bevat) — nu
opgelost, zie ✅ hierboven. Landstede Hammers is ook al opgelost (2026-08-15,
zie eigen sectie hierboven — BNXT League-API, niet deze site).

TivoliVredenburg werd eerst opgelost via een Songkick-omweg (aanname: de site
zelf toonde een "Just a moment..."-Cloudflare-challenge, bewust niet
omzeild) — **op 2026-08-17 bleek die aanname niet meer te kloppen** (of nooit
volledig juist te zijn geweest) en is de scraper herzien naar een directe
aanpak, zie ✅ hierboven en decisions.md 2026-08-17.

Hedon Zwolle bleek een lege Angular-SPA-shell (7KB) te zijn, maar heeft een
eigen `/api/events`-endpoint — opgelost, zie ✅ hierboven
(`scrape_hedon.py`). GelreDome (Webflow, client-side CMS-collectie) is
opgelost met Playwright. Ziggo Dome via Ticketmaster, Ahoy via Ticketmaster,
Effenaar/De Doelen/Paradiso/Concertgebouw/Rotown/Het Paard bleken stuk voor
stuk verkeerde-URL-fouten (zie decisions.md), Doornroosje/Grand Theatre
gewoon Playwright.

**Alle 15 oorspronkelijke landelijke podia zijn nu opgelost** (2026-08-15).

## 📍 Eenmalig opgelost, geen herhaalbaar script (2 bronnen)

| Bron | Notitie |
|---|---|
| De Lawei | 320 events staan er, ooit lokaal bevestigd — geen script |
| Van Beresteyn | 98 events staan er, ooit lokaal bevestigd — geen script |

## ✋ Handmatig / jaarlijks vast (1)

Be-Wonder (~1 event) + de vaste jaarevenementen in `scrape_handmatig.py`
(Bommen Berend, Zuidlaarder Paardenmarkt, Muzieknacht Zuidlaren).

DOS'46 (korfbal) is op 2026-11-28 opgelost (`scrape_dos46.py`, zie hierboven).
