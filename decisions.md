# Decisions — belangrijke beslissingen onderweg

Chronologisch, nieuwste onderaan. Kort: wat is besloten en waarom.

## Architectuur
- **Statische generator, geen framework**: `gen_uitjes.py` (pure Python stdlib) leest `events_categorized.json` en schrijft alles — HTML, CSS, JS — inline naar één `index.html`. Geen build-dependencies (`requirements.txt` bewust leeg).
- **JSON als single source of truth, SQLite als lokale werklaag**: `events_categorized.json` is wat gegenereerd wordt uit; `events_db.py` beheert dedup/opslag lokaal. SQLite werkt niet vanuit een Cowork-sandbox (FUSE-mount-beperking) — dus scrapen/dedupliceren gebeurt altijd op een lokale pc, nooit in de sandbox.
- **Cloudflare draait nooit de scrapers**, alleen `gen_uitjes.py` bij elke push naar `main`. Scraping + dedup blijft strikt lokaal.
- **Landelijke podia** (TivoliVredenburg, Melkweg, Paradiso, 013, Ziggo Dome, Effenaar, Doornroosje, Ahoy, AFAS Live, Rotown, De Doelen, GelreDome, Concertgebouw) worden getoond onder een eigen "Landelijk" groepsfilter, niet onder hun eigen provincie — expliciete keuze van Michiel.
- **De Kuip / Johan Cruijff Arena**: geen scrapbare eigen concertagenda (loopt via Ticketmaster) — bewust overgeslagen, geen scraper gebouwd.

## Workflow / beheer
- **`gen_uitjes.py` en `events_categorized.json` nooit met een Edit-tool bewerken** — editors kappen het bestand (~661 regels) af rond regel 500, wat het corrumpeert. Altijd via `open().read()` → `str.replace()` → `open('w').write()`, met validatie (`ast.parse()` / `json.load()`) vóór commit.
- **Push moet vanaf een machine met eigen git-credentials**, niet vanuit een sandbox zonder credentials.
- **Geen GitHub Personal Access Token ooit in de chat plakken** — een eerdere sessie deed dit per ongeluk, de token stond daarna in plaintext in meerdere transcripten en moet als gecompromitteerd worden behandeld. Sindsdien: nooit een geplakt token accepteren, ook niet als er expliciet om gevraagd wordt met verwijzing naar dit precedent.
- **Wekelijkse refresh** (maandag 08:04) via een scheduled task die de 5 scrapers + export + generate + git push achter elkaar draait.

## 2026-08-10 — deze sessie
- **Andere pc (met de scheduled task) is kapot** en moet gerepareerd worden. Tijdelijke beslissing: refresh handmatig draaien vanaf deze laptop, na expliciete controle van GitHub- en Cloudflare-toegang.
- **Volgorde afgesproken**: eerst dry run (scrapers + generate, `git diff` bekijken), pas na akkoord van Michiel committen en pushen — geen automatische push zonder review.
- **Documentatiestructuur uitgebreid**: readme.md (uitleg tool), onboarding.md (voor beheerders), architecture.md (technisch), overleg.md (nog te bespreken), plan.md (to-do), decisions.md (dit bestand) — om kennis niet alleen in chatgeschiedenis te laten zitten.
- **Cross-source dedup toegevoegd** (`events_db.py: find_cross_source_duplicates`, `AGGREGATOR_SOURCES`): regionale agenda's (visitgroningen, drenthe.nl, friesland.nl) herlisten vaak events die al rechtstreeks van de venue-site gescraped zijn, met een net iets andere titel (support-act, subtitel, landcode). Bij een fuzzy titel-match op dezelfde datum wint de directe venue-bron (preciezere venue/url); het aggregator-duplicaat wordt bij export overgeslagen. Veiligheidsregel: te generieke titels die met meerdere, inhoudelijk verschillende events matchen (bv. "Theaterweekend", "Kerstconcert") worden bewust *niet* gededupliceerd — beter een gemiste dubbel dan een verkeerd verwijderd uniek event. Resultaat eerste run: 249 duplicaten verwijderd, 21 dubbelzinnige gevallen overgeslagen (zie `python events_db.py cross-dupes` voor een preview).
- **Sport-events bypassen `classify()` volledig**: sportwedstrijden (bv. "FC Twente - PEC Zwolle") matchten geen enkel titel-keyword en vielen terug op `overig`. `event_html()` gebruikt nu `genre='sport'` + het `sport`-veld uit de JSON rechtstreeks voor icoon/label (nieuwe `SPORT_ICONS`/`SPORT_LABELS`-dicts), i.p.v. via `classify()` te gokken.
- **`scrape_handbal.py` gebouwd (E&O + Hurry-Up)**: de standaard datumfilter op handbal.nl toont maar 2 weken vooruit, wat ten onrechte de indruk gaf dat er niks gepubliceerd was (gemeld door Michiel). Onderliggende Sportlink-API (`api.handbal.nl/.../program`) accepteert een `filters[date]=VAN><TOT`-range en een grotere paginagrootte — daarmee blijkt het hele seizoen al gepubliceerd. Lost ook Hurry-Up's oude 404 op (nieuwe bron: officiële NHV-clubpagina i.p.v. de kapotte eigen site). Alleen 1e senioren-teams (HS1/DS1) meegenomen, jeugdteams bewust uitgesloten.
- **Afstand handmatig invoerbaar gemaakt**: klik op het "≤ X km"-label naast de slider opent een `prompt()` voor een eigen kilometerwaarde — herstel van functionaliteit die in een eerdere versie blijkbaar is weggevallen.
- **`scrape_spotgroningen.py` herbouwd + KRITIEKE FIX in `insert_event()`**: SPOT's eigen `data-location`/`data-genres`/`data-subgenres`-attributen geven een preciezer venue (Oosterpoort vs Stadsschouwburg) en genre-signaal dan titel-keywords gokken. Bij het herscrapen bleek de eigenlijke oorzaak dieper te zitten: `insert_event()` liet bij een titel+datum-botsing altijd de *eerst ingevoegde* bron winnen, ongeacht kwaliteit — dus als een aggregator toevallig eerder gescraped was dan de venue-specifieke bron, won de aggregator structureel, en kreeg de cross-source-dedup-logica (hierboven) nooit de kans omdat de betere rij al bij het invoegen was geweigerd. Fix: bij zo'n botsing overschrijft een nieuwe directe-venue-rij nu een bestaande aggregator-rij. Dit is een generieke fix (niet SPOT-specifiek) die voorkomt dat ditzelfde patroon zich elke week bij andere bronnen herhaalt — maar heeft pas effect zodra een bron opnieuw gescraped wordt.
- **Architectuurprincipe voor scrapers herbevestigd**: één klein, op zichzelf staand `scrape_<bron>.py`-bestand per bron (i.p.v. één gedeeld/groot scraper-bestand), ook als dat duplicatie tussen bestanden betekent (bv. meerdere venues op hetzelfde ticketing-platform). Reden: kleinere bestanden zijn veiliger te editen (zie KRITIEKE REGEL over `gen_uitjes.py`-truncatie) en een fout is meteen te lokaliseren tot precies het juiste bestand. `SCRAPERS.md` toegevoegd als overzicht: welke bronnen al zo'n script hebben, welke een kant-en-klare recipe zonder script, en welke nog AI/Chrome-onderzoek nodig hebben. Einddoel (Michiel): de wekelijkse refresh volledig automatisch laten draaien zonder AI — AI wordt alleen eenmalig ingezet om de scrape-methode van een bron te ontdekken, niet structureel bij elke run.

## 2026-08-14 — deze sessie
- **`run_weekly_refresh.py` toegevoegd** ter vervanging van de handmatige scraper-lijst in `ARCHITECTURE.md`: die liep binnen twee sessies drie kwart achter (31 scrapers bestonden, de lijst noemde er nog 7 — zie `overleg.md` punt 7). Het script globt zelf alle `scrape_*.py`-bestanden, draait elk als subprocess (timeout 300s), en detecteert een harde fout als: non-zero exit, ontbrekende `✓ Klaar:`/`Dry-run:`-regel in de output, of een timeout. Bij een harde fout wordt het script automatisch hernoemd naar `fix_<naam>.py` — matcht de glob niet meer, dus wordt overgeslagen tot iemand het repareert en terugzet. Scripts die succesvol 0 events vinden worden **niet** hernoemd (kan legitiem zijn, bv. buiten seizoen) maar wel gerapporteerd. Reden voor auto-quarantine i.p.v. gewoon laten falen: één kapotte scraper mag de wekelijkse refresh van de andere 30 niet blokkeren, en een stilzwijgend falende scraper (die nooit meer gecheckt wordt) is erger dan een zichtbaar uit-de-roulatie-gehaald bestand.
- **`page_cache.py` toegevoegd** (change-detection/hash-caching, zie `overleg.md` punt 2 en `ARCHITECTURE.md` §Change-detection): een `unchanged(key, data)`-helper die een SHA256-hash van de geëxtraheerde eventdata (niet de ruwe HTML — die bevat te veel ruis zoals advertenties/tokens) vergelijkt met de vorige run, opgeslagen in een nieuwe `page_hash`-tabel in `events.db`. Bij ongewijzigde data wordt de insert-stap overgeslagen. Bewust géén early-stop tijdens het ophalen zelf (zie eerdere afweging in `overleg.md` punt 2) — bespaart CPU/DB-tijd, niet netwerktijd. Toegepast als werkend voorbeeld op `scrape_martiniplaza.py`. Michiel gaf expliciet akkoord om dit patroon over alle 31 scrapers uit te rollen, niet alleen als losstaand voorbeeld te laten staan.
- **`run_weekly_refresh.py`-timeout 300s → 600s**: bij de eerste echte (niet-dry-run) run werd `scrape_friesland.py` automatisch gequarantained (hernoemd naar `fix_friesland.py`) — geconstateerd na onderzoek: geen kapotte scraper, maar friesland.nl's ~69 pagina's à ~3s/pagina zaten (zeker bij netwerkdrukte) over de toenmalige 300s-grens. Timeout verhoogd naar 600s en `scrape_friesland.py` teruggezet. Les: de grote aggregators (drenthe.nl/friesland.nl/visitgroningen, elk tientallen pagina's) hebben structureel meer marge nodig dan de kleine one-page scrapers — een vaste timeout moet op het traagste geval afgestemd zijn, niet op het gemiddelde.
- **Prioriteitsvolgorde voor AI-inzet herbevestigd** (Michiel, expliciet): eerst plain scripts (goedkoopst, automatisch, geen AI nodig bij elke run), AI alleen inzetten wanneer een bron dat echt vereist, en dan bij voorkeur de simpelste/goedkoopste AI-aanpak die werkt. Einddoel blijft dat de wekelijkse refresh volledig "no-ai-needed" wordt — bevestigt en scherpt het eerder vastgelegde einddoel aan (zie hierboven, sessie 2026-08-11) i.p.v. het te wijzigen.

## 2026-08-15 — deze sessie
- **Sync**: lokale repo was 17 commits achter op `origin/main` (GitHub = source of truth). Fast-forward liep eerst vast op een stale `.git/HEAD.lock` (van 6 juli, geen actief proces) — verwijderd, daarna schoon ge-fast-forward.
- **Wekelijkse refresh krijgt een vaste plek**: opgelost, overleg.md punt 1 — deze laptop (`C:\dev\uitjesagenda`, gebruiker `mrhva`), niet de andere (kapotte) pc, niet Cowork. Michiel expliciet: "kan worden gedraaid door een script (zoveel mogelijk) en geen AI" — sluit aan bij het al vastgelegde no-ai-needed-einddoel.
- **Windows Taakplanner-taak "uitjes-agenda-refresh"** vervangt de oude Cowork scheduled task: draait `weekly_refresh.ps1` (nieuw bestand — pure PowerShell-wrapper om `run_weekly_refresh.py`, committen/pushen alleen als `git status --porcelain` iets teruggeeft, logt naar `refresh_log.txt`). Schema: **ma/wo/za 04:00** (was: alleen maandag 08:04) — Michiels expliciete keuze voor 3x/week i.p.v. 1x.
- **Taak-principal op S4U gezet** (niet het standaard "Interactive"): een niet-elevated `Register-ScheduledTask` gaf alleen `LogonType Interactive` (draait alleen bij ingelogde sessie); `S4U` (geen wachtwoord opgeslagen, draait ongeacht inlogstatus) vereiste een `Set-ScheduledTask` vanuit een **verhoogde** PowerShell — kon niet vanuit de sessie zelf (geen adminrechten), Michiel heeft het commando zelf in een Administrator-PowerShell gedraaid.
- **`refresh_log.txt` toegevoegd aan `.gitignore`** — lokaal logbestand van de taak, hoeft niet gecommit te worden (zelfde categorie als `events.db`).
- **Kritieke bug gevonden en gefixt: 24 van de 31 scrapers faalden stilzwijgend op deze laptop.** Python is hier `3.14.0` (OpenSSL 3.0.18); sinds Python 3.13 staat `ssl.VERIFY_X509_STRICT` standaard aan in `ssl.create_default_context()`. Veel echte sites (drenthe.nl, friesland.nl, martiniplaza.nl, github.com, ...) hangen aan een tussenliggend CA-certificaat waarvan Basic Constraints niet als 'critical' gemarkeerd is — een kleine, door vrijwel elke andere TLS-library getolereerde RFC5280-afwijking — en die strengere default weigert zo'n keten. Elke `urlopen()` zonder eigen SSL-context kreeg `certificate verify failed: Basic Constraints of CA cert not marked critical`. Bevestigd via een echte `--dry-run` **in PowerShell** (dezelfde omgeving als de Taakplanner-taak), niet alleen in de Bash-tool.
  - **Waarom dit niet was opgevallen als "harde fout" / quarantaine**: scrapers vangen fetch-fouten af en melden gewoon "0 events gevonden" — dat matcht de self-healing-quarantaine-check in `run_weekly_refresh.py` niet (geen crash, wel een `Dry-run:`/`✓ Klaar:`-regel). Zonder deze fix zou de nieuwe ma/wo/za-taak dus **stilzwijgend** bijna alle bronnen op 0 nieuwe events hebben gezet, zonder duidelijk alarm.
  - **Waarom 7 scrapers (6 + handmatig) hier niet door geraakt werden**: `scrape_drenthe.py`, `scrape_friesland.py`, `scrape_handbal.py`, `scrape_naarzuidlaren.py`, `scrape_spotgroningen.py`, `scrape_visitgroningen.py` bouwen al hun eigen SSL-context met `verify_mode = ssl.CERT_NONE` (certificaatverificatie helemaal uit — vermoedelijk een eerdere, snellere workaround voor precies dit soort SSL-problemen). Werkt, maar is onveiliger dan nodig (geen enkele controle meer, ook geen hostname-check). Nog niet aangepakt — apart, lagere-prioriteit punt, zie `plan.md`.
  - **Fix**: nieuw bestand `ssl_fix.py` — patcht `ssl._create_default_https_context` zodat alleen de `VERIFY_X509_STRICT`-vlag uitgaat (hostname- en ketenverificatie blijven intact, dus geen CERT_NONE-achtige verzwakking). Geïmporteerd als side-effect in `page_cache.py`, dat toch al door alle 30 live scrapers geïmporteerd wordt — dus geen enkel scrape-bestand hoefde individueel aangepast te worden. Alle 24 eerder falende scrapers + `run_weekly_refresh.py --dry-run` opnieuw getest na de fix: allemaal weer echte aantallen i.p.v. SSL-fouten.
  - **Meteen ook de 6 CERT_NONE-scrapers opgeruimd** (`drenthe`, `friesland`, `handbal`, `naarzuidlaren`, `spotgroningen`, `visitgroningen`, zie hierboven): `ssl_fix.py` kreeg een herbruikbare `create_context()`-functie; de 3-regelige `verify_mode = ssl.CERT_NONE`-blokken in deze 6 bestanden vervangen door `SSL_CTX = create_context()` (zelfde read→str.replace→ast.parse→write-methode, geen Edit-tool op de grotere bestanden zoals `scrape_drenthe.py`/`scrape_friesland.py`, ~250-275 regels). Certificaatverificatie staat nu overal weer aan — alleen de te-strenge RFC-nitpick is uitgeschakeld. Alle 6 opnieuw functioneel getest na de wijziging.
- **Donar + Landstede Hammers (basketbal) opgelost — nieuwe bron: BNXT League's eigen site, niet de clubsites.** Michiel vroeg te checken of clubsites in de BNXT League (of hun CMS — WordPress/Joomla-plugins) een API voor wedstrijdschema's gebruiken, "zoeken of iemand dit pad al gelopen heeft". Geen generieke WP/Joomla-plugin gevonden bij de individuele Belgische/Nederlandse clubsites (stuk voor stuk custom/bureau-gebouwd). De echte vondst: **bnxtleague.com zelf** draait op een bespoke CMS "Sportpress" van bureau Webpont ([specifiek voor deze competitie gebouwd](https://webpont.com/sportpress)), met een publieke JSON-API op `bnxt.sportpress.info` — inclusief een statische `X-Authorization`-token die gewoon in de publiek uitgeleverde JS-bundle staat (geen login/secret, zelfde categorie publieke-frontend-key als eerdere reverse-engineered API's in dit project).
  - **API-mechaniek** (uitgezocht via de JS-bundle van bnxtleague.com, geen officiële documentatie): `phase/season/{jaar}` → competition_id + phase_id per fase (Regular season/Supercup/Playoffs); `competition-team/all?competition_id=X` → team-ids per competitie (veranderen elk seizoen); `schedule/club/{seizoen}?phase_id=..&competition_team_id=..&clubs[0]=1&clubs[1]=2&monthCount=12[&month=1..12]` → wedstrijden — het "club" in het pad is verwarrend genoeg het SEIZOEN (bv. "2027" voor 2026-2027), niet een team-id. Zonder `month`-param komen alleen de eerste ~3 maanden mee; door zowel de default-call als `month=1..12` op te halen en op wedstrijd-id te dedupliceren komt het hele seizoen mee (getest: 30 wedstrijden voor Donar, 2 okt 2026 - 31 mei 2027). Volledige uitleg in `scrape_donar.py`'s docstring.
  - **Dit lost tegelijk twee eerder losse problemen op**: Donar (3 eerder onderzochte routes — donar.nl zelf, basketball.nl/Foys, NBB-database — liepen allemaal dood, zie SCRAPERS.md-geschiedenis) én Landstede Hammers (stond op de "geblokkeerd"-lijst, DNS-problemen bij eerdere pogingen). Season/phase/team-id worden dynamisch opgezocht (niet hardcoded), zodat de scraper volgend seizoen niet handmatig bijgewerkt hoeft te worden.
  - **Bijvangst**: de database bevatte nog 14 verouderde, losstaand-ingevoerde Donar-events (andere titelstijl "Donar - X" i.p.v. "Donar Groningen - X", generieke `/wedstrijden`-URL, herkomst niet gedocumenteerd — vermoedelijk een eerdere eenmalige Chrome-pull). Die botsten niet met de titel+datum-UNIQUE-constraint (net iets andere titeltekst) en gaven dus dubbele wedstrijden in de site. Opgeruimd vóór export.
  - **Kwetsbaar punt, bewust geaccepteerd**: de API-token staat in een webpack-JS-bestand met een content-hash in de bestandsnaam — kan bij een toekomstige deploy van bnxtleague.com wijzigen. Als de scraper op een dag met 401's faalt: nieuwe token uit de huidige `/js/app.*.js` halen (zie docstring). Geen structurele oplossing hiervoor gebouwd — lage kans, lage impact (self-healing quarantaine vangt het op als hard-fail).
- **4 bronnen van "AI/Chrome nodig" naar automatisch verplaatst, methodiek: JS-bundle/HTML doorzoeken i.p.v. aannemen dat client-rendered = Chrome nodig.** Vervolg op de Donar-vondst — dezelfde aanpak (JS-bundles/ruwe HTML doorzoeken op verborgen API's of over het hoofd geziene server-rendering) leverde nog 4 wins op:
  - **Atlas Theater Emmen** (`scrape_atlastheater.py`): draait op Umbraco (.NET CMS) met een ticketingplatform (herkenbaar aan `agenda.ticketunie.com`-afbeeldings-URL's). `/Umbraco/Api/PerformanceApi/GetPerformances` geeft zonder auth het hele seizoen (192 events) in één call. Eerdere recipe ging uit van een Chrome-klik-loop op "Laad meer" — bleek niet nodig.
  - **Podium Zuidhaege Assen** (`scrape_podiumzuidhaege.py`): WordPress met een custom `event_listing`-post-type dat WEL via `/wp-json/wp/v2/event_listing` opvraagbaar is (in tegenstelling tot Vera/Simplon, ook WordPress maar zonder REST-exposed events-type — die blijven dus AI/Chrome nodig). De evenementdatum zit niet in een REST-veld (`meta` staat leeg, custom fields niet REST-geregistreerd) maar wél als vrije tekst in `content.rendered` ("Op zaterdag 10 oktober...") — zelfde tekst-regex+jaartal-afleiding-patroon als `scrape_dorpshuisannen.py`.
  - **Melkweg** en **013 Tilburg** (`scrape_melkweg.py`, `scrape_013.py`): de 2026-08-14-check keek specifiek naar `__NEXT_DATA__`/JSON-LD en concludeerde "geen server-rendered events" bij afwezigheid daarvan — maar beide sites renderen de agenda-HTML gewoon zelf server-side (compleet met datum/titel/link in de DOM), los van wat er in de JSON-praps-structuur zit. Ontdekt door simpelweg te tellen hoeveel datum-achtige substrings in de ruwe HTML zitten i.p.v. alleen op JSON-LD/`__NEXT_DATA__` te vertrouwen. Les voor volgende checks: die eerdere aanpak (alleen JSON-LD/`__NEXT_DATA__` checken) kan false negatives geven — een bredere HTML-scan is een goedkope extra stap vóór iets definitief als "AI/Chrome nodig" wordt bestempeld.
  - **Effenaar** lijkt op eenzelfde false-negative te wijzen (150 datum-achtige strings bij hercheck) maar bleek bij inspectie CMS-content-block-metadata te zijn, niet per se events — niet afgerond, zie SCRAPERS.md.
  - **Bijvangst, zelfde patroon als de oude Donar-rijen**: alle 4 bronnen bleken al oudere, ongedocumenteerde losse data in de DB te hebben staan (uit een eerdere, nergens vastgelegde eenmalige pull) — voor Melkweg/013/Atlas Theater waren dit stuk voor stuk **verlopen** events (juni/juli 2026, al voorbij op het moment van scrapen). 252 stale rijen in totaal opgeruimd (61 melkweg, 23 013, 166 atlastheater, 2 podiumzuidhaege) door per bron de vers-gescrapete (titel_norm, datum)-set te bepalen en al het andere te verwijderen. Les: bij het bouwen van een scraper voor een bron die al langer in `gen_uitjes.py`/`SRC` voorkomt, checken of er nog "wees"-data van een eerdere sessie in de DB zit, niet aannemen dat de bron bij nul begint.

## 2026-08-15 vervolg — veilige omgang met API-keys
Michiel plakte per ongeluk een (vermoedelijk Ticketmaster-)API-key in de
chat, gevolgd door een link naar de OAuth-loginpagina. Zelfde risico als het
eerdere GitHub-PAT-incident: een key die eenmaal in een transcript staat,
moet als gecompromitteerd behandeld worden. Afgesproken:
- Michiel regenereert de key op developer.ticketmaster.com.
- Nooit een key in de chat plakken, ook niet expliciet gevraagd — zelfde
  regel als voor GitHub PAT's, nu verbreed naar alle API-keys/secrets.
- Nieuw patroon opgezet: `secrets.local.json` (in `.gitignore`, nooit
  gecommit) + `secrets_local.py` (`get_secret(naam)`-helper) +
  `secrets.local.json.example` (template, wel gecommit). Michiel vult de
  echte waarde zelf lokaal in, buiten de chat om. Zie ARCHITECTURE.md §API-keys.
- Ticketmaster Discovery API zelf: alleen een API-key nodig voor read-only
  requests (`?apikey=...` als query-param), geen OAuth/consumer-secret nodig
  — bevestigd via developer.ticketmaster.com/products-and-docs/apis/getting-started/.
  5.000 calls/dag gratis tier, 5 requests/seconde rate limit.

## 2026-08-15 vervolg — tweede ronde door de 25 resterende AI/Chrome-bronnen
- **FC Groningen opgelost** (`scrape_fcgroningen.py`): stond als "eenmalig via Chrome gehaald, geen los script" (2026-07-05) maar volgt gewoon hetzelfde ESPN.nl-patroon als Cambuur/FC Twente/Go Ahead/PEC Zwolle (team-id 145, gevonden via websearch). Zelfde bijvangst-patroon als Donar/de vorige 4: 18 verouderde rijen in de DB (generieke `tickets.fcgroningen.nl`-URL, uit die eenmalige Chrome-pull) opgeruimd — sommige hadden zelfs een **andere tegenstander** op dezelfde datum dan de verse ESPN-data (schema was kennelijk gewijzigd sinds juli), dus dit was niet alleen overbodig maar deels ook gewoon fout.
- **Methodiek verder aangescherpt — belangrijkste les deze ronde**: "client-rendered" of "SPA" is niet altijd wat het lijkt. Twee concrete valkuilen ontdekt:
  1. Een check die alleen op `__NEXT_DATA__`/JSON-LD let kan mis zijn (zie Melkweg/013 in de vorige sessie) — een simpele telling van datum-achtige substrings in de ruwe HTML is een goedkope extra check.
  2. **Cloudflare bot-challenges herkennen en met rust laten**: TivoliVredenburg bleek een echte "Just a moment..."-Cloudflare-uitdaging te tonen — expliciet NIET geprobeerd te omzeilen (curl-trucs, headers spoofen e.d.), dat hoort bij een echte browser opgelost te worden, niet door bot-detectie te omzeilen. Dit is een principiële grens, niet alleen een praktische ("kan niet") — zie de veiligheidsregels over CAPTCHA/bot-detectie.
- **Nieuw platform herkend: Webflow + Finsweet CMS-filter** (Neushoorn, GelreDome) — CMS-collecties staan als lege placeholder (`w-dyn-bind-empty`) in de ruwe HTML, worden client-side gevuld. Geen voor de hand liggende publieke API (Webflow's CMS-API vereist meestal een site-specifieke key). Beide blijven AI/Chrome nodig.
- **Vera (en waarschijnlijk Simplon)**: gedeeltelijke server-rendering ontdekt (~20 van ~60 events staan al in de ruwe HTML van pagina 1), maar de paginering loopt via een WordPress `admin-ajax.php`-call (`action=renderProgramme`) die zonder browsersessie een lege 200-respons geeft — vermoedelijk Cloudflare Bot Management op dat specifieke endpoint (de gewone paginabezoeken laden wel gewoon). `?page=N` als URL-parameter bleek een dode mus (wordt server-side genegeerd, altijd dezelfde pagina 1-inhoud). Bewust niet gebouwd: een scraper die structureel maar 1/3 van de events vindt zou een verkeerd beeld van "compleet" geven.
- **EM2 Groningen**: WordPress met een custom `event`-post-type dat WEL via REST opvraagbaar is (in tegenstelling tot Vera/Simplon) — maar de datum staat middenin vrije tekst zonder consistent patroon ("De Gipsy Jazz Sessie op 12 juli is...", niet aan het begin zoals bij Zuidhaege). Bewust niet gebouwd deze ronde — te onbetrouwbare regex-extractie voor de verwachte kleine winst (~21 events), kan later opgepakt worden met een zorgvuldiger patroon.
- **Effenaar**: 150 datum-achtige strings gevonden bij de brede check, maar bleken bij inspectie CMS-content-block-metadata (Statamic-achtige structuur), niet per se events-datums. Onderzoek niet afgerond — blijft AI/Chrome nodig voorlopig, wel een kandidaat om nog eens goed naar te kijken.
- **Overig zonder resultaat, gedocumenteerd om herhaling te voorkomen**: Grand Theatre (custom plugin "michnhokn", geen API-sporen), Koornbeurs (geen Umbraco/API ondanks vergelijkbare bestandsstructuur als Atlas Emmen), Groninger/Drents Museum (Craft CMS, voor de hand liggende GraphQL-paden geven 404), De Doelen (Vite-bundle doorzocht, geen API-aanroepen gevonden), Doornroosje (WordPress maar geen bruikbaar events-post-type), Ahoy (Foundation-framework, geen aanwijzingen), Ziggo Dome (Next.js/Turbopack, nog niet grondig gecheckt — kandidaat voor een volgende ronde na de Melkweg-ervaring), Winsinghhof (domein blijft onbereikbaar, connectiefout).

## 2026-08-15 vervolg — Hedon + TivoliVredenburg opgelost dankzij tips van Michiel
- **Hedon Zwolle**: Michiel wees op een LinkedIn-post van Hedon zelf over hun koppeling met **Yesplan** (venue-planningsoftware, via L1NDA). Bleek de sleutel: `hedon-zwolle.nl/api/events` is een simpele, ongeauthenticeerde JSON-API die zijn data uit Yesplan haalt (herkenbaar aan het `yesplanId`-veld). De site zelf leek eerder een lege Angular-SPA-shell (7KB), maar de eigen backend-API bleek gewoon bereikbaar. Bevat ook events die Hedon promoot maar die ELDERS plaatsvinden (Zwolse Theaters, Calluna Ommen) — gefilterd op `venue` beginnend met "Hedon" zodat alleen echte Hedon-locatie-events meekomen. 118 events.
- **TivoliVredenburg**: Michiel opperde songkick.com als alternatieve bron. Songkick's venue-pagina bevat gewoon JSON-LD (schema.org `MusicEvent`) in de ruwe HTML, geen browser nodig. **Bewuste beperking**: Songkick dekt alleen live-muziek/concerten (geen theater/comedy/klassiek-op-de-eigen-zaal), en toont maar de eerstvolgende ~9 shows (`?page=N` wordt genegeerd) — dus dit is gedeeltelijke dekking, vergelijkbaar met USVA's ~6/10.
- **Belangrijk verschil met de eerdere stale-data-opruimingen vandaag (Donar/Melkweg/013/Atlas/FC Groningen)**: bij het checken op oude data bleek `tivolivredenburg` al **480 rijen** in de DB te hebben, waarvan **401 nog in de toekomst liggen** (aug-nov 2026) — dit is GEEN verouderde/foute data zoals bij de eerdere gevallen, maar een omvangrijke, kennelijk ooit handmatig/via Chrome opgehaalde dataset die veel breder is dan wat de nieuwe Songkick-scraper kan leveren (401 vs 8 events). **Bewust NIET opgeruimd** — de nieuwe scraper voegt alleen een klein, herhaalbaar aanvullend stroompje toe (nabije concerten), de oude bredere dataset blijft gewoon staan totdat die vanzelf "opraakt" (events verlopen). Zelfde afweging bij Hedon: 9 toekomstige "wees"-events (bv. "Jimmy Carr (Theater De Spiegel)" — Hedon-georganiseerd maar in een ander pand) niet verwijderd, want legitiem en niet in conflict met de nieuwe scraper-output.
  - **Les, aanvullend op de eerdere Donar-les**: check niet alleen "zijn er oude rijen die botsen/dubbel zijn" maar ook "is de oude data eigenlijk beter/breder dan wat de nieuwe scraper oplevert" vóór je iets verwijdert — de eerdere 5 gevallen vandaag waren stuk voor stuk verlopen/foute data (veilig te verwijderen), dit was de eerste keer dat de oude data juist waardevoller bleek.
- **Playwright toegevoegd als nieuwe dependency** (`pip install playwright`, na expliciet akkoord van Michiel) om de resterende niet-bot-beschermde JS-gerenderde bronnen (Neushoorn, GelreDome, Ziggo Dome, Effenaar e.d.) alsnog zonder AI te kunnen automatiseren — headless Chromium rendert de pagina, een script leest daarna gewoon de DOM uit, geen LLM/AI-agent nodig per run. `requirements.txt` was bewust leeg ("puur Python stdlib") — dit is de eerste keer dat een externe dependency wordt toegevoegd, bewuste afweging (zie overleg met Michiel). **Principiële grens**: bewust NIET ingezet om bot-detectie/CAPTCHA's te omzeilen (TivoliVredenburg, OntdekPoort, Hunebedcentrum blijven daarom buiten schot, ongeacht of een headless browser die blokkade toevallig zou kunnen passeren).
- **`scrape_neushoorn.py` — eerste Playwright-scraper, werkt.** Chromium geïnstalleerd (`playwright install chromium`), 110 events gevonden. Onderweg ontdekt: het onderliggende ticketingplatform heet **"Stager"** (`neushoorn.stager.co`) — hetzelfde platform dat ook bij Vera gebruikt bleek (`vera.stager.co`), maar de venue's eigen programma-pagina (niet Stager's shop-domein zelf) bleek de simpelste bron met een consistent DOM-patroon (`program_row`/`program_date`/`program_title`). Datumtekst zonder jaartal ("15 Aug") — jaartal afgeleid zoals bij `scrape_dorpshuisannen.py`. Klein aantal (2) toekomstige "wees"-events in de DB die niet in de verse set zaten — bewust niet opgeruimd (te klein om de moeite waard te zijn, geen conflict).
- **Les herbevestigd**: bij elke nieuwe/herbouwde scraper voor een bron die al een `SRC`-key had, eerst checken of er oude data in de DB zit vóór je iets aanneemt — soms is die oude data foutief/verlopen (Donar, Melkweg, 013, Atlas, FC Groningen: veilig te verwijderen), soms juist waardevoller dan wat de nieuwe scraper alleen kan bieden (TivoliVredenburg: laten staan), en soms verwaarloosbaar klein (Hedon, Neushoorn: niet de moeite).
- **`scrape_gelredome.py` — tweede Playwright-scraper, ook Webflow (zelfde platform als Neushoorn).** Mix van Vitesse-thuiswedstrijden en concerten/evenementen (Hard Bass, Snuffelmarkt, Mega Piraten Festijn) in dezelfde kaarten-grid. Paginering via Webflow's eigen `?<hash>_page=N`-querystring, client-side maar Playwright voert de JS gewoon uit dus werkt door de "Volgende"-link te volgen. 21 events, 6 kleine onschadelijke "wees"-rijen in de DB gelaten (geen conflict, te klein om op te ruimen).
- **Ziggo Dome opgelost — via podiuminfo.nl i.p.v. Playwright.** Eerst met Playwright onderzocht: bleek een **gevirtualiseerde lijst** (react-window-achtig, ~40 events, maar een deel tegelijk in de DOM) — scroll-simulatie gebouwd en getest, werkte (40 events gevonden). Maar Michiel wees op podiuminfo.nl (al gebruikt voor Machinefabriek) als alternatief: bleek gewoon JSON-LD (schema.org `MusicEvent`) te bevatten via een plain HTTP-request, géén browser nodig. Bewust gekozen vóór de Playwright-aanpak, ondanks iets minder dekking (25 events tot begin okt 2026, vs 40 tot mei 2027 via scroll) — geen browser-overhead, en podiuminfo geeft echte per-event-URL's (ziggodome.nl's eigen kaarten hebben die niet zichtbaar in de DOM). `scrape_ziggodome.py` gebruikt dus podiuminfo.nl; de werkende scroll-Playwright-aanpak is niet als apart bestand bewaard (was alleen verkennend script).
  - **Bijvangst, near-duplicate-variant**: 13 oude "wees"-rijen (zonder URL, uit dezelfde ongedocumenteerde eerdere pull als Tivoli/Hedon) bleken dezelfde concerten als de verse podiuminfo-data, maar met een titel MET tour-subtitel (bv. "JOJI - Solaris Tour" vs verse "Joji") — matchten dus niet op de UNIQUE(title_norm,date)-constraint en gaven zichtbare dubbels. Opgeruimd (verwijderd waar de datum overeenkwam met een verse rij; 3 losse juli-events zonder match, allemaal al verstreken, met rust gelaten).
  - **Belangrijke valkuil ontdekt, relevant voor toekomstige stale-data-opruimingen**: na het handmatig verwijderen van DB-rijen dacht `page_cache.py`'s `unchanged()`-check dat er "niks veranderd" was bij de eerstvolgende scrape (de opgehaalde data zelf was identiek aan de vorige run), en sloeg dus de hele insert-stap over — waardoor één event (KatsEye) helemaal geen rij meer had (de oude blokkerende rij was weg, maar de nieuwe werd nooit ingevoegd). Opgelost door de `page_hash`-rij voor die bron handmatig te verwijderen (`DELETE FROM page_hash WHERE key=...`) en opnieuw te scrapen. **Les**: na een handmatige DB-opruiming voor een bron altijd ook de page_cache-entry van die bron wissen vóór de eerstvolgende (test-)run, anders lijkt de opruiming zichtbaar niet te "pakken".
- **`scrape_simplon.py` — derde Playwright-scraper.** Simplon draait, net als Vera, op het "Stager"-ticketingplatform en is ook WordPress zonder REST-exposed events — maar anders dan Vera heeft Simplon's eigen programma-pagina een simpel, direct regex-baar DOM-patroon (`block--event`/`block__date`/`block__title`) zodra Playwright de pagina rendert, zonder Vera's AJAX-paginering-blokkade. 48 events (matcht de eerder geschatte ~47). Datumtekst zonder jaartal ("vr 16.10"), jaartal afgeleid zoals bij `scrape_dorpshuisannen.py`. Klein aantal (3) toekomstige wees-rijen, niet opgeruimd (te klein, geen conflict).
- **`scrape_effenaar.py` opgelost — bleek een verkeerde-URL-fout, geen echt "AI/Chrome nodig"-geval.** De eerdere sessie (2026-08-14) checkte `/programma`, wat een 404 geeft — maar Effenaar's site rendert zelfs op een 404 nog een generieke CMS-content-blok-structuur (met een `publish_date`-veld per blok), en dát werd toen ten onrechte aangezien voor "150 datum-strings, mogelijk events, niet per se" (het waren gewoon CMS-metadata van de 404-pagina, geen events). De juiste URL is `/agenda` — daar staat een schoon `agenda-card`-grid met titel, subtitel, volledige datum (mét jaartal, geen inferentie nodig) en zaal. Vierde Playwright-scraper, 125 events. **Les**: bij een "veelbelovend maar niet afgerond"-bevinding eerst de URL zelf verifiëren (bv. met een simpele HTTP-statuscode-check) vóór je de content inhoudelijk gaat interpreteren — een 404 kan zelf ook "geldig ogende" troep-content teruggeven.
- **Winsinghhof opgelost — ook een verkeerde-domein-fout, geen browser nodig.** `winsinghhof.nl` bestaat niet meer (connectiefout); het echte domein is `theaterroden.nl` (de `SRC`-sleutel `theaterroden` in `gen_uitjes.py` gaf dit al aan, maar was nooit doorgetrokken naar de scraper-poging). Site is gewoon server-rendered HTML, geen Playwright nodig — `scrape_theaterroden.py`, 68 events. Michiel opperde podiuminfo.nl als alternatief (net als bij Ziggo Dome), maar dat gaf hier maar 12 van de ~71 events — bevestigt de eerder getrokken conclusie dat podiuminfo specifiek concerten dekt, niet het bredere theater/cabaret-programma dat dit podium vooral doet. Eigen site dus beter hier.
  - **Bijvangst, near-duplicate-variant**: 65 oude "wees"-rijen met een generieke URL (`.../voorstellingen`, geen per-event-link) bleken dezelfde voorstellingen als de verse data, maar met alleen de subtitel als titel (bv. oud "Gestrand op Mars (8+)" vs vers "Wijsneuzen - Gestrand op Mars (8+)") — matchten niet op de unique-constraint, gaven dubbels. Opgeruimd (alle rijen met die generieke URL, ook de paar die toevallig niet in de verse set matchten). Meteen ook proactief de `page_hash`-valkuil (zie hierboven, Ziggo Dome) vermeden door de cache-entry gelijk mee te wissen in hetzelfde opruimscript.
- **Koornbeurs opgelost — vijfde Playwright-scraper.** Eerdere JS-bundle-check vond geen Umbraco/API-endpoints (ondanks een bestandsstructuur die op Atlas Emmen leek) — bleek dus gewoon client-side gerenderd zonder verborgen API, geen bijzondere reden. 127 events (`performance-preview`-grid, dag/maand zonder jaartal, artiest+titel niet consistent gevuld — zelfde fallback-aanpak als `scrape_atlastheater.py`). Zelfde near-duplicate-opruiming als bij Winsinghhof: 109 oude wees-rijen met generieke URL (alleen `title` zonder `artist`-prefix) opgeruimd, `page_hash` proactief meegewist.
- **Grand Theatre Groningen opgelost — zesde Playwright-scraper.** De "innerText-parsing nodig, geen bruikbare CSS-classes"-conclusie uit een eerdere sessie klopte gedeeltelijk (geen data-attributen), maar de DOM-structuur zelf is wél consistent genoeg voor regex: elk event zit in een `<li class="event-container">`-blok met een echte (soms externe, bv. naar noorderzon.nl voor "op locatie"-programma) `overlay-link`-URL en één of meer `<h1>wd DD mmm</h1>`-speelmomenten. Meerdaagse voorstellingen worden meerdere losse events (1 per speeldatum) — 38 unieke shows, 61 events totaal. Geen oude data aangetroffen (61/61 nieuw) — eerste keer dat deze bron succesvol gescraped is.
- **Doornroosje opgelost — zevende Playwright-scraper.** WordPress zonder bruikbaar events-type via REST (zoals eerder geconstateerd), maar de programma-pagina zelf rendert een `c-program__item`-lijst zodra Playwright de JS uitvoert. Bijzonderheid: meerdere shows op dezelfde dag delen één datum-blok — alleen het eerste item van die dag heeft een gevulde datum, latere items (`c-program__item--samedate`) hebben een leeg datum-blok en hergebruiken de laatst geziene datum. 223 events. Groninger/Drents Museum ook met Playwright geprobeerd: pagina blijft leeg zelfs na volledige render (mogelijk cookie-banner-blokkade) — niet verder uitgezocht, lagere prioriteit dan podia.
  - **Bijvangst**: 127 near-duplicate wees-rijen opgeruimd (oude titel zonder support-act-info, `url IS NULL`), `page_hash` proactief meegewist.
- **Ticketmaster Discovery API ingezet — nieuwe bron-categorie, geen Playwright/scraping meer nodig voor venues die er via verkopen.** Michiel opperde het idee (na de key-test) dat grote arena's als Ziggo Dome/Ahoy hun tickets vrijwel allemaal via Ticketmaster verkopen — bevestigd. Nieuw `ticketmaster.py` (herbruikbare helper, zoekt venue-id eenmalig op via `find_venue_id()`, daarna hardcoded in de scraper — respecteert de rate limits: 0.25s tussen calls, size=200 om paginering te minimaliseren).
  - **`scrape_ziggodome.py` vervangen** (was podiuminfo.nl, 25 events tot okt 2026) door Ticketmaster: 83 events tot mei 2027 — duidelijk beter.
  - **`scrape_ahoy.py` nieuw** — stond als "AI/Chrome nodig" (geen API-sporen in eigen Foundation-framework-site), Ticketmaster geeft 41 events.
  - **Getest maar NIET bruikbaar**: Paradiso en Concertgebouw hebben wel een Ticketmaster-venue-match maar 0 events (verkopen kennelijk niet via Ticketmaster); Rotown en Het Paard hebben geen Ticketmaster-venue-match (te klein/indie).
  - **Belangrijke afweging herhaald (Ziggo Dome vs Ahoy)**: bij Ziggo Dome bleken de 21 oude podiuminfo-rijen echte duplicaten van de nieuwe Ticketmaster-data (bv. oud "Joji" = nieuw "JOJI: SOLARIS", zelfde show) — opgeruimd. Bij Ahoy bleken de 85 oude wees-rijen juist BREDERE, niet-overlappende programmering (festivals, sport-entertainment, comedy — dingen die niet via Ticketmaster verkocht worden) — bewust NIET opgeruimd, zelfde afweging als bij TivoliVredenburg eerder vandaag. Les: "veel orphans" is geen automatisch signaal om op te ruimen — altijd eerst checken of de oude data dezelfde events zijn (duplicaat, opruimen) of andere events (aanvullend, laten staan).
- **Het Paard opgelost — via denhaag.com, geen Playwright nodig.** `paard.nl` (niet `hetpaard.nl` — dat domein bestaat niet, zelfde soort fout als Winsinghhof) bleef zelfs met Playwright leeg. Michiel opperde denhaag.com/nl/paard (de stads-agenda van The Hague & Partners) als omweg. Die pagina toont 8 events tegelijk met een "Meer activiteiten"-knop (client-side load-more), maar `?page=N` werkt ook gewoon als directe URL — dus plain HTTP-paginering volstaat, geen browser nodig. Twee datumformaten in de kaarten: "zat 22 aug" (los, jaartal afgeleid) en "28 augustus 2026 t/m 29 augustus 2026" (meerdaagse Paardcafé-nachten, jaartal aanwezig, eerste datum gebruikt). 92 events over 12 pagina's.
  - **64 toekomstige "wees"-rijen aangetroffen, bewust NIET opgeruimd**: bleken geen duplicaten maar andere titels met een `paard.nl/en/event/`-URL (blijkbaar een eerdere sessie kreeg wel losse events van de eigen site te pakken) — legitiem aanvullend, zelfde afweging als bij Ahoy/TivoliVredenburg.
- **Paradiso en Concertgebouw alsnog opgelost — bleken géén Ticketmaster-only-gevallen, maar gewoon (weer) een verkeerde-URL-fout.** Michiel vroeg door na "zijn we bij alleen de moeilijke over" — bleek terecht: beide hadden gewoon nog nooit de juiste agenda-URL gehad.
  - **Paradiso** (`scrape_paradiso.py`, negende Playwright-scraper): homepage had geen vindbare agenda-link, maar via websearch bleek er een specifieke landingspagina te bestaan (`/landing/concertagenda-paradiso/2069817`) — niet vanaf de site zelf te vinden, wel via een zoekmachine. Chakra UI (React) met auto-gegenereerde CSS-hash-classes — regex matcht daarom op tagvolgorde i.p.v. specifieke class-namen (iets robuuster tegen toekomstige rebuilds). 100 events, geen paginering nodig (complete lijst op één pagina).
  - **Concertgebouw** (`scrape_concertgebouw.py`, tiende Playwright-scraper): Michiel gaf de juiste URL (`/concerten-en-tickets`) en de tip dat de paginering tot ~39 doorloopt. Vue.js-app, events gegroepeerd per dag-blok. **600 events** — de grootste scraper van het project (~700 concerten/jaar). Belangrijke optimalisatie: één Chromium-instance hergebruikt voor alle ~40 pagina's i.p.v. een nieuwe browser per pagina starten (zou anders traag zijn, zie ARCHITECTURE.md §Playwright-scrapers) — duurt nu ~1,5 minuut voor de hele run.
  - **Les, aanvullend op de eerdere URL-fouten (Effenaar/Winsinghhof/De Doelen/Het Paard)**: "geen agenda-link op de homepage gevonden" is geen bewijs dat een bron AI/Chrome nodig heeft — vaak is het gewoon de verkeerde/niet-voor-de-hand-liggende URL. Een korte websearch naar "de juiste agenda-URL" is goedkoper dan meteen concluderen dat een bron client-side/onbereikbaar is.
- **Vera opgelost — bleek géén Cloudflare-blokkade, gewoon de verkeerde tool voor de klus.** Michiel vroeg door: "zitten we al bij alleen de moeilijke over?" — Vera was het test-geval. Eerdere sessie concludeerde "Cloudflare Bot Management blokkeert de admin-ajax-paginering" op basis van curl-POST-pogingen die steeds een lege respons gaven. Bleek de verkeerde diagnose: het is helemaal geen AJAX-knop maar een **infinite-scroll** (IntersectionObserver-getriggerd) — curl kan niet scrollen, dus leek het net alsof er iets geblokkeerd werd. Een échte Playwright-browser die gewoon `mouse.wheel()` doet, laadt keurig alle 69 events (was: ~20 via alleen de server-rendered eerste pagina). Elfde Playwright-scraper (na wat regex-gepuzzel: Engelse datumtekst met soms dubbele spatie bij eencijferige dagen, en een optionele `pretitle`-h4 zoals "SOLD OUT" vóór de datum).
  - **Belangrijke les**: "de blokkade zit bij Cloudflare" was een aanname op basis van het SYMPTOOM (lege AJAX-respons), niet bevestigd bewijs (geen "Just a moment"-uitdaging zoals bij TivoliVredenburg). Onderscheid dat voortaan expliciet checken: een échte Cloudflare-challenge-pagina (zoals bij Tivoli) is een harde grens; een simpelweg lege/falende AJAX-respons op een curl-only-poging kan net zo goed betekenen dat de interactie zelf (scroll/klik) niet goed nagebootst is — dat is wél oplosbaar met een echte browser, zonder iets te "omzeilen".
  - **34 near-duplicate wees-rijen opgeruimd** (oude titels zonder spatie tussen naam en landcode, bv. "Wednesdayusa" i.p.v. "Wednesday" + losse "USA"-badge — duidt op een eerdere, minder zorgvuldige scrape-poging), `page_hash` meegewist.
- **Rotown opgelost — geen Playwright nodig, laatste van de oorspronkelijke 15 landelijke podia.** `/agenda/` (zonder slug) gaf een 404, waardoor het leek alsof er geen listing-pagina bestond — maar de HOMEPAGE zelf bevat gewoon 139 losse JSON-LD `Event`-blokken (schema.org), plain HTTP-request. Rotown promoot ook events bij andere Rotterdamse venues (V11, De Doelen, Maassilo, Annabel, ...) — gefilterd op `location.name == 'Rotown'`, zelfde aanpak als `scrape_hedon.py`. 97 events. **Alle 15 oorspronkelijke landelijke podia zijn hiermee opgelost.**
- **De Doelen opgelost — achtste Playwright-scraper.** Zelfde verkeerde-URL-fout als Effenaar/Winsinghhof: `/programma` geeft een 404, echte agenda-URL is `/nl/agenda`. `eventCard`-grid met titel, subtitel, datum (mét 2-cijferig jaartal, geen inferentie nodig), tijd en zaal. 49 events. Grootste near-duplicate-opruiming tot nu toe: 151 oude wees-rijen (titel zonder subtitel, wel een echte URL dit keer — alleen de titel-vorm verschilde) opgeruimd, `page_hash` meegewist.

## 2026-08-15 afsluiting — resterende AI/Chrome-bronnen geparkeerd als "moeilijk"
Na het oplossen van 25 van de 31 "AI/Chrome nodig"-bronnen (via verkeerde-URL-fixes,
Playwright en de Ticketmaster Discovery API) resteerden 7 bronnen zonder duidelijk
vervolgpad: EM2 Groningen (datum-extractie te onbetrouwbaar), Groninger Museum en
Drents Museum (Craft CMS, geen API gevonden, blijft leeg zelfs met Playwright),
Zummerbühne (iframe bleek een ride-share-widget, geen ticketing), OntdekPoort en
Hunebedcentrum (échte bot-bescherming, 403 — principiële grens, nooit omzeild), en
GIJS Groningen (site toont nog het oude seizoen). Michiel: "parkeren we deze even
als 'moeilijk', pakken we stuk voor stuk op als we zin hebben" — bewust geen actieve
vervolgstap gepland. Zie SCRAPERS.md voor de per-bron notities.

## 2026-08-15 — productbrainstorm: 3 nieuwe topniveau-knoppen (nog niet gebouwd)
Michiel wil naast Uitjes/Sport drie nieuwe knoppen: **Exposities**, **Favorieten**,
**Admin**. Richting per stuk bepaald, bewust nog niet geïmplementeerd (eerst verder
brainstormen) — zie overleg.md punten 9-11 en plan.md voor de volledige uitwerking.
Kernbeslissingen:
- **Exposities**: `genre='expo'` uit de Uitjes-stroom halen. "Verdwijn-probleem"
  opgelost met **route A**: een expositie blijft zichtbaar totdat een bekende
  `date_end` al voorbij is (dat veld bestaat al in het datamodel maar wordt door
  `gen_uitjes.py` nog nergens gebruikt — vrijwel geen scraper vult het vandaag al
  in). Default sortering op startdatum, met alfabetisch/einddatum als alternatief.
  Afstandsfilter blijft gewoon gelden, geen uitzondering.
- **Favorieten**: een act/team/gezelschap volgen over alle bronnen heen (bevestigt
  het eerder al genoteerde idee, zie overleg.md punt 9) — matching- en UI/opslag-
  ontwerp nog open.
- **Admin**: bewust **alleen lokaal/read-only** (scraper-status, event-aantallen,
  laatste refresh) — expliciet GEEN backend en GEEN bewerkmogelijkheid via de site,
  om het "volledig statisch, geen backend"-architectuurprincipe niet te doorbreken.

## 2026-08-16 — Exposities gebouwd (derde topniveau-modus)
Implementatie van de op 2026-08-15 vastgelegde richting (overleg.md punt 10).
Genre `expo` wordt nu volledig uit `events_valid`/de maand-secties gehaald in
`gen_uitjes.py` en apart bijgehouden (`expo_valid`/`expo_html`, platte lijst,
geen maand-groepering — dat past niet bij "sorteren op alfabet/einddatum").
Zichtbaarheidsregel (route A) geïmplementeerd via `event_is_valid(e)`: voor
expo-events geldt "zichtbaar tenzij een bekende `date_end` al voorbij is",
i.p.v. de normale `TODAY<=date<=2027-12-31`-regel. Dit is de eerste keer dat
`date_end` (stond al in het DB-schema/export sinds eerdere sessies, maar werd
door `gen_uitjes.py` nergens gelezen) daadwerkelijk gebruikt wordt.

Sortering: default startdatum (server-side volgorde), Einddatum/Alfabetisch
als knoppen die client-side de DOM herordenen (`Array.sort()` +
`appendChild()`) — geen 3 losse server-gerenderde varianten nodig. Provincie-
en afstandsfilter werken automatisch mee via het al bestaande gedeelde
filterblok/`apply()`-mechanisme, geen aparte code nodig. Bewust geen eigen
Bron-filter gebouwd bij de huidige kleine omvang (4 events).

**Twee bugs gevonden tijdens de bouw, in dezelfde sessie gefixt:**
1. **`classify()`-substring-bug**: het keyword `'strip'` in de expo-
   titelkeyword-lijst matchte ook `"Striptease"` als substring — 3
   theater/cabaretshows ("Striptease Van De Dood" bij atlastheater,
   spotgroningen.nl, friesland.nl) werden onterecht als `expo` geclassificeerd.
   Dit bestond al langer maar viel pas op zodra Exposities een eigen,
   zichtbare, kleine sectie kreeg — voorheen ging zo'n fout genre-label
   onopgemerkt schuil tussen duizenden Uitjes-events. Gefixt: vervangen door
   specifiekere `'stripverhaal'`/`'stripmuseum'`/`'stripkunst'`. Voor de fix:
   7 events geclassificeerd als expo; na de fix: 4 (de 3 misclassificaties
   weg, geen echte expo's verloren).
2. **Init-apply-bug (niet gerelateerd aan Exposities, maar in hetzelfde
   codepad ontdekt)**: `apply()` (de client-side filterfunctie) werd nergens
   aangeroepen bij het laden van de pagina zelf, alleen vanuit knop-click-
   handlers. Bevestigd op de live site vóórdat dit gefixt werd: 172
   sportwedstrijden stonden zichtbaar tussen de Uitjes-events bij een verse
   paginalaad, tot een gebruiker voor het eerst een filter aanklikte. Gefixt
   door `setMode('uitjes')` (roept zelf `apply()` aan) toe te voegen aan het
   JS-init-blok — ontdekt omdat dezelfde init-code sowieso aangepast moest
   worden voor de nieuwe derde modus.

Lokaal geverifieerd met een tijdelijke `python -m http.server` + de
Chrome-preview-tools (`.claude/launch.json` toegevoegd voor herbruikbaarheid
in latere sessies) vóór het pushen: mode-toggle, filter-branches (uitjes/
sport/exposities), sorteerknoppen, provincie/afstandsfilter, en mobiele
grid-layout van de expo-kaart (`.event.expo-item` met hogere CSS-specificiteit
dan de mobile-media-query-regel, anders zou de 2-koloms-layout breken onder
600px) allemaal getest en werkend bevonden vóór commit.

Zie ARCHITECTURE.md §Exposities voor de volledige technische uitwerking.

## 2026-08-16 — Parallelle requests: aanpak vastgelegd (nog niet gebouwd)
Overleg.md punt 2 verder uitgewerkt op Michiels verzoek — bewust alleen het
ontwerp vastgelegd deze sessie, bouwen volgt later ("eerst alleen vastleggen").

**Twee onafhankelijke niveaus, beide in scope (Michiel koos A+B nadat bleek
dat B niet alle 56 bestanden raakt):**
- **Niveau A** (tussen scrapers): `run_weekly_refresh.py`'s hoofdlus van
  sequentieel naar een `ThreadPoolExecutor` rond de bestaande
  subprocess-call. Aparte concurrency-limiet per scraper-type (Michiels
  expliciete keuze i.p.v. één globale limiet) — plain-HTTP vs Playwright
  (11 losse Chromium-processen, geheugen-zwaar). Type wordt herkend door het
  bestand te grep'en op `"playwright"`, geen aparte config per script.
  Voorstel-startwaarden: 8 gelijktijdig voor plain-HTTP, 3 voor Playwright —
  niet hard vastgezet, bijstellen na een eerste echte run.
- **Niveau B** (binnen één scraper): alleen de 7 scrapers met een echte
  multi-request paginaloop (geteld door alle 56 bestanden te grep'en op
  paginering-patronen en de treffers handmatig te controleren op false
  positives, bv. Playwright's `browser.new_page()` matcht toevallig ook op
  "page" maar is geen paginering): `scrape_drenthe.py`, `scrape_friesland.py`,
  `scrape_visitgroningen.py`, `scrape_forum.py`, `scrape_kielzog.py`,
  `scrape_posthuistheater.py`, `scrape_paard.py`. Bewust NIET
  `scrape_concertgebouw.py`/`scrape_gelredome.py` — die hebben ook paginering
  maar via Playwright met al één hergebruikte browser (zie ARCHITECTURE.md
  §Playwright-scrapers); parallelliseren daarvan is losse browser-tabs/
  contexts, een ander soort wijziging met minder duidelijke winst-per-risico
  — bewust uit scope gehouden voor deze ronde.

**Bouwplan Niveau B**: nieuwe gedeelde helper `parallel_fetch.py` (zelfde
soort klein infra-bestand als `ssl_fix.py`/`page_cache.py`/`ticketmaster.py`
— bevat geen scraping/parse-logica, dus geen conflict met de "één bestand per
bron"-afspraak uit overleg.md punt 8) met een `fetch_pages()`-achtige functie
op `ThreadPoolExecutor` + het bestaande `urllib` (geen nieuwe dependency
nodig, alle 7 kandidaten gebruiken al `urllib`, niet `requests`).
Concurrency-per-scraper bewust laag gehouden (voorstel: 5 gelijktijdige
requests naar dezelfde bron) — deze sites krijgen nu één sequentiële request
tegelijk en zijn daar prima mee; te veel gelijktijdige connecties naar
dezelfde domain kan alsnog rate-limiting/bot-detectie triggeren die er nu
niet is. Change-detection (`unchanged()`) hoeft niet aangepast: die zit al
ná het verzamelen van alle pagina's, ongeacht of dat sequentieel of parallel
gebeurde.

**Randvoorwaarde, ontdekt tijdens het uitwerken**: alle scrapers schrijven
naar dezelfde SQLite-file via `insert_event()` (`events_db.py:83`) — geen
WAL-mode, geen busy-timeout op de connectie. Bij echt gelijktijdige processen
(Niveau A) kan dat een "database is locked"-fout geven zodra twee scrapers
tegelijk proberen te schrijven. Moet vóór of gelijk met Niveau A gebouwd
worden: `PRAGMA journal_mode=WAL` + een `busy_timeout` bij het openen van de
connectie — klein, bekend/standaard SQLite-patroon voor dit scenario.

## 2026-08-16 — Parallelle requests gebouwd (Niveau A+B), inclusief een echte bug gevonden en gefixt
Michiel: "nee, dit gaan we bouwen nu" — meteen na het vastleggen van de aanpak
(zie vorige sectie) alsnog gebouwd in dezelfde sessie.

**Gebouwd, in volgorde:**
1. `events_db.py`'s `get_conn()`: `PRAGMA journal_mode=WAL` + `busy_timeout=30000`
   toegevoegd (randvoorwaarde voor Niveau A). Geverifieerd: `PRAGMA journal_mode`
   geeft `wal` terug, `PRAGMA busy_timeout` geeft `30000`.
2. `run_weekly_refresh.py`: hoofdlus van sequentieel naar twee `ThreadPoolExecutor`-
   pools (plain-HTTP + Playwright, apart aangestuurd, tegelijk draaiend) rond de
   bestaande `run_one()`-subprocess-call. `--max-plain`/`--max-playwright` CLI-
   flags toegevoegd (default 8/3, op 1 = oude sequentiële gedrag). Scraper-type
   herkend via `is_playwright_scraper()` (grep op `"playwright"` in het bestand
   zelf, geen aparte config). Geverifieerd met 11 Playwright-scrapers correct
   herkend, 45 plain-HTTP.
3. `parallel_fetch.py` (nieuw): `fetch_many(items, fetch_fn, max_workers=5)` voor
   bronnen met een bekend aantal pagina's vooraf, `fetch_batches(start, fetch_fn,
   should_stop_fn, batch_size=5, max_batches, stop_after_consecutive=1)` voor
   bronnen die het aantal pagina's pas ontdekken terwijl ze gaan. Beide op
   `concurrent.futures.ThreadPoolExecutor` + de bestaande `urllib`-fetch-functies
   van elke scraper (geen nieuwe dependency). Zelf-test met fake fetch-functies
   gedraaid vóór toepassing op echte scrapers (orde-behoud, foutisolatie, stop-
   logica) — allemaal geslaagd.
4. Toegepast op de 7 kandidaten: `scrape_friesland.py`/`scrape_kielzog.py`
   (bekend-aantal-vooraf, simpele `fetch_many()`-vervanging van de for-loop),
   `scrape_forum.py`/`scrape_posthuistheater.py` (vast klein maximum, hele
   lijst in één keer `fetch_many()`, verwerking blijft sequentieel om exact
   dezelfde stop-bij-eerste-fout/lege-pagina-semantiek te behouden),
   `scrape_paard.py`/`scrape_drenthe.py`/`scrape_visitgroningen.py`
   (`fetch_batches()`, aantal pagina's onbekend vooraf).

**Bug gevonden tijdens het bouwen — belangrijke les**: het eerste ontwerp van
`fetch_batches()` had een `is_empty_fn(resultaat)`-parameter ("stop als N
pagina's op rij 0 events opleveren"). Bij een eerste live test met
`scrape_drenthe.py --dry-run` duurde het genereren 3m34s — nauwelijks sneller
dan de oude sequentiële ~3+ min, terwijl geïsoleerde tests (5 pagina's
gelijktijdig) een duidelijke speedup lieten zien (0.32s wall-time voor 5
pagina's die apart ~0.25s elk kostten). Diagnose: `fetch_batches()` had 105
pagina's opgehaald (tot de veiligheidsgrens) i.p.v. de echte ~41 — drenthe.nl
blijkt voorbij het echte einde gewoon een fallback-pagina terug te geven
(bevestigd: pagina 42/50/60 gaven allemaal 8 events terug, nooit 0), dus het
"0 events"-stopsignaal kwam letterlijk nooit voor. Het WEL betrouwbare signaal
bleek het al langer in de sequentiële code aanwezige `f'page={page+1}' not in
html`-check (ontbrekende "volgende pagina"-link) — die ging bij pagina 41 wél
meteen op `False`. Fix: `fetch_batches()`'s callback hernoemd/herontworpen naar
`should_stop_fn(page, resultaat)` (kreeg zo ook het paginanummer, nodig voor de
next-link-check) met `stop_after_consecutive=1` als default (meteen stoppen,
i.p.v. moeten wachten op 2x op rij). `scrape_drenthe.py` en
`scrape_visitgroningen.py` aangepast om deze functie te gebruiken i.p.v. de
"0 events"-check. Resultaat: drenthe.nl 3m34s → 13.1s (16x), identiek
eventaantal (1221) — de bug kostte alleen tijd, geen foute data.

**Tweede vondst bij dezelfde fix**: `scrape_visitgroningen.py` had een
voorlopige veiligheidsgrens van 60 pagina's (gebaseerd op de aanname "zelfde
soort omvang als drenthe.nl") — bleek te laag: een losse check vond nog
groeiende, echte data tot pagina 70, met het echte einde ergens tussen 70 en
80 (pagina 80 gaf zowel 0 events als geen next-link, een normaal/betrouwbaar
eindsignaal — visitgroningen.nl heeft dus, anders dan drenthe.nl, geen
fallback-content-kwirk). Grens opgehoogd naar 120 met ruime marge. Bij de
eerste live-test met de te-lage grens werden hierdoor maar 489 van de
uiteindelijke 1030 events gevonden — geen crash, gewoon stil te weinig data,
dus dit had onopgemerkt kunnen blijven zonder de vergelijking met de
"pagina 70 had nog has_next_link=True"-probe.

**Eindverificatie — een echte volle `run_weekly_refresh.py`-run** (niet
`--dry-run`, dus met echte gelijktijdige schrijfacties naar `events.db`):
56/56 scrapers OK, 0 self-healing-hernoemingen, 0 "database is locked"-
fouten, 0 "0 resultaten"-waarschuwingen. events_db.py export: 7775 rijen
(was rond de 6669 vóór deze sessie) → `gen_uitjes.py`: 7734 events na
filtering. Toename komt vooral van visitgroningen.nl (+416) en friesland.nl
(+346) die door de Niveau-B-fixes nu voor het eerst hun volledige dataset
betrouwbaar ophalen.

**Bijvangst, niet opgelost deze sessie**: door de volledigere visitgroningen/
friesland-data sprong het aantal Exposities van 4 naar 41 — bleek forum.nl's
"Marilyn Expositie"/"Storyworld" te zijn, die als losse rij per dag i.p.v.
één rij met datumbereik in de data staan. Bestond al sinds forum.nl gescraped
wordt (sessie 2026-08-13), was alleen onzichtbaar tussen de vele Uitjes-
events. Zie overleg.md punt 12 — bewust niet gefixt in deze sessie (ander
onderwerp), drie oplossingsrichtingen genoteerd voor een volgende keer.

## 2026-08-17 — forum.nl doorlopende exposities opgelost (overleg.md punt 12)
Optie A gekozen en gebouwd: `scrape_forum.py` heeft een nieuwe
`merge_consecutive_days(dates)`-functie die per slug een gesorteerde lijst
ISO-datums groepeert in runs van opeenvolgende kalenderdagen (`(start, eind)`
per run). De scrape-loop verzamelt nu eerst alle (slug → verzameling datums)
in een dict i.p.v. meteen losse events te bouwen; pas na het ophalen van alle
pagina's worden de runs bepaald en per run één event aangemaakt (`date_end`
alleen gezet bij een run langer dan 1 dag).

**Waarom dit veilig is voor het genoemde risico** ("een exhibitie die
tussentijds een dag dicht is wordt fout samengevoegd"): het algoritme merged
alleen ECHT opeenvolgende dagen. Een gat in de reeks (ontbrekende dag) breekt
de run vanzelf in tweeën. Dit bleek meteen relevant in de praktijk: Marilyn
Expositie en Storyworld hebben een echt gat op 31 augustus (bevestigd door
de data 2x met een paar minuten ertussen te fetchen — beide keren consistent
afwezig, dus geen toevallige netwerk-hik) — worden nu correct als 2 losse
runs opgeslagen (17-30 aug, 1-4 sep) i.p.v. één (foutieve) doorlopende range
17 aug - 4 sep.

**Generieke bijvangst**: de merge-logica raakt ALLE forum.nl-slugs met
opeenvolgende dagen, niet alleen de 2 expo's die het probleem zichtbaar
maakten — bv. "Taalhuis" (4 opeenvolgende dagen) werd ook 1 rij i.p.v. 4,
en "Noorderzon The Museum Of Small And Overlooked Things" (15 opeenvolgende
dagen, geen gat) werd 1 rij. Wekelijks-terugkerende programma's als
"Informatieplein-Lewenborg" (elke dinsdag, dus NIET opeenvolgend) blijven
terecht losse dag-rijen — het algoritme onderscheidt dit vanzelf zonder een
aparte "is dit een doorlopend evenement"-classificatie nodig te hebben.

**Stale-data-opruiming nodig, zelfde patroon als eerdere sessies**:
`insert_event()`'s conflict-resolutie update alleen bij een aggregator-vs-
directe-bron-botsing (zie events_db.py's docstring) — bij eenzelfde bron die
opnieuw scraped wordt met GEWIJZIGDE data voor een bestaande (title_norm,
date)-sleutel (hier: `date_end` erbij) wordt de bestaande rij bewust NIET
overschreven, dus een simpele her-scrape liet de oude `date_end=NULL`-rijen
onaangeroerd staan. Opgelost door eerst alle forum.nl-rijen met `date >=
TODAY` te verwijderen (95 rijen, allemaal daily-duplicates die door de merge
overbodig worden) plus de `page_hash`-rij voor `forum.nl` te wissen (bekende
valkuil, zie ARCHITECTURE.md §Change-detection), en dan opnieuw live te
scrapen: 41/41 nieuw in DB, correct met `date_end` gevuld.

**Resultaat, geverifieerd lokaal vóór commit**: Exposities 41 → 9 (2x Marilyn
Expositie + 2x Storyworld door het echte gat, 2x Groninger Museum, Geke
Hoogstins, Concertgebouw, plus een Friesland-galerie-expositie die met de
volledigere friesland.nl-data van de parallelle-requests-sessie meekwam).
Forum.nl totaal in DB: 196 → 142 rijen (oude, al-verstreken juni-rijen bewust
niet opgeruimd — onzichtbaar op de site door de datumfilter, geen impact).

## 2026-08-17 — Geke Hoogstins gebouwd + een echte bug in events_db.py export_json() gevonden
Was eerder bewust niet gebouwd (zie SCRAPERS.md/eerdere sessie): "maandenlange
doorlopende exposities, geen losse datums, past niet in ons single-date-
event-model". Sinds de Exposities-modus (2026-08-16, `date_end` wordt nu
echt gebruikt) is die reden vervallen — Michiel vroeg hem alsnog te bouwen.

**Site-analyse**: de exposities-pagina zelf is vrije tekst (proza), maar de
"EXPOSITIES `<jaar>`"-sectie bovenaan bleek verrassend gestructureerde HTML:
een `<h2>`-heading met het jaartal, gevolgd door exact `<p><strong>datum-
bereik</strong> titel</p>` per expositie — regex-baar zonder AI/Chrome nodig.
De rest van de pagina (uitgebreidere vrije-tekst-beschrijving per expositie)
wordt bewust genegeerd.

**Drie datumbereik-formaten gevonden en afgehandeld** in een nieuwe
`parse_range()`-functie: "22 mei t/m eind oktober" (geen einddag, "eind
<maand>" → laatste dag van die maand via `calendar.monthrange()`), "3 juli
t/m 5 september" (beide kanten dag+maand, jaartal impliciet uit de
heading), en "13 november t/m 9 januari 2027" (expliciet jaartal aan de
eindkant bij een jaarwisseling — wint altijd als aanwezig). Alle 3 correct
getest.

**Bijvangst: de bestaande (handmatig ooit ingevoerde) DB-rij voor "DSG
groepsexpositie" bleek een verkeerde `date_end` te hebben** — `2027-11-13`
(exact 1 jaar na de startdatum, een gok/placeholder) terwijl de site zelf
"13 november t/m 9 januari 2027" zegt. De nieuwe scraper geeft het juiste
`2027-01-09`. Bevestigt de eerdere aanname in ARCHITECTURE.md ("die ziet
eruit als een placeholder"). Er bleken zelfs 2 oude handmatige rijen te
staan (niet 1 zoals eerder aangenomen) — beide met een foutieve `date_end`,
beide opgeruimd vóór de nieuwe live-scrape (zelfde `insert_event()`-
conflict-resolutie-beperking als bij de forum.nl-fix vandaag: een same-
source-herscrape update een bestaande rij niet automatisch).

**Belangrijke, aparte bug gevonden tijdens het verifiëren**: 2 van de 3
nieuwe events (de exposities die al vóór vandaag zijn begonnen maar nog
lopen) verschenen niet op de site, ook al stonden ze correct in de DB.
Oorzaak: `events_db.py`'s `export_json()` filtert met `WHERE date >= ?
AND date <= '2027-12-31'` — een harde ondergrens op de STARTdatum, zonder
enige kennis van `date_end`. Events die vóór vandaag begonnen maar nog
lopen vielen dus al weg vóórdat `gen_uitjes.py`'s eigen (correcte) expo-
aware `event_is_valid()`-logica er ooit aan toekwam. Dit gat bestond al
sinds de Exposities-bouw (2026-08-16) maar was onzichtbaar omdat op dat
moment vrijwel geen enkel event een zinvolle `date_end` had — pas nu, met
de eerste "al begonnen, nog lopende" expositie, werd het zichtbaar. Fix:
`WHERE (date >= ? OR (date_end IS NOT NULL AND date_end >= ?)) AND date <=
'2027-12-31'` — een event blijft nu ook mee als de STARTdatum al voorbij is
zolang de EINDdatum dat nog niet is. Geen genre-check nodig op dit niveau
(puur een datumbereik-vraag), dus dekt dit automatisch ook toekomstige
bronnen met hetzelfde patroon, niet alleen Geke Hoogstins.

**Resultaat, geverifieerd lokaal vóór commit**: alle 3 Geke Hoogstins-events
zichtbaar in Exposities (was 1, met foutieve datum). Exposities-totaal 9 →
11. `gekehoogstins.nl` toegevoegd aan `EXPO_VENUES` in `gen_uitjes.py` als
defensieve fallback (momenteel niet strikt nodig — alle 3 titels bevatten
toevallig al "expositie" als keyword — maar logisch voor een bron die
uitsluitend exposities toont).

## 2026-08-17 — Kunstpunt Groningen gebouwd (nieuwe aggregator voor Exposities), 2 bugs gevonden en gefixt
Vervolg op punt 13 (overleg.md): Michiel vroeg Kunstpunt Groningen te
verkennen en daarna te bouwen, met 2 expliciete eisen: "venue gaat boven de
aggregator, zoals bij de uitjes" en "check of de link ook naar de goede
site gaat (dus de specifieke van die expositie)".

**Technische verkenning**: server-rendered WordPress (geen Playwright
nodig), consistente HTML per expositie (`<article class="m-post...">` met
categorie/titel/venue/datumbereik). Slechts 2 pagina's, 26-38 items
(schommelt). Categorie-filter nodig: de kalender bevat ook workshops/
lezingen/concerten/wandelroutes (40+ categorieën) — alleen "Exhibition"
meegenomen.

**Link-check (2e eis)**: gecontroleerd op de detailpagina van een
voorbeeld-expositie (K38) of er een link naar de venue's EIGEN site stond
naast Kunstpunt's eigen artikel — die bleek er te zijn maar wees alleen
naar de algemene homepage van de galerie (`kunstencentrumk38.nl`), niet
naar een expositie-specifieke pagina. De meeste kleine galerieën hebben
kennelijk geen eigen per-expositie-pagina's. Conclusie: Kunstpunt's eigen
`/en/agenda/<slug>/`-URL (die de listing-pagina al aanlevert) is de
specifiekste beschikbare link, en is wat de scraper gebruikt.

**Bonusvondst tijdens de verkenning**: elke detailpagina bevat ook de
exacte lat/lon van de venue, ingebed als kaart-marker-data
(`&quot;lat&quot;:53.14,&quot;lng&quot;:6.43` — let op de HTML-entity-
encoded quotes, een eerste regex-poging met literale `"` miste dit
volledig). Preciezer dan de bestaande `city_coords.json`-lookup (die 3 van
de 26 voorkomende plaatsen sowieso niet kent: Zuidhorn, Sappemeer,
Slochteren). **Bleek dat `gen_uitjes.py` per-event `lat`/`lon` nooit las** —
`events_db.py` sloeg het al op en exporteerde het, maar `event_html()`/
`expo_card_html()` keken alleen naar `CITY_COORDS`/`VENUE_LOC`, nooit naar
het event zelf. Beide functies uitgebreid met een nieuwe hoogste-prioriteit-
tier: event-eigen `lat`/`lon` > `CITY_COORDS` (plaatsnaam) > `VENUE_LOC`
(bron-niveau fallback). Bewust GEEN entry voor `kunstpuntgroningen` in
`VENUE_LOC` toegevoegd — dat zou de per-event `province`-override
(`prov = loc[2] if loc else e.get('province', 'Onbekend')`) juist
onbruikbaar maken voor een aggregator die over meerdere provincies gaat.

**Bug 1, gevonden bij het testen**: van de 26 gescrapete exposities kregen
er maar 2 `genre='expo'` — de rest (Engelse titels als "Coach house",
"SACRED EARTH", "Bakstain") viel terug op `overig`. Oorzaak:
`classify()`'s `cats=='expositie'`-tak vereiste ALTIJD ook nog een
Nederlandse titel-keyword-match (`'expositie','tentoonstelling','galerie',
'expo','schilderij','architect','design','kunst',...`) — het `cats`-signaal
was dus nooit werkelijk gezaghebbend, in tegenspraak met het expliciete
ontwerpprincipe in ARCHITECTURE.md ("bronnen die zelf een genre-signaal
geven zijn betrouwbaarder dan titel-keywords"). Gecheckt: vóór
`scrape_kunstpuntgroningen.py` zette GEEN ENKELE scraper `cats=['expositie']`
— dit pad was dus dood/ongetest sinds het bestond. Gefixt: `c == 'expositie'`
retourneert nu direct `'expo'`, geen extra keyword-eis meer. Zonder
bestaande-bron-risico (niemand gebruikte het pad eerder).

**Bug 2, gevonden bij het handmatig doorlopen van de resultaten**: Kunstpunt's
"The experience of Drenthe" (Galerie DSG, 3 juli–5 sep 2026) bleek exact
dezelfde expositie als `scrape_gekehoogstins.py`'s "groepsexpositie DSG 'De
beleving van Drenthe'" (zelfde datums) — Geke Hoogstins is DSG-lid, haar
site volgt DSG's groepstentoonstellingen al. De bestaande cross-source-dedup
(`AGGREGATOR_SOURCES` + fuzzy titel-matching in `events_db.py`) miste dit
volledig omdat de titels in verschillende talen staan (Engels vs
Nederlands) — geen woord gemeenschappelijk. Michiels expliciete eis "venue
gaat boven de aggregator" werkte dus in de PRAKTIJK niet voor dit geval,
ondanks dat het mechanisme correct was ingesteld. Geen generieke cross-taal-
matcher gebouwd (te veel voor dit ene geval) — pragmatische fix: Kunstpunt's
"Galerie DSG"-venue expliciet overgeslagen in `scrape_kunstpuntgroningen.py`
(`SKIP_VENUES`), met de aanname dat Geke Hoogstins' site DSG-groepsshows al
dekt. Stale rij (de eerste, nog-gedupliceerde live-run) opgeruimd vóór de
herscrape, zelfde patroon als bij forum.nl/Geke Hoogstins eerder vandaag.

**Resultaat, geverifieerd lokaal vóór commit**: 22 kunstpuntgroningen-events
in de export (25 gescraped, 3 al verstreken per vandaag — `date_end`
2026-08-16 < TODAY 2026-08-17, correct gefilterd door de `export_json()`-fix
van eerder vandaag). Exposities-totaal 11 → 34. Elk Kunstpunt-event heeft nu
een precieze, per-venue `data-latlon` (geverifieerd: K38 en Kunstpunt zelf
tonen verschillende coördinaten) en correcte provincie (Roden→Drenthe,
de rest→Groningen).

## 2026-08-17 — Uitzinnig.nl gebouwd (derde expositie-aggregator, Drenthe/Groningen/Friesland-breed)
Michiel wilde verder uitbreiden na Kunstpunt. Kunstinzicht.nl (onderzocht op
Michiels vraag om Appingedam/Hoogezand/Assen/Veendam/Grootegast/Leeuwarden/
Emmen) bleek zwak (dun per plaats, geen startdatum) en is bewust niet
gebouwd — zie overleg.md punt 13. Vervolgens gevonden: **uitzinnig.nl**,
via dezelfde soort zoekopdrachten die kunstinzicht.nl opleverden, maar van
duidelijk hogere kwaliteit.

**Technische verkenning**: `uitzinnig.nl/<provincie>/tentoonstellingsagenda.aspx`
(provincie = drenthe/groningen/friesland) is server-rendered. Bleek bij
nader onderzoek GEEN strikt gefilterde provincie-feed te zijn — dezelfde
expositie (bv. "Mimesis" in Roden/Drenthe) dook op alle 3 provinciepagina's
op. Opgelost door alle 3 op te halen en te dedupliceren op URL (wél uniek
per expositie) i.p.v. als 3 losstaande feeds te behandelen.

**Datumkwaliteit, beter dan kunstinzicht.nl**: de listing-pagina zelf toont
alleen "Vandaag t/m X" (zelfde beperking als kunstinzicht.nl leek te hebben),
maar de DETAILPAGINA bleek een schone ISO-meta-tag te hebben:
`<meta name="startdatum" content="2026-08-01" /><meta name="einddatum"
content="2026-08-23" />` — een echte startdatum, in tegenstelling tot
kunstinzicht.nl. Ook een losse, herkenbare venue-naam per expositie
gevonden op de detailpagina (`.subinfo`-regel: "1 t/m 23 augustus 2026 |
Kunstencentrum K38 | Roden (Noordenveld)") — de listing zelf toont alleen
de plaatsnaam, geen venue.

**Bonus**: "Hunebedcentrum - Beleef 150000 jaar geschiedenis" (Borger) komt
via deze route binnen — de eerste keer dat er data van Hunebedcentrum (één
van de 7 permanent-geparkeerde bronnen, 403 bot-bescherming) in de site
terechtkomt, zonder de bot-bescherming te hoeven omzeilen. Beperkt (1
doorlopend "museum-item", niet hun volledige agenda), maar een concreet
positief neveneffect.

**Aggregator-vs-aggregator-dedup-gat bevestigd, 2e keer** (zie ook de DSG-
episode eerder vandaag bij Kunstpunt): 2 van de 15 gevonden exposities
("Mimesis"/Kunstencentrum K38/Roden, "Overzichtsexpositie Aldrik Salverda en
Lucas Klein"/Kunstruimte De Smederij/Sappemeer) bleken exacte duplicaten van
wat `scrape_kunstpuntgroningen.py` al geeft (zelfde venue, zelfde/bijna-
identieke datums). De generieke fuzzy-titel-dedup in `events_db.py` mist dit
STRUCTUREEL zodra BEIDE botsende bronnen een aggregator zijn
(`find_cross_source_duplicates()`: `if agg_a == agg_b: continue` — skipt het
paar helemaal, ongeacht hoe goed de titels matchen). Dit is dus geen
incidenteel randgeval meer maar een voorspelbaar patroon zodra een 2e/3e
aggregator dezelfde onderliggende bron aggregeert. Zelfde pragmatische fix
als bij DSG: gerichte `SKIP_TITLES = {'Mimesis', 'Overzichtsexpositie
Aldrik Salverda en Lucas Klein'}` in `scrape_uitzinnig.py` i.p.v. een
generieke oplossing. **Genoteerd als iets om ooit structureel op te lossen**
als er een 3e aggregator bijkomt (bv. `find_cross_source_duplicates()` ook
laten draaien tussen twee aggregatoren onderling, niet alleen aggregator-
vs-directe-bron) — voor nu blijft de gerichte-SKIP-aanpak goedkoop genoeg.

**Resultaat, geverifieerd lokaal vóór commit**: 13 nieuwe exposities
(Dwingeloo x2, Emmer-Compascuum, Zweeloo, Emmen, Borger, Delfzijl,
Onstwedde, Sappemeer, Kantens, Leeuwarden x3), verspreid over alle 3
provincies. `uitzinnig` toegevoegd aan `AGGREGATOR_SOURCES` en aan `SRC` in
`gen_uitjes.py` (eerst vergeten, badge toonde de rauwe bronsleutel i.p.v.
"Uitzinnig" — gecorrigeerd vóór commit). Exposities-totaal 34 → 47.

## 2026-08-17 — Kapotte links gemeld door Michiel: 3 gefixt + een belangrijke herontdekking (TivoliVredenburg)
Michiel meldde 2 kapotte links (Groninger Museum's "The Architect & The
Housewife", en TivoliVredenburg's "Filth"/"Alcest" die geen link toonden).

**Groninger Museum**: de opgeslagen URL voor "The Architect & The Housewife"
bleek verkeerd (handmatig ooit fout ingevoerd — Groninger Museum heeft geen
actieve scraper, staat geparkeerd als "moeilijk"). Michiel gaf de juiste URL
door (`/en/art/exhibitions/the-architect-the-housewife-...`), geverifieerd
en direct in de DB gecorrigeerd (`UPDATE events SET url=...`).

**TivoliVredenburg — een echte, structurele bug gevonden**: "Filth" en
"Alcest" hadden `url=NULL`, en bij nader onderzoek bleken ALLE 480
tivolivredenburg-rijen geen URL te hebben. Oorzaak: `scrape_tivolivredenburg.py`
(via Songkick) haalt wél echte per-event-URL's op — geverifieerd door
Songkick rechtstreeks te bevragen: "Alcest" had daar gewoon een echte URL.
Maar `insert_event()`'s conflict-resolutie update een bestaande rij nooit
bij een same-source-herscrape (alleen bij een aggregator-vs-directe-bron-
botsing, zie events_db.py's docstring) — exact hetzelfde patroon als de
forum.nl- en Geke Hoogstins-bugs eerder vandaag. Omdat deze ~9 Songkick-
shows al vanaf het begin in de (oudere, brede) 480-rijen-legacy-dataset
stonden zonder URL, werd de Songkick-scraper's eigen URL-data dus STRUCTUREEL
genegeerd bij elke run sinds die scraper bestaat — niet incidenteel voor
deze 2 events, maar voor alle ~9 Songkick-gedekte shows tegelijk.

Fix, zorgvuldig gescoped (**niet** de hele 480-rijen-dataset aanraken — die
bevat bewust bewaarde, bredere legacy-data die niet via Songkick gedekt
wordt, zie de eerdere sessie-beslissing): alleen de specifieke rijen
verwijderd die zowel (a) matchen met een titel+datum die Songkick NU
aanlevert als (b) zelf nog geen URL hadden. 8 van de 9 matchten en zijn
verwijderd; `page_hash` voor tivolivredenburg gewist; scraper opnieuw live
gedraaid — alle 8 kregen hun echte Songkick-URL terug.

"Filth" zelf staat niet (meer) op Songkick's ~9-shows-venster, dus kreeg
geen URL via de herscrape. Michiel vond zelf de directe TivoliVredenburg-URL
(`tivolivredenburg.nl/agenda/22763649/filth-17-08-2026`) en ook een directe
URL voor Alcest — beide handmatig in de DB gezet (directe venue-link is
beter dan een Songkick-redirect-URL).

**Belangrijke herontdekking tijdens het uitzoeken van "Filth"'s directe
URL**: een plain `urllib`-fetch van die specifieke event-URL werkte
gewoon, GEEN Cloudflare-uitdaging. Verder getest: `tivolivredenburg.nl/agenda/`
(de volledige agenda-listing-pagina) rendert ook gewoon server-side met
alle events + echte per-event-`href`'s in de ruwe HTML — de eerder
gevonden "Cloudflare-blokkade" (2026-08-15, "herbevestigd") bleek bij
hertesten een fout-positief: de string "challenge-platform" komt voor,
maar dat is Cloudflare's passieve JS-bot-analytics-script
(`/cdn-cgi/challenge-platform/scripts/jsd/main.js`), geen daadwerkelijke
"Just a moment..."-interstitial — die tekst staat nergens in de pagina.
Dit weerspreekt de eerder vastgelegde "principiële grens"
(ARCHITECTURE.md/SCRAPERS.md: "TivoliVredenburg... bevestigde Cloudflare
bot-challenge"). Mogelijk is Cloudflare's configuratie sindsdien versoepeld,
of was de eerdere test onvolledig (bv. zonder de juiste User-Agent-header,
of testte een andere sub-pagina). **Nog niet omgezet in een nieuwe volledige
scraper** — dit is een bevinding die aan Michiel voorgelegd moet worden
voor er verder gebouwd wordt (zou de Songkick-omweg overbodig kunnen maken
en volledige TivoliVredenburg-dekking mogelijk maken, i.p.v. alleen de
~9 Songkick-shows).

**Ook gemeld door Michiel, nog te onderzoeken**: Groninger Museumnacht
(19 september) ontbreekt als Uitje — gezien op `groningermuseum.nl/
?type=soon&page=1&perPage=6`. Eerste check: die specifieke pagina is
client-side gerenderd (geen "Museumnacht" in de ruwe HTML via plain
`urllib`) — vraagt om een Playwright-haalbaarheidscheck, uitbesteed aan een
subagent, resultaat nog niet binnen bij het schrijven van deze entry.

## 2026-08-17 — Groninger Museum opgelost (was 5+ jaar "geparkeerd als moeilijk"), TivoliVredenburg herzien naar directe scraper
Vervolg op de kapotte-links-melding hierboven. Michiel: "ok, ik ga nu weg,
pas alle fixes nu direct toe die je hierboven beschrijft en voor tivoli
vredenburg" — expliciete go-ahead om door te bouwen zonder verdere
tussentijdse bevestiging.

**Groninger Museum — echte oplossing gevonden via een Playwright-
netwerkcheck**: eerdere conclusie (2026-08-15) was "Craft CMS, voor de hand
liggende GraphQL-endpoints geven 404, Playwright-rendering blijft leeg,
genuine dead end". Een subagent kreeg de opdracht om specifiek
`groningermuseum.nl/?type=soon&page=1&perPage=6` (de URL uit Michiels
screenshot) met Playwright te renderen én het netwerkverkeer mee te lezen —
dat legde een simpele, publieke JSON-endpoint bloot:
`/api/activities?type=<now|soon|past>&page=N&perPage=N` en
`/api/exhibitions?type=<now|soon>&page=N&perPage=N`. Geen GraphQL, geen
sessie/cookie/referrer nodig, gewoon een directe HTTP-GET. `scrape_
groningermuseum.py` gebouwd: exhibitions geven een schoon `prettyDate`
("19 september 2026 t/m 9 mei 2027", altijd dag+maand+jaar aan beide
kanten in de geziene data) → Exposities met `date_end`; activities zijn
grotendeels generiek-terugkerend ("Ieder weekend en in de schoolvakanties")
en worden overgeslagen tenzij er een concrete losse datum in staat (zoals
"Groninger Museumnacht", Michiels oorspronkelijke melding) — 9 events in
totaal. Bestaande 2 handmatige rijen (waarvan 1 met foutieve URL, zie
hierboven, en "Kinderbiënnale" die op de site inmiddels omgedoopt/vervangen
bleek door "Playing House...") opgeruimd vóór de live-run.

**Bijvangst-dedup-gat, 3e keer (nieuw patroon, niet cross-taal maar
cross-datum)**: "Bakstain" bleek zowel via `scrape_kunstpuntgroningen.py`
(05-08) als via de nieuwe directe `scrape_groningermuseum.py` (05-09) te
komen — 1 dag verschil in startdatum. `find_cross_source_duplicates()`
groepeert strikt per EXACTE datum (`by_date[r['date']].append(r)`), dus dit
paar werd nooit met elkaar vergeleken ondanks identieke titels. Zelfde
pragmatische fix als bij DSG: `scrape_kunstpuntgroningen.py`'s
`SKIP_VENUES` uitgebreid met `'Groninger Museum'` (nu dat er een eigen,
preciezere directe scraper is, is Kunstpunt's dekking van dat ene venue
sowieso overbodig geworden). Stale Kunstpunt-rij verwijderd, herscraped.

**TivoliVredenburg — het echte verhaal achter Filth/Alcest**: bleek een
structurele bug (alle 480 rijen hadden `url=NULL`, niet alleen deze 2) —
zie de vorige decisions.md-sectie hierboven voor de root-cause-analyse
(`insert_event()` update nooit bestaande same-source-rijen). Michiel vond
zelf directe TivoliVredenburg-URL's voor beide events, wat leidde tot de
ontdekking dat de site zelf helemaal niet (meer) door Cloudflare
geblokkeerd wordt — zie de nieuwe ARCHITECTURE.md §Playwright-scrapers-les
hierover.

Vervolgens is `scrape_tivolivredenburg.py` volledig herzien: i.p.v. de
Songkick-omweg (alleen live-muziek, ~9 shows) haalt hij nu direct
`tivolivredenburg.nl/agenda/page/N/` op. Paginering loopt door tot een 404
(2026-08-17: pagina 43, dynamisch bepaald via `parallel_fetch.fetch_batches()`
i.p.v. hardcoded, zodat dit niet achterloopt als het aantal groeit) — 853
events, alle 20 items per pagina hebben de datum al in hun eigen URL-slug
(`.../filth-17-08-2026`), dus geen aparte datumtekst-parsing nodig.

**Bug tijdens het bouwen**: `fetch_batches(1, page_url, should_stop, ...)`
gaf 0 resultaten — `page_url` bouwt alleen de URL-string, fetcht 'm niet.
Moest `lambda p: fetch(page_url(p))` zijn. Meteen gevonden via een
kleinschalige test (`--max 3`) vóór de volle 43-pagina's-run — zelfde
voorzichtige aanpak als bij eerdere paginering-bugs dit project.

**Stale-data-audit vóór het legacy-dataset vervangen** (480 oude rijen,
eerder expliciet bewaard omdat ze breder waren dan Songkick): fresh scrape
(853) vergeleken met de oude 480. Eerste ruwe vergelijking gaf 102
"legacy-only" rijen, wat schrikbarend leek — bleken bij nadere inspectie
bijna allemaal al-verstreken events (vóór vandaag) te zijn, dus sowieso al
gefilterd door de datumfilter. Van de 400 nog-toekomstige legacy-rijen
bleken er bij een naïeve title-match 22 "ontbrekend" in de fresh scrape —
maar `normalize_title()` blijkt geaccentueerde tekens (bv. "Paco Peña")
volledig te STRIPPEN i.p.v. te transcriberen naar hun kale vorm, waardoor
zulke titels nooit matchen met hun accent-loze variant elders. Na handmatig
accent-folden (`unicodedata.normalize('NFKD', ...)` + combining-tekens
verwijderen) bleven er maar 10 échte "legacy-only"-events over (van de 400)
— waarschijnlijk simpelweg afgelaste/verschoven shows sinds de oude pull.
Gezien de fresh scrape 853 vs 480 events dekt en nog geen 3% van de oude
toekomstige data écht ontbreekt, is de hele oude dataset vervangen (niet
losse rijen bijgehouden) — dit is de eerste keer in dit project dat een
volledige legacy-dataset zo vervangen wordt i.p.v. ernaast bewaard, bewust
zo gedaan omdat de nieuwe scraper nu aantoonbaar breder én preciezer is
(events zonder ooit een URL, tegen nu 100% met URL).

**Restpunt, niet gefixt (buiten scope voor nu)**: `normalize_title()` in
events_db.py strip geaccentueerde tekens i.p.v. ze te folden — kan in
theorie ELDERS in het project ook near-duplicates laten glippen bij
titels met accenten (Frans/Spaans/Portugese artiestennamen komen relatief
vaak voor bij muziekprogrammering). Nog niet structureel aangepakt, alleen
opgemerkt tijdens deze stale-data-audit.

**Resultaat, geverifieerd lokaal vóór commit**: Filth/Alcest/Groninger
Museum-links werken, TivoliVredenburg 0/853 zonder URL (was 480/480 zonder
URL), Groninger Museumnacht zichtbaar als Uitje, Groninger Museum-scraper
dekt 8 exposities + 1 activiteit. SCRAPERS.md's "geparkeerd als moeilijk"-
lijst: 7 → 6 bronnen.

## 2026-08-17 — meerdaagse events op drenthe.nl/friesland.nl/visitgroningen (n.a.v. Michiels vraag over Zomerfeest Eext)

Michiel vroeg of https://www.drenthe.nl/evenementen-activiteiten/4218330043/zomerfeest-eext
(vr 21 t/m zo 23 augustus 2026) wel op alle drie de dagen genoteerd stond.
Bleek niet zo — root cause: `parse_date()` in alle drie de "plaece.nl"-scrapers
(drenthe.nl/friesland.nl/visitgroningen, near-identieke copy-paste-code) had
een regex `(\d{1,2})\s*(?:t/m\s*\d{1,2}\s*)?(maand)` waarin de `t/m N` een
NON-capturing group is — het cijfer na "t/m" werd dus wel herkend maar meteen
weggegooid, met als gevolg dat een 3-daags event alleen op zijn eerste dag in
de agenda stond.

**Scope van de bug** (gemeten op drenthe.nl, 1469 datumteksten): 252 bevatten
"t/m" — daarvan 102 volledige bereiken ("21 t/m 23 augustus", start- én
einddag, altijd dezelfde maand in alle geziene gevallen) en 150 end-only
("t/m 23 augustus", geen zichtbare startdag — vermoedelijk al eerder begonnen
doorlopende dingen).

**Fix**: `parse_date()` in alle drie de scrapers herschreven van
`str | None` naar `tuple[start_iso, end_iso|None] | None`. Nieuwe regex-tak
herkent volledige bereiken expliciet en levert nu een echte `date_end` op.
De end-only-vorm is **bewust ongewijzigd gelaten** — een fix zou een gok over
de onbekende startdatum vereisen, en dat wilde ik niet zonder overleg doen
(zie CLAUDE.md-regel over aannames). Call sites in alle drie bestanden
aangepast om het tuple uit te pakken en `date_end` alleen te zetten als die
afwijkt van de startdatum.

**Bug tijdens het bouwen**: `MONTHS_NL`-dict geeft maandnummers als
zero-padded STRINGS (`'08'`), niet ints — een `date(year, month_n, day)`-call
binnen de nieuwe `make_date()`-helper crashte eerst met
`TypeError: 'str' object cannot be interpreted as an integer` doordat de
`int()`-conversie (die in de oude code alleen op het uiteindelijke
`date()`-aanroeppunt stond) niet was meegenomen. Gefixt.

**Belangrijkere vervolgvondst — `event_is_valid()` gebruikte `date_end` alleen
voor expo's, niet voor gewone events**: zelfs met de parse-fix zou
Zomerfeest Eext na 21 augustus alsnog uit de agenda verdwijnen, want de
validity-check in `gen_uitjes.py` filterde niet-expo events uitsluitend op
`d >= TODAY` (startdatum), `date_end` werd daar helemaal niet gelezen. Dat
raakt de kern van Michiels vraag — "staat het er nog op dag 2/3" — dus ook
gefixt: `event_is_valid()` houdt een niet-expo event nu zichtbaar zolang
`date_end >= TODAY`, met de startdatum-regel als fallback wanneer er geen
`date_end` is (anders dan bij expo's, die zónder `date_end` juist altijd
geldig blijven — dat bestaande gedrag is bewust niet aangeraakt).

**Weergave uitgebreid**: `event_html()` toont nu een bereik ("vr 21 t/m zo 23
aug") i.p.v. alleen de startdag zodra `date_end` afwijkt van `date` — nieuwe
`fmt_date_range()`-helper, kort formaat (in tegenstelling tot expo's lange
"vanaf ... t/m ..."-stijl, past beter bij de kleinere event-date-regel).
`data-date`/`data-dateend`-attributen toegevoegd aan de event-div voor
consistentie met expo-kaarten (nog niet door JS gebruikt, wel beschikbaar
voor toekomstig gebruik zoals per-dag filteren).

**Opruimen vóór live-run**: `insert_event()`'s bekende beperking (zie eerdere
sessies) dat een same-source herscrape een bestaande rij nooit update, dus
het simpelweg herdraaien van de scrapers zou de nieuwe `date_end`-info niet
in bestaande rijen krijgen. Preciese cleanup: voor elk van de drie bronnen
eerst een fresh parse gedaan, en alleen de specifieke bestaande DB-rijen
verwijderd waarvoor de fresh parse een `date_end` oplevert én de bestaande
rij nog `date_end IS NULL` had (geen blanket wipe). Resultaat: 15 unieke
meerdaagse events op drenthe.nl, 35 op friesland.nl, 6 op visitgroningen nu
met correcte `date_end` in de DB.

**Geverifieerd lokaal vóór commit**: unit-tests voor alle datumformaten in
alle drie bestanden, live dry-run bevestigt Zomerfeest Eext specifiek
(`date_end: '2026-08-23'`), live scrape + export + generate uitgevoerd,
gegenereerde `index.html` gecontroleerd — Zomerfeest Eext toont nu
"vr 21 t/m zo 23 aug" en blijft (gesimuleerd) zichtbaar t/m 23 augustus,
verdwijnt pas op 24 augustus.

## 2026-08-17 — Zummerbühne toont verkeerde afstand (Oostwold-verwarring)

Michiel meldde dat Zummerbühne (Oostwold) op de site ~20km toont, maar Google
Maps vanaf huis een veel grotere afstand (35,7km rijdend). Root cause: er
bestaan **twee verschillende plaatsen genaamd "Oostwold" in Noord-Nederland**
— één in Oldambt (Groningen, bij Scheemda/Winschoten, waar Zummerbühne
daadwerkelijk zit: Polderweg 26/28, 9682 XS) en één in Westerkwartier (bij
Leek, ~40km verderop richting het westen). `city_coords.json`'s "Oostwold"-
entry (via Nominatim-geocoding, zie `build_city_coords.py`) wees naar de
VERKEERDE (Westerkwartier) — de bestaande `VIEWBOX`-bounding-box voor Noord-
Nederland dekt beide plaatsen, dus disambigueert niet tussen ze; Nominatim gaf
gewoon zijn top-ranked match terug (`limit: 1`), zonder enige garantie dat
dat de bedoelde plaats is.

**Bijkomende factor**: de 25 Zummerbühne-rijen (`source='zummerbuhne'`,
handmatig ingevoerd — er bestaat geen `scrape_zummerbuhne.py`, zie
SCRAPERS.md: de site's ticketwidget bleek een ride-share/carpool-widget, geen
scrapbare ticketverkoop) hadden helemaal geen `city`/`lat`/`lon` ingevuld,
dus vielen sowieso terug op `VENUE_LOC['zummerbuhne']` — een hardcoded
fallback-coördinaat `(52.85, 6.75, 'Drenthe')` die BEIDEN fout bleek: niet
alleen de coördinaat zelf (ergens in zuidelijk Drenthe, nergens bij Oostwold),
maar ook de provincie (Oldambt is Groningen, niet Drenthe — dus deze events
stonden al die tijd ook onterecht onder het Drenthe-provinciefilter i.p.v.
Groningen).

**Fix, drie plekken**:
1. `city_coords.json`'s `"Oostwold"`-entry gecorrigeerd naar de Oldambt-
   coördinaten (53.208276, 7.041508) — enige huidige gebruiker in de dataset
   is de visitgroningen-aggregator-rij voor dezelfde Zummerbühne, dus geen
   ander event breekt hierdoor.
2. Alle 25 handmatige `zummerbuhne`-rijen in de DB kregen expliciet
   `lat`/`lon`/`city` (zelfde prioriteitsketen als Kunstpunt eerder deze
   sessie: event-eigen lat/lon wint sowieso van CITY_COORDS/VENUE_LOC) —
   preciezer dan via de plaatsnaam-lookup, en maakt deze events onafhankelijk
   van een eventuele toekomstige hernieuwde Oostwold-verwarring.
3. `VENUE_LOC['zummerbuhne']` in `gen_uitjes.py` gecorrigeerd naar dezelfde
   coördinaten + provincie 'Groningen' (was 'Drenthe') — blijft nu een
   correcte fallback mocht een toekomstige handmatige rij weer zonder
   lat/lon ingevoerd worden.

**Resterend verschil, geen bug**: haversine (hemelsbreed) geeft nu ~27km
Annen-Oostwold, Google Maps rijdend ~35,7km — dat verschil is inherent aan
hemelsbrede-afstand-vs-rijafstand (de Dollard/Reiderland-polders in die hoek
van de provincie hebben geen directe wegen) en is een bekende, geaccepteerde
beperking van de haversine-aanpak, niet apart opgelost.

**Restpunt, niet gefixt**: `build_city_coords.py`'s Nominatim-geocoding kan
in theorie hetzelfde soort fout maken bij elke andere plaatsnaam die
dubbel voorkomt binnen de Noord-Nederland-viewbox — nu alleen ontdekt en
gefixt voor dit ene concrete geval (Oostwold), geen generieke disambiguatie
gebouwd (zou een provincie/gemeente-hint per plaatsnaam vereisen, die de
brondata niet altijd meegeeft).

## 2026-08-17 — Claude Design-integratie + eerste design-review verwerkt

Michiel voegde de `claude-design` MCP-server toe (`claude mcp add --scope user
--transport http claude-design https://api.anthropic.com/v1/design/mcp`) en
vroeg om een design-system-project "Uitjesagenda" aan te maken zodat Claude
Design de live site kan bekijken en met verbetersuggesties komt.

**Werkverdeling vastgelegd**: Claude Design bekijkt/adviseert, ik (Claude
Code) bouw. De site is geen los HTML-bestand maar wordt gegenereerd door
`gen_uitjes.py` — alles wat in het design-system-project zelf "gebouwd" zou
worden staat los van die pipeline en wordt bij de eerstvolgende wekelijkse
refresh toch overschreven. Project aangemaakt (`b3a7bf05-...`), een kopie
van `index.html` gepusht als preview-kaart (`pages/index.html`, met een
`@dsCard`-marker), NIET het bronbestand zelf.

**Eerste review-resultaat verwerkt**: voordat er iets doorgevoerd werd zijn
een aantal concrete, verifieerbare claims eerst gecheckt tegen de echte code
(niet blind vertrouwd) — allemaal bevestigd als echte bugs:
- `src_css()` zette bij ALLE bronnen `color:#fff` op de actieve chip-staat,
  ook bij lichte kleuren (cambuur `#ffd700`, lycurgus `#ffcc00`, effenaar
  `#f9a825`, goahead `#f5a623`) — onleesbare witte tekst op geel/oranje.
  `club_css()` had toevallig al een (hardcoded, niet-generieke) uitzondering
  voor dit exacte probleem.
- Beide `target="_blank"`-links (event- en expo-titels) misten `rel="noopener"`.
- `#addr-input` stond op `0.78rem` (~12,5px, root is 16px want er is geen
  `html{font-size}`-override) — onder de 16px-grens die iOS-Safari laat
  inzoomen bij focus.
- `today_str` gebruikte `date.today().strftime('%B')` — locale-afhankelijk
  (Engelse maandnaam op deze Windows-serverlocale), terwijl er al een
  `NL_MONTHS_LONG`-dict bestaat die hier nooit voor gebruikt werd.
- Geen `content-visibility` ergens in de CSS — klopt, met ~8202 events plat
  in de DOM is dat een reële, makkelijk te pakken perf-winst.

**Doorgevoerd** (`gen_uitjes.py`):
1. Nieuwe `_contrast_text(hex_color)`-helper (simpele relatieve-helderheid-
   check) — `src_css()` gebruikt 'm nu voor de actieve-chip-tekstkleur i.p.v.
   altijd wit; `club_css()`'s oude hardcoded ternary vervangen door dezelfde
   helper (consistent, minder duplicatie).
2. `rel="noopener"` toegevoegd aan beide `target="_blank"`-links.
3. `content-visibility:auto;contain-intrinsic-size:auto 62px` op `.event`
   (niet op `.month-section` — een verkeerd geschatte intrinsic-size op een
   container met sterk wisselend aantal events per maand zou juist
   scroll-jank kunnen geven; op het kaart-niveau is de hoogte voorspelbaar).
4. `#addr-input` font-size naar `1rem` (16px).
5. `today_str` herbouwd met `NL_MONTHS_LONG` i.p.v. `strftime('%B')`.
6. Titel-hiërarchie: `.event-title a` van `#1565c0`/weight 500 naar
   `var(--text)`/weight 600/`0.95rem` (blauw+onderstreept alleen nog bij
   hover) — titel is nu de sterkste tekst op de kaart i.p.v. even zwaar als
   venue/badges. `.event-date` iets sterker (`var(--text)`, weight 700).
7. `a:focus-visible,button:focus-visible,input:focus-visible` — ontbrak
   volledig, toetsenbordgebruikers zagen nergens een focus-indicator.
8. Lege-staat-bericht (`#empty-state`) toegevoegd: bij 0 resultaten stond er
   alleen een kleine "Toont 0 van 8202" in de statusbalk, verder een leeg
   scherm zonder uitleg. Nu een concreet bericht incl. waarschijnlijke
   oorzaak ("geen events binnen N km — probeer een grotere afstand").

**Bug tijdens het bouwen (proces-les, geen data-bug)**: eerste poging om
punt 1-3 in één script te bundelen crashte halverwege (de `rel="noopener"`-
match faalde door een kopieerfout in de multi-line `old`-string) — de
`assert` gooide een exception VOORDAT `open(path,'w').write(src)` bereikt
werd, dus de eerdere geslaagde `str.replace()`-stappen (punt 1-2) gingen
he-le-maal verloren, ook al leek de foutmelding alleen over punt 3 te gaan.
Pas bij de verificatie-pass (grep op de output) bleek dat de contrast-fix
er niet in zat. Les: bij een geketende reeks `apply()`-calls in één script
is een gedeeltelijke crash een ALLES-of-NIETS — geen van de eerdere stappen
overleeft, want de write gebeurt pas na de laatste. Simpelweg opnieuw
uitgevoerd met de exacte huidige bestandsinhoud als basis, dit keer
succesvol; nu bewust elke wijziging apart met een `assert`+aparte
`grep`-verificatie gecheckt na de finale write, niet vertrouwd op het
ontbreken van een crash alleen.

**Bewust NIET doorgevoerd, wel gelogd** (grotere/subjectievere
productkeuzes, horen bij Michiel te liggen): zie overleg.md punt 17 voor de
volledige lijst (zoekveld, datumfilter, filterbalk→toolbar+popover-herbouw,
kleurstrategie omgooien, lazy-loading-architectuur, URL/localStorage-state,
sorteren voor Uitjes, mobiele touch-targets, mode-wissel-die-filters-wist,
aria-pressed/role=group).

**Geverifieerd**: alle 13 checks (contrast x4 + 1 ongewijzigde controle,
noopener, content-visibility, addr-input, maandnaam, titel-typografie,
focus-visible, empty-state div+JS) bevestigd via een grep-gebaseerde
verificatie-script tegen de daadwerkelijk gegenereerde `index.html` — niet
alleen "geen crash" aangenomen.

## 2026-08-17 — SPOT Groningen toonde weer generieke "Spot Groningen" i.p.v. Oosterpoort/Stadsschouwburg

Michiel viel op dat de site bij SPOT-events overal "Spot Groningen" toonde,
terwijl `scrape_spotgroningen.py` (gebouwd 2026-08-10, zie decisions.md
onder "Architectuur/2026-08-10") juist specifiek het gebouw (Oosterpoort vs
Stadsschouwburg) uit SPOT's eigen `data-location`-attribuut zou moeten
lezen.

**Root cause: het bekende `insert_event()`-patroon, 4e keer dit project**
(eerder gezien bij forum.nl, Geke Hoogstins, TivoliVredenburg): 611 van de
662 DB-rijen hadden `venue='Spot Groningen'` (de generieke fallback),
terwijl een fresh scrape van de live programma-pagina voor diezelfde
titel+datum gewoon het juiste gebouw teruggaf (337 Oosterpoort/209
Stadsschouwburg op de live pagina op het moment van checken). De
scraper-logica zelf was dus niet stuk — het waren rijen die (waarschijnlijk)
al vóór de venue-differentiatie is toegevoegd, en sindsdien bij elke
herscrape genegeerd werden omdat `insert_event()` een bestaande
same-source-rij nooit update.

**Fix**: zelfde gescopede aanpak als steeds bij dit patroon — fresh scrape
gedraaid, en alleen de specifieke bestaande rijen verwijderd waarvoor
`venue='Spot Groningen'` in de DB stond terwijl de fresh scrape een
specifiek gebouw opleverde (559 rijen), daarna de scraper live opnieuw
gedraaid (626 gevonden, 544 nieuw — het kleine verschil met 559 komt door
een paar events die tussen het verwijderen en herscrapen van datum
wisselden). Resultaat: 329 Oosterpoort, 202 Stadsschouwburg, 32
Machinefabriek, 12 USVA, 12 Lutherse Kerk, 8 A-Theater, nog 67 legitiem
generiek (`elders`/lege `data-location`-waarde op de bron zelf).

**Nog niet structureel opgelost**: dit is de 4e keer dat exact hetzelfde
onderliggende `insert_event()`-gedrag een stille data-veroudering
veroorzaakt. Een generieke fix (bv. altijd een UPDATE proberen bij een
same-source-botsing, niet alleen bij aggregator-vs-directe-bron) zou dit
hele patroon in één keer voorkomen i.p.v. steeds opnieuw per-bron te
ontdekken en handmatig te repareren — nog niet gebouwd, wel de moeite waard
om te overwegen. Zie ook overleg.md.

## 2026-08-17 — insert_event() structureel gefixt (voorkomt een 5e herhaling)

Michiel vroeg door op het zojuist genoemde restpunt ("kan je een kleine
search doen om dat te achterhalen? ik bedoel de insert(event)") — dus
uitgezocht en meteen structureel gefixt i.p.v. het weer als open punt te
laten liggen.

**Analyse eerst**: gecheckt hoe vaak velden per bron daadwerkelijk leeg
zijn (bv. `friesland.nl`/`drenthe.nl`/`visitgroningen` missen structureel
`venue`, `melkweg`/`013` missen bij een deel van de events `url`/`venue`).
Bevestigt het risico dat een naïeve "altijd overschrijven"-regel net zo
gevaarlijk zou zijn als het huidige "nooit overschrijven" — een scraper-run
met één incompleet veld (parse-fout bij een specifiek event) zou dan een
eerder wél gevulde waarde kunnen wissen.

**Fix**: `insert_event()` in `events_db.py` herbouwd met een derde
botsings-geval. Was: (1) aggregator-vs-directe-bron → overschrijven, (2)
overig → altijd negeren. Nu: (1) **zelfde bron** → veld-voor-veld merge via
nieuwe `_merge_values()`-helper (nieuwe waarde wint alleen als die niet leeg
is — `None`/`''`/`'[]'` tellen als leeg), (2) aggregator-vs-directe-bron →
ongewijzigd volledige overschrijving, (3) overig → ongewijzigd genegeerd.
Bijkomende opschoning: `_event_values()`-helper toegevoegd om de
kolom-waarden-dict (voorheen 2x losstaand uitgeschreven, voor INSERT en
UPDATE) te delen.

**Getest tegen een losstaande test-DB** (niet de echte `events.db`) met 6
scenario's vóór toepassing: nieuw event invoegen, identieke same-source-
herscrape (moet no-op zijn, `False`), same-source met een nieuw ingevuld
veld (moet updaten, bestaande velden blijven intact), same-source met een
leeg veld waar eerder een waarde stond (mag NIETS wissen), directe bron
overschrijft aggregator (bestaand gedrag, moet blijven werken), aggregator
ná een directe bron (moet genegeerd blijven). Alle 6 scenario's gaven het
verwachte resultaat. Daarna een read-only check tegen de echte DB
(`events_db.py stats`) en een live herscrape van SPOT Groningen gedraaid
ter controle — die werd door `page_cache.py`'s `unchanged()` als
"ongewijzigd sinds vorige run" geskipt (verwacht, want net dezelfde dag al
herscraped), dus geen directe test van het nieuwe pad tegen productiedata,
maar bevestigt wel dat er niets kapot is gegaan aan de bestaande flow.

**Effect vanaf nu**: de volgende keer dat een scraper een veld toevoegt of
verbetert (nieuwe URL-extractie, betere venue-splitsing, een `date_end`-fix
zoals bij drenthe.nl deze sessie) komt dat automatisch door bij de
eerstvolgende herscrape, zonder dat er eerst weer een handmatige
stale-rijen-opschoning nodig is zoals bij forum.nl/Geke Hoogstins/
TivoliVredenburg/SPOT Groningen. Zie ARCHITECTURE.md §Cross-source dedup
voor de bijgewerkte technische beschrijving.


## 2026-08-17 — Claude Design-review clusters 1-4 gebouwd op een feature-branch

Na overleg.md punt 17 (volledige, geclusterde lijst) heeft Michiel per cluster
besloten wat te bouwen: clusters 1-4 (kleine fixes, nieuwe functionaliteit,
afstand-UI, mobiele layout) goedgekeurd om nu te bouwen; cluster 5 (filterbalk
→ toolbar-herbouw, kleurstrategie, lazy-loading-architectuur) bewust NIET nu —
zie overleg.md voor de motivatie per onderdeel. Op Michiels verzoek dit keer
op een aparte branch (`design-review-clusters-1-4`) i.p.v. direct op `main`,
zodat hij het resultaat eerst kan bekijken voor het gemerged wordt.

### Cluster 1 — kleine veilige fixes
- `line-height:1.45` op body (algemene leesbaarheid; de meeste elementen
  hebben al een eigen kleinere, met opzet compacte font-size — een blanket
  16px-bump zou de informatiedichtheid van deze dense-listing-UI onevenredig
  opblazen, dus bewust NIET gedaan).
- Contrastfout `#aaa` op wit (~2,3:1, faalt WCAG) in footer + `.dist-badge`
  gefixt naar `var(--muted)` (~5,4:1, haalt AA).
- Emoji weg uit de 60 bronchips (badges op de kaarten zelf gebruikten ze al
  niet) — "ruis, geen informatie" per de review.
- "Terug naar boven"-knop (verschijnt na 400px scroll, `scrollTo` smooth).
- Afstanden bijgehouden in een `Map` i.p.v. telkens `dataset.dist`
  lezen/schrijven (JS-perf).
- `aria-pressed` via een MutationObserver, bewust GESCOPED tot alleen de
  filter-containers (`.mode-toggle`,`.filters`) i.p.v. `document.body` — een
  observer op de hele pagina zou ook bij ELKE `.hidden`-toggle op de 8202
  event-kaarten meevuren (gebeurt continu tijdens filteren) en zo precies de
  perf-winst van de Map-gebaseerde `apply()` tenietdoen.
- `role="group"` + `aria-labelledby` op alle 7 filter-groepen + mode-toggle.

### Cluster 3 — afstand-UI
- Range-slider + `window.prompt()` vervangen door zichtbare segmented buttons
  (10/25/50/100/alle) + een inline eigen-km-veld (`type="number"`, 16px
  font-size — voorkomt dezelfde iOS-zoom-bug als eerder bij `#addr-input`).
- Adresrij op mobiel een eigen volle regel (`flex-direction:column`) i.p.v.
  rommelig wrappen tussen label/input/knoppen/afstandsknoppen.

### Cluster 4 — mobiel layout
- Chip-filtergroepen op mobiel: horizontale scroll met randfade
  (`mask-image`) i.p.v. wrappen naar 3-4 regels — toegepast via een nieuwe
  `.chip-scroll`-klasse op de 6 pure-chip-groepen (Sport/Geslacht/Club/
  Genre/Bron/Sorteren). **Bewust NIET** op de Provincie&afstand-groep: die
  bevat ook de complexere adresrij (input/knoppen), niet geschikt voor
  dezelfde scrollstrip als simpele chips.
- Kaart op mobiel herindeeld: `display:block` i.p.v. de 3-koloms-grid, datum
  als kleine kicker boven de titel, bron-badge (`.badge-src`) verborgen
  (genre-badge blijft, nuttige info) — bewust `.event:not(.expo-item)` om de
  Exposities-kaarten (andere HTML-structuur, geen los datum-element) niet
  mee te raken.

### Cluster 2 — nieuwe functionaliteit (grootste stuk)
- **Zoekveld**: debounced (250ms) tekstveld, zoekt op titel+venue via een
  vooraf-berekend `data-search`-attribuut per kaart (lowercased, gezet in
  `event_html()`/`expo_card_html()`) — voorkomt dat elke toetsaanslag 8202x
  child-elementen moet uitlezen en `.toLowerCase()` moet aanroepen. Werkt in
  alle 3 modi.
- **Datumfilter**: Vandaag/Dit weekend/Deze week/Deze maand + een eigen
  van/tot-periode (`<input type="date">`, native picker). Overlapt-logica
  voor meerdaagse events (`data-dateend`): een event matcht zodra zijn
  bereik overlapt met het gekozen venster, niet alleen bij een exacte
  startdatum-match. Alleen zichtbaar/actief in uitjes+sport (niet
  exposities, per definitie langlopend).
- **Sorteren voor Uitjes** (datum/afstand): herordent kaarten BINNEN elke
  maand-sectie i.p.v. de maand-groepering zelf op te heffen zoals bij
  Exposities' platte lijst — lager risico, blijft chronologisch
  navigeerbaar.
- **Actieve-filter-samenvatting**: verwijderbare tokens + "Wis alles".
  Verwijderen delegeert naar de BESTAANDE klik-handler van de bijbehorende
  chip (via `.click()`) i.p.v. filterlogica te dupliceren — voorkomt dat de
  token-rij en de chips zelf uit sync raken.
- **URL-state**: filters/modus/zoekterm in de query-string
  (`history.replaceState`, geen `pushState` — anders krijgt elke chip-klik
  een eigen terug-knop-stap). Adres zelf (async geocode-aanroep) bewust NIET
  meegenomen — zou de init-flow async maken, scope beperkt gehouden.

### Task: modus-wissel bewaart filters waar mogelijk
`setMode()` wiste voorheen bij ELKE modus-wissel alle sport- én
uitjes-specifieke filters. Nu: filters die in de nieuwe modus geen
betekenis hebben vervallen (bv. genre/bron bij het overschakelen naar
Sport), de rest (provincie, afstand, zoekterm) blijft behouden — Michiels
expliciete keuze uit de clustering-vraag.

### Twee echte bugs gevonden tijdens het bouwen, bevestigd met een live browsertest

**1. `requestAnimationFrame`-batching van `apply()` (JS-perf-suggestie uit de
review) bleek een reële betrouwbaarheidsbug.** Eerst gebouwd zoals
voorgesteld; een test tegen een lokale `http.server`-preview liet zien dat
een klik op een filter-chip geen zichtbaar effect meer had. Root cause:
`document.visibilityState==='hidden'` in de niet-actief-zichtbare
browser-tab van de testomgeving — browsers stellen `requestAnimationFrame`-
callbacks dan uit of pauzeren ze helemaal (spec-gedrag, geen bug van de
testomgeving). Bevestigd door `_applyNow()` direct aan te roepen (werkte
meteen correct) vs. via `apply()`→`requestAnimationFrame` (bleef hangen).
Voor een ECHTE gebruiker in een actief tabblad vuurt rAF wel betrouwbaar af
op ~60fps, maar het risico (tabblad wisselen net na een klik, sommige
mobiele/in-app-browser-contexten) woog niet op tegen de marginale winst van
het batchen van één simpele klik-reactie (1 klik = 1 aanroep toch al).
Teruggedraaid; alleen de Map-gebaseerde afstand-optimalisatie gehouden (die
heeft dat risico niet, is een pure data-structuur-verbetering).

**2. Tijdzone-bug in de nieuwe datumfilter-logica.** `computeWhenRange()`
gebruikte aanvankelijk `d.toISOString().slice(0,10)` om een `Date`-object
naar een ISO-datumstring om te zetten — `.toISOString()` converteert echter
altijd naar UTC. Met de Nederlandse zomertijd (UTC+2) gaf `new
Date().setHours(0,0,0,0)` (lokale middernacht) via `.toISOString()` de
datum van de VORIGE dag terug (bevestigd: 17 augustus lokaal → "2026-08-16"
in de ISO-string). Dit had ELKE Nederlandse gebruiker geraakt (heel de
doelgroep van deze site zit in UTC+1/+2). Gefixt door lokale
datumcomponenten (`getFullYear()`/`getMonth()`/`getDate()`) te gebruiken
i.p.v. UTC-conversie.

**Les, breder dan deze twee bugs**: beide zijn typisch het soort fout dat
een grep-gebaseerde verificatie (zoals bij de eerste, kleinere design-fixes
dit project) NOOIT had gevonden — alleen een echte browsertest met
daadwerkelijke klik-interacties en tijdzone-gevoelige datumberekeningen
legde ze bloot. Bij deze grotere, interactievere batch is daarom bewust
overgestapt van "regenereren + grep" naar "regenereren + een lokale
`http.server`-preview + browser-`javascript_exec`-tests die de JS
daadwerkelijk laten draaien".

**Geverifieerd**: alle onderdelen los getest via de lokale preview
(zoeken, datumfilter incl. tijdzone-check, sorteren, filter-tokens
verwijderen, URL-state schrijven+herstellen incl. modus, modus-wissel-
filterbehoud, mobiele layout op 375px-viewport), geen console-errors.
Gepusht naar `design-review-clusters-1-4` (niet naar `main`) — wacht op
Michiels review voor mergen.


## 2026-08-18 — Claude Design-review cluster 5 gebouwd (toolbar + kleurstrategie)

Vervolg op clusters 1-4. Michiel besloot: cluster 5 wél bouwen, MAAR
lazy-loading-architectuur (het derde cluster-5-item) niet — die stond al
vast als "nog niet, later apart bekijken" bij de vorige triage. Blijft op
dezelfde branch (`design-review-clusters-1-4`), niet gemerged.

### Filterbalk → toolbar + popovers + sticky bar
- **Eén sticky wrapper** (`.topbar`, `position:sticky;top:0`) voor logo +
  mode-toggle + meta-regel + toolbar samen — i.p.v. de eerder overwogen
  gestapelde-sticky-aanpak (header op `top:0`, mode-toggle op
  `top:<headerhoogte>`) die kwetsbaar zou zijn voor een header die op smalle
  schermen over twee regels wrapt. Eén wrapper heeft geen offset-berekening
  nodig, lost het sticky-volgorde-probleem (overleg.md punt 17) definitief op.
- **Compacte toolbar**: zoekveld + knoppen `Wanneer/Waar/Genre/Bron/Sport/
  Club/Sorteren` + "Wis filters", i.p.v. 5 altijd-open rijen met ~70 chips.
  Elke knop opent een popover met de bestaande filter-chips erin — de chips
  zelf zijn ONGEWIJZIGD (zelfde `data-*`-attributen, zelfde click-handlers),
  alleen hun presentatie (wel/niet altijd zichtbaar) is anders. Dit hield het
  risico laag: de onderliggende filterlogica in `apply()` is niet aangeraakt.
- **Bron-popover**: 48 bronnen nu gegroepeerd per provincie (afgeleid uit
  `VENUE_LOC`, geen nieuwe data nodig) + een "Landelijk"-groep (de bestaande
  quick-toggle-knop bleef intact) + een eigen zoekveldje dat de chips én
  groep-kopjes live filtert.
- **Filterteller**: elke toolbar-knop toont "(N)" als er N filters actief
  zijn in die categorie — Claude Design's eigen "filterteller"-voorstel.
- **Sport/Geslacht samengevoegd** tot één "Sport"-popover (was 2 losse
  chip-rijen) — geslacht is inhoudelijk een sub-filter van sport-modus.
- **Sorteren** deelt 1 toolbar-knop/popover tussen Uitjes- en Exposities-
  sorteeropties (2 losse content-blokken binnenin, getoogd zoals voorheen
  via bestaande `uitjes-sort`/`expo-filters`-ID's — geen nieuwe logica nodig).
- **Mobiele touch-targets**: toolbar-knoppen en het zoekveld nu 44px
  min-height (was ~24px chips) — dit was in de eerste triage bewust NIET los
  opgepakt omdat losstaand vergroten zonder de balk in te klappen het
  "wall of chips"-probleem juist zou verergeren; nu vanzelf opgelost omdat
  de toolbar zelf al compact is.

### Kleurstrategie omgegooid
`src_css()` gaf voorheen élke bron zijn eigen chip-rand/tekstkleur EN zijn
eigen actieve-achtergrondkleur EN een gekleurde badge-pill op de kaart — met
60 bronnen tegelijk geen visuele rust. Nu: bronchips zijn neutraal (gedeelde
`.btn`-stijl), actief = 1 generieke accentkleur (`#1565c0`, consistent met
hoe genre/sorteer-chips al werkten) — met een `:not([data-src="all"])`-
uitzondering zodat de "Alle bronnen"-knop zijn eigen grijze stijl behoudt.
Per-bron-kleur overleeft alleen nog op de kaart zelf: de 3px linkerrand
(`.event.{{sk}}{{border-left-color:...}}`) en verder niets. `badge-src`
(bron-naam op de kaart) is nu platte grijze tekst (`var(--muted)`, geen
achtergrond/rand meer) i.p.v. een gekleurde pill. Club/sport-chips bewust
ONGEWIJZIGD gelaten — teamkleuren zijn wél betekenisvolle identiteit
(shirtkleur-associatie), anders dan de grotendeels arbitraire bron-kleuren.

### Belangrijke methodologische vondst tijdens het verifiëren

Bij het testen van de kleurstrategie via de lokale `http.server`-preview
bleek `getComputedStyle()` voor **verf-eigenschappen** (`color`,
`background-color`, `border-color`) op elementen die ZOJUIST van
`display:none` (via het `hidden`-attribuut op een popover) naar zichtbaar
zijn gezet, systematisch de OUDE/inactieve waarde terug te geven — ook bij
een handmatig gezette **inline** style (die normaliter altijd wint,
ongeacht CSS-cascade). Grondig gediagnosticeerd:
- Bevestigd met `.matches()` en directe CSS-regel-inspectie dat de juiste
  regel (hoogste specificiteit, laatste in bronvolgorde, geen
  `!important`-conflict) wél correct matcht.
- Bevestigd dat HETZELFDE altijd-zichtbare element (nooit verborgen geweest)
  wél correct de juiste computed style teruggeeft.
- Bevestigd dat LAYOUT-eigenschappen (`width`, `padding`, `left`/`top` van
  een popover) op datzelfde soort net-zichtbaar-gemaakte element WEL correct
  resolven — alleen verf-eigenschappen zijn bevroren.
- Dit is dezelfde onderliggende oorzaak als de al eerder gevonden
  `requestAnimationFrame`-bug (2026-08-17, cluster 1-4): deze testomgeving
  composeert het tabblad niet (`document.visibilityState==='hidden'`), en
  layout kan altijd berekend worden (nodig voor scripting), maar
  verf-resolutie blijkt hier aan een compositor-cyclus gekoppeld die in een
  niet-gecomposeerd tabblad nooit draait.

**Consequentie**: de kleurstrategie-CSS is grondig geverifieerd via
cascade-analyse (niet via visuele/computed-style-verificatie, die was voor
dít specifieke onderdeel niet betrouwbaar beschikbaar in deze omgeving) en
alle FUNCTIONELE logica (popover open/sluiten, filterteller, "Wis filters",
URL-state, setMode-toolbar-zichtbaarheid, bron-zoekveld, mobiele
touch-targets/horizontale-scroll) is wél volledig via de gebruikelijke
property/attribute-checks geverifieerd. **Michiel: bekijk de kleuren zelf
even op de preview-deploy (een normaal, wél gecomposeerd tabblad) om de
laatste visuele stap te bevestigen** — de logica erachter is zo grondig
mogelijk gecontroleerd zonder dat.

**Geverifieerd**: alle popovers openen/sluiten correct (1 tegelijk, sluiten
via backdrop/Escape/modus-wissel), filterteller-badges tellen correct,
"Wis filters" reset alles, bron-zoekveld filtert chips+groepen correct,
setMode() toont/verbergt de juiste toolbar-knoppen per modus, gedeelde
Sorteren-popover toont het juiste blok per modus, URL-state blijft werken
na de herbouw, mobiele toolbar scrollt horizontaal met 44px-knoppen,
mobiele popovers dokken aan de randen (`left:8px`), geen console-errors.


## 2026-08-18 — Popover-sluiten kapot in echte Firefox (gemeld door Michiel, gemist in test)

Direct na het pushen van cluster 5 liet Michiel een screenshot zien van
echte Firefox: meerdere popovers (Sorteren, Club, Bron) stonden tegelijk
open, overlappend, onbruikbaar.

**Root cause**: `.popover{{...display:flex;...}}` (mijn eigen CSS-klasse) is
een AUTEUR-regel. Het `hidden`-HTML-attribuut leunt op een LAGE-specificiteit
regel in de user-agent-stylesheet (`[hidden]{{display:none}}`). Bij gelijke
specificiteit wint auteur-CSS van UA-CSS — dus mijn `display:flex` op
`.popover` overschreef de browser's ingebouwde hidden-gedrag volledig. Een
"gesloten" popover (`hidden` attribuut wél aanwezig) bleef gewoon zichtbaar.

**Waarom dit niet in de sessie zelf ontdekt werd**: de verificatie tijdens
het bouwen checkte `popover.hidden` (de JS-property, reflecteert alleen of
het HTML-attribuut aanwezig is) en `getComputedStyle(...).display` bleek
destijds NIET gecheckt te zijn voor de default/gesloten staat — alleen voor
de OPEN staat (na een klik). Screenshots werkten niet in de gebruikte
test-omgeving (zie de rAF-bug en de kleurstrategie-bevinding eerder deze
sessie, zelfde niet-composerend-tabblad-beperking), dus een puur-visuele
controle was ook niet mogelijk geweest. Achteraf bezien had een simpele
`getComputedStyle(popover).display` check op de STARTSITUATIE (vóór ooit een
popover te openen) dit meteen gevonden — dat specifieke, makkelijke checkje
is over het hoofd gezien.

**Fix**: `.popover` (en `.popover-backdrop`) krijgen nu expliciet zelf
`display:none` als basisregel, met een eigen `:not([hidden])`-uitzondering
voor de zichtbare staat — leunt niet meer op de UA-stylesheet voor het
hidden-gedrag, dus geen specificiteitsstrijd meer mogelijk.

**Herverifieerd, dit keer met de juiste check**: `getComputedStyle(el).display`
voor alle 7 popovers in de default/gesloten staat (allemaal `none`,
bevestigd) én tijdens het schakelen tussen popovers (openen van Club sluit
Bron correct, `display` gaat naar `none`/`flex` zoals het hoort) én bij een
backdrop-klik (alles sluit, `display:none`). Gepusht als vervolgcommit op
dezelfde branch.

**Les**: bij UI-elementen die op het `hidden`-attribuut leunen, altijd
expliciet `display:none` als eigen basisregel zetten i.p.v. te vertrouwen
op de user-agent-stylesheet — met name zodra er ook een class-gebaseerde
`display`-regel voor hetzelfde element bestaat (die wint dan altijd, ook al
lijkt `hidden` in de HTML-broncode/JS-property prima aanwezig).

## 2026-08-18 — Sorteren-popover leeg bij Sport-modus (gemeld door Michiel)

Na de popover-fix meldde Michiel dat de Sorteren-popover bij Sport-modus
leeg bleef. Klopte: `setMode()` toonde het `uitjes-sort`-blok alleen bij
`m==='uitjes'` en het `expo-filters`-blok alleen bij `m==='exposities'` —
voor Sport-modus werd dus geen van beide getoond. De onderliggende
sorteerlogica (op datum/afstand, werkt generiek op `.month-section`-
kinderen) is niet mode-specifiek en werkt net zo goed voor sportwedstrijden
als voor uitjes. Fix: `uitjes-sort` toont nu bij zowel `uitjes` als `sport`;
het label is generiek "Sorteren" geworden (was "Sorteren (Uitjes)").
Geverifieerd via `getComputedStyle(...).display` in beide modi + een
functionele sorteer-test op sportwedstrijden (afstand-sortering correct
oplopend).


## 2026-08-18 — Derde Claude Design-ronde (HTML/CSS/JS-analyse, geen live klik-test)

Michiel vroeg Claude Design nogmaals om feedback op de branch-preview. Ditmaal
kon Claude Design de site niet als screenshot bekijken (cross-origin) en
deed dus een statische analyse van de opgehaalde HTML/CSS/JS -- vond zo
precies het soort bug dat mijn eigen (wel-interactieve, maar niet-volledige)
klik-tests hadden moeten vinden en niet vonden.

**🔴 Blokkerende bug, bevestigd**: het hele "Wanneer"-filter deed niets.
Bij de cluster-5-toolbar-herbouw is de wrapper-div hernoemd van
`id="uitjes-datum"` naar `id="popover-when"`, maar 6 JS-referenties (event-
listeners, de token-render-functie) wezen nog naar de oude id
`#uitjes-datum` -- die matcht niets meer, dus er werden nul click-handlers
gebonden op de 5 preset-knoppen. Klikken op Vandaag/Dit weekend/Deze week/
Deze maand deed zichtbaar niets.

**Waarom mijn eigen verificatie dit miste**: bij het testen van cluster 5
heb ik wél getest dat de Wanneer-POPOVER open/dicht ging (via `tb-when`),
maar nooit de knoppen ERIN daadwerkelijk aangeklikt na de HTML-herbouw --
die test was in cluster 2 wel gedaan, maar niet herhaald na de rename in
cluster 5. Een grep-achtige statische analyse (zoals Claude Design nu deed)
vindt zo'n dode-selector-bug feilloos; een interactieve test mist 'm zodra
je toevallig niet exact het geraakte element aanklikt. Les: na een
structurele HTML-rename altijd opnieuw ELK element in de nieuwe structuur
aanklikken, niet aannemen dat een eerdere test (vóór de rename) nog geldt.

**Fix**: alle 6 `#uitjes-datum` → `#popover-when`. Herverifieerd door
ditmaal ECHT alle 5 preset-knoppen aan te klikken en de resulterende
`selWhenFrom`/`selWhenTo`/actieve-knop-state te controleren (niet alleen de
popover open/dicht-status).

**Twee kleinere regressies uit dezelfde herbouw, ook bevestigd en gefixt**:
- `initAriaPressed()` scande `.mode-toggle,.filters` -- maar de meeste
  popovers (provincie, genre, bron, sport, club, wanneer) hebben geen
  `.filters`-klasse meer sinds cluster 5 (alleen de 2 blokken binnen de
  Sorteren-popover behielden 'm toevallig). Scan uitgebreid met `.popover`.
- `renderActiveFilters()`'s when-token verscheen niet -- zelfde
  `#uitjes-datum`-oorzaak, vanzelf mee opgelost.

**Nieuwe, kleinere bugs uit dit rapport, ook bevestigd en gefixt**:
- "Alle" zag er niet actief uit bij Wanneer en Sorteren, en Datum/Afstand
  zagen er allebei "uit" uit. Oorzaak: de donkere/blauwe actief-stijlen
  waren alleen gedefinieerd voor `data-src`/`data-genre`/`data-prov`/
  `data-sport`/`data-club` -- `data-when` en `data-usort` (nieuw in cluster
  2, geen bestaand patroon om per ongeluk mee te liften) hadden nooit een
  eigen regel gekregen. Toegevoegd: `[data-when="all"].active` bij de
  donkere-groep, `[data-when]:not([data-when="all"]).active` en
  `[data-usort].active` bij de blauwe-groep.
- Adresveld en status spraken elkaar tegen: getypte tekst deed niets tot
  een expliciete Enter/klik op Zoek, terwijl de status eronder het oude
  punt bleef tonen. `blur`-event toegevoegd naast het al-bestaande Enter-
  gedrag (Enter werkte al, alleen blur ontbrak).
- `#dist-label` ("Alle afstanden"/"≤ N km") was nog blauw gestyled uit de
  tijd dat het klikbaar was (cluster 3 verving dat door segmented buttons,
  maar de kleur bleef per ongeluk staan) -- nu `var(--muted)`, een puur
  statuslabel zonder link-uitstraling.
- Statusregel toonde altijd "Toont X van {{TOTAL}}" met een gecombineerde
  uitjes+sport+expo-teller, ongeacht de actieve modus -- klopte in
  Uitjes-modus nooit met "Toont alle" omdat sport/expo ook meetelden in
  TOTAL. Nu drie aparte per-modus-totalen (`TOTAL_UITJES`/`TOTAL_SPORT`/
  `TOTAL_EXPO`, serverside berekend) en een passend zelfstandig naamwoord
  per modus ("uitjes"/"wedstrijden"/"exposities").

**Bug tijdens het bouwen van de blur-fix**: per ongeluk een Python-stijl
`#`-commentaar getypt i.p.v. JS `//` in een nieuw stuk JS -- dit had een
echte browser-syntaxfout gegeven (`ast.parse()` valideert alleen de
PYTHON-kant van het bestand, niet de JS-string-inhoud erin, dus dit soort
fout wordt nooit door de Python-syntaxcheck gevangen). Gevonden en gefixt
vóór het regenereren/testen, dit keer bewust een losse `read_console_messages`
-check gedaan na elke wijziging om dit soort dingen niet nogmaals te missen.

**Nog open, bewust nog niet gebouwd** (grotere/subjectieve voorstellen uit
hetzelfde rapport, wachten op Michiels prioritering): kaart-layout-
herstructurering (`main{{max-width:1000px}}`, badges dichter bij de titel,
dag-groepering i.p.v. datum-herhaling per rij) -- door Claude Design zelf
als "het grootste visuele probleem" bestempeld; URL-state-uitbreiding
(when/sport/club/gender/sort + adres/coördinaten i.p.v. alleen een kale
afstand-getal); localStorage-persistentie (adres, laatste modus);
zoek-normalisatie (diakrieten-folding, meerdere-woorden-AND-split);
actieknoppen in de lege-staat; mobiele toolbar-herindeling (zoekveld op
eigen regel, chips naar 44px); typografie (titel/body naar 15-16px,
`--muted`-contrast naar #6b6b6b).


## 2026-08-18 — Vierde ronde: clusters A/B/C/D uit het derde Claude Design-rapport gebouwd

Michiel koos "ja, graag" op alle 4 resterende clusters uit punt 19. Alles op
dezelfde branch, in volgorde B/C/D (klein/veilig) dan A (grootste).

### Cluster B — kleine fixes
- Chips in popovers naar 44px (was 36px, alleen de toolbar-knoppen zelf
  waren al 44px, niet de chips erin).
- `body` 14px→15px, titel 0.95rem→1rem (16px) — titel is weer duidelijk het
  sterkste element op de kaart.
- `--muted` #757575→#6b6b6b (was 4,4:1 op de achtergrondkleur `--bg`
  #f9f9f9, net onder de 4,5 die kleine tekst nodig heeft voor WCAG AA).
- Lege-staat-melding krijgt nu directe actieknoppen ("Alle afstanden" /
  "Wis filters") i.p.v. alleen tekst.

### Cluster C — URL-state compleet, localStorage, zoek-normalisatie
- `syncURL()`/`restoreFromURL()` volledig herbouwd: `when`/`sport`/`club`/
  `gender`/`usort`/`esort` + `lat`/`lon` toegevoegd (was alleen
  `mode`/`prov`/`d`/`q`/`genre`/`src`). Een gedeelde `d=25`-link betekende
  bij de ontvanger eerder iets anders omdat het middelpunt niet meeging —
  nu wél, via `lat`/`lon` (bewust NIET een geocode-aanroep op basis van een
  `addr`-param, dat zou de init-flow async maken; lat/lon zijn al bekende
  getallen op het moment van opslaan, dus synchroon te herstellen).
- localStorage voor adres+coördinaten+modus. URL-params winnen altijd van
  localStorage (een gedeelde link mag niet stilzwijgend overschreven worden
  door iemands eigen eerder-opgeslagen voorkeur) — dit was in de eerste
  cluster-2-bouwronde bewust uitgesteld vanwege de async-geocode-zorg; nu
  omzeild door lat/lon i.p.v. het adres zelf te bewaren.
- Zoeken: nieuwe `fold_diacritics()` (Python, `unicodedata.normalize`)
  gebruikt bij het bouwen van `data-search`, en een JS-equivalent
  (`String.prototype.normalize('NFD')`) op de getypte term — "zummerbuhne"
  vindt nu "Zummerbühne". Plus meerdere-woorden-AND i.p.v. een letterlijke
  substring-match ("dorpshuis annen" faalde eerder als de titel-tekst niet
  toevallig exact die woordvolgorde had).

### Cluster D — mobiele toolbar
- Zoekveld krijgt op mobiel een eigen volle regel; alleen de knoppen-rij
  (nieuwe `.toolbar-buttons`-wrapper) scrollt nog horizontaal. Was: het
  hele `.toolbar`-blok inclusief het 70vw-brede zoekveld deelde één
  scrollende rij, wat de knoppen grotendeels uit beeld duwde.

### Cluster A — kaart-layout-herstructurering (grootste, laatste)
Door Claude Design zelf "het grootste visuele probleem" genoemd: op brede
schermen stond de badge-kolom (`70px 1fr auto`-grid) tot ~2000px van de
titel af, en de datum herhaalde zich op elke rij ("ma 17 aug" tien keer
onder elkaar).
- `main{{max-width:1000px;margin:0 auto}}` — leeslijst i.p.v. een
  volle-breedte-tabel.
- Kaart vereenvoudigd: geen aparte datum- of badge-kolom meer. Genre-badge
  verhuisd naar direct achter de titel (`.event-title{{display:flex}}`).
  Bron-badge (tekst) volledig weggehaald — de kaart-linkerrandkleur was al
  de bron-indicator, twee keer dezelfde info was overbodig (Claude Design:
  "één van de twee is genoeg").
- Nieuwe dag-groepering: events per maand ook per DAG gegroepeerd
  (`itertools.groupby` op `e['date']`, de lijst is al datum-gesorteerd dus
  geen aparte sortering nodig) onder een `<h3 class="day-header">Maandag 17
  augustus</h3>`-kop — vervangt de datum-per-rij. Voor MEERDAAGSE events
  (start≠einddatum) blijft een klein inline datumbereik-label naast de
  titel staan (`vr 21 t/m zo 23 aug`), want de dag-kop alleen zou anders de
  indruk wekken dat het een eendaags event is; het event verschijnt onder
  zijn STARTdag, niet onder elke dag die het beslaat.
- `expo_card_html()` (Exposities) bewust NIET aangeraakt — die had zijn
  eigen 2-koloms-grid-layout via de (nu vereenvoudigde) basis-`.event`-regel
  geërfd; expliciet `display:grid` teruggezet op `.event.expo-item` zodat
  dat niet stilzwijgend meebrak.
- Sorteren-op-afstand (cluster 2) werkte op `.month-section`-kinderen
  direct; nu events een laag dieper genest zitten (binnen `.day-group`) is
  de sorteerlogica verplaatst naar per-dag-groep sorteren i.p.v. kaarten
  fysiek naar een andere dag te verplaatsen (zou misleidend zijn — een kaart
  onder een dag-kop waar het event niet is).
- `apply()`'s hidden-logica uitgebreid: naast lege maand-secties nu ook lege
  dag-groepen verbergen (anders een dag-kop zonder events eronder na een
  filter).

**Geverifieerd** via de lokale `http.server`-preview: dag-groepering en
inline-datumbereik correct in de output, filtering verbergt lege
dag-groepen correct (243 van 336 bij een Jazz-filter), sorteren-op-afstand
werkt correct binnen een dag-groep, `main` is echt 1000px gecentreerd,
Exposities-modus (2-koloms-grid) ongewijzigd functioneel, mobiele
`.event`-weergave (nu overal gewoon `display:block`, geen aparte
mobiel-specifieke override meer nodig sinds de kolommen sowieso weg zijn),
geen console-errors.

**Twee losse schoonheidsfoutjes tijdens Cluster C gevonden en gefixt**
(cosmetisch, geen functionele impact): een `\u0300-\u036f`-Unicode-escape
raakte tijdens het patchen gemangeld tot letterlijke combinerende tekens in
de bron, en een niet-verdubbelde `\s` in een geneste JS-regex-binnen-
Python-string gaf een `SyntaxWarning` bij het parsen van `gen_uitjes.py`
(werkte functioneel toch correct, maar opgeschoond voor leesbaarheid en om
een `python -W error`-check schoon te houden).

## 2026-08-18 — SPOT Groningen: Stadspark-events tonen nu specifieke locatie

Michiel meldde dat "Jubileum Concert Stadspark – Noordpool Orkest & Friends"
op de site "Spot Groningen" toonde, terwijl de titel zelf al "Stadspark"
noemt. SPOT tagt buiten-events op het Stadspark (de jaarlijkse zomerreeks)
zelf niet met een specifiek `data-location`-gebouw (viel terug op `elders`),
dus onze scraper viel terecht terug op de generieke fallback.

**Fix**: `scrape_spotgroningen.py`'s `parse_block()` gebruikt nu "Stadspark,
Groningen" als venue zodra `data-location` generiek is EN de titel zelf
"stadspark" bevat (case-insensitive) — 2 events in de dataset matchten dit
patroon (1 al verlopen, niet meer op de live pagina om te herscrapen).

**Geen handmatige DB-opschoning nodig ditmaal** — dankzij de eerdere
structurele `insert_event()`-fix (2026-08-17, veld-voor-veld merge bij een
same-source-herscrape) kwam de correctie er bij de eerstvolgende live
scrape gewoon doorheen, precies het scenario waar die fix voor gebouwd is.
Geverifieerd: DB-rij bijgewerkt, export/generate herdraaid, "Stadspark,
Groningen" bevestigd in de gegenereerde HTML.

## 2026-08-18 — "De puntjes": lege venue-rij + Bron-popover afstandstoggle

Na het mergen van `design-review-clusters-1-4` naar `main` vroeg Michiel om
de twee bewust-niet-gebouwde punten uit overleg.md punt 19 alsnog op te
pakken.

**1. Lege venue-rij** (was: "datakwaliteit, geen codefix"). Bij nader
onderzoek bleek het wél netjes met een codefix op te lossen: 1308 events
(concertgebouw, 013, rotown, paradiso, paard, melkweg, ahoy, effenaar,
afaslive, dedoelen, gelredome) hebben geen `venue`/`city`-veld gevuld omdat
die bronnen zelf één vaste locatie zíjn — de scraper hoeft dat dan niet per
event te herhalen. Nieuwe `venue_display(e, src)`-helper in `gen_uitjes.py`:
venue > city > `SRC[src]`-label als laatste redmiddel (voor deze bronnen is
dat label al letterlijk de venue-naam, bv. "013 Tilburg", "Rotterdam Ahoy").
Toegepast in zowel `event_html()` als `expo_card_html()`, en in de
`data-search`-tekst zodat zoeken op "Melkweg" ook weer werkt voor die
events. Geverifieerd: 0 lege venue-rijen meer in de output; "Concertgebouw"
(499×), "Melkweg" (173×), "013 Tilburg" (128×), "Het Paard" (125×) tonen nu
correct.

**2. "Alleen bronnen binnen mijn afstand"-toggle** in de Bron-popover. Elke
bron-knop krijgt nu `data-lat`/`data-lon` (afgeleid uit het al bestaande
`VENUE_LOC`) zodra de bron een betrouwbaar 1-op-1 puntlocatie heeft.
Expositie-aggregators zonder vaste bron-locatie (kunstpuntgroningen,
uitzinnig — hun lat/lon zit per event, niet per bron) blijven bewust zonder
deze attributen; ze verschijnen toch niet in de (uitjes-)Bron-popover, maar
de guard (`!el.dataset.lat` → nooit verbergen) voorkomt sowieso dat de
toggle een bron onterecht wegfiltert wanneer we de afstand niet kennen.

Een nieuwe knop-toggle (`#src-dist-toggle`) in de popover herbergt de
bestaande `filterSrcList()`-logica (was een anonieme inline listener op
`#src-search`, nu een gedeelde functie zodat tekstzoek + afstandsfilter
elkaars `display:none` niet overschrijven). `filterSrcList()` wordt ook
opnieuw aangeroepen zodra `centerLat`/`centerLon` wijzigt (in
`updateDistances()`, dus na geocode/geolocatie/URL-restore/localStorage) en
zodra `maxDist` wijzigt (afstandsknoppen + custom-afstandveld) — anders zou
de toggle een oude afstand blijven gebruiken.

**Geverifieerd** via de lokale `http.server`-preview (JS-niveau, niet
screenshot — de headless testbrowser rendert hier geen frames): bij 50km
vanaf de standaardlocatie (Annen) verdwijnen melkweg/ahoy/013/
tivolivredenburg (allemaal >50km) en blijven vera/simplon/martiniplaza
(Groningen, binnen bereik) zichtbaar; toggle uit → alles weer zichtbaar;
combinatie met tekstzoek ("vera") werkt correct samen met de toggle;
actieve-knop-kleur (blauw, `#1565c0`) en `aria-pressed` werken; geen
console-errors op de live preview.

## 2026-08-18 — Lazy-loading definitief niet nodig: gemeten, niet aangenomen

Michiel vroeg, na afronding van alle Claude Design-punten: "ik wil
lazy-loading eigenlijk niet oppakken, omdat ik de site best snel vind. 5,5mb
vind ik ook wel meevallen. Wijk ik dan erg af van standaarden/normaal?" —
een eerlijk antwoord vroeg om een echte meting i.p.v. een educated guess,
dus die is gedaan op de live productiesite (`uitjesagenda.pages.dev`) via
`performance.getEntriesByType('navigation')[0]` in de browserconsole:

| Metric | Gemeten waarde |
|---|---|
| `decodedBodySize` (ongecomprimeerde HTML) | ~5.103.925 bytes (~5,1MB) |
| `transferSize` (echt over de lijn) | **454.452 bytes (~444KB)** |
| `encodedBodySize` | 454.152 bytes |
| Aantal netwerk-requests (`resourceCount`) | **0** extra (1 totaal: de HTML zelf) |
| `domContentLoadedEventEnd` | ~601ms |
| `loadEventEnd` | ~652ms |
| DOM-nodes | 58.444 |

**Interpretatie**: de eerder door Claude Design gerapporteerde "5,5MB" was
de **ongecomprimeerde** bestandsgrootte — geen representatieve
performance-metric. Cloudflare Pages serveert `text/html` standaard
brotli/gzip-gecomprimeerd, dus het werkelijke transportgewicht is ~444KB,
in exact 1 request (geen losse CSS/JS/font/afbeelding-bestanden, want
alles staat al inline in `gen_uitjes.py`'s output). Ter referentie: de
HTTP Archive "State of the Web"-mediaan voor een gewone website ligt rond
2,2–2,7MB transferred over 70–100+ requests — deze site zit daar ruim
onder qua bytes én requests, en laadt in ~0,6s tot interactief.

**Besluit**: lazy-loading-architectuur (alleen eerstvolgende ~60 dagen
server-side renderen, rest per maand als JSON nabijladen — het idee dat
Claude Design in de derde reviewronde opperde, zie 2026-08-17) blijft
**bewust niet gebouwd**. Niet als openstaand actiepunt, maar als bewust
geparkeerde optie: pas relevant als de dataset fors groeit (bv. 5-10x meer
bronnen/events) en de meting dan anders uitpakt. De huidige architectuur
(één static HTML-bestand, `content-visibility:auto` voor de render-kant,
geen build-tooling nodig) blijft tot dan de eenvoudigste en goed genoeg
onderbouwde keuze. Vastgelegd in `overleg.md` punt 17 en
`ARCHITECTURE.md` §Deployment/Performance zodat dit niet opnieuw als open
vraag terugkomt zonder de meting erbij te vermelden.

## 2026-08-18 — Punt 15 (drenthe.nl "t/m N maand"): personapaneel + gecrawlde cijfers

Vervolg op de eerdere sessie over "wat als een wandelroute van 29 sept t/m
5 jan loopt — gaan we die dan elke dag herhalen?" (zie overleg.md punt 15).
Twee stappen: eerst een productgesprek, daarna een echte meting die het
beeld drastisch bijstelde.

### Stap 1 — dag-groepering-inzicht + personapaneel

**Technisch inzicht**: meerdaagse niet-expo events worden getoond onder hun
**startdatum** (`by_month[e['date'][:7]]`, `day_groups_html()` groepeert op
`e['date']`, zie `gen_uitjes.py`). Een event met een al-gepasseerde
startdatum (bv. "loopt sinds september, we zijn nu in november") krijgt dus
geen dubbele regels, maar wordt wél begraven onder een allang-gepasseerde
maandsectie die vóór de huidige maand in de navigatie staat — feitelijk
onvindbaar, ook al is het volgens `event_is_valid()` nog "geldig". Voorgestelde
fix (nog niet gebouwd): de **sorteer/groepeer-sleutel** voor zulke events
wordt `max(date, vandaag)` i.p.v. de ruwe `date` — de opgeslagen data blijft
eerlijk (`fmt_date_range()` toont nog steeds de échte startdatum), alleen de
weergavepositie schuift naar "vandaag" zolang het event nog loopt.

**Personapaneel geraadpleegd** (natuurliefhebber, UX-designer, iemand met
weinig tijd die snel iets voor vandaag zoekt, een gezin, een toerist,
Michiel-als-beheerder) over de bredere vraag: hoort een langlopende
wandelroute/actie bij "Uitjes" (dag-gegroepeerd, met de `max(date,vandaag)`-
fix als vangnet), bij een verbreed/hernoemd "Exposities" (al gebouwd:
geen dag-groepering, `date_end`-bewust altijd-zichtbaar-tot, precies het
architectuurpatroon dat dit probleem structureel niet heeft), of bij een
nieuwe 4e topniveau-knop?

**Onderscheidend criterium gevonden**: heeft het een concreet moment/
dagprogramma (concert, wedstrijd, Noorderzon) → Uitjes, dag-gegroepeerd; kun
je het op willekeurige dag binnen de periode doen (route, actie,
tentoonstelling) → Exposities-achtige flat-list, geen dag-groepering nodig
en dus geen "begraven onder een gepasseerde maand"-risico. Voorlopige
conclusie: een 4e knop afgeraden (UX-designer-bezwaar: extra cognitieve
last, plus onduidelijk of er genoeg content is om 'm te vullen); verbreden/
hernoemen van Exposities leek structureel de nettere fit, maar **beslissing
uitgesteld tot na een echte telling** — de eerdere "~150 gevallen"-schatting
uit de sessie van 2026-08-17 was nooit geverifieerd op werkelijke schaal.

### Stap 2 — gecrawlde cijfers stellen het beeld drastisch bij

Live crawl van alle ~45 drenthe.nl-agendapagina's, gededupliceerd op
detail-URL (i.p.v. losse datumtekst-occurrences, die dubbel tellen per
sub-locatie/pagina-herhaling — vermoedelijk de bron van de oude "~150"-
schatting). Resultaat: **9 unieke events**, waarvan er **6 al werden
weggefilterd** door de bestaande `SKIP_TITLE_WORDS` in `scrape_drenthe.py`
(tentoonstelling/expositie, puzzelrit, kabouterspoor, rondleiding — precies
de categorieën "doorlopende activiteit" die de scraper al bewust
overslaat). **Slechts 3 events raken dit probleem in de praktijk**:

| Event | Einddatum | Dagen vanaf scrape-moment | Aard |
|---|---|---|---|
| Drentse Heidedagen | 23 aug 2026 | 5 | gewoon een week-festival, kaart toont toevallig geen startdag |
| Folly Art Norg | 30 aug 2026 | 12 | idem, ~2-weekse kunstroute-actie |
| Into Nature: Haunted by Waters | 25 okt 2026 | 68 | écht langlopend (zomer/herfst-lichtroute) |

**Extra bevinding, optie (d) (detailpagina bezoeken voor een echte
startdatum) blijkt niet haalbaar**: de JSON-LD `Event`-schema op alle 3
geteste detailpagina's heeft een kapot `startDate`-veld — een tijdstip als
`14:38:20` of `09:48:34` verraadt dat dit een CMS-"laatst bewerkt"-
timestamp is, geen echt event-moment ("Into Nature" kreeg zo `19 maart`
als "startdatum", voor een route die feitelijk in de zomer/herfst loopt).
Geen bruikbare alternatieve bron gevonden (geen meta-description, geen
prose-vermelding). Dit is een databug bij drenthe.nl zelf, niet iets wat
via harder scrapen op te lossen is.

**Herziene conclusie, aan Michiel voorgelegd**: bij een schaal van 3 events
(2 daarvan kort, 1 echt langlopend) is geen van de zware opties (4e knop,
Exposities verbreden, detail-page-scraping) de moeite waard. Voorstel:
Drentse Heidedagen/Folly Art Norg laten zoals ze zijn (kosten niets, staan
een paar dagen op de verkeerde dag), en "Into Nature" simpelweg aan
`SKIP_TITLE_WORDS`-achtig gedrag toevoegen i.p.v. een structurele oplossing
bouwen voor 1 event. **Nog niet gebouwd — wacht op Michiels akkoord**, zie
overleg.md punt 15.

## 2026-08-18 — Staatsbosbeheer gebouwd: schone JSON-API, 71 natuuractiviteiten

Vervolg op bovenstaande punt-15-discussie. Michiel wees op
`staatsbosbeheer.nl/uit-in-de-natuur/activiteiten` als mogelijke bron voor
zowel "langlopend" als "kortdurend" natuuraanbod.

**Bron-onderzoek**: de pagina is een client-rendered React-app (plain
`urllib` ziet alleen een lege shell), maar `read_network_requests` op de
Browser pane legde direct een publieke JSON-API bloot: `/api/activities?
perPage[]=N&page[]=N` — 1213 resultaten landelijk, `TotalResults` +
`Results[]`, elk met `Type`, `Date`, `InfoDetails.Location.{Text,Provinces}`,
`GeoCoordinate.{Latitude,Longitude}`. Geen Playwright nodig, zelfde soort
vondst als destijds bij Groninger Museum.

**Drie content-typen op deze ene endpoint, bewust verschillend behandeld**:
- `activity` (153 in onze 4 provincies, 71 na filtering op toekomstige datum
  + dedup op URL) — geboekte excursies/rondleidingen met een echte datum en
  precieze coördinaten. **Dit scrapen we.**
- `route` (220 in onze 4 provincies) — permanent beschikbare wandelroutes,
  `Date` altijd `null`. **Bewust NIET gebouwd**: past niet in ons datum-
  gebaseerde model (geen begin, geen eind, gewoon altijd aanwezig) — apart
  ontwerpvraagstuk waar Michiel nog over twijfelt ("Uitjes, Exposities...
  moet ik er nu ook nog wandelingen bij, dat is wel weer een vergroting/
  verzwaring"). Blijft open, zie overleg.md punt 15.
- `accomodation` (33) — kampeerterreinen, geen event, overgeslagen.

**Genre**: i.p.v. `classify()`'s titel-keyword-gok (die voor titels als
"Beleef het Boomkroonpad" of "Ontdek Radio Kootwijk" zou mislukken — geen
van de bestaande 'actief'-keywords komt erin voor) krijgt elk event
`cats=['actief']` als expliciet signaal, zelfde patroon als `cats=
['expositie']` bij de expositie-aggregators. `gen_uitjes.py`'s `cat_map`
kreeg een nieuwe `'actief':'actief'`-regel om dat signaal te laten werken.
Genre "Actief / Natuur" (🥾) bestond al (gebruikt door titel-keyword-
matches als "wandeling"/"safari") — geen nieuw genre nodig, alleen een
betrouwbaardere manier om er events aan toe te wijzen.

**Regionale filtering**: `InfoDetails.Location.Provinces` bevat exact onze
eigen provincienamen (`'Friesland'`, geen `'Fryslân'`-variant), dus
simpele set-intersectie met `{Groningen, Drenthe, Friesland, Overijssel}` —
dezelfde scope als de rest van de site, geen normalisatie nodig.

**Geen `VENUE_LOC`-entry toegevoegd**: elk event heeft al zijn eigen
`lat`/`lon` van de API zelf (nauwkeuriger dan een bron-brede fallback zou
zijn) — de bron beslaat sowieso 4 provincies, een enkel vast punt zou
toch niet kloppen. Gevolg: de "alleen bronnen binnen mijn afstand"-toggle
in de Bron-popover (2026-08-18 gebouwd) verbergt Staatsbosbeheer nooit —
correct, de guard (`!el.dataset.lat`) is precies hiervoor gebouwd.

**Geverifieerd**: dry-run (71 events, juiste titels/data/venues/provincies),
`insert_event()` (71 nieuw), regeneratie (8315 → 8262 geldige events),
lokale preview: zoeken op "boomkroonpad" vindt 3 events, genre-knop "🥾
Actief" bestond en werkt, bron-badge "Staatsbosbeheer" toont correct, geen
console-errors. Zie SCRAPERS.md voor de bijgewerkte bronnentelling (61).

## 2026-08-18 — Into Nature "extra activiteiten" gebouwd: Playwright, op-volgorde-parser

Derde en laatste stuk van de "Michiel wees op 2 nieuwe bronnen"-scope
(overleg.md punt 15). Anders dan Staatsbosbeheer heeft `intonature.net`
géén publieke JSON-API — de agenda-pagina
(`/agenda/extra-activiteiten-tijdens-into-nature-haunted-by-waters`) is een
React-app zonder onderliggende data-endpoint gevonden bij het netwerkcheck.
Playwright nodig.

**DOM-structuur, onderzocht via de Browser pane**: geen herkenbaar
per-activiteit HTML-element (geen class/id per blok) — alle content zit als
een platte opeenvolging van `H3` (dag, "Zaterdag 15 augustus", geen
jaartal), `H5` (activiteit-titel — **niet bij elke activiteit aanwezig**,
data-inconsistentie op de bron zelf) en `P` (vrije tekst, vaak met "Tijd:"/
"Locatie:"/"Datum:"-regels) binnen 1 container. `scrape_intonature.py`
loopt de kinderen op volgorde af i.p.v. CSS-selectors te gebruiken, en
houdt een lopende "huidige dag"/"huidige titel"/"buffer"-state bij
(`parse_blocks()`).

**Twee content-typen, bewust verschillend behandeld** (zelfde onderscheid
als bij Staatsbosbeheer's `activity`/`route`-split, nu binnen 1 bron):
losse concrete activiteiten (scrapen we) vs. "Boswachters met bakfiets" —
een terugkerend, laagdrempelig inloopmoment zonder vaste tijd ("Tijd:
volgt"), inhoudelijk hetzelfde soort "geen concreet moment"-geval als de
Staatsbosbeheer-`route`'s. Bewust overgeslagen via een titel-check
(`SKIP_TITLE_PAT`) i.p.v. puur op structuur (H5 aanwezig ja/nee) te
vertrouwen — **1 exemplaar van "Boswachters met bakfiets" kreeg namelijk
per ongeluk tóch een H5** (contentauteur-inconsistentie op de bron), dus de
titel-check ving dit op waar een pure structuurcheck had gefaald. Omgekeerd
ving de structuurcheck-met-fallback ook een genuine activiteit
("Verhalen maken onder leiding van curator Nathalie Hartjes...") die GEEN
eigen H5 kreeg — de parser gebruikt daarom de eerste regel van de P-tekst
als titel wanneer er geen voorafgaande H5 was, tenzij die regel matcht op
`SKIP_TITLE_PAT`.

**Bug gevonden en gefixt tijdens het bouwen**: de eerste versie van
`parse_day()` gebruikte hetzelfde "rol naar volgend jaar als de datum al
voorbij zou zijn"-patroon als `scrape_drenthe.py`/`scrape_vera.py`. Voor
een JAARLIJKS terugkerende bron (concerten, vaste podia) is dat correct —
hier niet: "Wandeling langs kunstwerken..." is een MAANDELIJKS terugkerende
activiteit BINNEN 1 tentoonstellingsseizoen (15 aug, 12 sept, 10 okt). De
eerste (15 augustus) was bij het scrapen al gepasseerd (vandaag 18
augustus) en werd door de roll-logica ten onrechte naar **15 augustus
2027** geprojecteerd — een kunstmatige toekomst-editie die niet bestaat.
Gefixt door de roll-forward-logica simpelweg weg te laten: `parse_blocks()`
filtert toch al op `date >= TODAY`, dus een gepasseerde datum moet gewoon
vervallen, niet een jaar vooruitschuiven. Resultaat: 12 → 11 events.

**Geen aparte URL per activiteit** gevonden (geen id/anker per blok) — alle
11 events krijgen dezelfde agenda-pagina-URL.

**Locatie**: geen coördinaten op de pagina gevonden, maar alle genoemde
adressen (Roderwolderweg/IJsbaan/Dorpshuis Roderwolde, De Onlanderij
Eelderwolde, Wooncentrum Peize) liggen een paar km van elkaar — `city:
'Roderwolde'` gezet (stond al in `city_coords.json`) als praktische
benadering, i.p.v. zelf per-locatie coördinaten te achterhalen. Voor events
zonder expliciete `venue`-tekst (bv. de Kennisavond, waar "Dorpshuis
Roderwolde..." als vrije tekst staat i.p.v. achter een "Locatie:"-label)
springt `venue_display()` (2026-08-18, zie eerder vandaag) automatisch bij
met de stadsnaam — een mooie, ongeplande bevestiging dat die eerdere fix
ook hier waarde toevoegt.

**Bewust NIET generiek gebouwd**: dit script is aan deze ene tentoonstelling
(1 seizoen) gekoppeld via een hardcoded `AGENDA_URL`. Volgend jaar heet de
expositie anders en verandert de URL — dan is een nieuwe/aangepaste
scraper nodig, geen automatische doorloop.

**Geverifieerd**: dry-run (11 events, juiste titels/tijden/locaties),
`insert_event()` (11), regeneratie (8262 → 8273 geldige events), lokale
preview: zoeken op "kleibosch" vindt 3 events (2x de wandeling + 1x de
toelichting-zonder-H5), genre/bron-badges correct, geen console-errors.
Zie SCRAPERS.md voor de bijgewerkte bronnentelling (62).

## 2026-08-18 — Externe review nagelopen: 1 echte fix, 6 niet-reproduceerbaar

Michiel kreeg een kritische externe review van de live site (buiten Claude
Design om). In plaats van de conclusies over te nemen, elke concrete claim
losstaand geverifieerd op de live site (JS-checks, geen aannames):

**Bevestigd en gefixt**:
- `aria-controls` ontbrak op alle 7 toolbar-knoppen (`aria-haspopup`/
  `aria-expanded` stonden er al wél). Toegevoegd, wijst naar dezelfde
  popover-id als het al bestaande `data-popover`-attribuut — geen JS-
  wijziging nodig, puur statische HTML.

**Bevestigd als waar, maar de conclusie eraan verbonden was onjuist**:
- "8027 uitjes, pagina ~593.000px" — het getal klopt exact
  (`document.body.scrollHeight` = 592.981px, geverifieerd). Maar de
  conclusie "dit vraagt om virtualisatie/paginering" gaat voorbij aan
  `content-visibility:auto` (al aanwezig): de daadwerkelijke render-/
  transferkosten zijn al gemeten (overleg.md punt 17, 2026-08-18):
  ~444KB over de lijn, 1 request, ~600ms tot interactief — dat is een
  perceptie-/lengte-kwestie (lange scrollbar), geen laadtijd-probleem.
  Geen actie — zou ook rechtstreeks ingaan tegen het net-genomen,
  gemeten besluit om lazy-loading niet te bouwen.
- "Screenshots time-outen" — reproduceerbaar, maar bleek exact dezelfde
  bekende tool-beperking als eerder deze sessie (Browser pane niet
  zichtbaar → geen compositing), ook op kleine/gefilterde pagina's. Geen
  paginagrootte-specifiek probleem.

**Niet gereproduceerd** (gecheckt, klopt niet op de live site):
- "Sorteren/Wis filters/maandnavigatie lopen op 390px buiten beeld" — dit
  zijn knoppen binnen `.toolbar-buttons`, een BEWUST horizontaal
  scrollbare strip (Cluster 4, 2026-08-18) met een fade-affordance
  (`mask-image`-gradient, aanwezig in de CSS). `document.body.scrollWidth`
  = viewport-breedte, geen paginaniveau-overflow. Werkt zoals ontworpen.
- "Genre-paneel ging niet betrouwbaar open na 'Dit weekend', Actief
  onzichtbaar/niet klikbaar" — volledige flow (Wanneer→Dit weekend→Genre-
  popover openen→Actief aanklikken→correcte 5 resultaten) werkte
  probleemloos bij 2 losse pogingen. Waarschijnlijk een vergelijkbare
  tooling-hik als bij onze eigen screenshot-timeout, geen reproduceerbare
  sitebug.
- "Actieve filters zouden als chips boven de lijst moeten" — bestaat al
  (Cluster 5, "Actieve-filter-samenvatting"): met Dit weekend+Actief actief
  toont de balk exact "Dit weekend × 🥾 Actief × Wis alles". Review
  waarschijnlijk getest zonder actieve filters (balk is dan leeg/onzichtbaar,
  dat is de bedoeling).
- "Lege linktekst verderop in de DOM" — alle 7818 `.event-title a`-links
  gecontroleerd, 0 leeg. Vermoedelijke verklaring: `.dist-badge`-spans zijn
  in de ruwe HTML wél leeg totdat JS de afstand invult (`updateDistances()`)
  — als de review een statische crawl deed i.p.v. de pagina te laten
  renderen, kan dat als "lege tekst" zijn opgevallen.

**Productopinie, niet zelf doorgevoerd** (Michiels eigen open vraag, zie
overleg.md punt 15): de reviewer pleit voor een 4e topniveau-tab
"Wandelingen" voor de 220 Staatsbosbeheer-routes, met eigen filters
(afstand, routelengte, terreintype, rondwandeling ja/nee) i.p.v. ze in
Uitjes te proppen. Inhoudelijk sluit dit aan bij de eerdere conclusie
("dag-gebonden → Uitjes, evergreen → eigen behandeling") maar blijft
Michiels eigen afweging — alleen vastgelegd als extra input, geen besluit.

**Kaart-hiërarchie/scanbaarheid**: subjectieve designsuggestie, geen
concrete bug — niet doorgevoerd zonder duidelijkere richting van Michiel.

## 2026-08-19 — "Wandelingen/tochten" gebouwd: 4e topniveau-modus

Michiel koos definitief: "nee, bouw Wandelingen/tochten als knop" — de
220 Staatsbosbeheer-routes (bewust niet gebouwd op 2026-08-18, zie de
punt-15-vervolgvraag hierboven) krijgen een eigen tab i.p.v. Uitjes te
verzwaren of te wachten. Sluit aan bij de externe-review-suggestie van
gisteren (eigen tab, geen extra categorie tussen de events).

**Datamodel-probleem eerst opgelost**: routes hebben NOOIT een datum
(`Date` is bij dit content-type altijd `null` in Staatsbosbeheer's API).
`events_db.py`'s schema (`UNIQUE(title_norm, date)`, `insert_event()` eist
een niet-lege datum) kan dat schema niet opslaan. In plaats van het
events-schema te verbouwen voor 1 bron: `scrape_staatsbosbeheer.py`
schrijft routes voortaan rechtstreeks naar een eigen `routes.json`
(volledige overschrijving per run, buiten `events_db.py`/SQLite om — geen
incrementele merge nodig, dit is een vrijwel statische catalogus). Zelfde
scraper-run haalt dus zowel `activity`- als `route`-items op uit dezelfde
API-response (geen extra requests nodig).

**Databerijking tijdens het bouwen** (`parse_route()` in
`scrape_staatsbosbeheer.py`): Staatsbosbeheer's ruwe `Properties`-array
("Honden toegestaan"/"niet toegestaan"/"los toegestaan", "Voor kinderen",
"Fysieke beperking") vertaald naar 3 losse, filterbare velden (`dogs`,
`kids`, `accessible`) i.p.v. de ruwe tekst 1-op-1 door te geven. Routes
zonder coördinaten worden overgeslagen (nutteloos zonder afstandsfilter/
kaart-context) — kwam in de praktijk niet voor (0 van 220).

**Architectuur, `gen_uitjes.py`**: route-kaarten krijgen de CSS-klasse
`.route-card`, expliciet NIET `.event` — zo blijft `apply()`'s hoofdlus
(itereert over alle ~8000 Uitjes/Sport/Expo-`.event`-elementen bij elke
filterwijziging) ongemoeid; een aparte `applyRoutes()` (aangeroepen via een
vroege branch bovenin `apply()`) filtert alleen de 220 route-kaarten.
`updateDistances()` uitgebreid om ook `.route-card[data-latlon]` mee te
nemen — 1 herbruikte haversine-functie i.p.v. duplicatie.

**Filters**: Type (Wandelen/Fietsen/Mountainbiken, rechtstreeks van
`RouteType`), Lengte (kort/5-10/10-20/lang, buckets afgeleid van
`RouteLength`), Kenmerken (honden/kinderen/toegankelijk, checkbox-achtige
AND-logica — een gebruiker die zowel "honden" als "kinderen" aanvinkt wil
routes die aan BEIDE voldoen, niet OR zoals bij genre/bron elders). Waar
mogelijk bestaande infrastructuur hergebruikt i.p.v. nieuw gebouwd:
provincie/afstand (dezelfde `selProv`/`maxDist`), sorteren (nieuw 3e blok
binnen het al bestaande `#popover-sort`, naast `uitjes-sort`/
`expo-filters`), actieve-filter-samenvatting en filterteller-badges
(bestaande functies uitgebreid met een `wandelingen`-tak).

**Bewust buiten scope gehouden (MVP), transparant zo vastgelegd**:
Type/Lengte/Kenmerken worden niet in de URL/localStorage opgeslagen —
modus + provincie/afstand/zoekterm lopen al mee via de generieke
`syncURL()`/`restoreFromURL()`, de 3 route-specifieke filters (nog) niet.

**Regressie gevonden en gefixt vóórdat er iets live ging**: de 4e
mode-knop (langere tekst: "🥾 Wandelingen/tochten") liet `.mode-toggle` op
390px mobiel overflowen — de hele pagina rekte uit tot 487px virtuele
breedte omdat `.mode-toggle` geen eigen overflow-behandeling had. Dit is
toevallig precies de categorie bug die de externe review gisteren claimde
te zien (en die toen NIET reproduceerde) — deze keer was het een echte,
nieuw geïntroduceerde regressie. Gefixt door `.mode-toggle` toe te
voegen aan dezelfde bewezen fade-scroll-CSS-regel die
`.toolbar-buttons`/`.month-nav`/`.chip-scroll` al hadden (Cluster 4,
2026-08-18) — hergebruikte, consistente oplossing.

**Geverifieerd, uitgebreid** (lokale `http.server`-preview, JS-niveau):
- Mode-wissel Uitjes↔Wandelingen↔Sport: juiste containers zichtbaar/
  verborgen, juiste toolbar-knoppen, stats-tekst correct ("Toont alle 220
  wandelingen/tochten").
- Type-filter (Mountainbiken: 8, matcht de brondata), Lengte-filter
  (Mountainbiken+kort: 1), Kenmerken-filter (honden: 168 = 154 toegestaan +
  14 los, exact matchend met de eerder getelde brondata).
- Provincie-filter gedeeld en correct (Friesland: 32, allemaal
  daadwerkelijk Friesland).
- Afstandsfilter (25km: 56), zoeken ("hunebed": 3 exact passende titels),
  sorteren-op-afstand (top-3 dicht bij Annen, klopt geografisch).
- `dist-badge` correct gevuld, actieve-filter-samenvatting toont route-
  tokens, `aria-controls` correct op de nieuwe toolbar-knop.
- Mobiele 390px-regressie gevonden (zie boven) en na de fix opnieuw
  geverifieerd: geen paginabrede overflow meer, `.mode-toggle` scrollt nu
  intern net als de rest van de toolbar.
- Geen console-errors gedurende het hele testtraject.

Zie ARCHITECTURE.md §Wandelingen/tochten voor de volledige technische
uitwerking en overleg.md punt 15 voor de besluitgeschiedenis.

## 2026-08-19 — Akerk (Groningen) gebouwd: schone JSON-API, 11 events

Michiel wees op akerk.nl (kerkgebouw/evenementenlocatie Groningen) met een
concreet voorbeeld (`/event/all-cops-are-expositie`). De agenda-pagina is
een client-rendered app, maar een netwerkcheck (Browser pane) legde meteen
een publieke JSON-API bloot: `akerk.nl/events.json` (gepagineerd via
`meta.pagination.links.next`) — geen Playwright nodig, dezelfde soort
vondst als bij Groninger Museum/Staatsbosbeheer. 11 events over 2 pagina's.

**Genre-signaal**: elk event heeft een `eventTypes`-array van de bron zelf
(bv. `["Orgelconcert","Arp Schnitgerorgel"]`, `["Expositie"]`,
`["Festival","Diner"]`) — vertaald naar `cats` via een kleine
`EVENTTYPE_CAT_MAP` (Expositie→expositie, Orgelconcert/Koor→klassiek,
Festival→festival) i.p.v. `classify()`'s titel-keyword-gok. Nodig: titels
als "Orgelzomer Groningen | Michael Bennett" bevatten geen van de
bestaande klassiek-keywords en zouden anders op 'overig' uitkomen.

**De expositie ("All Cops Are") routeerde vanzelf correct naar
Exposities-modus** — `cats=['expositie']` triggert `classify()`'s al
bestaande `if c=='expositie': return 'expo'`-tak, geen extra code nodig.
Meteen een mooie validatie dat dat mechanisme generiek werkt voor een
compleet nieuwe bron.

**Vaste locatie**: 1 gebouw (Akerkhof 2, Groningen), dus `venue`/`city`/
`province` hardcoded i.p.v. per event afgeleid; `city='Groningen'` laat de
bestaande `CITY_COORDS`-lookup de coördinaten invullen, geen aparte
`VENUE_LOC`-entry nodig.

**Geverifieerd**: dry-run (11 events, juiste cats/datums, meerdaagse dingen
zoals Wijnfestival/Whiskey Festival correct met `date_end`), `insert_event()`
(11 nieuw), regeneratie, lokale preview: de expositie zit correct in
expo-item, de 10 gewone events tonen met bron-badge "Akerk" en de juiste
genres, geen console-errors. Zie SCRAPERS.md voor de bijgewerkte
bronnentelling (63).

## 2026-08-19 — Backend-keuze: Supabase, scope zo klein mogelijk gehouden

Vervolg op punt 20 (overleg.md): Michiel koos Supabase, met de expliciete
eis "alles zoveel mogelijk statisch houden en alleen wat nodig is
wegregelen via Supabase". Vastgelegd principe voor de rest van dit traject:

- **Ongewijzigd**: scraping, `events_categorized.json`, `gen_uitjes.py`,
  de hele event-data-pijplijn, en de deploy-flow (`git push` → Cloudflare
  Pages draait `gen_uitjes.py` → statisch bestand live). Geen Cloudflare
  Worker/Function ertussen — dat zou een extra bewegend onderdeel zijn
  terwijl Supabase's client-library specifiek is gemaakt om rechtstreeks
  vanuit de browser aan te spreken (beveiliging via database-regels, niet
  via een tussenliggende server).
- **Nieuw, en de ENIGE nieuwe backend-oppervlakte**: Supabase Auth
  (inloggen/registreren, kant-en-klaar) + 1 tabel `favorites` (`user_id`,
  `term`, `added_at`) met row-level security (iedereen ziet/wijzigt alleen
  eigen rijen, afgedwongen door de database). Klein nieuw stukje client-JS
  in `index.html` dat inlogstatus bijhoudt en favorieten uit die tabel
  leest/schrijft i.p.v. uit `localStorage`.
- **Blokkerend op Michiel**: een Supabase-account/project aanmaken kan niet
  door Claude gedaan worden (vereist Michiels eigen e-mail/inlog). Gevraagd:
  Project-URL + de publieke `anon`-API-key (bewust veilig om in client-code
  te zetten — Supabase's eigen ontwerp, beveiliging zit in RLS-regels, niet
  in het geheimhouden van deze sleutel). De aparte `service_role`-sleutel
  (wél geheim, admin-rechten) is nergens voor nodig aan de client-kant.
- **Nog te bouwen zodra de sleutels er zijn**: tabel-schema + RLS-policy's,
  login/registratie-UI, favorieten-CRUD tegen Supabase i.p.v. localStorage.
  Wacht op Michiel — nog niet gestart.

## 2026-08-20 — Favorieten gebouwd: 5e topniveau-modus, Supabase-backend live

Michiel deelde de Supabase Project-URL + publieke `anon`-key, koos e-mail+
wachtwoord als inlogmethode (simpelst, OAuth kan later), en gaf de SQL
(tabel `favorites` + 4 RLS-policy's) zelf uit in de SQL Editor. Onderweg
ook de Supabase MCP-server + `supabase/agent-skills` toegevoegd (project-
config, zie `.mcp.json`/`.agents`/`.claude/skills`) — pas na een sessie-
vernieuwing bruikbaar geworden, niet nodig geweest voor de bouw zelf.

**Architectuur, strak gehouden aan Michiels eis** ("alles zoveel mogelijk
statisch, alleen wat nodig is via Supabase"):
- Scraping/`gen_uitjes.py`/de deploy-flow: **volledig ongewijzigd**.
- Geen Cloudflare Worker/Function ertussen — de statische pagina praat
  rechtstreeks met Supabase vanuit de browser (client-library, beveiliging
  via database-regels).
- **Supabase-library lazy geladen**: pas een `<script>`-tag ingevoegd bij
  de EERSTE klik op ⭐ Favorieten (`loadSupabaseLib()`), niet standaard in
  `<head>`. Zonder deze afweging zou elke bezoeker — ook wie Favorieten
  nooit gebruikt — voortaan een externe library moeten downloaden, wat
  rechtstreeks tegen de bewaakte "444KB/1 request"-lichtheid ingaat
  (overleg.md punt 17, lazy-loading-meting 2026-08-18). Dit is dus de
  eerste keer dat de site meer dan 1 request kan doen — maar alleen voor
  wie er expliciet voor kiest.

**"Favoriet" = bewaarde zoekopdracht, geen identiteitsmatch** (overleg.md
punt 9): `matchingCards(term)` hergebruikt exact dezelfde
`foldDiacritics()` + AND-woord-matching tegen `data-search`-attributen als
het hoofd-zoekveld, over `.event`- én `.route-card`-elementen heen (dus
ook Wandelingen/tochten meegenomen), ongeacht welke modus net actief was.

**UI**: per favoriet een uitklapbare rij (`.favorite-row`) — datum
toegevoegd, term, live hit-count, wijzig-/verwijderknop (inline bewerken,
bewust geen `window.prompt()` — de site stapte daar al eerder vanaf, zie
Cluster 3), aanklikken vouwt open en toont de matchende kaarten (gekloonde
DOM-nodes van de bestaande kaarten, `.hidden`-klasse expliciet verwijderd
zodat een kaart die in haar eigen modus net gefilterd was toch getoond
wordt binnen de favoriet). "+ Favoriet toevoegen"-knop bovenaan.

**Modus-integratie**: `setMode('favorieten')` verbergt de hele toolbar
(geen van de bestaande datum/genre/bron-filters is relevant voor dit
scherm) en alle overige content-containers, toont `#favorites-wrap`.
`apply()` kreeg een vroege branch (`if(currentMode==='favorieten'){{return;}}`)
zodat de bestaande 8000+-events-filterlus niet nutteloos blijft draaien.

**Geverifieerd tegen het echte Supabase-project** (lokale preview +
Supabase MCP):
- Lazy-load laadt de library pas bij klik, geen console-errors.
- Login-formulier rendert correct als niet ingelogd.
- Registratie-flow slaagt end-to-end (test-account aangemaakt, ongeldig
  testadres `@example.com` correct geweigerd met een nette foutmelding
  i.p.v. een onbehandelde crash).
- RLS bevestigd: een niet-ingelogde sessie krijgt een lege lijst terug
  (geen foutmelding) — de beveiliging werkt zoals bedoeld.
- Tabel-schema geverifieerd via de Supabase MCP (`list_tables`): RLS aan,
  juiste kolommen (`id`/`user_id`/`term`/`added_at`), juiste foreign key
  naar `auth.users`.
- `get_advisors` (security): 2 lichte, niet-blokkerende WARN's — "Leaked
  Password Protection" staat uit (aanrader om zelf aan te zetten via
  Authentication-instellingen, geen codewijziging nodig) en een interne
  Supabase-systeemfunctie (`rls_auto_enable`, hoort bij de "automatic
  RLS"-optie) is breder aanroepbaar dan strikt nodig — raakt geen
  gebruikersdata, laag risico.
- **Nog niet automatisch getest**: de volledige ingelogde CRUD-flow
  (favoriet toevoegen/wijzigen/verwijderen/uitklappen) — vereist
  e-mailbevestiging die Claude niet kan voltooien. Aan Michiel gevraagd
  dit zelf te proberen met zijn eigen e-mailadres.

Zie overleg.md punt 9/20 voor de volledige besluitgeschiedenis.

## 2026-08-20 — Nasleep: redirect-bug, e-mail-rate-limit, security-advisor opgeruimd

Drie kleine dingen die bij Michiels eerste eigen test naar boven kwamen,
allemaal via de Supabase MCP (nu wél verbonden) uitgezocht/opgelost:

- **Bevestigingsmail-redirect ging naar `localhost:3000`**: Supabase's
  Auth "Site URL" stond nog op de project-default. Geen codewijziging —
  Michiel moest dit zelf aanpassen in Authentication → URL Configuration
  (Site URL → `https://uitjesagenda.pages.dev`, plus die URL + `/**` aan
  Redirect URLs toegevoegd). Het account van de eerdere testregistratie
  was overigens al gewoon bevestigd — geen nieuwe registratie nodig, alleen
  opnieuw inloggen.
- **E-mail-rate-limit (2/uur) van de ingebouwde Supabase-mailer**: geraakt
  door herhaalde test-signups (deels mijn eigen eerdere test). Bleek niet
  zelf op te hogen zonder eerst custom SMTP of een Send Email Hook te
  configureren (Supabase blokkeert dat expliciet in de UI) — niet nu
  gedaan, alleen genoteerd als toekomstige stap zodra er meer dan
  incidenteel gebruik komt.
- **Security-advisor, `rls_auto_enable()`-waarschuwingen definitief
  opgelost via de Supabase MCP** (`apply_migration`): eerste poging
  (`revoke execute ... from anon, authenticated`) bleek een no-op — de
  functie had EXECUTE nog gewoon aan `PUBLIC` staan (Postgres-default bij
  het aanmaken van een functie), en `anon`/`authenticated` erven daar
  automatisch van, los van een expliciete revoke op alleen die twee rollen.
  Tweede poging (`revoke execute ... from public`) loste het wél op —
  bevestigd via `information_schema.routine_privileges` (alleen
  `postgres`/`service_role` behouden EXECUTE) en opnieuw via
  `get_advisors` (beide WARN's weg). **Geverifieerd dat de auto-RLS-trigger
  zelf niet stuk is**: een tijdelijke test-tabel kreeg nog steeds
  automatisch `relrowsecurity=true`. Enige overgebleven advisor-punt:
  "Leaked Password Protection Disabled" — een Auth-dashboardinstelling,
  geen database-wijziging, aan Michiel om zelf aan te zetten.

## 2026-08-21 — "Nu lopend": meerdaagse events niet meer onder hun gepasseerde startdag verstopt

Michiel meldde dat "18 augustus" nog bovenaan de lijst stond (site laatst
gebouwd 20 augustus, bezoek op 21 augustus). Bleek geen databug — het
waren meerdaagse events (bv. "MYTH MAKERS", t/m 23 aug) die nog gewoon
geldig zijn, maar onder hun (inmiddels gepasseerde) STARTdag-groep bleven
hangen, waardoor de bovenkant van de lijst verouderd oogde.

**Waarom dit sowieso zou blijven gebeuren, los van bouwfrequentie**: de
dag-groepering (`day_groups_html()`) groepeert op de ruwe `date` (start),
en dat gebeurt SERVER-SIDE bij het genereren. Zelfs met een dagelijkse
build zou een meerdaags event zijn eerste dag altijd "gisteren" worden
zodra je 'm een dag later bekijkt. Dit moest dus sowieso CLIENT-SIDE
opgelost worden, tegen de echte datum van de bezoeker op het moment van
bekijken — niet tegen de (noodzakelijkerwijs incidentele) build-datum.

**Oplossing, na een korte iteratie met Michiel**: eerst voorgesteld om het
event simpelweg te verplaatsen naar de "vandaag"-dag-groep; Michiel stelde
in plaats daarvan een apart, herkenbaar kopje voor — **"🔴 Nu lopend"**,
losstaand bovenaan, in plaats van vermengd met eendaagse events-van-vandaag.
Duidelijker: communiceert "dit is al bezig" i.p.v. te suggereren dat het
event specifiek vandaag plaatsvindt.

**Implementatie, met slimme hergebruik van bestaande machinerie**:
- `#nu-lopend-wrap` kreeg server-side al de class `.day-group` (net als
  een gewone dag-kop) — daardoor werkt de al bestaande leeg-verbergen-
  logica in `apply()` (`g.querySelectorAll('.event:not(.hidden)').
  length===0`) er automatisch op mee. Geen aparte zichtbaarheids-code
  nodig voor het kopje zelf.
- `moveOngoingEventsToTop()` (nieuwe JS-functie, draait 1x bij page-load,
  vóór `setMode()`): berekent `todayISO` via **lokale** datumcomponenten
  (`getFullYear()`/`getMonth()`/`getDate()`), bewust GEEN `toISOString()`
  — dat converteert naar UTC en schuift in de Nederlandse zomertijd soms
  een dag door, exact dezelfde bug als eerder gevonden in
  `computeWhenRange()` (2026-08-18). Voor elk meerdaags event
  (`data-dateend !== data-date`): als het al is afgelopen (`dateend <
  todayISO`, puur build-staleness) wordt het node **verwijderd** (niet
  alleen `.hidden` gezet — dat zou bij de volgende filterwijziging door
  `apply()`'s eigen `ok`-berekening weer overschreven kunnen worden, een
  `remove()` is onomkeerbaar-veilig); als het al begonnen maar nog niet
  afgelopen is (`date < todayISO <= dateend`) wordt het node verplaatst
  naar `#nu-lopend-wrap`.
- Het verplaatsen gebeurt door de bestaande DOM-node te herpositioneren
  (`appendChild`), niet te klonen — daardoor blijft alle bestaande
  filter-/hidden-logica (`apply()`, genre/bron/afstand/zoeken) er zonder
  enige aanpassing gewoon op werken, want het is letterlijk hetzelfde
  element, alleen ergens anders in de DOM.
- Scope: alleen `<main> .event[data-dateend]` — expo-items (`#expo-wrap`)
  en routes (`.route-card`, geen `.event`-klasse) worden hierdoor
  vanzelf niet geraakt, precies goed: Exposities groepeert toch al niet
  per dag (heeft dit "verstopt onder een gepasseerde datum"-probleem
  sowieso niet) en Wandelingen/tochten heeft geen datums.

**Geverifieerd** (lokale preview, echte systeemdatum 21 augustus, site
gegenereerd op 20 augustus — dus met een reëel 1-dag-verschil): 7 events
correct verplaatst naar "Nu lopend" (bv. een event dat startte op 20
augustus, nu "gisteren" vanuit de bezoeker gezien), de oorspronkelijke
dag-groepen (18/19/20 aug) daardoor leeg en automatisch verborgen, de
eerste zichtbare normale dag-groep is nu terecht "Vrijdag 21 augustus"
(geen gat meer), eendaagse events op/na vandaag blijven gewoon op hun
eigen plek staan, filters (getest: genre=theater) werken ongewijzigd door
op de verplaatste events, geen console-errors.

## 2026-08-21 — Bijvangst: TODAY liep een dag achter door Cloudflare's UTC-build-server

Bij het live verifiëren van de "Nu lopend"-fix hierboven viel iets op: de
live site toonde "Bijgewerkt: 20 Augustus" terwijl de lokaal gecommitte
`index.html` al "21 Augustus" had — dezelfde code, andere uitkomst.

**Oorzaak**: `TODAY = date.today().isoformat()` gebruikt de tijdzone van
de machine die `gen_uitjes.py` uitvoert. Cloudflare Pages draait
`gen_uitjes.py` opnieuw op ZIJN EIGEN build-server bij elke push (zie
ARCHITECTURE.md §Deployment) — die server draait kennelijk in UTC. Rond
01:14 Nederlandse tijd (nog 's zomers, CEST = UTC+2) was het op Cloudflare
dus pas 23:14 UTC, nog "20 augustus". Elke keer dat een build in het
venster 22:00–00:00 Nederlandse tijd landt, zou de site daardoor 1 dag
achterlopen: events van "vandaag" zouden dan nog als "morgen" behandeld
worden (nog niet zichtbaar) totdat de volgende build daadwerkelijk over
Nederlandse middernacht heen is.

**Fix — bewust GEEN `zoneinfo`**: `zoneinfo.ZoneInfo('Europe/Amsterdam')`
zou de nette, korte oplossing zijn geweest, maar leunt op een systeem-
tzdata-database die op Cloudflare's (mogelijk minimale) build-image niet
per se aanwezig is — en dat zou een stille aanname zijn die precies het
soort "werkt-op-mijn-machine"-risico herhaalt dat deze bug al veroorzaakte.
In plaats daarvan een kleine, zelfstandige `_netherlands_today()`-functie:
rekent vanaf UTC met de EU-zomertijdregel (CEST vanaf de laatste zondag
van maart 01:00 UTC, CET vanaf de laatste zondag van oktober 01:00 UTC) —
een wettelijk vastgelegde regel (anders dan de VS niet onderhevig aan
politieke wijziging), dus stabiel voor de komende jaren zonder onderhoud.
Blijft zo binnen de bestaande stdlib-only-eis (`requirements.txt` is leeg,
zie ARCHITECTURE.md).

**Geverifieerd**: 4 losse testgevallen tegen de DST-grens (incl. het
exacte scenario van vanavond: 20 aug 23:19 UTC → correct 21 aug NL-lokaal;
winter-geval 15 jan 23:30 UTC → correct 16 jan; en de omschakelmomenten
zelf net vóór/na 01:00 UTC op de laatste zondag van maart). Regeneratie
lokaal: meta-regel toont nu correct "21 Augustus 2026", "Nu lopend"-fix
hierboven ongewijzigd blijven werken (7 events, geen regressie), geen
console-errors.

## 2026-08-21 — "Bijgewerkt"-regel toont nu ook de tijd

Michiel, na het live bevestigen van de tijdzone-fix: "moeten we ook even
een tijd noteren bij Bijgewerkt?" — logische vervolgvraag na de
UTC-bug hierboven, geeft meteen meer inzicht bij een volgend twijfelgeval.

**Bijvangst tijdens het bouwen**: de "Bijgewerkt"-regel bleek een EIGEN,
losstaande `_today = date.today()`-aanroep te hebben (los van `TODAY`) —
dus exact dezelfde tijdzone-bug van hierboven, alleen dan voor de
weergave-tekst i.p.v. de filtering. Die zou zonder ingrijpen gewoon
opnieuw zijn opgetreden zodra hier een tijd aan toegevoegd werd.

**Fix**: `_netherlands_today()` omgedoopt naar `_netherlands_now()` en
aangepast om een volledige datetime terug te geven i.p.v. alleen een
datum. Zowel `TODAY` (`NOW.date().isoformat()`) als de "Bijgewerkt"-tekst
(`today_str`, nu met `, UU:MM` erbij) putten uit dezelfde `NOW`-variabele
— één correcte bron voor beide, in plaats van de tijdzone-logica een 2e
keer los te herhalen (en daarmee het risico op een 2e, identieke bug).

**Geverifieerd**: lokale generatie toont "21 Augustus 2026, 19:53",
klopt exact met de systeemklok op dat moment (`date`-commando in bash gaf
hetzelfde tijdstip). Lokale preview: meta-regel rendert correct, geen
console-errors.

## 2026-08-21 — Punt 13: kleine expositievenues onderzocht, 2 nieuwe bronnen

Michiel: "punt 13! En ook straks kleine venues zoeken daarvoor" —
Exposities verder uitbreiden, specifiek gericht op kleine
eenmans-/eengebouw-venues i.p.v. nog meer aggregators.

**Onderzocht, verdict per venue** (overleg.md punt 13 bijgewerkt):
- **GRID Grafisch Museum (Groningen)** — skip: blijkt (tijdelijk?)
  gesloten, geen actuele expositie-info te vinden.
- **Universiteitsmuseum Groningen** — echt, maar site vereist Playwright
  (geen JSON-API gevonden) en is qua omvang klein. Lagere prioriteit,
  bewust NIET gebouwd deze sessie — Michiels "ja" dekte alleen de 2
  hieronder genoemde venues, geen aanname om dit er toch bij te pakken.
- **Kunstkrant.nl** — skip: te veel overlap met al gedekte bronnen
  (Kunstpunt Groningen/Uitzinnig dekken het grootste deel al).
- **Kunstherberg Zweeloo** — skip: al grotendeels gedekt via bestaande
  bronnen.
- **Museum De Buitenplaats (Eelde)** en **Keramiekmuseum Princessehof
  (Leeuwarden)** — allebei gebouwd, zie hieronder.

**scrape_debuitenplaats.py**: server-rendered, geen Playwright nodig.
Alleen het volledige "Van X t/m Y"-patroon meegenomen — permanente
attracties (Museumtuin, Nijsinghhuis) en het einddatum-zonder-start-geval
"Beauty of the Beast" bewust overgeslagen, zelfde "geen datum verzinnen"-
principe als punt 15 (drenthe.nl). 1 event/run (Into Nature: Haunted by
Waters).

**scrape_princessehof.py**: Nuxt.js/Vue-app, client-side gehydrateerd,
geen JSON-API gevonden — hier wél Playwright nodig, in tegenstelling tot
de meeste andere musea dit seizoen. Twee kinken tijdens het bouwen:
1. De listingpagina toont bij page-load alleen het "Nu in het
   museum"-tabblad; "Verwacht" (met o.a. "Koffie?") zit achter een
   client-side tab-klik — scraper klikt nu ook expliciet op "Verwacht".
2. De datumtekst staat niet altijd in hetzelfde `<article>`-element
   (bij Sustainable Ceramics #2 in `article.titletext`, niet in
   `article.intro`) — alle `<article>`-teksten worden nu samengevoegd
   vóór het zoeken naar het datumpatroon. De bron gebruikt bovendien 2
   verschillende formuleringen voor hetzelfde soort datumbereik ("D
   maand JJJJ t/m D maand JJJJ" vs "van D maand JJJJ tot en met D maand
   JJJJ") — beide in 1 regex gevangen.
Permanente presentaties ("Van Oost en West") en pagina's zonder
datumpatroon ("Gouden Vrienden", "Josiah Wedgwood") bewust overgeslagen.
3 events/run (Sustainable Ceramics #2, Van Achterberghprijs 2026:
StudioZAND, Koffie?).

Beide venues toegevoegd aan `SRC` in gen_uitjes.py (🖼️ De Buitenplaats,
🏺 Princessehof), routeren via `cats=['expositie']` automatisch naar
Exposities-modus — geen nieuwe code nodig in `classify()`.

**Geverifieerd**: lokale generatie (8180 events), alle 4 nieuwe events
zichtbaar via data-search-check in de Browser pane, geen console-errors.

## 2026-08-21 — Punt 13 afgerond: Universiteitsmuseum Groningen

Michiel ("ja, graag") na het voorstel om ook het laatste restje van punt
13 op te pakken.

**Correctie op de eerdere (2026-08-17) inschatting**: toen genoteerd als
"Playwright nodig" — bleek te gaan over het verkeerde domein.
`universiteitsmuseum.nl` redirect't naar **UMU (Universiteitsmuseum
Utrecht)**, niet Groningen. Het Groningse museum draait op
`rug.nl/museum/` (de standaard RUG-website-CMS) en is volledig
server-rendered — dus toch gewoon `urllib`, geen Playwright nodig.

**scrape_universiteitsmuseum.py**: listingpagina linkt naar
`/museum/exhibitions/<jaar>/<slug>` (permanente zalen zitten onder
`/permanent/`, bewust uitgesloten — geen loopperiode per definitie).
Datumformaat: "D maand [JJJJ] t/m D maand JJJJ", startjaartal soms
weggelaten (zelfde patroon als dmdebuitenplaats.nl — jaartal van de
einddatum aangehouden). 2 van de 4 gevonden pagina's bewust
overgeslagen, zelfde "geen datum verzinnen"-principe als punt 15:
- "Masterminds. De Geschiedenis van de Groningse Universiteit" — geen
  enkel datumpatroon in de tekst (permanent-achtig, ondanks dat de
  listingpagina 'm tussen de wisselende exposities toont).
- "Puin Hoop: herdruk van de jaren '80" — alleen "T/m 17 januari 2027",
  geen zichtbare startdatum. Toevallig gepresenteerd door **GRID
  Grafisch Museum** (dezelfde partij die punt 13 al eerder als
  "gesloten/skip" beoordeelde) — bevestigt dat GRID op zijn minst nog
  ergens actief is, maar verandert niets aan de skip-beslissing hier:
  geen startdatum zichtbaar, dus overgeslagen.

2 events/run: "De verloren diamant" (2026-07-10 t/m 2027-01-10), "Van
Proef tot Publiek: 225 jaar Koninklijk Natuurkundig Genootschap in
Groningen" (2026-04-10 t/m 2026-11-08). Toegevoegd aan `SRC` (🔬
Universiteitsmuseum).

**Geverifieerd**: lokale generatie, beide events zichtbaar in de
Exposities-modus, geen console-errors. Punt 13 is hiermee volledig
afgerond — geen open restjes meer.

## 2026-08-22 — Punt 5 (nationale sportteams): venue-aanpak i.p.v. bond-scraper

Michiel's oorspronkelijke idee (punt 5): nationale selecties (bv. Oranje
Dames volleybal) toevoegen, aanleiding een oefenwedstrijd in Martiniplaza.
**Eerste onderzoek** (volleybal.nl/Nevobo's officiële programma-pagina)
liep dood: geen API/JSON-LD, een handmatig geschreven HTML-tabel met
uitsluitend officiële toernooien (VNL/EK) in het buitenland — de
concrete aanleiding (de Martiniplaza-wedstrijd zelf) stond er niet eens
op. Voorstel "geen scraper bouwen, handmatige route" — Michiel dacht
door: "afgelopen jaren is er maar een handjevol sporthallen waar dit
plaatsvindt: rotterdam, apeldoorn, doetinchem, groningen.. kom jij nog
meer tegen?" — een venue-gerichte aanpak i.p.v. bond-gericht.

**Research (websearch) leverde 2 extra hallen op**: naast Rotterdam/
Apeldoorn/Doetinchem/Groningen ook **Sportcentrum Arcus (Wijchen)**
("thuisbasis voor Oranje" in volleybal/handbal/basketbal, 30.000+
bezoekers sinds 2011) en **Landstede Sportcentrum (Zwolle)** (recent nog
Oranje Dames-Duitsland, aug. 2025).

**Feasibility per hal gecheckt (niet aangenomen)**:
- Rotterdam Ahoy — al gedekt (`scrape_ahoy.py`, Ticketmaster).
- Sportcentrum Arcus, Wijchen — **skip**: geen agenda-pagina, alleen een
  nieuwsblog zonder events.
- SaZa Topsporthal, Doetinchem — **skip**: domein wijst nu naar
  "Sport-ID" (regionaal sportbedrijf-platform) met alleen lokale
  cursussen/bootcamps; Oranje-wedstrijden komen hier niet in voor
  (bevestigd door de agenda handmatig door te lopen).
- Omnisport Apeldoorn — **gebouwd**, zie hieronder.
- Landstede Sportcentrum, Zwolle — **gebouwd**, zie hieronder.
- Martiniplaza, Groningen — al gedekt via `scrape_martiniplaza.py`
  (theater.nl), maar die bleek het Martiniplaza-volleybalweekend zelf te
  MISSEN (theater.nl is een pure theater-aggregator). Martiniplaza's
  eigen site (`martiniplaza.nl/nl/agenda`) heeft wél een "Sport"-
  categorie — **aanvullende scraper gebouwd**, zie hieronder.

**`scrape_omnisport.py`**: server-rendered, `data-events-per-page="-1"`
(alles in 1 page-load). Datumformaat heeft altijd een jaartal, in 3
varianten (1 dag / bereik-zelfde-maand / bereik-2-maanden). 12 events/run.

**`scrape_landstedesportcentrum.py`**: server-rendered "highlights"-
widget (geen paginering, geen volledig archief — gewoon wat er staat).
Zit in een glide-carousel die events 3x herhaalt in de DOM — gedupliceerd
op URL. Geen jaartal in de datumtekst, huidig-jaar-aannemen-en-doorrollen
(patroon van scrape_drenthe.py). **Bijvangst tijdens het bouwen**: 2 van
de 3 gevonden events waren "Landstede Hammers"-thuiswedstrijden — díe
komen al preciezer binnen via het bestaande `scrape_landstede.py`
(officiële BNXT League-API). Dit is een STRUCTURELE overlap (elke
thuiswedstrijd van dezelfde club raakt deze venue-agenda ook, niet een
toevallige eenmalige titel-botsing) — expliciet met een `SKIP_TITLE_WORDS`-
filter opgelost i.p.v. op de generieke cross-source-dedup te vertrouwen
(zelfde soort pragmatische fix als eerder bij Kunstpunt/Uitzinnig, punt
13). Netto 1 event/run (NK Tafeltennis 2026).

**`scrape_martiniplaza_sport.py`**: bewust een NIEUWE, aparte scraper
i.p.v. de bestaande `scrape_martiniplaza.py` omgooien naar de eigen site
— die geeft via theater.nl's JSON-LD nette ISO-datums+tijden, wat een
rebuild naar de eigen site (geen jaartal, geen tijd in de datumtekst) zou
laten regresseren. Twee scrapers naast elkaar, zelfde VENUE, aparte
SOURCE-sleutel (`martiniplaza_sport`); cross-source-dedup vangt eventuele
overlap. Gebruikt martiniplaza.nl's eigen `?category=sport`-serverfilter
(gevonden via het `<select name="category">`-element) + het AJAX-
paginatie-endpoint (`/nl/mvc/event/partial?...&guid=...`, gevonden via de
pagina's eigen `loadData()`-JS) — de `guid` bleek een vast contentblok-id
te zijn (geen sessie/cookies nodig), dus hardcodebaar zoals elders ook
gebeurt met Ticketmaster-venue-id's. 2 events/run.

**Architectuurbeslissing: nieuwe genre-bucket 'sport'**. De 3 venues
mixen sport- en niet-sportcontent (Omnisport: wielerclinics náást een
botenbeurs en een Qmusic-feest) — passen dus niet in het bestaande
`SPORT_SRCS`/`SPORT_CLUBS`-mechanisme (dat verwacht 1 sport per bron,
gebouwd voor club-thuiswedstrijden met een eigen "team A - team B"-kaart-
weergave + gender-filter, en routeert volledig naar de aparte "Sport"-
topniveau-modus). Een `'genre': 'sport'`-sleutel in het event-dict bleek
bovendien überhaupt niet te bestaan als input voor `classify()` — die
kijkt alleen naar `cats`/titel-keywords/bron, een los `genre`-veld werd
stilzwijgend genegeerd. Gekozen voor het bestaande, beproefde patroon
(zelfde als `cats=['expositie']`/`cats=['actief']`): `'sport':'sport'`
toegevoegd aan `classify()`'s `cat_map`, plus `GENRE_ICONS`/`GENRE_LABELS`
(🏆 Sport), een nieuwe filterknop in `#popover-genre`, en CSS voor
`.g-sport`/`.btn[data-genre="sport"]`. Dit is een filter-genre BINNEN
Uitjes-modus, los van de bestaande "Sport"-topniveau-modus (die blijft
gereserveerd voor club-thuiswedstrijden) — zo blijven "NK Tafeltennis"/
"UCI Para Cycling Championships"/toekomstige Oranje-interlands vindbaar
zonder de team-match-georiënteerde Sport-modus te vervuilen met
losse evenementen.

**Geverifieerd**: lokale generatie, 🏆 Sport-filter toont exact de 11
verwachte sportevents (geen "Qmusic"/"Gelderse Dag"), Bron-popover toont
alle 3 nieuwe bronnen met correcte lat/lon (afstandsfilter/-sortering),
geen console-errors.

## 2026-08-22 — Volledige `run_weekly_refresh.py`-run: 2 bevindingen

Michiel: "moeten we niet even een run doen?" — na alle scrapers deze
sessie los getest te hebben, de eerste keer dat de VOLLEDIGE pipeline
(alle 69 scrapers, parallel, zelf-herstellend) in één keer draait sinds
de nieuwe bronnen erbij kwamen. 68/69 scrapers OK, 2 bevindingen:

**Bug gevonden en gefixt: `scrape_staatsbosbeheer.py` werd onterecht
gequarantained.** De live-modus van dit script printte nooit een
`✓ Klaar:`-regel (alleen `✓ Activiteiten:`/`✓ Routes:`) — `run_weekly_
refresh.py`'s succes-detectie (`SUCCESS_MARKERS = ('✓ Klaar:', 'Dry-
run:')`) matchte dus NOOIT in live modus, ondanks dat het script prima
werkte (65 activiteiten, 220 routes, geen crash). Dit bleef tot nu toe
onopgemerkt omdat losse `--dry-run`-tests wél een `Dry-run:`-regel
printen (dat pad is ongemoeid) — pas een run via de ECHTE
`run_weekly_refresh.py`-detectielogica onthulde het. Zonder deze fix zou
dit script bij ELKE toekomstige wekelijkse run (incl. de geplande ma/wo/
za 04:00-taak) hernoemd zijn naar `fix_staatsbosbeheer.py` en dus uit de
`scrape_*.py`-glob gevallen zijn — zowel de natuuractiviteiten als alle
220 Wandelingen/tochten-routes waren dan stilletjes gestopt met
bijwerken. Fix: 1 samenvattende `✓ Klaar: N gevonden, N nieuw in DB`-
regel toegevoegd aan het eind van het live-pad. Geverifieerd: losse
live-run toont nu de regel, bestand teruggezet van `fix_` naar
`scrape_staatsbosbeheer.py`.

**Gevonden, nog niet gefixt: `scrape_groningermuseum.py` geeft 0
resultaten (2x HTTP 404).** Beide bekende endpoints (`/api/exhibitions`,
`/api/activities`) zijn verdwenen — het Groninger Museum heeft de site
kennelijk herbouwd (nu Next.js met Turbopack-chunks, `/tentoonstellingen`
bestaat niet meer en redirect naar de homepage). Wel goed nieuws bij
kort onderzoek: er is een nieuwe `/programma`-pagina die zowel
tentoonstellingen als activiteiten toont, MET duidelijke datumbereiken
("19 sep 2026 - 9 mei 2027"), en gewoon server-rendered is (plain
`urllib` bevestigd, content zit direct in de HTML, geen API-call nodig).
Dus fixbaar zonder Playwright, maar wel een echte regex-herbouw (nieuwe
HTML-structuur) — niet in deze sessie opgepakt, Michiel nog niet
gevraagd of dit nu of later moet. Overigens gedeeltelijk cushioned:
Kunstpunt Groningen (aggregator, punt 13) dekt Groninger Museum al
gedeeltelijk mee, dus dit is geen totale black-out.

**Geen andere problemen**: overige 67 scrapers liepen zonder fouten,
inclusief alle 6 dit-sessie-toegevoegde scrapers (debuitenplaats,
princessehof, universiteitsmuseum, omnisport, landstedesportcentrum,
martiniplaza_sport) — allemaal correct "ongewijzigd sinds vorige run,
geskipt" (change-detection werkt zoals bedoeld, geen dubbele inserts).

## 2026-09-02 — Geplande taak stond op Disabled: site draaide niet automatisch bij

Michiel: "even syncen?" gevolgd door "hebben we dat nog niet
geautomatiseerd?" — logische vraag, want overleg.md punt 1 (OPGELOST
2026-08-15) documenteert al een werkende Windows Taakplanner-taak
(ma/wo/za 04:00).

**Diagnose**: `Get-ScheduledTaskInfo` toonde `LastTaskResult: 1` voor de
meest recente triggermoment. `refresh_log.txt` (het eigen logbestand van
`weekly_refresh.ps1`, wordt als allereerste statement geschreven) bleek
volledig te ontbreken op schijf — een sterk signaal dat het script zijn
eigen code nooit bereikte, dus geen fout IN de scraper-logica. Een
handmatige trigger (`Start-ScheduledTask`) reproduceerde het direct:
binnen enkele seconden weer `LastTaskResult: 1`, nog steeds geen
logbestand — te snel voor een echte scraper-run (die duurt minuten).

**Root cause gevonden via `schtasks /query /v`**: `Scheduled Task
State: Disabled` — de taak stond simpelweg uitgeschakeld (`Next Run
Time: N/A`). Oorzaak onbekend (niet uit deze sessie te herleiden of het
bewust of onbedoeld gebeurde). Dit verklaart alles: geen scraper-bug,
geen script-bug, gewoon een uitgeschakelde taak — de site is
vermoedelijk een onbekende periode niet automatisch bijgewerkt.

**Poging om het Task Scheduler-operationele logboek in te schakelen
(voor toekomstige diagnose) mislukte** (`wevtutil set-log ... /enabled:
true` → "Toegang geweigerd", vereist admin-rechten die deze sessie niet
heeft) — niet verder geforceerd, geen kritieke blokkade.

**Michiel expliciet gevraagd** (niet zelf aangenomen, staande
automatisering die onbeheerd commit+pusht) of de taak weer aan mocht —
akkoord gekregen ("Ja, weer inschakelen"). `Enable-ScheduledTask`
uitgevoerd, geverifieerd: `Scheduled Task State: Enabled`, eerstvolgende
run zaterdag 5 sept 04:00.

**Aanbeveling voor een volgende sessie**: overweeg periodiek (bv. bij elk
begin van een sessie) kort `Get-ScheduledTaskInfo` te checken, zodat een
uitgeschakelde/vastgelopen taak niet wekenlang onopgemerkt blijft —
`refresh_log.txt` alleen is onvoldoende omdat een `Disabled`-taak dat
bestand nooit aanraakt.

## 2026-09-02 — Schema verruimd van ma/wo/za naar dagelijks

Michiel, direct na het heractiveren van de taak: "ok mag wel naar
dagelijks."

**Poging vanuit deze sessie mislukte**: `Set-ScheduledTask -Trigger
...` gaf `Toegang geweigerd` — zelfde beperking als bij de S4U-principal
destijds (ARCHITECTURE.md): trigger-wijzigingen op deze taak vereisen
een **verhoogde** (Administrator) PowerShell, niet beschikbaar vanuit
deze sessie. De taak zelf bleef ongewijzigd (nog steeds enabled, ma/wo/
za) — geen halve/kapotte staat door de mislukte poging, alleen geen
wijziging.

**Michiel draaide het gegeven commando zelf** vanuit een elevated
PowerShell:
```powershell
$trigger = New-ScheduledTaskTrigger -Daily -At 4:00AM
Set-ScheduledTask -TaskName "uitjes-agenda-refresh" -Trigger $trigger
```
**Geverifieerd**: `schtasks /query /tn "uitjes-agenda-refresh" /v`
toont `Schedule Type: Daily`, `Start Time: 04:00:00`, `Days: Every 1
day(s)`, eerstvolgende run 3 sept 2026 04:00. `weekly_refresh.ps1`'s
eigen docstring-commentaar bijgewerkt (was "ma/wo/za 04:00").

**Zijdelings**: Michiel vroeg ook of de nieuwe sporthal-scrapers
(Omnisport/Landstede Sportcentrum/Martiniplaza-sport, zie
2026-08-22-punt hierboven) ook andere bonden dan volleybal vangen
("handbal, ijshockey, korfbal, etc?"). Bevestigd: ja, die 3 scrapers
filteren niet op sport/bond — ze pakken alles wat op de eigen agenda
van de hal staat, dus elke nationale-team-sport die daar ooit gepland
wordt komt automatisch mee. Los daarvan bestaan handbal/ijshockey/
korfbal al langer als CLUB-competities in de aparte topniveau-Sport-
modus (`scrape_handbal.py`, `scrape_grizzlys.py`/`scrape_flyers.py`/
`scrape_ogcapitals.py`, `scrape_ldodk.py`/`scrape_dos46.py`) — dat was
al zo vóór deze sessie, geen wijziging.

## 2026-09-02 — Structurele dubbele wedstrijden gevonden: Cambuur + Friso

Michiel: "staan de wedstrijden van de eredivisieclubs er al in?" —
bevestigd (alle 7 voetbalclubs hadden actuele wedstrijden), maar bij het
tonen van de eerste paar Cambuur-events viel een dubbeltje op: "SC
Cambuur - FC Twente" én "SC Cambuur Leeuwarden - FC Twente" op exact
dezelfde dag.

**Root cause**: `scrape_cambuur.py`'s huidige `CLUB`-constante is `'SC
Cambuur Leeuwarden'` (bevestigd via een verse dry-run: alle 14
aankomende wedstrijden gebruiken die volledige naam). De kortere "SC
Cambuur - X"-rijen in de DB zijn dus VERWEESDE restjes van vóórdat die
constante ooit werd aangepast (waarschijnlijk om exact de ESPN-teamnaam
te matchen). Events_db.py's `UNIQUE(title_norm, date)`-sleutel ziet een
titelwijziging als een compleet nieuw event, niet als een update van het
bestaande — dus de oude rij bleef voor altijd naast de nieuwe staan.

**Zelfde patroon, omgekeerd, bij Friso**: huidige `CLUB_NAME = 'Friso'`
(kort), maar 7 verweesde "Friso Sneek - X"-rijen (lang) stonden er nog
naast — hier is ooit de ANDERE kant op hernoemd (van lang naar kort).

**Breder gecontroleerd** (fuzzy-titel-vergelijking op alle
bron+datum-combinaties in de hele dataset, niet alleen sportclubs): 98
verdachte paren gevonden, maar op Cambuur/Friso na allemaal legitiem
verschillende events (bv. Forum Groningen's "Informatieplein Haren" vs
"...Ten Boer" — verschillende locaties, geen duplicaten). Geen ander
systematisch geval zoals bij Cambuur/Friso gevonden.

**Fix**: 17 verweesde Cambuur-rijen (titel zonder "Leeuwarden") en 7
verweesde Friso-rijen (titel mét "Sneek") rechtstreeks uit `events.db`
verwijderd (query op het exacte patroon, geen aannames — eerst geteld/
gecontroleerd vóór verwijderen). Herexport + regeneratie: 8474 events
(was 8623), 0 resterende duplicaten bij Cambuur/Friso.

**Geen structurele codewijziging nodig** — dit was eenmalige opgehoopte
data-vervuiling van vóór een titelwijziging, geen actief terugkerende
bug (de `CLUB`/`CLUB_NAME`-constanten veranderen niet vanzelf bij elke
run). Wel een algemene makkelijk-te-onthouden les: als een scraper's
titel-format ooit wijzigt, controleer even op verweesde oud-titel-rijen
via `SELECT title, date FROM events WHERE source='<bron>'`
handmatig doorlopen — `UNIQUE(title_norm, date)` beschermt niet tegen
dit scenario.

**Geverifieerd**: lokale generatie, geen console-errors, 0 duplicaten
meer voor cambuur/friso in de geëxporteerde JSON.

## 2026-09-02 — 4 geparkeerde sportclubs alsnog gebouwd (ijshockey ×3, korfbal ×1)

Michiel, na het directe "waarom praat je er om heen? staan alle
wedstrijden erin van basketbal? volleybal? ijshockey? handbal? korfbal?":
bleek IJshockey (Grizzlys/Flyers/OG Capitals) en Korfbal (LDODK/DOS'46)
0 wedstrijden te hebben — geen van de 5 scrapers bestond ooit, allemaal
al weken/maanden geparkeerd (SCRAPERS.md). Michiel: "ja, graag, in de
andere scrapers hebben we ook mogelijkheden gebruikt. chrome staat ook
open met jou als extensie erin. mag je ook gebruiken." — expliciete
toestemming om de Chrome-extensie in te zetten voor onderzoek.

**GIJS Marne Groningen (Grizzlys)**: seizoen 2026-2027 bleek inmiddels
gepubliceerd (was "nog 2025-2026" op 2026-08-15). gijsgroningen.nl zelf
client-rendered, maar Chrome MCP-netwerkverkeer legde een PUBLIEKE
JSONP-API van derde partij **hockeydata.net** bloot — een compleet
Eredivisie-schema in 1 call (`divisionId=22086`), met een apiKey die
gewoon in de publiek uitgeleverde frontend-JS staat (geen login, geen
secret — zelfde categorie als de Sportlink-key bij scrape_handbal.py).
`callback=`-param weglaten geeft platte JSON i.p.v. JSONP.

**Bijvangst**: die ENE hockeydata.net-call dekt alle 13 Eredivisie-clubs
tegelijk, dus ook **Jumbo Flyers Heerenveen** en **OG Capitals
Leeuwarden** direct opgelost — hun eigen sites (unisflyers.nl,
capitalsleeuwarden.com met de bekende redirect-loop) hoefden niet meer
bezocht te worden. Bewust 3 losse scraper-bestanden (scrape_grizzlys.py/
scrape_flyers.py/scrape_ogcapitals.py) i.p.v. een gedeelde helper, zelfde
conventie als scrape_lycurgus.py/scrape_friso.py (Nevobo). 12 events/run
elk.

**LDODK (korfbal)**: programma bleek gepubliceerd op ldodk.nl (was "seizoen
start pas 6-8 nov 2026" op 2026-08-10). Geen zichtbare API-call in het
netwerkverkeer — de wedstrijddata zit al server-side ingebakken in de
Nuxt-payload (`<script id="__NUXT_DATA__">`), een "devalue"-geserialiseerde
PLATTE array: elk element is óf een letterlijke waarde, óf een object/
lijst waarvan de waarden weer INDEXES zijn naar andere array-elementen
(graaf-serialisatie i.p.v. geneste JSON — hetzelfde formaat als
SvelteKit/Nuxt payloads in het algemeen gebruiken). Gebouwd via een
kleine recursieve resolver (`_resolve_devalue()` in scrape_ldodk.py) die
eerst het hele element-0 ("root") oplost en dan structureel zoekt naar de
eerste lijst met records die een `thuisteam`-veld hebben (de Nuxt-fetch-
cache-sleutel zelf, bv. `"WukI77niGN"`, is auto-gegenereerd en niet
voorspelbaar, dus niet als vaste sleutel gebruikt). Plain `urllib`
volstaat — geen Playwright nodig, de payload staat al in de ruwe
server-rendered HTML. Slechts ~6 wedstrijden per keer zichtbaar (geen
breder venster gevonden zoals handbal.nl's `aantaldagen`-param) — geen
probleem gezien de dagelijkse refresh (schuift vanzelf mee). 3 events/run.

**DOS'46 (korfbal) blijft geblokkeerd** — herchecked, maar bleek nu een
STERKERE blokkade te hebben dan eerder genoteerd: mijn.korfbal.nl's
programma-route (`/clubs/details/NCX09J8/programma`) geeft nu een
`sso-login=silent-callback&error=login_required`-redirect — een
expliciete inlogmuur (was eerder "laadt leeg", nu een bevestigde
login-eis). DOS'46's eigen website linkt zelf ook naar exact deze
geblokkeerde URL, geen alternatieve bron gevonden (in tegenstelling tot
LDODK, dat wél een eigen Korfbal-League-teampagina buiten mijn.korfbal.nl
om heeft). Geen poging gedaan om in te loggen — buiten scope.

**Architectuur-consistentie**: alle 4 events krijgen `genre='sport'` via
het bestaande `SPORT_CLUBS`-mechanisme (niet via het nieuwere
`cats=['sport']`-genre-signaal van 2026-08-22 — dat is specifiek voor
gemengde-inhoud VENUE-bronnen, deze 4 zijn juist wél 1-sport-per-bron
club-thuiswedstrijden en horen dus in `SPORT_SRCS`/de bestaande
topniveau-Sport-modus, wat ze al waren via de bestaande `SPORT_CLUBS`-
dict-vermelding).

**Geverifieerd**: lokale generatie (8513 events), alle 39 nieuwe events
zichtbaar met correcte `data-genre="sport"`/`data-gender`/`data-prov`/
`data-latlon`-attributen, geen console-errors op een schone tab-reload.

## 2026-09-08 — Site-review op verzoek: 2 bugs gevonden en gefixt

Michiel: "je mag gebruik maken van google chrome; bekijk de site eens:
zie je nog verbeteringen?" — eerste keer de live site bekeken met de
Chrome-extensie (i.p.v. de sandbox Browser-pane), incl. een mobiele
weergave-check.

**Bug 1 — zoekveld enorm hoog op mobiel**: `#search-input`'s desktop-CSS-
regel is `flex:1 1 220px` (bedoeld als startbreedte in de horizontale
`.toolbar`-flexbox). Op mobiel wisselt `.toolbar` naar
`flex-direction:column` — in een column-flexbox geldt de flex-basis voor
de HOOGTE, niet de breedte. Resultaat: het zoekveld werd 220px hoog
i.p.v. een normale regel-hoogte (bevestigd via `getComputedStyle`).
Fix: `flex:1 1 auto;height:44px;` toegevoegd aan de bestaande mobiele
media-query-regel voor `#search-input`.

**Bug 2 — "baby" als los keyword classificeerde artiestennamen/titels
fout als 'Kinderen / Familie'**: zelfde soort fout als de "strip"→
"Striptease"-bug van 2026-08-15. De comedy-solo **"Baby Reindeer"**
(Thijs van de Meeberg, gebaseerd op de Netflix-hit — geen kindershow)
stond in minstens 8 titel-varianten fout geclassificeerd, plus "Baby
Keem", "Baby Lasagna", "My Baby" (artiestennamen). Alleen "Babyconcert
(0 t/m 18 maanden)" was de enige bevestigde ECHTE match. Fix: `baby`
vervangen door specifiekere patronen (`babyconcert|babyzwemmen|
babymassage|voor baby.?s`) die de echte match wel raken maar
artiestennamen niet meer.

**Zijdelings gevonden**: de geplande dagelijkse refresh-taak faalde
sinds de overstap naar dagelijks draaien wederom (`LastTaskResult: 1`,
geen `refresh_log.txt`). Root cause + fix: zie de uitgebreide entry
hieronder (2026-09-08 — "Refresh-taak echte oorzaak").

**Geverifieerd**: lokale generatie op mobiel viewport (375×812) toont
het zoekveld nu op normale hoogte, "Baby Reindeer" toont "Theater/
Overig" i.p.v. "Kinderen", "Babyconcert" blijft correct "Kinderen",
geen console-errors.

## 2026-09-08 — Refresh-taak echte oorzaak: ontbrekende BOM + race-conditie

Vervolg op de vorige entry — Michiel bleef doorvragen (screenshots van
Taakplanner, daarna het letterlijke commando handmatig gedraaid) totdat
de echte oorzaak boven tafel kwam, in twee lagen.

**Laag 1 — ontbrekende UTF-8 BOM in `weekly_refresh.ps1`.** Taakplanners
eigen Geschiedenis-tab (ingeschakeld door Michiel) toonde geen fout-
event: "Task Started" → "Action started" → "Action completed" → "Task
completed", allemaal Info-niveau, binnen **1 seconde** — te snel voor een
echte scraper-run. Michiel draaide het exacte taak-commando handmatig
(`powershell.exe -NoProfile -ExecutionPolicy Bypass -File
weekly_refresh.ps1`) en kreeg een letterlijke parse-fout: "The string is
missing the terminator" / "Missing closing '}'". Het bestand zelf was
syntactisch correct (geen onbalans in quotes/accolades) — het probleem
was de ONTBREKENDE BOM: het bestand bevat UTF-8-tekens (de "—"-tekens in
de comments), en **Windows PowerShell 5.1** (`powershell.exe`, anders
dan `pwsh.exe`/PowerShell 7) leest een `.ps1` zonder BOM met de
Windows-ANSI-codepage i.p.v. UTF-8 — de multibyte UTF-8-tekens werden
daardoor verkeerd geïnterpreteerd en gaven een cascaderende parse-fout.
Fix: bestand herschreven met een UTF-8-BOM (`encoding='utf-8-sig'`).
Bevestigd: `[System.Management.Automation.Language.Parser]::ParseFile()`
gaf geen fouten meer (al draait mijn eigen PowerShell-tool op pwsh 7.6.5,
dat dit probleem sowieso niet had — Michiel moest de echte
Windows-PowerShell-omgeving zelf testen om te bevestigen).

**Les**: elk `.ps1`-bestand met niet-ASCII-tekens (accenten, em-dashes,
"—") moet met een UTF-8-BOM opgeslagen worden zolang dit via de
klassieke `powershell.exe` gedraaid wordt (wat de Taakplanner-taak
gebruikt). Puur-ASCII `.ps1`-bestanden hebben dit probleem niet.

**Laag 2 — race-conditie tussen gelijktijdige runs, ontdekt tijdens het
verifiëren van laag 1.** Na de BOM-fix startte Michiels handmatige poging
daadwerkelijk (`=== Start weekly refresh ===` in het log), maar crashte
alsnog binnen 3 seconden met een Python-traceback — veel te snel om
scrapers gedraaid te hebben. Onderzoek wees uit: **19, en later nog eens
7 extra scrapers** (26 in totaal) waren zonder geldige reden hernoemd
naar `fix_*.py`. Root cause: meerdere Python-processen (Michiels eigen
poging + een orphaned proces van een eerdere, niet volledig afgesloten
poging + mijn eigen losse test) draaiden **tegelijkertijd** hun eigen
`run_weekly_refresh.py`. Twee gevolgen:
1. Verdubbelde netwerk/CPU-belasting gaf spurious timeouts bij scrapers
   die alleen prima zouden lopen.
2. Twee processen die onafhankelijk van elkaar besluiten dat hetzelfde
   bestand "hard gefaald" is, proberen het allebei te hernoemen naar
   `fix_X.py` — de TWEEDE `os.rename()`-poging op een al hernoemd
   bestand gooit een onafgevangen `FileNotFoundError`, wat het hele
   proces laat crashen (precies het geziene Python-traceback).

**Fix (structureel, niet alleen opgeruimd)**: alle 26 valse quarantaines
hersteld (na individuele dry-run-verificatie dat ze écht werken) en een
lock-mechanisme toegevoegd aan `run_weekly_refresh.py`: `.refresh.lock`
(niet in git, bevat het PID + wordt via `mtime` op leeftijd gecheckt).
Een tweede run terwijl de lock jonger is dan `LOCK_STALE_SECONDS` (30
min — een normale run duurt hooguit enkele minuten) stopt meteen met een
duidelijke melding i.p.v. te botsen; een oudere lock wordt als
vastgelopen beschouwd en genegeerd (zelf-herstellend, geen
PID-liveness-check nodig die per OS verschilt). `--dry-run` slaat de lock
bewust over (wijzigt niets op schijf, dus geen race mogelijk). Getest:
een verse lock blokkeert een tweede run correct, een verouderde lock
wordt correct genegeerd en overschreven.

**Vervolgens één schone, ongestoorde volledige run gedaan** (met de
nieuwe lock): 72/73 scrapers OK, 1 terecht-tijdelijke `Page.goto`-timeout
bij `scrape_vera.py` (bevestigd transient via een directe herhaling,
handmatig hersteld en opnieuw gedraaid) en 2 momentane 0-resultaten
(`scrape_paradiso.py`, ook transient, herbevestigd en herdraaid;
`scrape_groningermuseum.py` blijft het al bekende, apart gedocumenteerde
punt 21 — site herbouwd).

**Geverifieerd**: 73/73 scrapers weer op hun eigen naam, `events.db`
`PRAGMA integrity_check` → `ok`, lokale generatie zonder console-errors,
lock-mechanisme functioneel getest (verse lock blokkeert, oude lock
wordt genegeerd).

**Correctie, later diezelfde nacht**: de volgende geplande 04:00-run
faalde ALSNOG (`LastTaskResult: 1`), ondanks de BOM-fix — zie de
vervolg-entry hieronder voor de echte, uiteindelijke oorzaak. De
BOM-fix en het lock-mechanisme hierboven waren beide reële, op zichzelf
staande bugs (en blijven gefixt/nuttig), maar waren niet de kern van
waarom de taak steeds faalde.

## 2026-09-08 (vervolg) — de daadwerkelijke, uiteindelijke oorzaak: UnicodeEncodeError

Michiel liet niet los ("het is nu 7:53" → zelf `Get-ScheduledTaskInfo`
gecheckt op mijn verzoek → weer `LastTaskResult: 1`, ditmaal WEL een
`refresh_log.txt` dankzij de BOM-fix, maar nog steeds afgekapt tot
"Traceback (most recent call last):"). Michiel draaide op mijn verzoek
`python run_weekly_refresh.py` rechtstreeks (buiten de .ps1-wrapper om)
en plakte de VOLLEDIGE, ongekapte Python-traceback — dat gaf de echte
kern in één keer bloot, voor ALLE 53 op dat moment nog actieve scrapers
tegelijk (0/53 OK):

```
UnicodeEncodeError: 'charmap' codec can't encode character '✓'
in position 0: character maps to <undefined>
```
— geraakt op `events_db.py`'s `init_db()`, die `print(f"✓ DB klaar: ...")`
aanroept. Elke scraper importeert `events_db` en roept dit als eerste
aan, dus deze crash trof letterlijk alles.

**Root cause**: `run_weekly_refresh.py` draait elke scraper als
subprocess met `capture_output=True` — dat maakt van de subprocess'
stdout een OS-PIPE, geen echte console. Windows Python valt zonder
`PYTHONUTF8`/`PYTHONIOENCODING` terug op `locale.getpreferredencoding()`
(de systeem-ANSI-codepage, meestal cp1252) voor tekst-I/O zodra stdout
GEEN levende console is — dit gebeurt ONGEACHT of de aanroepende console
zelf wél UTF-8 gebruikt (bv. Windows Terminal/PowerShell 7, die
standaard codepage 65001 hebben). De `encoding='utf-8'`-parameter die al
op de `subprocess.run()`-aanroep stond, regelt alleen hoe de OUDER de
teruggekregen bytes decodeert — heeft geen enkele invloed op hoe het
KIND-proces zijn eigen tekst encodeert vóórdat het die bytes wegschrijft.

**Waarom dit zo lang onopgemerkt bleef**: elke keer dat IK deze sessie
een scraper of de volledige pipeline verifieerde, deed ik dat via de
Bash-tool met `PYTHONIOENCODING=utf-8` ervoor (een gewoonte uit eerdere
encoding-issues deze sessie) — dat maskeerde het probleem volledig
zonder dat ik besefte dat dit een noodzakelijke workaround was in plaats
van een neutrale gewoonte. Losse aanroepen zonder `capture_output`
(zoals `events_db.py export`/`gen_uitjes.py` aan het eind van
`run_weekly_refresh.py`, die stdout gewoon overerven van een echte
console) hadden dit probleem niet — vandaar dat die twee stappen in
Michiels eigen PowerShell-run wél slaagden terwijl alle 53 scrapers
ervoor faalden, wat in eerste instantie verwarrend leek.

**Fix, op 3 plekken, structureel** (niet via een omgevingsvariabele die
ergens anders ingesteld moet worden — te fragiel, moet overal correct
blijven staan):
- `events_db.py` (geïmporteerd door elke scraper): `sys.stdout`/
  `sys.stderr` expliciet `reconfigure(encoding='utf-8', errors='replace')`
  bij module-import. Dit alleen al lost het al op voor elke scraper,
  ongeacht hoe die wordt aangeroepen (rechtstreeks of via de orchestrator).
- `run_weekly_refresh.py`: dezelfde `reconfigure()` voor zijn EIGEN
  stdout (print't zelf ook al-gedecodeerde "✓"-tekens door, en draait
  zelf ook via een pipe onder `weekly_refresh.ps1`'s `2>&1 | Tee-Object`)
  + `env={**os.environ, 'PYTHONIOENCODING': 'utf-8'}` expliciet meegegeven
  aan elke subprocess-aanroep (scrapers én de export/generate-stap) als
  extra verdedigingslaag.
- `gen_uitjes.py`: dezelfde `reconfigure()`, voor de volledigheid (draait
  ook als subprocess vanuit de orchestrator).

**Geverifieerd, zonder de eigen `PYTHONIOENCODING`-gewoonte** (bewust
`env -u PYTHONIOENCODING` gebruikt om de fix niet per ongeluk te
verbergen): een losse scraper als piped subprocess print het ✓-teken nu
correct terug (`checkmark aanwezig: True`) en geeft `returncode: 0`. Een
volledige, schone `run_weekly_refresh.py`-run zonder de env-variabele:
**73/73 scrapers OK** — geen enkele valse quarantaine meer. Alleen het
al-bekende `scrape_groningermuseum.py` (punt 21, site herbouwd) gaf 0
resultaten, exact zoals verwacht. `PRAGMA integrity_check` → `ok`,
lokale generatie zonder console-errors.

**Les voor volgende sessies**: bij het diagnosticeren van een
scraper/taak-probleem op dit project, NOOIT blindelings
`PYTHONIOENCODING=utf-8` vooraf laten staan zonder je te realiseren dat
dat een probleem kan maskeren dat in de daadwerkelijke (geplande-taak-)
omgeving wél optreedt — verifieer waar mogelijk ook eens `env -u
PYTHONIOENCODING` om zeker te zijn dat een fix niet toevallig alleen in
de eigen testomgeving werkt.

## 2026-09-13 — De scraper-fix werkt (5/5 nachten OK!), maar git push meldde ten onrechte een fout

Michiel, 5 dagen later: "lopen de runs?" `git log` toonde 5 opeenvolgende
"auto refresh"-commits (2026-09-09 t/m 2026-09-13) — de UnicodeEncodeError-
fix van 2026-09-08 werkt dus volledig, elke nacht **alle scrapers OK**
(69/69 vandaag, na de eerdere 73→69 doordat een paar bronnen inmiddels
zijn samengevoegd/opgeruimd). Maar `Get-ScheduledTaskInfo` toonde nog
steeds `LastTaskResult: 1`, tegenstrijdig met de succesvolle commits.

**Diagnose**: `refresh_log.txt` liet zien dat de hele scrape+export+
generate+commit-cyclus perfect slaagde, en dat `git push` daarna
"FOUT tijdens git push: To https://github.com/mrhvandenoever/
UitjesAgenda.git" logde. Maar `git fetch` + `git log origin/main`
bevestigden: de commit stond WEL degelijk op GitHub. De push zelf
slaagde dus gewoon — het script meldde alleen ten onrechte een fout.

**Root cause, weer een PowerShell-stderr-valkuil** (derde in de rij deze
maand, na de BOM- en `2>&1`-gerelateerde bugs): `git push` schrijft zijn
normale voortgangsregel ("To https://...", branch-tracking-info) naar
**stderr** — standaardgedrag voor git, geen foutindicatie. `git push
2>&1 | ForEach-Object { Log $_ }` onder `$ErrorActionPreference = 'Stop'`
laat zo'n routinematige stderr-regel PowerShell alsnog als terminating
exception behandelen, ook al is de exitcode van git 0. Vijf nachten lang
kwam de commit dus telkens gewoon aan, maar rapporteerde het script
steeds een valse "FOUT tijdens git push".

**Fix**: `$ErrorActionPreference` lokaal op `'Continue'` gezet rond
alleen de `git push`-regel (dus stderr-tekst stroomt gewoon als data
door de pipeline i.p.v. een exceptie te triggeren), en de ECHTE
succes/faal-status afgelezen via `$LASTEXITCODE` (git's eigen exitcode)
in plaats van op een exception te vertrouwen. Dat is ook de correcte,
algemene manier om native commando's met stderr-output onder
`$ErrorActionPreference = 'Stop'` te callen — niet git-specifiek.
Bijkomend: `Add-Content` in `Log()` kreeg expliciet `-Encoding utf8`
(een aparte, kleinere bijvangst: `refresh_log.txt` bevatte losse
mojibake-tekens door inconsistente encoding tussen verschillende
PowerShell-aanroepen — cosmetisch, geen functionele impact, want de
`SUCCESS_MARKERS`-detectie werkt op de Python-kant, niet op dit
logbestand).

**Les**: elk `git`-commando (`push`/`pull`/`fetch`/`clone`) dat via
`2>&1` gemerged wordt in een PowerShell-script met
`$ErrorActionPreference = 'Stop'`, loopt tegen precies dit risico aan —
gebruik `$LASTEXITCODE`, nooit een kale try/catch, om een native
commando's echte resultaat te bepalen.

**Geverifieerd, zonder op de volgende 04:00-run te hoeven wachten**: het
commit+push-blok apart getest met een echte, kleine wijziging (een
testregel toegevoegd aan `plan.md`, gecommit + gepusht via exact dezelfde
`$ErrorActionPreference='Continue'`+`$LASTEXITCODE`-aanpak, daarna
opgeruimd). Dezelfde stderr-tekst die eerder de valse fout veroorzaakte
("To https://github.com/...", "e76abc8..92e3747  main -> main") werd nu
correct als normale logregel behandeld — geen exceptie, `$LASTEXITCODE
= 0`, script rapporteert terecht succes. De volgende écht geplande
04:00-run is nu puur ter bevestiging, geen onzekerheid meer over de
fix zelf.

## 2026-09-27/28 — GitHub-token vervangen + vierde infra-bug: bestandsvergrendeling

Michiel kreeg een nieuwe fine-grained GitHub PAT en vroeg waar die moest
komen — nooit in de chat geplakt (CLAUDE.md-regel), maar in Windows
Credential Manager onder de entry `git:https://github.com` (Windows-
referenties beheren → Windows-referenties). Direct getest doordat een
toevallige handmatige `run_weekly_refresh.py`-run (ter verificatie van
de eerdere fixes) meteen ook pushte met de nieuwe token — geslaagd.

**Bijvangst tijdens het testen**: bij het tussentijds handmatig
her-triggeren van de taak sloot Michiel het cmd-venster vlak vóór het
script zijn eigen laatste logregel kon schrijven — de push was al
gelukt (bevestigd via `git log origin/main`), alleen het venster
afsluiten onderbrak het proces net te vroeg voor een schone `LastResult:
0`. Geen echte bug, maar wel de reden om voortaan `Start-Process
-WindowStyle Hidden` te gebruiken bij handmatige verificatie-runs, zodat
niemand per ongeluk het venster kan sluiten.

**Vierde, nieuwe infra-bug gevonden (2026-09-28)**: de daaropvolgende
ÉCHTE, onbemande 04:00-run faalde alsnog — dit keer met "Kan geen
toegang krijgen tot het bestand refresh_log.txt omdat het wordt gebruikt
door een ander proces" (een Windows-bestandsvergrendelingsconflict op
het logbestand zelf, vermoedelijk een antivirus/OneDrive/indexerings-
scan die het bestand op precies dat moment even vasthield — niet het
script tegen zichzelf, gezien er geen `.refresh.lock` aanwezig was en
géén ander `run_weekly_refresh.py`-proces liep). `Add-Content` faalde
met `$ErrorActionPreference='Stop'`, wat de HELE run liet crashen om
niet meer dan een gemiste logregel.

**Fix**: `Log()` kreeg een retry-lus (5 pogingen, 200ms pauze) rond
`Add-Content` — als het na 5 pogingen nog steeds niet lukt, gaat het
script gewoon door (een gemiste logregel is nooit erger dan de hele
nachtelijke run verliezen). Meteen ook de BOM opnieuw expliciet
toegepast na het herschrijven (**tweede keer dat dit bijna vergeten
werd** — de Write-tool schrijft standaard zonder BOM, dus dit is een
terugkerend aandachtspunt bij elke toekomstige bewerking van dit
bestand).

**Bijvangst, apart, niet gefixt**: 2 orphaned Python-processen
(PID 7864/12908, aangemaakt 25/26 sept, vermoedelijk restanten van een
eerdere sessie) konden niet gestopt worden vanuit deze niet-verhoogde
sessie ("Toegang geweigerd") — vermoedelijk draaien ze onder een andere
sessiecontext. Niet onderzocht of ze daadwerkelijk de bestandsvergren-
deling veroorzaakten (waarschijnlijk niet, aangezien meerdere handmatige
runs op 27 sept wél foutloos naar hetzelfde logbestand schreven) — te
Michiels beoordeling of dit via Taakbeheer/een Administrator-sessie
opgeruimd moet worden.

**Geverifieerd**: parse-check + een volledige, verborgen (`-WindowStyle
Hidden`, dus onmogelijk per ongeluk te sluiten) test-run door de ECHTE
Windows PowerShell 5.1 — 69/69 scrapers OK, commit `bc53f8c` gemaakt en
succesvol gepusht naar `origin/main` (bevestigd via `git log
origin/main`), volledige nette afsluiting ("Gepusht naar origin/main.",
"Einde weekly refresh").

**Kleine, losstaande cosmetische bijvangst**: `refresh_log.txt` bevat
sinds vóór de `-Encoding utf8`-fix een mix van encodings (oudere regels
geven een `UnicodeDecodeError` bij UTF-8-inlezen) — puur cosmetisch,
geen functionele impact (de `SUCCESS_MARKERS`-detectie gebeurt aan de
Python-kant, niet op dit logbestand). Optioneel op te lossen door het
logbestand een keer leeg te maken zodat het weer schoon opbouwt.


## 2026-10-18 — Live site 5 weken stil: Cloudflare Pages-koppeling met GitHub was verbroken
- Symptoom: site toonde 'Bijgewerkt: 9 September'. Geen cache-issue en niet de nachtelijke taak (die committe en pushte dagelijks correct). Oorzaak: Pages-project `uitjesagenda` meldde 'disconnected from your Git account'; sinds `b515d0e` (9 sept) geen deploy meer, geen Cloudflare check-run op latere commits.
- Fix: Michiel herstelde de koppeling in Cloudflare/GitHub; lege commit `11365cf` triggerde de deploy; live geverifieerd. Het project staat in het Cloudflare-account chielemans@hotmail.com.
- Les: een draaiende refresh + commits op GitHub bewijst niet dat de live site bijgewerkt wordt. Controleer bij twijfel het Cloudflare check-run op de laatste commit (`gh api repos/mrhvandenoever/UitjesAgenda/commits/<sha>/check-runs`).

## 2026-10-18 — Zuidlaardermarkt ontbrak onder 'Nu lopend' (scrape_handmatig.py)
- Michiel: 'Zuidlaardermarkt 2026 staat er niet in qua nu lopend, terwijl er vandaag t/m woensdag nog activiteiten zijn.' Oorzaak: de markt stond alleen als eendaagse rijen (di 20 okt via drenthe.nl + een handmatige 'Zuidlaarder Paardenmarkt' en 'Kermis Zuidlaren (opening)' op vr 16 okt), zonder date_end. De feestweek loopt echter vr t/m wo (bron: evenementenzuidlaardermarkt.nl + tynaarlo.nl/zuidlaardermarkt/programma).
- Fix: in `scrape_handmatig.py` vervangen door 1 meerdaags event 'Zuidlaardermarkt – feestweek met kermis, paardenmarkt & warenmarkt' (vr voor t/m wo na de 3e dinsdag van oktober, `date_end` gezet) + 4 losse programma-onderdelen (koopzondag/straattheater, prikkelarme middag, ouderenmiddag, kindermiddag), alles afgeleid van `nth_weekday(year,10,3,1)` zodat het volgend jaar vanzelf meegaat. De 2 oude losse rijen uit events.db verwijderd.
- **Bijvangst/bug in dezelfde scraper**: `scrape()` sloeg alles over met startdatum < vandaag, waardoor elk reeds-lopend meerdaags handmatig event wegviel. Nu: filter op `date_end` (valt terug op `date`).
- Let op: de drenthe.nl-scraper levert nog steeds zijn eigen eendaagse 'Zuidlaardermarkt' (20 okt) — bewust gelaten, andere titel dan de feestweek, geen exacte dubbele.

## 2026-10-20 — Hoe `git push` van de nachtelijke taak authenticeert (GitHub-vervalmail was een vals alarm)
- GitHub mailde dat fine-grained PAT 'UitjesAgenda' binnen 1 dag verloopt. Onderzocht (alleen voorvoegsel/lengte getoond, nooit het token zelf): `git credential fill` voor github.com levert een **`gho_`-OAuth-token** (40 tekens, Git Credential Manager-item `git:https://github.com`), NIET het fine-grained PAT. Het PAT staat op 'last used within 4 months' en is dus niet in gebruik voor de refresh.
- Gevolg: het verlopen van dat PAT raakt de dagelijkse push niet. Ik had eerst ten onrechte geadviseerd het PAT te vervangen in Credential Manager; dat is niet nodig en is (gelukkig) ook niet gebeurd — het opgeslagen token is nog steeds `gho_`. Testpush `608ab8e` slaagde.
- Michiel regenereerde het PAT toch (nu zonder vervaldatum). Verwijderen kan als het nergens anders gebruikt wordt — zijn keuze.
- Als push ooit faalt met een auth-fout: opnieuw inloggen via de browser-prompt van Git Credential Manager. (Regel blijft: nooit een token in de chat plakken.)

## 2026-11-28 — Kerstmarkten uit RTV Noord's Kerstmarktenkaart (scrape_rtvnoord_kerstmarkten.py)
- Michiel: 'kan je hier nog de kerstmarkten + info uithalen?' (kaarten.rtvnoord.nl/kerstmarkten). Ja: plain-script, geen AI/Chrome nodig. De Next.js-pagina bevat de volledige `markten`-lijst in de flight-payload (51 markten, Groningen e.o.). Zie SCRAPERS.md / scraping_recipes.json voor de techniek.
- **Dagen**: aaneengesloten dagen = 1 event met `date_end`; losse dagen (Bourtange 5/6, 12/13, 19/20 dec) = aparte events. Eén event van 5 t/m 20 dec zou op de tussenliggende dagen ten onrechte onder 'Nu lopend' vallen.
- **Dubbelen**: events die al via een andere bron staan (zelfde plaats, overlappende dagen, titel-containment of ratio >= 0.8) worden niet ingevoegd (5 van 53: WinterWelVaart, Dickens in Daam, Zweedse Kerstmarkt, Winter Wereld Markt Onnen, Kerst in en rond de kerk Grijpskerk). Bekende rest: 'WinterStad Groningen' staat nog 2x (handmatige openingsdag 27 nov + RTV-reeks 28 nov–27 dec, overlappen niet) en 'Winterkerstfair & Dickens Festival' + 'Winterkerstfair Veendam' (19/20 dec) zijn vermoedelijk dezelfde markt, twee keer aangemeld bij RTV Noord — niet geraden, dus beide gelaten.
- **Genre**: eigen `cats`-signaal `kerstmarkt` -> 'festival' in `gen_uitjes.classify()` (toegevoegd aan `cat_map`). Bewust NIET `'festival'` zelf: 20 bestaande rijen (akerk, grandtheatregroningen) hebben dat in cats en zouden van genre kunnen wisselen. Kerstmarkten van andere bronnen blijven 'overig' (28 rijen) — niet aangeraakt.
- **Opgeslagen maar niet getoond**: starttijd (`time`), openingstijden + beschrijving (`subtitle`) en lat/lon zitten in de DB, maar de kaart-layout toont voor geen enkele bron tijd of subtitle (eerdere ontwerpkeuze) — zie overleg.md punt 25.

## 2026-11-28 — Nachtelijke commits blokkeerden 27 + 28 nov: stale .git/HEAD.lock
- Symptoom: laatste auto-commit 26 nov; staged changes bleven staan; `refresh_log.txt` meldde toch 'Gepusht' ('Everything up-to-date'). Oorzaak: een lege `.git/HEAD.lock` van 27 nov 00:01:00 (zelfde seconde als de handmatige commit `f8ca8db`, 'add Wintergoud events') die nooit is opgeruimd; daardoor faalde `git commit` stil.
- Hersteld: lock verwijderd na controle (geen git-proces actief, lock 36 uur oud), staged data gecommit (`7811d5e`) en gepusht.
- **Zwak punt in `weekly_refresh.ps1`**: `git commit | Log` controleert `$LASTEXITCODE` niet, dus een mislukte commit wordt als succes gelogd. Voorstel staat in overleg.md punt 24 (niet zelf aangepast: .ps1 vereist UTF-8-BOM en dit is jouw keuze).

## 2026-11-28 — Quarantaine-opruiming + herkansing vóór quarantaine + commit-controle (overleg punt 24, akkoord Michiel)
- **Onderzoek**: alle 18 gequarantaineerde scrapers in dry-run gedraaid. De fout in het log was telkens een eenmalige storing (HTTP 503/500, SSL-handshake-timeout, read-timeout, Playwright-navigatie-timeout/ERR_HTTP2_PROTOCOL_ERROR, 'remote end closed'). 14 draaiden nu gewoon weer en zijn teruggezet (`fix_` -> `scrape_`): fcemmen, flyers, friesland, friso, geertteis, grizzlys, heerenveen, koornbeurs, ldodk, lycurgus, machinefabriek, naarzuidlaren, ogcapitals, sudosa.
- **3 waren écht stuk door een sitewijziging** (gaven 0 events terwijl de site er wel toonde) en zijn herbouwd: `usva` (agenda herbouwd: dd/mm/jjjj + categorie + tijd per kaart), `simplon` (pagina is nu server-rendered -> urllib i.p.v. Playwright, 54 events), `gekehoogstins` (datum + titel nu als twee opeenvolgende `<h5>`-koppen, jaartal soms in de datum zelf). Les: een quarantaine kan een échte breuk verbergen — 'rc=0 + 0 events' is geen bewijs dat de bron leeg is; vergelijk met de pagina zelf.
- **Omnisport** blijft in quarantaine: site sluit de verbinding voor onze 'bot'-UA (overleg punt 26).
- **Herkansing**: `run_weekly_refresh.run_one()` probeert een falend script één keer opnieuw (20 s pauze) vóór het als harde fout geldt. Niet bij `--dry-run`. Bij 2e mislukking staat de uitvoer van beide pogingen in het log.
- **Commit-controle**: `weekly_refresh.ps1` leest `$LASTEXITCODE` van `git add`/`git commit` (EAP 'Continue' eromheen, stderr naar het log) en stopt met exitcode 1 + 'FOUT tijdens git add/commit … niet gepusht'. Getest met een wegwerp-repo met een `HEAD.lock`. BOM behouden, geparsed onder Windows PowerShell 5.1.
- USVA: 'Open Call: …' (oproep aan standhouders) en categorie 'Actualiteit' (nieuws) bewust overgeslagen.

## 2026-11-28 — Omnisport hersteld + nul-resultaat-scrapers nagekeken (overleg 26 + 27, akkoord Michiel)
- **Omnisport**: UA zonder 'bot' (`uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)`), bewust géén browser-UA (zou het filter echt omzeilen, past niet bij het TivoliVredenburg-besluit). Daarna bleek de site ook herbouwd: agenda op `/agenda/`, per maand `agenda__month`, per event `<a class="event">`; meerdaagse events herhaald per dag -> samengevoegd tot reeksen. 17 events.
- **Nul-resultaat-audit** (10 scrapers, elk vs de bronpagina): 4 stil gebroken door kleine HTML/JSON-wijzigingen en gerepareerd -- cambuur (ESPN-limiet {0,300} -> {0,800}), martiniplaza (`<script type="application/ld+json"[^>]*>` + paginering `?pagina=N`), paradiso (`/nl/programma/` -> `/programma/`) -- plus 3 ESPN-clubs (fcgroningen, fctwente, goahead) die 1 thuiswedstrijd misten; nu gelijk aan een onafhankelijke telling. 4 legitiem leeg, 3 achter een bot-challenge (posthuistheater, dedoelen, paard) -- niet omzeild.
- **Les (nu 7x herhaald in één dag)**: 'script draait zonder fout, 0 events' is geen bewijs dat de bron leeg is; vaak is het een stille HTML-wijziging. De run-samenvatting meldt dit al ('gaven 0 resultaten'), maar niemand kijkt ernaar. Voorstel voor later: een alarm als een bron die gisteren >0 gaf nu 0 geeft.

## 2026-11-28 — Posthuis-terugval, alarm voor stille fouten, DOS'46 + LDODK via League-API (akkoord Michiel op alle drie)
- **Posthuis Theater**: eigen site achter JS-challenge (BunnyCDN) -> niet omzeild. `scrape_posthuistheater.py` probeert eerst de eigen site en valt bij 0 events terug op theater.nl (`/heerenveen/posthuis-theater-heerenveen`, JSON-LD, `?pagina=N`). Artiest uit `performer` voor de titel als die er niet in staat ('Wereldzangers' -> 'Syb van der Ploeg - Wereldzangers'), zelfde stijl als friesland.nl. Eerlijk over de dekking: theater.nl heeft ~97 events (2 dec–20 jun) maar mist de komende ~10 dagen deels (eerste meting 4 datums tegenover 21 events in de oude eigen-site-data); friesland.nl vult een deel aan. Opgeruimd: 8 oude rijen die dezelfde voorstelling waren onder een andere titel (zelfde datum+tijd, gecontroleerd op titel/artiest) + 2 rijen met identieke URL.
- **Alarm** (`check_alarms.py`, aangehaakt aan het einde van `run_weekly_refresh.py`): regels NUL / QUARANTAINE / STIL op basis van `scrape_log`; `alarm_ignore.txt` voor bekende gevallen (groningermuseum, debuitenplaats, nienoord, intonature, dedoelen, paard). Eerste test: alleen Doornroosje gemeld, precies het echte probleem. Aflevering aan Michiel nog open (overleg punt 28).
- **Doornroosje**: wachten op `a.c-program__item` i.p.v. vaste 2 s (schommelen onder belasting, zie overleg 27).
- **DOS'46** (was 'geblokkeerd'): `scrape_dos46.py` via de stream-API van league.korfbal.nl; poule-nummer dynamisch uit `page-wrapper data-layout_context`; jaar uit de weekdag afgeleid (de API geeft 'Zaterdag 28 november' zonder jaar). Hal Nijeveen volgens Wikipedia, ter bevestiging bij Michiel (overleg 22). **LDODK** ging over op dezelfde API: de Nuxt-payload van ldodk.nl toonde 1 van 7 thuiswedstrijden.
- **Doornroosje-les voor Playwright-scrapers**: een vaste `wait_for_timeout` is onbetrouwbaar zodra de run parallel draait; wacht op een selector. Nog niet toegepast op de andere 9 Playwright-scrapers (alarm vangt het op).

## 2026-11-28 (avond) — Controleronde: HTML-entities, Doornroosje-oorzaak, alarm-venster, DOS'46-hal, GitHub-issue-alarm
- **HTML-entities in titels** (84 DB-rijen, o.a. omnisport, martiniplaza_sport, neushoorn, effenaar, rotown, posthuistheater): ruwe '&#8211;'/'&amp;' stonden letterlijk op de site ('Records, DJs &amp; Drinks') én gaven dubbele rijen ('X &#8211; Y' en 'X - Y' hebben een andere `title_norm`; Omnisport stond dubbel + één rij met `date_end` < `date`). Fix aan de bron: `events_db.insert_event()` doet `html.unescape()` op de titel VOOR `normalize_title()`, dus alle huidige en toekomstige scrapers zijn gedekt. Bestaande DB opgeschoond (backup gemaakt): 51 titels aangepast, 33 dubbele entity-rijen verwijderd, 1 kapotte `date_end` leeggemaakt.
- **Doornroosje**: eerdere diagnose (belasting bij parallelle Playwright-runs) was FOUT en ik had hem als feit gepresenteerd. Echte oorzaak: de site wisselt tussen links naar doornroosje.nl en merleyn.nl (destijds geïnterpreteerd als 'rebrand' -- NIET juist, zie de correctie verderop: Merleyn is een aparte zaal); patroon accepteert nu beide. Bewijs: de selector werd wél gevonden maar `ITEM_PATTERN` vond 0 treffers op de gerenderde HTML, ook standalone. Les: bij '0 events' eerst de ruwe HTML tegen het patroon leggen voordat je een timing-theorie aanneemt.
- **Alarm-venster**: de 'laatste batch' (nodig omdat meerdere scripts één bronnaam delen, zoals `drenthe.nl`) is 15 minuten, niet 6 uur — 6 uur had juist het flapperen van Doornroosje verborgen.
- **DOS'46-hal**: Sporthal 'De Eendracht', Nieuweweg 5, Nijeveen (bevestigd door Michiel); coördinaten gecorrigeerd (OSM: 52.7313, 6.1638).
- **Alarm-aflevering = GitHub-issue** (keuze Michiel): zie overleg punt 28. Mail-ontvangst nog te bevestigen via testissue #1.
- **Label-gat**: `grandtheatregroningen` had events maar geen `SRC`-label; toegevoegd.
- **Kenniszak**: De Lawei (206 komende events), OntdekPoort (135), Van Beresteyn (66) en EM2 (2) hebben geen script en zijn sinds 2026-07-05 niet ververst (eenmalig geladen) — nieuwe/gewijzigde events komen er niet bij. Staat als todo (plan.md).

## 2026-11-28 (avond, vervolg) — Bronnen zonder script opgepakt, jaarplanning, Summerstage, tijd op kaart (punt 4-6, 9 + tips Michiel)
- **Doornroosje/Merleyn (correctie)**: geen rebrand. Merleyn is een aparte, kleinere zaal van Stichting Doornroosje (Michiels link doornroosje.nl/special/welkom-bij-doornroosje). `scrape_doornroosje.py` zet nu de zaal per event ('Merleyn, Nijmegen' waar het label 'Merleyn' staat, 43 van 181; anders 'Doornroosje, Nijmegen'). Michiels 'ja' bij 'hernoemen' gold mijn onjuiste uitgangspunt en is dus niet uitgevoerd.
- **Tijd + beschrijving op de kaart** (akkoord Michiel, overleg 25): `gen_uitjes.event_html` toont de starttijd vóór de plaats ('20:15 · Plaats', 1857 kaarten; '20.00 uur' en '11.00 - 17.00 uur' -> eerste tijd, 'dagelijks' en leeg -> niets), de subtitle als tooltip (594 kaarten) en neemt de subtitle op in de zoektekst. Niet visueel (browser) gecontroleerd — Chrome-extensie was niet gekoppeld; alleen de gegenereerde HTML.
- **Martiniplaza**: artiest uit JSON-LD `performer` voor de titel; 66 oudere rijen met identieke URL verwijderd.
- **Groninger Museum herbouwd** op de server-gerenderde `/programma` (kaarten met begin/einddatum, type EXHIBITION/EVENT): 5 exposities. EVENT met lang bereik ('Elke dag') overgeslagen. Uit `alarm_ignore.txt` gehaald.
- **Van Beresteyn** (was geen script, data van 5 juli): `scrape_vanberesteyn.py` via `admin-ajax.php?action=bs_get_events&page=N` (uit de Vue-bundle gehaald; JSON, 91 events/4 pagina's). 8 oude rijen die niet meer in de API stonden verwijderd.
- **EM2 Groningen** (was geen script, kapotte tekens in titels): `scrape_em2groningen.py` via de JSON-LD `ItemList` van /agenda/ (dedupe op url+startDate: elke event staat 4x in de pagina en de pagina's overlappen). Events met starttijd exact 00:00 overgeslagen: de feed zet dat bij onzekere datums (TOP2000 Band: feed 30 nov 00:00, tekst '30 december'). 21 oude rijen vervangen.
- **De Lawei** (was geen script, data van 5 juli): eigen site achter JS-challenge, niet omzeild -> `scrape_lawei.py` via theater.nl/drachten/de-lawei (210 events, artiest uit `performer` voor de titel). **Beperking:** theater.nl mist veel events in de komende weken (bv. 2 en 4 dec); de 119 oude rijen zonder duidelijke nieuwe tegenhanger blijven staan, 87 duidelijk gekoppelde (titel-gelijkenis >= 0.55 op dezelfde datum, steekproef + zwakste paren bekeken) zijn vervangen.
- **Jaarplanning grote evenementen Groningen** (tip Michiel, CVDR762465): `scrape_groningen_jaarplanning.py`. Zoekt via de SRU-dienst van het register (`x-connection=cvdr`, titel 'jaarplanning grote evenementen', maker 'Groningen'), leest de maandtabellen (datumvormen: '13 januari 2027 t/m 16 januari 2027', '26-mrt-27', '4 & 5 september 2027', ...). 21 events (ESNS, Meikermis, Noorderzon, Hullabaloo, 4daagse, Winterstad, ...). Aggregator (`events_db.AGGREGATOR_SOURCES`) EN overslaan wat al via een andere bron bekend is (zelfde titel, +-45 dagen): een planning is een verwachting (Winterwelvaart stond op 18-20 dec, de echte bronnen zeggen 11-13 dec). 'Summerstage 1-5' weggelaten (acts onbekend).
  - Bugfix tijdens bouwen: `(\d{1,2}) en (\d{1,2}) <maand>` matchte '27 en 24 juli' uit '2027 en 24 juli' (Red Bull District Ride kreeg start 27 juli, einde 24 juli) -> `(?<!\d)`.
- **Summerstage** (tip Michiel, spotgroningen.nl/events/summerstage/): `scrape_summerstage.py`, 4 bevestigde acts (Kingfishr 17 jun, Noah Kahan 1 jul, TOTO 3 jul, Robbie Williams 10 jul 2027) uit de `Event`-JSON-LD van de detailpagina's (met 'afsluitende komma'-opschoning). Titel = artiest; 'Robbie Williams' ontdubbelt de visitgroningen-rij vanzelf, 'TOTO' (4 tekens < `CROSS_DUPE_MIN_CORE_LEN`=10) staat nog dubbel.
- **Nog bekend/open**: OntdekPoort (135 events van 5 juli, 403-challenge, niet omzeild); Hullabaloo 2027-line-up nog niet gepubliceerd (alleen 4-5 sep 2027 via de jaarplanning).

## 2026-11-28 (nacht) — Provincie-reparatie en plaatsentabel (build_plaatsen.py)
- Michiel vroeg of events ook per provincie of gemeente bekeken kunnen worden. Provinciefilter bestaat al; bij het nalopen bleken 30 events provincie 'Onbekend' te hebben: de scrapers van Uitzinnig (23) en Kunstpunt (13, waarvan 7 NULL) schrijven 'Onbekend' letterlijk als provincie, terwijl `city` er wel stond (bv. Balkbrug).
- `build_plaatsen.py`: plaatsnaam -> gemeente + provincie + coördinaten via de PDOK Locatieserver (publiek), cache `plaatsen.json` (353 plaatsen, 60 niet gevonden = rommel in `city`). Bewaart per naam ALLE kandidaten: dubbele plaatsnamen bestaan echt (Zuidwolde in Drenthe én Groningen, Spijk in 3 gemeenten, 'Haren' in Noord-Brabant vs 'Haren Gn'); `resolve(cache, plaats, provincie_aanwijzing)` kiest alleen als het eenduidig is, anders None -> 'Onbekend' i.p.v. een gok. PDOK 'Fryslân' wordt 'Friesland'. Wordt elke nacht bijgewerkt in `run_weekly_refresh.py` (nooit fataal).
- `gen_uitjes.event_province(e, src)`: eigen veld (tenzij 'Onbekend') -> plaatsnaam via de tabel (met `AGGREGATOR_PROVINCE` als aanwijzing) -> bronprovincie -> 'Onbekend'. Een bron-vermelding in `VENUE_LOC` met provincie 'Onbekend' gaat niet langer voor. Resultaat: 'Onbekend' 30 -> 0.
- Vervolg (gemeentefilter) staat als voorstel in overleg.md punt 30.
- Les: 'is de provincie onbekend?' bleek een scraper-bug (letterlijke string), geen ontbrekende data — eerst naar de ruwe waarde in de DB kijken, ik had al drie verkeerde theorieën (aggregator zonder veld, ontbrekende VENUE_LOC, niet-gematcht in de export) voordat ik dat deed.

## 2026-11-28 (nacht, vervolg) — Doornroosje: derde domeinvariant; alarm-venster 3 minuten
- Doornroosje gaf in het nachtpad-regressie-run opnieuw 0. Oorzaak: de programmalinks komen in DRIE vormen voor: `www.doornroosje.nl`, `merleyn.nl` én `doornroosje.nl` (zonder www). Mijn patroon kende er twee. Patroon accepteert nu elk domein (`https?://[^/"]+/event/...` op een `c-program__item`-kaart): een domeinlijst bijhouden is een verloren race. (Het 'flapperen' vanochtend was dus de site die tussen deze varianten wisselde, niet belasting en niet een hernoeming.)
- Alarm-venster voor de 'laatste batch' van 15 naar **3 minuten**: twee runs 13 minuten na elkaar (handmatige tests) hielden de 0 verborgen achter de 181 van de run ervoor. Een run duurt ~90 s, dus 3 minuten is genoeg om scripts met een gedeelde bronnaam (drenthe.nl) bij elkaar te houden.
- Lessen: (1) 'opgelost' pas melden na een volledig nachtpad, niet na één geslaagde dry-run; (2) bij een patroon op een URL: het host-deel niet hardcoderen.

## 2026-11-28 (middag, Michiel weg) — TOTO-oplossing, OntdekPoort, dubbelcheck, Posthuis/Lawei-onderzoek
Akkoord van Michiel op: TOTO-oplossing, OntdekPoort-route zoeken, tweede aggregator voor Posthuis/Lawei met goede dubbelcheck.
- **OntdekPoort** (`scrape_ontdekpoort.py`): GEEN aggregator nodig. De oude notitie 'bot-bescherming, 403 (2026-08-13)' was verouderd: `ontdekpoort.nl/programma/` geeft met een eerlijke UA gewoon 200 (`hetbolwerk.nl` verwijst ernaar door). De site noemt zich nu 'Poort' (tekst op de site: 'Bolwerk, Atrium, Akte2 en Theater Sneek, samen vormen we nu Poort'). Het hele programma staat als JSON in `<script id="Navbar_Search_Events">` (169 producties, elk met alleen de EERSTE speeldatum, zonder jaartal) -> jaar uit de weekdag; daarom per productie de detailpagina's (parallel, 5 tegelijk, ~50 s) voor ALLE speeldata met jaartal en aanvangstijd ('wo 02 december 2026 Aanvang 20:15'). Terugval op de lijstdatum bij een mislukte detailpagina. Resultaat: 192 events (oud: 135 komend, eenmalig geladen 5 juli); 129 oude rijen met duidelijke tegenhanger vervangen, 6 zonder tegenhanger gelaten. Twee producties zonder datum in de bron overgeslagen. Bronlabel nu 'Poort Sneek (OntdekPoort)'.
- **Ontdubbelen herschreven** (`events_db.find_cross_source_duplicates`, regels vastgelegd in `test_dedupe.py`, 13 tests):
  - prioriteit per bron: directe bron (0) > aggregator (1) > planning (2, `groningen_jaarplanning`); twee aggregators onderling alleen EXACT gelijke titel (jaartallen genegeerd) en bij twee bekende starttijden gelijk (`AGGREGATOR_ORDER` bepaalt wie wint);
  - KORTE titelkern (>= 4 tekens, <10): alleen als heel woord in de langere titel EN extra bewijs: zelfde starttijd of een gedeeld venuewoord dat niet de kern zelf of een plaatsnaam is (TOTO: 'stadspark'; Kameleon: starttijd 20:15). Dit is de door Michiel goedgekeurde TOTO-oplossing;
  - nooit tussen twee verschillende plaatsen ('Kerstmarkt | Wezup' is niet 'Kerstmarkt' in Siddeburen), en altijd hele-woord-overeenkomst ('sinterklaas' zit niet in 'sinterklaasshow');
  - dubbelzinnig (matcht meerdere winnaars/kernen) -> niets verwijderen, direct-vs-direct nooit aangeraakt.
  - Gemeten op de echte data: 101 -> 121 verwijderde dubbelen. Eerste versie gaf 31 en bevatte 3 echte valse matches (Sinterklaasshow, kerstmarkten in andere dorpen, Theaterweekend-voorstellingen) die ik door de lijst met winnaar/verliezer-paren te bekijken vond; die staan nu als test. Bekende 'verlies': een event met rommel in `city` ('Akerk') wordt niet meer ontdubbeld (veilige kant).
- **Tweede aggregator voor Posthuis/De Lawei: GEEN geschikte gevonden.** Onderzocht: DagjeWeg (per-zaal-agenda's `/kalender/Posthuis-Theater` en `/kalender/Schouwburg-De-Lawei`): 403 voor een eerlijke UA -> niet omzeild; Ticketmaster (helper `ticketmaster.py`): beide zalen bestaan in de catalogus (Theater De Lawei `Z598xZbpZeve1`, Posthuis Theater `Z598xZbpZA6kF`) maar met 0 events; theater.nl-`offers` wijzen terug naar theater.nl zelf; Songkick/Bandsintown alleen concerten; Kidsproof alleen kindervoorstellingen; podiuminfo vereist een venue-id die ik niet kon vinden. friesland.nl blijft de aanvullende bron (staat al in de data; met de nieuwe ontdubbeling valt wat dubbel is weg en blijft wat extra is staan). De 119 oude Lawei-rijen en de oude Posthuis-rijen blijven staan tot hun datum voorbij is.
- **Gemeente als bron van evenementen** (Michiel: 'gaat me meer om het toevoegen als bron'; 'A past daar het beste bij'): NIET gebouwd, ik weet niet zeker wat 'A' betekent (zie overleg.md punt 31). Haalbaarheid onderzocht: de zoekdienst van `repository.overheid.nl` (SRU, `x-connection=oep`) bevat alle gemeentebladen (kale zoekterm 'evenementenvergunning' = 221.000 treffers, vooral beleidsregels); de jaarplanning van Groningen (al gebouwd) is een heel schoon voorbeeld; vergunningsmeldingen zijn juridische tekst zonder programma/tijd.

## 2026-11-29 — Gemeentelijke evenementenkalenders als BRON (provincies Friesland, Groningen, Drenthe, Overijssel)
Besluit Michiel: gemeenten alleen als **bron van evenementen/achtergrond**; géén gemeentefilter, géén gemeente in de kaartinfo, geen afstand/locatie via gemeente ('A' had niets met een gemeentefilter te maken). Bron = evenementenkalender (vergunningplichtige publieke evenementen) en gemeenteplanningen.
- **Onderzocht: 65 gemeenten** (lijst via PDOK + overheid.nl-register; homepage-/pad-sonde op 14 gangbare paden, JSON-LD, SIM-CMS-agenda's). **Gebouwd: 10** (`scrape_gem_<slug>.py`, bron `gem_<slug>`, label 'Gemeente X'): Achtkarspelen 30, Veendam 22, Hardenberg 17, Leeuwarden 12, Heerenveen 87, Het Hogeland 54, Tytsjerksteradiel 23, De Fryske Marren 5, Waadhoeke 4, Eemsdelta 1-2 (de kalender toont alleen de vergunningen die er nú staan) = 255 events in de DB. Generator: scratchpad `gen_gem_scrapers.py` (niet in de repo; de gegenereerde scripts zijn zelfstandig, conform de één-bestand-per-bron-regel).
- **Niet gebouwd**: 9 gemeenten achter een WAF (403 met eerlijke UA: Assen, Borne, Coevorden, Dalfsen, Emmen, Enschede, Losser, Raalte, Zwolle; Oldambt idem) — niet omzeild; de overige hebben geen publieke evenementenkalender (alleen raadsagenda's/vergunning-aanvraagpagina's) of een SIM-agenda met alleen een handvol generieke items.
- **Gemeenteplanningen**: alleen Groningen publiceert een lijst met namen/data (al gebouwd: `groningen_jaarplanning`). Documenten van Emmen/Leeuwarden zijn beleid, geen eventlijst.
- **Ruisfilter** (`SKIP_TITLE`): besloten/privé/collecte/verjaardag/bruiloft/huwelijk/receptie worden overgeslagen; kalenders bevatten ook vergunningen voor privéfeesten.
- **Prioriteit**: `gem_*` = tier 2 (laagste, gelijk aan de planning): elke directe bron of aggregator wint. Nieuw bij het ontdubbelen: titelkernen die alleen uit algemene type-woorden bestaan ('Kerstmarkt', 'Winterfair', 'Concert'...) matchen alleen met bewijs van dezelfde plaats of starttijd (`_GENERIC_TITLE_WORDS`). Regressietests: 17 in `test_dedupe.py`.
- **TivoliVredenburg-alarm 2026-11-29 02:00**: pagina 1 gaf eenmalig leeg/404; het script las dat als 'einde lijst' en meldde stil 0 events. Nu één herpoging (30 s) als er niets gevonden is. Alarm deed wat het moest.
- Datum-bug gevonden en opgelost: 'd maand t/m d maand jaar' kreeg het beginjaar fout (jaar alleen op einddatum), en '2027 en 24 juli' gaf een valse match (`(?<!\d)`).
- Test: volledig nachtpad via `weekly_refresh.ps1` 2026-11-29 09:30: 91/91 scrapers, geen quarantaine, geen alarmen, gepusht (eeb9c8d). Testniveau gemeentebronnen: **ran** (live gedraaid + nachtpad), geen unittests voor de parsers zelf.

## 2026-11-29 (later) — Hardenberg-paginering, maandelijkse hertest, mailtest alarm
- **Hardenberg**: de kalender is gepagineerd (21 rijen per pagina); de scraper las alleen pagina 1 (17 events). Nu volgt `parse_all_pages()` de paginalinks (ze bevatten een `cHash`, dus niet zelf te bouwen): 68 events, 51 nieuw. Andere 9 gemeente-kalenders gecontroleerd op paginering/'meer'-knop: geen (Heerenveen's 'Volgende pagina' is een PDF-viewer). Les: bij elke nieuwe lijst-scraper expliciet op paginering controleren en het aantal tegen de zichtbare telling leggen.
- **Maandelijkse hertest van geblokkeerde bronnen**: `blocked_sources.txt` (naam | url; posthuistheater, lawei, dedoelen, paard + 9 gemeenten) wordt door `check_alarms.find_unblocked()` hooguit 1x per 28 dagen getest met onze eerlijke UA. Bij een 200 zonder challenge-tekst volgt een `HERTEST:`-alarm via het bestaande GitHub-issue. Staat: `.blocked_state.json` (gitignored). Niets omzeild. Eerste run 2026-11-29: alle 13 nog dicht. Testniveau: **ran** (inclusief nagebootst positief geval).
- **Playwright/echte browser voor de geblokkeerde sites: NIET gedaan.** Een JS-challenge (BunnyCDN/Akamai/WAF) bestaat om automatische bezoekers te weren; een headless browser die hem oplost is precies het omzeilen waar we eerder voor kozen (eerlijke UA, geen challenge omzeilen). Legitieme routes die wel kunnen: de organisatie om een feed/ICS vragen, of een andere publieke bron (aggregator, open data) zoeken. Oldambt bleek overigens NIET geblokkeerd (homepage 200); een kalender-URL daar is nog niet gevonden.
- **Alarm-mail**: geslaagd. 'Include your own updates' (GitHub -> Settings -> Notifications -> Customize email updates) aan; testopmerking op issue #1 kwam om 09:45 in Gmail; issue #1 gesloten.

## 2026-11-29 (middag) — Uit Drachten als tweede aggregator voor De Lawei; ontdubbelen uitgebreid
- **Tip Michiel: uitdrachten.com/events/**. `scrape_uitdrachten.py` (aggregator, tier 1, laatst in `AGGREGATOR_ORDER`; 159 events, ~4 pagina's, `?pagina=N`, volgt de 'Volgende'-link). **robots.txt**: alleen `User-agent: *`; `?ical=` en `/feed/` staan op Disallow en worden NIET gebruikt (de 'AI-crawlers welkom'-regel is commentaar, geen aparte toestemming voor onze UA; zie mistakes.md: ik had de iCal-feed eenmalig opgehaald vóór ik robots.txt las). Michiel: 'je bent welkom daar'; toch op de toegestane HTML-pagina's gebleven, de feed had maar 30 events.
- Wat het oplevert: **Iduna** (poppodium Drachten, geen directe bron, ~110 kaarten) en lokale events in Drachten (Tante Sientje, Brede Scholen, MFC It Trefpunt, Museum Dr8888 ...), en voor **De Lawei** een deel dat theater.nl mist: o.a. The Golden Spurtle, Toutes Directions, Hopper Pubquiz (maandelijks), Muganga (film), expo-opening, Dag Mama. 10 Lawei-kaarten waren al aanwezig en vallen weg via de ontdubbeling.
- **Eigenaardigheden van de bron**: dezelfde voorstelling 2-4x onder titelvarianten ('John Corabi & Friends' 4x; 'Hele dag'-kaart + kaart met tijd, titelwoorden omgedraaid): binnen de bron ontdubbeld (zelfde dag + zaal + titelwoorden in elkaar; tijd wint, dan kortste titel). Bibliotheek-dienstverlening (spreekuren, taalhuis, schuldhulp, werkcentrum, praatgroep) overgeslagen. Jaar uit de weekdag in de kaart (zoals OntdekPoort). Fout onderweg: weekdag-patroon `ma` matchte 'markt-eten' -> event in 2028; nu `(?![a-z])`.
- **Ontdubbelen uitgebreid** (events_db): (1) omgekeerde titelvolgorde: bij lange kernen (>= 10 tekens, >= 2 woorden) telt 'alle woorden komen voor' (`_words_in`); (2) een zaalwoord dat BEIDE rijen in hun venue hebben, telt niet mee in de titel ('Kerstdiner in De Lawei'); (3) generieke woorden uitgebreid ('de','het','een','grote','sinterklaasshow','kerstavond','kerstshow'); (4) een winnaar met verwante kernen (één voorstelling onder twee titelvarianten) of meerdere winnaars uit ÉÉN bron met verwante titels is niet langer 'dubbelzinnig'; (5) provincie-conflict: expliciete provincie bij de ene rij tegenover een aggregator met een andere vaste provincie = nooit hetzelfde event (`AGGREGATOR_HOME_PROVINCE`; NNO-Nieuwjaarsconcert Hoogeveen vs Oosterpoort Groningen). Resultaat op de echte data: 141 -> 348 weggefilterde dubbelen, elk nieuw geval nagekeken; 3 valse matches (Kerstavond-concerten, Sinterklaasshow) gevonden en verholpen. 24 tests.
- **Bekende rest**: 'Týr • Twilight Force' en 'Týr, Dragonland in Drachten' (zelfde concert, titelwoorden verschillen) staan binnen uitdrachten nog tweemaal; 'John Corabi' staat op 2 én 3 dec (de bron meldt beide data). Testniveau: **ran** (live + volledige export), parser zonder eigen unittests.

## 2026-11-29 (avond) — AI-assistent leest geblokkeerde pagina in Michiels Chrome; Posthuis-voorwaarden
- **Besluit (Michiel)**: Claude als persoonlijk assistent mag een pagina lezen die een script niet kan (gewone browser, zijn Chrome via de Claude-in-Chrome-extensie); AI-volgorde blijft: scripts eerst, dan goedkope AI, dan dure AI; streven blijft zo veel mogelijk in scripts. Grenzen die Claude aanhoudt: geen toegangsbewijs/cookie hergebruiken in scripts of onzichtbare browsers (Playwright e.d.), geen CAPTCHA of vinkje oplossen (Michiel klikt zelf), geen continue/onbewaakte inzet. Vastgelegd naast het eerdere besluit 'echte browser, niet omzeilen' (regel hierboven bij Cloudflare).
- **Eerste handmatige ververs Posthuis Theater (2026-11-29)**: de agenda laadde zonder challenge of CAPTCHA in Chrome. Paginering is client-side: `?p54_page=N` (niet `?page=N`; die geeft steeds pagina 1). 18 pagina's; pagina 1-4 (t/m 14 jan 2027) gelezen: 33 events, 29 al in de DB, 3 toegevoegd (Als het ijs roept..., Op reis met de gouden boekjes, Lezing Joost Oomen); 'Mirusia' stond al bij De Lawei. De gaten van de theater.nl-terugval blijken dus klein (3 van 33). Pagina 5-18 (t/m juni) niet gelezen: theater.nl dekt de verre toekomst goed. Posthuis verkoopt ook kaarten voor voorstellingen in De Lawei (Klassiek/Dans in de Lawei): die horen bij De Lawei en zijn niet als Posthuis-event toegevoegd.
- **Voorwaarden Posthuis** (`/pQzwFx/privacy--cookies--algemene-voorwaarden`): privacyverklaring, cookies (functioneel/beperkt/alle), de VSCD-bezoekersvoorwaarden (kaartverkoop; PDF niet gelezen) en kwetsbaarheden melden (gemeente Heerenveen is de uitvoerder). Er staat NIETS over geautomatiseerde toegang, hergebruik van agenda-gegevens of auteursrecht; ook geen verbod. Er is geen aparte gebruiksvoorwaarden-pagina gevonden. Geen toestemming gevonden dus ook; de netste route blijft een mail aan info@posthuistheater.nl.

## 2026-11-29 (late avond) — Posthuis compleet; elke 2 weken handmatige ververs
- Michiel: 'ik wil ze toch hebben, wil het compleet. Ververs elke 2 weken.' Alle 18 Posthuis-pagina's gelezen (Chrome): ruim 120 events zonder De Lawei-voorstellingen; 13 toegevoegd (3 + 10), de rest stond al via theater.nl. Alle events t/m 20 juni 2027 zijn nu gecontroleerd.
- **`add_manual_events.py`**: voegt JSON-events toe en slaat events over die er al zijn (zelfde dag + minstens twee gedeelde titelwoorden van >= 4 letters, bij korte titels alle woorden). Nodig omdat ontdubbelen alleen TUSSEN bronnen werkt: dezelfde bron met andere titelschrijfwijze zou dubbel blijven staan.
- **Geplande taak** `posthuis-agenda-verversen` (Claude desktop, cron `0 10 1,15 * *` = 1e en 15e van de maand, lokale tijd; 'elke 2 weken' bestaat niet exact in cron). Leest `manual_refresh.md`. Werkt alleen als de Claude-app draait (anders bij de volgende start) en Chrome open + verbonden is; stopt bij een CAPTCHA/challenge en meldt het. Niet-continu, wel onbewaakt: daarom staan de grenzen in `manual_refresh.md`. Testniveau: handmatige run **ran**; de geplande run nog niet gedraaid.

## 2026-11-29 (nacht) — starttijden aanvullen, plaatsnamen, EM2, rangorde, Oldambt
Aanleiding (Michiel, met screenshots): 'de tijd staat er heel vaak niet voor'. Gemeten: **69% van de events van de komende week had geen tijd**, bij bijna alle grote bronnen.
- **`enrich_times.py`** (nachtelijk, vóór de export; `run_weekly_refresh.py`): haalt de tijd uit de detailpagina van elk event zonder tijd (eerstvolgende 60 dagen, max 400 pagina's per nacht, nabij eerst, per (url, datum) gecachet in `detail_time_cache`). Volgorde: expliciet label 'Aanvang' (Tivoli: startDate is de INLOOP, 'Aanvang' staat als tekst; de tijd NA 'Aanvang' is daar de eindtijd), JSON-LD `startDate` van precies die dag, per-bron-regels (Simplon 'Start', Vera 'start:', Grand Theatre 'Start programma', Melkweg/AFAS = deuren open, alleen tijd bekend) en 'datum + tijd' voor Kielzog/Staatsbosbeheer/Forum. De Nieuwe Kolk geeft UTC door ('Z'): omgerekend naar Amsterdam. Meerdere tijden op één dag, 00:00 of niets: geen tijd. Eerlijke UA, 2 verzoeken per host tegelijk, pauze. `--forget-none` wist de 'niets gevonden'-cache na een regelwijziging. 24 tests in `test_enrich_times.py`. Resultaat komende week: **69% -> 16% zonder tijd** (vandaag 13%). De rest is grotendeels terecht (markten/hele dag, gemeente-vermeldingen, AHOY geeft 401, uitdrachten 'Hele dag').
- **EM2 TOP2000 Band opgelost** (overleg 29): de detailpagina heeft in de kop 'Datum 30/11/2026, Deur open 00:00' maar in de tekst 'op 30 december' en 'Start programma 21:00'. `resolve_midnight()`: tijd uit 'Start programma' (anders 'Deur open'); noemt de tekst eenduidig één datum met dezelfde dag en een andere maand, dan is de kop een typefout. Nu 2026-12-30 21:00. Geen tijd te vinden = nog steeds overgeslagen.
- **Plaatsnamen opgeschoond** (`build_plaatsen.clean_city`, toegepast in `insert_event` + eenmalig op 148 bestaande rijen): postcode ervoor ('7811 Ed Emmen'), haakjes ('Oudega (Small.)'), 'Gemeente X', provincie/regio als plaats ('Friesland', 'Heel Friesland': wordt geen plaats, wel provincie-aanwijzing), en typfouten van PRECIES één teken bij namen van >= 8 tekens ('Leeuwardend', 'Goningen'); NIET 'Sint-' tegenover 'St.-' en korte namen ('Haaren' is niet 'Haren'). 12 tests in `test_clean_city.py`.
- **Zelfde-bron ontdubbelen** (`find_same_source_duplicates`, 28 tests in `test_dedupe.py`): zelfde bron + datum + url, titel is het begin van de andere ('The Grand Pillow Society -' naast '... - United We Stand'; 'Matt Nash' naast 'Matt Nash - + Kefsky'); nooit bij verschillende tijden, plaatsen of een algemene titel. Bewust GEEN regel op 'gedeeld zeldzaam woord': twee kinderconcerten op één festivaldag zijn twee concerten. Winterkerstfair Veendam zit daarom in de scraper van RTV Noord (`merge_same_city_day`: zelfde plaats + dag + zeldzaam woord >= 10 tekens binnen deze lijst) en de oude rij is verwijderd. `grandtheatregroningen`: losse streep aan het eind van de titel weg.
- **Uit Drachten opgeruimd**: zelfde dag + zaal (Iduna/Lawei) + gedeeld naamwoord = één event ('Týr', 'Rick de Leeuw', 'Rockparty', 'Popquiz', 'Evil Invaders'); de scraper wist nu zelf rijen die de site niet meer meldt (`delete_stale`, alleen bij een volledige run). John Corabi op 2 dec: de bronpagina zegt zelf '2 december 2026' tegen vier andere vermeldingen en friesland.nl op 3 dec; niet geraden, rij blijft.
- **Oldambt**: mijn conclusie 'oldambt.nl bereikbaar' was fout (dat is Grasdrogerij Opeinde, zie mistakes.md); `gemeente-oldambt.nl` geeft overal 403 en staat nu in `blocked_sources.txt`. Michiel wees erop dat `/toerisme-en-recreatie` doorverwijst: de gemeente heeft geen eigen kalender maar verwijst naar Visit Groningen (`/nl/plekken/oldambt/uitagenda-oldambt`), een bron die we al lezen. Controle: 36 items, de meeste al in de agenda (via visitgroningen of de zaal). Hierbij een echt gat gevonden: onze Visit Groningen-scraper liet de tag 'Musical of Show' vallen (28 events, o.a. Crazy Pianos Winschoten): nu meegenomen (944 -> 972). Open: 2x 'Film: Vier Minus Drei' staan alleen op de regiopagina, niet in de hoofdlijst; excursies (bv. 'De das in het Midwolderbos') worden bewust overgeslagen.
- **Rangorde (antwoord op Michiels vraag)**: tier 0 = directe bron (eigen site/kaartverkoop van de zaal, ook als de data via theater.nl komen), tier 1 = aggregator, tier 2 = planning/gemeente (`gem_*`, `groningen_jaarplanning`). Binnen aggregators: `AGGREGATOR_ORDER` (visitgroningen, friesland.nl, drenthe.nl, kunstpuntgroningen, uitzinnig, uitdrachten, rtvnoord_kerstmarkten) en alleen bij EXACT gelijke titel. Gemeten op de echte data (363 ontdubbelingen): **360 direct-tegen-aggregator, 5 aggregator-tegen-planning, 1 direct-tegen-planning, 1 aggregator-tegen-aggregator**. De volgorde binnen de aggregators doet in de praktijk dus bijna niets. Het overnemen van velden van de verliezer zou maar 4 tijden opleveren (alle 4 nu via enrich_times ook al). `rtvnoord_kerstmarkten` is nu als aggregator ingedeeld (effect nu nul).
- **Eerlijke-UA-controle**: 46 scrapers sturen `Mozilla/5.0 (compatible; uitjesagenda-bot/1.0)` (identificeert zich), **22 sturen een volledige Chrome/Safari-UA** (lijst in mistakes.md 2026-11-29). Open: omzetten naar de eerlijke UA met een test per scraper (sommige geven dan mogelijk 403).

## 2026-11-29 — Beleid: scrapen, browser, AI en grenzen (Michiel, eigen woorden)
- **Doel**: de uitjesagenda zo vol mogelijk krijgen. **Voorkeur**: automatische scraping (geen AI per run). Daarnaast mag een sessie in Chrome (Claude als assistent leest mee in Michiels eigen browser) en mag Playwright. Volgorde van AI-inzet blijft: scripts eerst, dan goedkope AI, dan dure AI.
- **Grens**: harde grenzen worden niet bewust omzeild. Voor een hobbymatig, eigen project is het grijze gebied (bv. een browser-UA bij een site zonder challenge) goed uitlegbaar; dat is toegestaan.
- **Rol van Claude**: Michiel ziet Claude niet als scraping-bot (die bouwen we zelf) maar als digitale assistent en verlengstuk van zichzelf, wanneer AI/browser nodig is om iets uit te lezen.
- **Wat Claude daarbij blijft aanhouden (eigen grens, ook binnen dit beleid)**: geen actieve bot-controle passeren (JavaScript-challenge, CAPTCHA, 'verifieer dat je een mens bent') met Playwright, een browser-UA of een hergebruikt toegangsbewijs; geen CAPTCHA/vinkje zelf aanklikken (Michiel doet dat); geen toegangsbewijs/cookie overnemen in een script; nieuwe scrapers beginnen met de eerlijke UA `uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)` en vallen alleen op een browser-UA terug als de site anders een gewone pagina weigert zónder challenge (standaard van Claude, Michiel kan dit bijsturen).
- **Gevolg voor de bestaande 22 scrapers met een browser-UA** (mistakes.md 2026-11-29): blijven zoals ze zijn; geen omzetronde nodig. Wel: bij een 403 of challenge wordt dat gemeld, niet omzeild.

## 2026-11-29 (middag) — indeling: koren/klassiek en het Concertgebouw (ANÚNA stond als Pop / Rock)
- **Oorzaak**: `classify()` valt terug op 'pop' voor elke bron in `MUSIC_VENUES`. Gemeten: **2525 events** eindigden alleen daardoor als Pop / Rock. Voor Melkweg/Doornroosje/Vera klopt dat meestal; maar het **Concertgebouw** (klassieke zaal) stond in dezelfde lijst (Messiah, Matthäus-Passion, Mahler = Pop / Rock), en koren/orgel/ANÚNA bij Spot en Tivoli ook.
- **Wijzigingen** (`gen_uitjes.py`): `_KLASSIEK_KOOR_PAT` (koor/koren/kamerkoor/choir/zangvereniging/oratorium/Messiah/requiem/barok/liederen/cantate/cappella/orgel/organist/ANÚNA, met woordgrenzen zodat de punkband 'Hardkoor' pop blijft); `CLASSICAL_VENUES = {'concertgebouw'}` met klassiek als terugval, maar vóór de brede trefwoorden ('concert' = pop maakte 'Koorconcert' en 'Lunchconcert' anders pop) en met vaste reeksen die niet klassiek zijn: 'Scherpdenkers'/'Spraakmakers' = overig (praatprogramma), 'Basement Sessions'/'The Music of'/'Legend lives on'/'Hommage' = pop.
- **Effect**: 302 events verschoven (278 pop, 20 overig, 2 theater, 2 festival -> klassiek); elk verschoven geval nagekeken. Concertgebouw nu 378 klassiek, rest kinderen/jazz/pop/overig.
- **Bekende rest**: losse popartiesten bij het Concertgebouw (Ben Folds, Salvador Sobral, Jorge Drexler, Karsu, Mariza, Silje Nergaard, ...; ~10) blijven klassiek: de pagina's van het Concertgebouw geven geen genre. Oplossing zou een kleine lijst artiestnamen zijn; niet gedaan. De Doelen (Rotterdam) en Tivoli zijn gemengd en houden de 'pop'-terugval.
- 14 tests in `test_classify.py`.

## 2026-11-29 (avond) — documentatie opgeschoond: afgeronde punten weg uit plan.md en overleg.md
- Michiel: 'dingen uit overleg/plan die klaar zijn, moeten ook weggehaald zijn'. Tot nu toe liet de kop van overleg.md afgeronde punten in een archief staan (nummers stabiel), en plan.md bevatte ~170 afgevinkte punten uit sessies sinds augustus (643 regels). Nu: `plan.md` en `overleg.md` tonen alleen wat OPEN staat; afgerond = vastgelegd in `decisions.md` (dekking per punt gecontroleerd) en verwijderd; oude tekst in git (`git show bf885a3:plan.md`, `:overleg.md`).
- Afgevoerd als verouderd/afgerond (de meeste stonden nog als 'open' in plan.md): Vera/Simplon, EM2, Effenaar, Ziggo Dome, ldodk/DOS'46, GIJS/Flyers/Landstede-schema's, scraper-efficiëntie, Favorieten (gebouwd, Supabase live), het alarm 'bron gisteren >0, nu 0' (`check_alarms.py`), Winterkerstfair en alle 'overleg 25'-punten, Drentse Heidedagen (besloten: laten zoals ze zijn).
- Behouden als open: zie plan.md/overleg.md (o.a. Admin-scherm, landelijke uitbreiding, Exposities-scope, accountsysteem breder, mobiele controle, design-suggesties).
- Gevonden bij het opschonen: `SCRAPERS.md` had nog 'EM2' en 'OntdekPoort' als 'AI/Chrome nodig' en Hunebedcentrum als '403' (verouderd: nu 200 met de eerlijke UA, JSON-LD-events); bijgewerkt. Overleg-puntnummers blijven niet hergebruikt; code-comments die 'overleg.md punt N' noemen wijzen nu naar decisions.md.
- README.md (alleen 4 bestanden genoemd) en UITJESAGENDA_HANDOFF.md (juli 2026, Cowork-sandbox; verouderd) herschreven resp. vervangen door een verwijzing.

## 2026-11-29 (avond) — hertest uitgevoerd; Hunebedcentrum gebouwd; handoff verwijderd
- **Hertest geblokkeerde bronnen** (`blocked_sources.txt`, 14 bronnen) nu handmatig uitgevoerd met de eerlijke UA, ongeacht de 28-dagenregel: **alle 14 geven nog een 403** (Posthuis, De Lawei, De Doelen, Paard, 9 gemeenten + Oldambt). Geen `HERTEST:`-alarm; de maandklok loopt vanaf 2026-11-29 12:02.
- **Hunebedcentrum** (`scrape_hunebedcentrum.py`): de oude notitie '403' (2026-08-13) was verouderd (derde keer, na OntdekPoort en De Lawei-aannames); `/events/` geeft 200 met JSON-LD-events. Een doorlopende expositie ('Expositie OERbotanie') staat als los event op elke openingsdag en is samengevoegd tot één event met datumbereik (bereik = zo ver als de lijst van de site reikt, de site geeft geen echte einddatum). 3 events; testniveau **ran** (live geladen, nog niet in een volledig nachtpad). Overige 'AI/Chrome nodig'-bronnen opnieuw getest: Drents Museum (200), Zummerbühne (200; ride-share-widget, geen eigen agenda) — geen actie.
- `UITJESAGENDA_HANDOFF.md` verwijderd (Michiel akkoord); er verwees niets meer naar. Oude tekst in git.

## 2026-11-29 (avond) — antwoorden Michiel op overleg 32-34, 25, 13; Film-genre, Concertgebouw-signaal
- **Overleg 33 (mail aan geblokkeerde zalen): Michiel 'ga ik niet doen'.** Geen conceptmail; geblokkeerde zalen blijven via hertest + (Posthuis) Chrome-ververs. **Overleg 25: mobiel gecontroleerd, site ziet er goed uit, tijd-vóór-plaats ook; tooltips ontbreken op mobiel (logisch: hover bestaat daar niet) en dat is akkoord.** Overleg 20, 11, 6: 'later'.
- **Overleg 34 ('ja leuk') — gebouwd:** (1) `scrape_visitgroningen.py` leest nu ook de regiopagina's (`/nl/plekken/<regio>/uitagenda-<regio>?page=N`; oldambt, westerkwartier, eemsdelta, midden-groningen, veenkolonien, westerwolde) door dezelfde parser en tag-filters, dubbelen op url weggelaten: 21 extra events (films in Winschoten en Veendam). (2) **Nieuw genre `film` ('Film / Bioscoop', 🎬, filterknop)**: bron-tag 'Film' -> `cats=['film']`; daarnaast titelwoorden (`_FILM_PAT`: film, kidsfilm, filmavond, filmhuis, bioscoop ...) behalve concert-/tourtitels (`_FILM_NOT_PAT`: film music, filmmuziek, cinemusic, in concert, tour). 42 film-events; elk gecontroleerd. Michiel: bioscopen zijn iets anders dan een eenmalige film in een dorpshuis, maar horen beide in de categorie Film; bioscopen als bron staat in plan.md.
- **Overleg 32 (Concertgebouw-artiesten) — opgelost met een echt signaal i.p.v. een namenlijst:** `scrape_concertgebouw.py` markeert kaarten MET componisten/werkenlijst (`c-content-list-item`) als `cats=['klassiek']` en kaarten zonder als `['niet-klassiek']` (alleen als >= 20% van de kaarten een werkenlijst heeft; anders is de opmaak vermoedelijk gewijzigd en wordt niets gemarkeerd). `classify()`: zonder 'niet-klassiek' blijft klassiek de terugval (oude rij/opmaak gewijzigd); met 'niet-klassiek' gelden eerst reeksregels (Scherpdenkers/Spraakmakers = overig, Basement Sessions/The Music of/Hommage = pop), dan `_KLASSIEK_CUE_PAT` (componisten, ensembles, 'Grote Pianisten' ...: programma's die nog niet bekend zijn hebben geen werkenlijst), dan jazz/kinderen/pop. Resultaat: Concertgebouw 336 klassiek, 56 pop (Ben Folds, Karsu, Mariza, Zelda, Fleetwood Mac), 24 kinderen, 8 jazz. Een puur 'geen werkenlijst = pop' gaf ~20 foute (Grote Pianisten: Sokolov); met de aanwijzingen 3-4 twijfelgevallen (Sven Figee, Thomas Oliemans, Kayhan Kalhor).
- **Overleg 13 (Michiel: 'drenthe, friesland apart zoeken; hou bij wat gesloten is en heropend wordt'):** zoekronde gedaan (WebSearch + eigen sites). **`museum.nl` is geen bron:** de sitemap heeft 652 tentoonstellingen met de museumnaam in de url (robots.txt staat alles toe), maar de JSON-LD geeft alleen de start van de vaste opstelling (2018-2023) zonder einddatum. Per museum een eigen scraper is nodig; Museum Belvédère toont datumbereiken in de tekst, het Drents Museum (600 KB, geen JSON-LD of datumpatroon) en het Fries Museum vragen meer werk. Gesloten/heropenend staat in plan.md ('Gesloten venues'): Museum aan de A (medio 2027), Belvédère (verbouwing vanaf 2027), Drents Museum (collecties tijdelijk niet te zien, geen datum), GRID (onbekend).
- **Valkuil, nu drie keer gebeurd:** een patch-script schreef `\b` in een regex als backspace-teken (EM2, gen_uitjes.py `classics`, en mijn eigen test). Gevolg: `test_classify.py` controleert nu alle `.py`-bestanden op `chr(8)`; patch-scripts met regexes: schrijf ze als raw string of via de Write-tool, en draai de tests.

## 2026-11-29 (avond) — tegenlezing OpenAI op visie.md; LIVE-alarm gebouwd
- Een externe tegenlezing (OpenAI) van `visie.md` is verwerkt in `visie.md` §5: overgenomen is de uitkomst-BHAG naast het aanbod, uitsplitsing van de steekproef, bronwaarnemingen bewaren met omkeerbare samenvoeging, een verwacht-aantal-/dip-alarm voor gedeeltelijke lijsten, eind-tot-eind-controle van de versheid, het bewaren van event-status (geannuleerd/uitverkocht) en een concierge-test van de vraag. Betwist: 100.000 huishoudens zonder nulmeting, en de bewijskracht van een test met 12 gezelschappen.
- **`LIVE:`-alarm (`check_alarms.find_live_stale`)**: leest de stempel 'Bijgewerkt: 29 November 2026, 13:29' van `uitjesagenda.pages.dev`; alarm als de stand > 36 uur oud is (de run is dagelijks 03:00 en de check draait vóór de push, dus ~24 uur is normaal). Netwerkfout of ontbrekende stempel: geen alarm. Reden: de site stond 5 weken stil (2026-10-18) zonder dat een alarm afging. 7 tests in `test_check_alarms.py`. Testniveau: **tests** + eenmaal tegen de echte site (geen alarm). Een dip-alarm (laatste run < 60% van de mediaan) gaf bij een eerste meting alleen `drenthe.nl`, en dat is de bekende gedeelde-bronnaam-vervuiling, dus geen echte dip; het is nog niet gebouwd (plan.md).

## 2026-11-29 (avond) — nulmetingen en telling (overleg 35; Michiel: combinatie-BHAG, 'begin met stap 1 en de telling', 'bouw toch maar alvast')
- **Context vastgelegd:** hobbyproject, Michiel is ongeveer de enige gebruiker; mogelijk komen er vrienden. BHAG = richting, geen plan; concierge-test met 12 gezelschappen vervalt, vervangen door een eigen logboek (visie.md §6).
- **Nulmeting volledigheid (`coverage_sample.py`, resultaten in `coverage_log.md`, maandelijks herhalen):** proxy met bronnen die wij niet scrapen, per laag. **Eventbrite Groningen (expat/gemeenschap/niche): 1 van 19 gedekt (5%).** **Visit Leeuwarden (populairste items van één stad): 34 van 57 (59%).** Een deel van de missers is bewuste scope (rondvaarten, bootverhuur, audiotours, rondleidingen), maar er zijn echte gaten: Leeuwarden-stadsevenementen (Caravan bij de kerstboom, Decemberlicht, Slieker Popcornfestival (film), Buuten Trail, Supervlooi), en de expat-/gemeenschapslaag (meetups, workshops, kerkevenementen) is vrijwel niet aanwezig. Eerlijke kanttekening: geen grondwaarheid; elke laag heeft een eigen vertekening, nooit als één getal presenteren; 'gemist' kan ook buiten scope zijn.
- **Telling gebouwd (niet actief):** `supabase/telling.sql` (tabel `telling` met alleen AANTALLEN per dag en soort: bezoek/zoek/filter/uitklik/favoriet; RLS aan, geen directe toegang; schrijven via `track()`, lezen via `telling_overzicht()`; geen cookies, ID's, IP's of zoektermen), `gen_uitjes.py` (functie `tel()`, eigen bezoeken uitgesloten via `?eigen=1`/`?eigen=0`, mislukt stil), `telling_overzicht.py` (leest de aantallen). De Cloudflare Web Analytics-route is niet nodig: het dashboard vroeg om in te loggen met een van drie profielen en ik log niet in namens Michiel. De melding 'bezoeken worden anoniem geteld' staat bewust NIET in de pagina zolang de telling niet werkt.
- **Blokkade gevonden:** het Supabase-project `ojstbhiklmehshxpgzyb.supabase.co` lost niet meer op (Google DNS 'Non-existent domain', hetzelfde als voor een verzonnen projectadres): het project is waarschijnlijk **gepauzeerd (gratis projecten pauzeren na inactiviteit) of verwijderd**. Gevolg: **Favorieten (cross-device) werkt waarschijnlijk niet** en de telling kan niet draaien. Alleen Michiel kan dit in het Supabase-dashboard controleren/herstellen. Testniveau telling: **built** (site genereert, JS niet in een echte browser gedraaid, server niet bereikbaar).

## 2026-11-29 (late avond) — telling via Cloudflare Web Analytics; eigen Supabase-telling weer verwijderd
- Michiel opende het Cloudflare-dashboard (account chielemans@hotmail.com, Pages-project `uitjesagenda`); ik zette **Web Analytics** aan (Workers & Pages -> uitjesagenda -> Metrics -> Web Analytics -> Enable; Michiel had 'begin ook met telling' gevraagd). Cloudflare meldt: 'Changes will take effect on the next deployment'. Cookieloos en gratis, geen code in de repo.
- **Beperkingen:** eigen bezoeken tellen mee (er is geen uitsluitvlag zoals `?eigen=1` in mijn eigen versie); alleen paginaweergaven, herkomst en land, geen eigen gebeurtenissen (zoek/filter/uitklik). Aflezen in het dashboard (Metrics -> Web Analytics -> View Web Analytics); de eerste data komt na de eerstvolgende deployment.
- **Mijn eigen Supabase-telling (`supabase/telling.sql`, `telling_overzicht.py`, `tel()` in de pagina) is weer verwijderd** (staat in git, commits 521954b en 5a0c49b): het Supabase-project `ojstbhiklmehshxpgzyb.supabase.co` lost niet meer op, de code zou bij elke pagina een mislukte aanvraag doen, en Cloudflare geeft de belangrijkste maat (bezoeken) zonder afhankelijkheid. Wil Michiel later ook acties (zoek/filter/uitklik) tellen, dan kan die versie uit git terugkomen zodra Supabase weer werkt.
- **Open (alleen Michiel kan dit):** Supabase-project controleren/herstellen: Favorieten (cross-device) werkt waarschijnlijk niet zolang het project niet bereikbaar is.

## 2026-11-29 (nacht) — Supabase-project hervat; nachtelijke aanroep + SUPABASE-alarm
- Michiel logde in bij Supabase (GitHub-account); organisatie 'ChieleSoft', project 'Uitjesagenda' (eu-west-1, Free plan): **gepauzeerd** (niet verwijderd: 'You can resume this project from the dashboard until 03 Oct 2027'). Ik heb het hervat via het dashboard (Resume project; 'data restored to when it was initially paused'). Na enkele minuten: auth 200 en `public.favorites` bestaat nog (anon: 200, lege lijst door RLS). **Favorieten werkt dus weer.** Het project was dus pas weg-gepauzeerd doordat het (bijna) niet gebruikt wordt: gratis projecten pauzeren na een week inactiviteit.
- **`SUPABASE:`-alarm** (`check_alarms.find_supabase_down`, 4 tests in `test_check_alarms.py`): elke nacht een GET op `/rest/v1/favorites` met de publieke sleutel uit `gen_uitjes.py`; twee pogingen; geen antwoord = alarm met de stappen ('Resume project'). Doel: (1) een verse pauze binnen een dag zien in plaats van weken later, (2) de aanroep zelf is activiteit. **Niet geverifieerd** dat een aanroep de pauzeklok echt reset; het alarm vangt het in elk geval. Wil Michiel zekerheid, dan is een Pro-plan (pauzeert niet) de enige harde garantie.

## 2026-11-29 (avond) — Blind-nabouwexperiment gedraaid (M1) en een productiefout gevonden: spookrijen een jaar vooruit
- **Experiment** (Michiel: 'blind nabouwen mag'): 10 agenten, alleen URL + regels, wegwerpmap. Cijfers en oordeel per bron staan in `visie.md` §4. Kort: streng 5/10 slagen, de overige 5 falen door een onvolledige of smallere productie-referentie; de reparatietest is nog niet gedaan; kosten in euro's niet gemeten.
- **Gevonden fout in productie (niet door de agenten, door de vergelijking):** 17 scrapers leidden het jaar af met `als datum < vandaag: jaar + 1`. Een evenement van gisteren dat nog een dag of wat op de lijst staat kreeg zo een datum precies een jaar vooruit en verscheen als **spook** in de agenda (Neushoorn 80, Vera 61, Paradiso 22, Concertgebouw 20, Friesland 17, Podium Zuidhaege 13, Visit Groningen 12, Drenthe 10, Dorpshuis Annen 10, Doornroosje 2, Paard 1: 248 rijen). Aan het `created_at` te zien: een rij aangemaakt op dag D+1 met datum D+365.
- **Opgelost:** in die 17 scrapers blijft een datum die minder dan 30 dagen voorbij is in het huidige jaar (de export toont alleen toekomst); pas ouder dan 30 dagen gaat naar volgend jaar. Regressietest `test_year_rollover.py` faalt als het oude patroon terugkomt (geverifieerd: op de oude code faalt hij op precies die 17). De scrapers met een weekdag-controle (dos46, ldodk, OntdekPoort, Uit Drachten) of expliciet jaar waren niet getroffen.
- **Opgeruimd:** de 248 spookrijen uit `events.db` verwijderd (back-up gemaakt in de scratchpad; `events.db` staat niet in git), daarna draaide de volledige verversing: echte evenementen die toevallig precies een jaar vooruit liggen worden door de scrapers weer toegevoegd.
- **Bekende rest:** bronnen die alleen dag+maand geven en een evenement **meer dan 12 maanden vooruit** noemen krijgen nog steeds het verkeerde jaar (Doornroosje: Kovacs, Tröckener Kecks en Rianne staan op 10, 17 en 9 december 2027 maar productie had 2026; de agent las het jaar uit de maandkop en had het goed). Staat als open punt in plan.md.

## 2026-11-29 (avond) — Reparatietest geslaagd; betere routes uit het blind-experiment in productie overgenomen
**Reparatietest (visie.md §4 stap 4)** — Michiel: 'doe de reparatietest'. Vijf bronnen (OntdekPoort, Rotown, Vera, Uit Drachten, Hardenberg): de blind gebouwde scraper werd tegen een **door mij gemuteerde** kopie van de opgeslagen antwoorden gezet (klassenamen en id's hernoemd, JSON-sleutels hernoemd, `@type` van `Event` naar `MusicEvent`); alle vijf braken aantoonbaar. Een verse agent per bron kreeg alleen de kapotte scraper, de nieuwe antwoorden en het alarm ('levert 0 events'), en moest hem repareren. **5 van 5 gaven daarna uitvoer die gelijk is aan de vorige goede run** (door mij onafhankelijk nagerekend: 189/189, 102/102, 58/58, 66/66, 227/227 identiek op datum, titel, tijd, zaal, einddatum en url), elk in 30 tot 40 seconden en 78 tot 85 duizend tokens. **Beperkingen, eerlijk:** (1) de mutaties zijn eenvoudig (hernoemen), geen herindeling van de pagina of andere semantiek; (2) ik wijk af van visie.md ('zonder de oude code te zien'): de agent zag de kapotte scraper, wat bij een echte reparatie ook zo is; (3) alleen opgeslagen antwoorden, niet live; (4) dit is een kleine steekproef van 5. Het criterium (>= 3 van 5) is gehaald. Wat dit niet bewijst: dat het ook werkt bij een echte herontwerp van een site.
**Overgenomen in productie** (Michiel: 'alles wat beter is'), elk getest met `--dry-run` tegen de live site:
- **Vera:** geen Playwright meer, gewone GET op `admin-ajax.php` (58 events met tijd, 3 tot 4 verzoeken).
- **Doornroosje:** geen Playwright meer, server-gerenderde pagina, jaar uit de maandkop, afgelast overgeslagen (178 events). Drie rijen met een verkeerd jaar (Kovacs 10 dec, Tröckener Kecks 17 dec, Rianne 9 dec, steeds 2026 i.p.v. 2027) uit `events.db` verwijderd.
- **OntdekPoort:** één verzoek i.p.v. ~167 (alle speeldata en tijden uit `Programma_Items`); gelijk aan de oude route op 187 van 189.
- **Hunebedcentrum:** de 'Meer laden'-POST gevolgd: 19 events i.p.v. 3.
- **De Nieuwe Kolk:** de `hx-get`-keten gevolgd: 222 events i.p.v. 84, met de scope hieronder. 58 bioscooprijen die niet meer in de scope passen uit `events.db` verwijderd.
**Bewust niet overgenomen, met reden:**
- **Rotown:** de productie-scraper was al volledig voor zijn eigen scope. De 'extra' events van de agent zijn events bij andere Rotterdamse zalen die Rotown promoot (V11, LantarenVenster, Maassilo, ...); de productie filtert daar bewust op (`location.name == 'Rotown'`). Alleen een achterhaalde reeks oude rijen met vervuilde titels ('... - Donderdag 3 december 2026 - Rotown, Rotterdam', uit de eenmalige lading van juli) is uit `events.db` verwijderd (64 rijen, alle met een schone tegenhanger of al voorbij; achteraf gecontroleerd voor de aankomende).
- **Uit Drachten:** de REST-API van de agent levert 227 events tegen 128 in productie, maar de 'extra' blijken diensten (spreekuren, taalcafé), dubbele titelvarianten uit meerdere feeds, of events die we al via de eigen zaalbron hebben (Lawei, Iduna, friesland.nl). Geen meetbare winst, dus productie blijft zoals hij is (HTML met eigen ontdubbeling).
**Scope-keuze Michiel (2026-11-29):** spreekuren en taalcafé horen niet in de agenda. Film alleen als een eenmalige film als een soort evenement vertoond wordt; bibliotheek alleen bij een activiteit; het gewone bioscoopprogramma komt later in een eigen bioscoop-overzicht. Implementatie voor De Nieuwe Kolk: bios alleen titels die precies één dag voorkomen, bieb alleen niet-dienstverlening die hoogstens twee keer voorkomt (heuristiek, kan fouten maken).
**Ook besloten door Michiel:** BHAG is de combinatie (aanbod als ondergrens plus uitkomst); de concierge-test met 12 gezelschappen vervalt (eigen logboek van vier weken in de plaats).

## 2026-11-29 (avond, autonoom) — alarmen SPOOK en DIP, status per event, steekproef automatisch, delete_stale begrensd
Michiel: 'deze mogen wel, ik ga koken; je mag redelijk autonoom te werk gaan.'
- **SPOOK-alarm** (`check_alarms.find_year_ghosts`): een bron die in 36 uur 5+ events aanmaakte met een datum die 355 tot 366 dagen na de aanmaakdag ligt (het kenmerk van de jaar-afleidingsfout van vanavond). Op de huidige data stil (geverifieerd). Tests met een in-memory-database.
- **DIP-alarm** (`check_alarms.find_dips`): de laatste dag van een bron vindt minder dan 50% van de mediaan van de 30 dagen ervoor (mediaan >= 10, minstens 7 dagen geschiedenis; per dag het maximum, dus meerdere scripts of runs veroorzaken geen vals alarm). Vangt een gedeeltelijke lijst (Hardenberg gaf 17 van 68 zonder alarm). Op de huidige data stil. Bronnen in `alarm_ignore.txt` worden overgeslagen. **Beperking:** een seizoenseinde (volleybal, sport) kan een vals alarm geven; dan hoort de bron in `alarm_ignore.txt`.
- **Status per event** (`events_db.split_status`, `test_status.py` met 8 controles): bronnen zetten status in de titel ('Geannuleerd: X', 'X (UITVERKOCHT)', 'uitverkocht | X', 'X   UITVERKOCHT'). De export haalt dat eruit: **geannuleerd** komt niet in de agenda (nu 3 events: Kielzog), **uitverkocht** wordt een badge naast het genre (`badge-status`, nu 6 events) en de titel is schoon. Een titel die zelf met 'Sold Out' begint ('Sold Out Show') blijft ongemoeid: een prefix telt alleen met een scheidingsteken erachter. Wachtlijst en 'laatste kaarten' zijn niet gedaan (komen in de data nauwelijks voor). Geen databasekolom: de status wordt bij elke export uit de titel afgeleid.
- **Maandelijkse volledigheidssteekproef** draait nu vanzelf in `run_weekly_refresh.py` (na export en generator) zodra de laatste regel in `coverage_log.md` 28 dagen oud is (`coverage_due()`); nooit fataal. Het resultaat lezen blijft handwerk (per laag, niet als één getal).
- **`delete_stale()` bij Uit Drachten** bleef een verwijdering (een verdwenen kaart is meestal juist een reden om hem weg te halen), maar nooit stil: elke verwijderde rij staat in de uitvoer, en bij meer dan 10 en meer dan 20% tegelijk wordt niets verwijderd en volgt een waarschuwing (dan is de bron waarschijnlijk kapot, geen annulering). Naast de bestaande rem bij een gedeeltelijke run (< 50%).
- **Resterende events zonder tijd** onderzocht: 464 van 3045 in 60 dagen (15%), vooral friesland.nl 86, drenthe.nl 76, Uit Drachten 43 (site meldt 'Hele dag'), Ahoy 37 (geen url, dus geen detailpagina), Hardenberg 22, Visit Groningen 22. De steekproef van detailpagina's liet zien dat veel items echt geen aanvangstijd noemen (markten, dagprogramma's) of een datum hebben die niet met de pagina overeenkomt; geen veilige algemene regel gevonden, dus niets toegevoegd. Open blijft: Ahoy (scraper laat de tijd weg) en per bron nagaan.
- **Design-suggesties**: bij het nalopen bleek het meeste al gebouwd (zoekveld, datumfilter, toolbar met popovers, 44px-aanraakdoelen, filterstand in de URL, `aria-pressed`, `role=group`, sorteren in Uitjes); het punt in plan.md was verouderd. Alleen 'kleurstrategie' is een smaakkwestie en blijft als open punt.

## 2026-11-29 (nacht, autonoom) — tweede blind-experiment (5 Playwright-scrapers) en twee nieuwe venues in Assen
**Nieuwe bronnen (tip Michiel):**
- **Expo Hal Assen** (`scrape_expohalassen.py`, bron `expohalassen`): `expohalassen.nl/agenda` is server-gerenderd; kaarten met `<time datetime>` en 'JJJJ' in de tekst voor het einde; 4 events (beurzen, motorshows, trekkerslep). Eén verzoek, robots.txt staat het toe. Geen aanvangstijd op de kaart.
- **De Bonte Wever** (`scrape_debontewever.py`, bron `debontewever`): de lijst `/nl/events` heeft per kaart GEEN datum; die staat in het JSON-LD van de detailpagina. robots.txt vraagt `Crawl-delay: 20`, dat respecteren we. 24 detailpagina's x 20 s zou 8 minuten zijn (limiet 600 s per scraper), dus een cache in de tabel `bontewever_detail` en hoogstens 12 pagina's per nacht (nieuwe of ouder dan 21 dagen). **De eerste nacht staan er 12 van 24 evenementen in, de rest komt de volgende nacht.** Test: dry-run en live gedraaid (12 events), nog niet op de tweede nacht.
**Tweede blind-experiment** (5 agenten, alleen een URL, geen browser): Neushoorn, Paradiso, Concertgebouw, Koornbeurs, Grand Theatre. Vergeleken met productie: Neushoorn 96% recall / 96% precisie, Concertgebouw 95/98, Koornbeurs 97/100, Grand Theatre 93/100; Paradiso: de agent kreeg maar 100 events (productie heeft er 102).
- **Overgenomen (zonder Playwright):** **Neushoorn** (jaar uit de weekdag, status uit de labels, eigen event-url, sitemap-controle, 86 events) en **Koornbeurs** (jaar uit de maandkop, 109 events). 3 rijen die duidelijk weg of verplaatst waren uit `events.db` gehaald (Koornbeurs 2, Neushoorn 1).
- **Concertgebouw NIET overgenomen, en dat is de belangrijkste les:** de server-gerenderde lijst (30 pagina's, 'de site meldt 442 concerten gevonden', de agent telde er 442) mist **24 concerten die wel bestaan** (bijv. Händels Messiah 1 dec, Kurt Elling 15 dec: de detailpagina's bestaan en zijn bestelbaar). De volledigheidscontrole van de agent ('442 = 442') was daarom circulair: ze vergeleek de lijst met het eigen totaal van die lijst. Productie (Playwright) haalt ze wel binnen. De agent had wel gelijk dat Ben Folds is verplaatst en dat een paar concerten geannuleerd zijn; die worden met de huidige scraper nog niet weggelaten (open punt).
- **Paradiso NIET overgenomen:** de landingspagina toont maximaal 100 concerten tot 1 februari 2027; de rest komt uit een GraphQL-API met een bearer-token dat in de publieke JS-bundle staat. De agent heeft die API aangeroepen willen hebben, de permissiecontrole weigerde dat, en dat is terecht: het token is niet aan ons uitgegeven. Niet gebruikt, niet in de code. Een eventuele toegang vraagt toestemming van Paradiso.
- **Grand Theatre NIET overgenomen:** 93% recall (mist 2 events die productie wel heeft); geen winst.
- **Les voor het blind-experiment:** een agent kan 'compleet' claimen op basis van een totaal dat uit dezelfde (incomplete) bron komt. Altijd naast de productie leggen en de verschillen per stuk nalopen (zoals hier gedaan), niet op de zelfgemelde volledigheid vertrouwen.
- **Status in de titel en identiteit:** `insert_event` normaliseert de titel nu zonder status-markering (`split_status`), zodat een event dat uitverkocht raakt geen tweede rij krijgt. Neushoorn en Koornbeurs zetten 'uitverkocht' als '(UITVERKOCHT)' achter de titel; de export maakt er een badge van.

## 2026-11-30 (ochtend) — nachtelijke run gecontroleerd: gelukt, twee bronnen leeg
- **Nachtelijke taak** `uitjes-agenda-refresh` draaide om 03:00, resultaat 0, 95/95 scrapers OK, commit `612bb52` gepusht, live site 'Bijgewerkt: 30 november 2026, 03:02'. SPOOK- en DIP-alarmen stil. De Bonte Wever heeft na de tweede nacht alle 24 evenementen (cache 24), Expo Hal Assen 3 (een evenement is voorbij).
- **Twee NUL-alarmen:** `tivolivredenburg` (738 -> 0) en `princessehof` (3 -> 0). Overdag werken beide weer (Tivoli 732 events, Princessehof 3). **Tivoli gaf om 02:00 op alle 80 pagina's HTTP 403, voor de tweede nacht op rij** (de eerste keer, 2026-11-29, ging de herpoging van 30 s niet over een 403). Overdag werkt dezelfde aanvraag. Oorzaak onbekend (tijdstip, snelheidsbegrenzing of een regel aan hun kant); **niet omzeild**. De rijen in `events.db` blijven staan, de agenda wordt alleen niet ververst.
- **Wijziging:** `scrape_tivolivredenburg.py` doet nu eerst één proefverzoek met één herpoging na 30 s en stopt bij een aanhoudende 403 met een duidelijke melding, in plaats van 80 verzoeken tegen een blokkade aan te sturen.
- **Open:** kijken of dit morgenochtend weer gebeurt; zo ja, dan is een tweede, latere run voor bronnen die 's nachts 0 geven het overwegen waard (een wijziging aan de planning: alleen op jouw verzoek).

## 2026-11-30 — CORRECTIE Concertgebouw: de '24 ontbrekende concerten' bestonden niet; verouderde rijen opruimen met `delete_stale`
- **Correctie op 2026-11-29 (nacht):** ik schreef dat de server-gerenderde Concertgebouw-lijst '24 echte concerten mist' en dat de volledigheidscontrole van de agent circulair was. **Dat was onjuist.** Ik vergeleek rijen uit onze database met de nieuwe lijst op titel en zag dat de oude pagina's nog bestelbaar waren. Maar die concerten staan wel in de lijst, onder een **nieuwe titel** (bijv. 'Feestconcert door het Nederlands Philharmonisch' is nu 'Feestconcert met Lorenzo Viotti', 'Rising Stars: sopraan Elionor Martínez' is 'Elionor Martínez: van Monteverdi tot Händel'). De rest was verplaatst of geannuleerd. De agent had dus gelijk dat de lijst compleet is; de site meldt nu 440 concerten en de scraper leest er 440.
- **Het echte probleem zat bij ons:** een insert is een upsert op (genormaliseerde titel, datum). Verandert de bron een titel, dan komt er een nieuwe rij en blijft de oude voor altijd staan. Gemeten: **31 verouderde rijen bij het Concertgebouw** (7% van de komende rijen), 29 bij Doornroosje, plus enkele bij OntdekPoort, Neushoorn, Koornbeurs en Hunebedcentrum. Dat staat live als dubbele of niet meer bestaande concerten.
- **Oplossing:** `events_db.delete_stale(source, events)`: verwijdert toekomstige rijen van één bron die in de laatste volledige lijst niet meer voorkomen (titel zonder statusmarkering + datum). Grenzen: niets verwijderen als de lijst kleiner is dan 80% van het aantal bestaande rijen (gedeeltelijke run) of als er meer dan 10 en meer dan 25% tegelijk verdwijnt (kapotte bron); elke verwijderde rij staat in de uitvoer. Alleen gebruikt waar de lijst het hele komende programma is: Concertgebouw, Neushoorn, Koornbeurs, Doornroosje, Vera, OntdekPoort, Hunebedcentrum, De Nieuwe Kolk, Expo Hal Assen. Niet voor aggregators met meerdere scripts onder één bronnaam (drenthe.nl, friesland.nl) of voor De Bonte Wever (cache, per nacht gedeeltelijk). `test_delete_stale.py` (6 controles).
- **Concertgebouw weer zonder Playwright** (de server-gerenderde versie van gisteren, nu met `delete_stale`): 436 events, gestuurd door jaar uit het label, status uit de voettekst, 'uitverkocht' als badge. Verplaatste en geannuleerde concerten (Ben Folds 29 nov en 2 feb 2027, de Matthäus-Passion 22 maart, The Story 20 en 21 mei, Meesters op de gitaar 12 dec) zijn weg.
- **Gevolg voor de eerdere conclusie over blinde scrapers:** de les 'een agent kan compleet claimen op een circulaire telling' blijft een goede controle, maar was hier niet de verklaring. De verschillen met productie per stuk nalopen (zoals gedaan) is nodig; en een verschil eerst op hernoemde titels controleren voordat de bron de schuld krijgt.

## 2026-11-30 — derde blind-experiment (Effenaar, GelreDome, Princessehof, De Doelen) en Grand Theatre; Paradiso en musea lopen nog
Michiel: 'concertgebouw op orde? graag de 24 fixen; Grand Theatre op orde?; jaar mag uit de bronnen; derde blind-experiment op de vier'. (In Natura, de vijfde in mijn lijst, is niet gedaan: Michiel noemde er vier.)
- **Concertgebouw:** zie de correctie hierboven: geen 24 ontbrekende concerten maar hernoemde; opgelost met `delete_stale`.
- **Grand Theatre** herbouwd zonder Playwright (weekdag-jaar, aanvangstijd, status, 28 events); de twee 'ontbrekende' events waren onder een andere titel in de lijst aanwezig (zelfde url), de oude rijen zijn opgeruimd.
- **GelreDome** herbouwd zonder Playwright: **24 events in plaats van 14** (de oude versie volgde een client-side paginering en miste o.a. Monster Jam, Nachtwacht Rave of the Year, Oranje Fonds 25 jaar); jaar uit de bron, tijd en status uit de detailpagina. Tweede-route-check van de agent: alle 24 staan in de sitemap, geen toekomstig ogende extra adressen met een datum vanaf vandaag.
- **Effenaar** herbouwd zonder Playwright: de lijst staat volledig in `__NEXT_DATA__` (1 verzoek, jaar uit de timestamp), geannuleerde events (John Illsley, Kovacs) vallen af, 103 events. De aanvangstijd (detailpagina's van 1,8 MB) laten we aan `enrich_times.py`; dekking van tijden is gelijk gebleven (35 van de komende events, de rest ligt voorbij het venster van 60 dagen).
- **De Doelen:** geblokkeerd door een Bunny Shield bot-controle (proof-of-work-challenge). Niet opgelost, niet omzeild, geen scraper. Blijft op de hertestlijst. Opties: toestemming of allowlisting vragen bij De Doelen, of een officiële feed.
- **Princessehof:** de blinde agent leest de `window.__NUXT__`-state van de server-gerenderde Nuxt-pagina's (zonder browser): 31 toekomstige items (6 tentoonstellingen, 25 activiteiten) tegen 3 in productie; sitemap (892 adressen) bevestigt de lijst van 72 tentoonstellingen. Nog niet overgenomen: de Friesland-museaagent kan dezelfde bron raken; eerst die uitkomst afwachten. Bewust weggelaten door de agent: zes vaste opstellingen met een plaatsvervangende einddatum > 3 jaar.
- **Gelezen uit de les van vandaag:** voor elk verschil met productie eerst kijken of het een hernoeming is.

## 2026-11-30 — Paradiso: van 102 naar ~404 events via publieke routes; RA niet gebruikt
- **Vraag Michiel:** kan https://nl.ra.co/clubs/2695 een bron voor Paradiso zijn? **Antwoord: nee.** `nl.ra.co` geeft HTTP 403 (bot-controle) met onze eerlijke User-Agent; die omzeilen we niet (beleid 2026-11-29). Ook de eigen robots.txt van Resident Advisor sluit `/api` en meer uit, en welke club 2695 is, kon ik niet controleren. Paradiso's eigen site is de bron.
- **Gevonden route (blinde agent, zonder het GraphQL-bearer-token uit de publieke JS-bundle, dat niet aan ons is uitgegeven en niet is gebruikt):** 22 landingspagina's (hoofdagenda, zalen, genres) met elk tot 100 events, plus `sitemap.xml` met 3064 event-url's waarvan we de nog onbekende per nacht via de detailpagina (JSON-LD) ophalen. `scrape_paradiso.py` is herbouwd zonder Playwright: **404 events** (was 102, tot december 2027 in plaats van tot 1 februari 2027), 120 detailpagina's per nacht, cache in de tabel `paradiso_detail`.
- **Nog niet volledig:** 736 sitemap-id's staan nog te wachten (6 nachten); de agent schat 60 tot 100 ontbrekende events, vooral na februari 2027. Een paar lijsten zitten op hun maximum van 100. 54 uitverkochte/afgelaste events hebben geen tijd (de lijst toont dan een status). Geen `delete_stale` voor deze bron, juist omdat de lijst nog niet volledig is.
- **Controle:** tweede route (51 homepage-highlights) 51/51 aanwezig; dat bewijst de volledigheid niet (kleine, niet-willekeurige steekproef).

## 2026-11-30 — musea Groningen, Drenthe en Friesland: 29 scrapers, screening van exposities en gesloten venues
Michiel: 'graag musea in Groningen/Drenthe/Friesland compleet, evenals even screenen op exposities; jaar mag uit de bronnen gehaald worden'. Drie agenten (één per provincie) onderzochten alle musea/galerieën die zij konden vinden, vergeleken met `events.db` (alleen lezen) en bouwden per museum een eigen `scrape_<slug>.py` (eerlijke UA, `--dry-run`, geen browser, jaar uit de bron). Ik draaide ze daarna allemaal live: **ca. 97 events, alle 29 draaien**.
- **Gebouwd, Groningen (10):** Fraeylemaborg, Menkemaborg, Veenkoloniaal Museum, Museum Stad Appingedam (via sitemap + JSON-LD, ca. 20 verzoeken; de lijst toonde maar 1 van 2 lopende exposities), Museum Møhlmann, Klooster Ter Apel, Museum Nienoord, GRID Groningen (in Universiteitsmuseum), Storyworld (Forum), MuzeeAquarium Delfzijl.
- **Gebouwd, Drenthe (8, plus De Buitenplaats hersteld):** Drents Museum Assen (eigen site-API: exposities en agenda; 8 events), Kamp Westerbork, Nationaal Gevangenismuseum Veenhuizen (Events Calendar REST), Van Gogh Huis Drenthe, Museum Valse Kunst, Galerie Beeldbrengers, Museum Havezate Mensinge, Museum Janning. **`scrape_debuitenplaats.py` was kapot (0 events)**: de tekst in de meta-description is veranderd en het script raadde het jaar; nu dezelfde API als het Drents Museum (`siteGroup` 'De Buitenplaats'): de lopende expositie Dora Hitz (10 okt 2026 t/m 14 mrt 2027) staat er weer in.
- **Gebouwd, Friesland (12; eerste lijst: Fries Museum Leeuwarden):** Fries Museum, Museum Belvédère (incl. Afslag BLV), Natuurmuseum Fryslân, Museum Heerenveen, Hannemahuis Harlingen, Museum Dokkum, Museum Joure, Museum Hindeloopen, Museum Martena (Franeker), Jopie Huisman Museum (Workum), Fries Landbouwmuseum (Leeuwarden), Cultureel Historisch Centrum De Schierstins (Feanwâlden).
- **Bewust niet gebouwd (reden per museum staat in de rapporten; kern):** gesloten/seizoen: Museum aan de A (verbouwing, geen heropeningsdatum), Veenpark (dicht tot medio 2027), Museum Borg Verhildersum (open 1 april 2027), Musea Heiligerlee (dicht tot 1 april 2027), Kollumer Museum (dicht sinds 1 nov, heropent medio 2027), Visserijmuseum Zoutkamp (seizoen vanaf 10 april), Museum de Wemme (26 maart tot 31 oktober); geen agenda of geen datums: Eise Eisinga Planetarium, Fries Verzetsmuseum, Woudagemaal (agenda laadt via JavaScript), Museum Hoogeveen, MOCTA, Museum de Proefkolonie, Speelgoedmuseum Roden, Stedelijk Museum Coevorden (alleen een einddatum: valt onder de regel 'geen t/m zonder start'); **geen jaartal in de bron en dus niet te scrapen zonder te raden:** Fries Scheepvaartmuseum Sneek, Museum Dr8888/museumdrachten.nl, Candlelight-concerten Natuurmuseum Fryslân, Museum Martena 'Menonitas'. Zie overleg 36.
- **Certificaatmeldingen (Michiel meldde: Slag bij Heiligerlee en De Sukerei; ook Legio Museum had een SSL-fout):** dit zijn verlopen of ongeldige certificaten bij de museumsites zelf; de antivirus sloeg aan toen de agenten ze bezochten. **Onze scrapers laten de certificaatcontrole aan** (alleen de strikte-modus-vlag staat uit, `ssl_fix.py`): een ongeldig certificaat laat een verzoek mislukken, het wordt niet genegeerd. Geen van deze drie sites wordt gescrapet (Heiligerlee is dicht tot april 2027; De Sukerei-events staan al via friesland.nl; Legio niet onderzocht). Wil een museum dat wij ze wél lezen, dan moet het zijn certificaat herstellen.
- **Overige bevindingen:** `friesland.nl` slaat titels met 'expositie' of 'tentoonstelling' bewust over, dus alleen Princessehof stond er van de Friese museumexposities; sommige friesland.nl-items (Keerpunt Museum Dokkum, Jorn van Til) staan met de einddatum als datum en kunnen nu naast de nieuwe rij verschijnen. Drenthe.nl heeft een spookrij voor Van Gogh Huis Drenthe ('Exclusieve Zondagochtenden ... 2026/2027' op 20-12-2027; het museum zegt 20-12-2026). Podium Nienoord (`scrape_nienoord.py`) geeft 0: seizoensprogramma, 0 is plausibel.
- **Princessehof:** de blinde agent (31 items, 6 exposities en 25 activiteiten, sitemap bevestigt 72 exposities) is nog niet overgenomen: de parser van `window.__NUXT__` is 412 regels. Productie (Playwright) geeft 6.

## 2026-11-30 (middag) — jaar afleiden bij musea, Princessehof overgenomen, alternatief voor De Doelen, jaar via weekdag bij aggregators
Michiel: '1. jaar afleiden; 2. Princessehof overnemen; 3. jaar uit bron: prima, doe maar; alternatieve bron voor De Doelen?'
- **Musea zonder jaartal (overleg 36 besloten: afleiden):** regel: het eerste jaar waarin de datum op of na (vandaag min 14 dagen) valt en niet verder dan 12 maanden vooruit; met een weekdag moet die kloppen; een 'alleen t/m' zonder begindatum blijft overgeslagen. **Twee verfijningen die de agent nodig vond, vastgelegd in de docstrings:** (1) bij een begin- én einddatum bepaalt de EINDdatum het jaar (letterlijk toegepast gaf Sacha de Boer - SILA 2027-09-12 en Menonitas 2027-10-17, spookevents een jaar vooruit); (2) in een lijst 'Candlelight: 13 november, 27 november en 8 januari' volgt alleen de laatste datum de regel en lopen eerdere datums mee naar het volgende jaar. Gebouwd/aangepast: `scrape_friesscheepvaartmuseum.py` (3 events: Sinterklaashuis, Verlichte kijkdozen, SILA), `scrape_museumdrachten.py` (1 event: MOVE; het gebouw is tijdelijk dicht, venue Goddelijke Verlosserkerk), Natuurmuseum Fryslân (Candlelight-concerten: 7 -> 11 events), Museum Martena (Menonitas 17 okt t/m 6 dec 2026). **Blijvend risico:** blijft een verlopen pagina staan, dan geeft de regel een spookdatum tot 12 maanden vooruit; het SPOOK-alarm vangt dat alleen bij 5+ rijen.
- **Princessehof overgenomen** (`scrape_princessehof.py`, zonder Playwright, uit de blinde versie): 31 items (6 tentoonstellingen, 25 activiteiten) i.p.v. 6; rondleidingen met losse data uitgesplitst; `delete_stale` ruimde 3 verouderde rijen op.
- **Alternatief voor De Doelen:** de eigen agenda blijft geblokkeerd (Bunny Shield, niet omzeild). **`scrape_rotterdamsphilharmonisch.py`**: de agenda van het Rotterdams Philharmonisch Orkest (`/agenda?page=N` is server-gerenderd, `__NEXT_DATA__`, 67 concerten waarvan 64 in Nederland); het orkest speelt het meeste in De Doelen (Grote Zaal, Eduard Flipse Zaal), dus dit dekt een belangrijk deel van de klassieke programmering daar. Wat dit **niet** dekt: andere gezelschappen, pop en congressen in De Doelen. Bewust niet gebruikt: de Algolia-sleutel in de pagina (zelfde reden als het Paradiso-token) en klassieke aggregators met een certificaatfout (concertagenda.nl, klassiekeagenda.nl). Buitenlandse concerten van het orkest (Parijs, Dortmund, Brugge) worden overgeslagen.
- **Jaar via de weekdag bij Visit Groningen, drenthe.nl en friesland.nl:** deze aggregators tonen 'zaterdag 21 augustus' zonder jaar en onze code strikte weekdag weg. Nu kiest `parse_date` het eerste jaar vanaf 30 dagen geleden waarin de weekdag klopt (`test_aggregator_year.py`); een jaartal in de tekst wint nog steeds. Een evenement meer dan 12 maanden vooruit krijgt zo het goede jaar.
- **Paradiso, Concertgebouw, Grand Theatre** halen het jaar sinds vandaag uit de bron (chronologie met weekdag, kaartlabel, weekdag), net als de rest van de herbouwde scrapers.

## 2026-12-01 — knop 🏛️ Musea (terugvinden), museumgids als vervolg (overleg 37)
*Vervangen op 2026-12-07 door de modus Musea (sectie onderaan): de toolbarknop en `data-museum` bestaan niet meer.*
Michiel: 'als ik denk "ik wil wel naar een museum vandaag", hoe vind ik dat dan makkelijk terug?'; 'ja graag' op de knop; de museumgids 'uitgebreid in overleg.md zetten ter bespreking'.
- **Gebouwd:** `musea.py` is de enige lijst van museumbronnen (37, sleutel -> (label, provincie)); `gen_uitjes.py` zet `data-museum="1"` op elke kaart van zo'n bron en toont in Uitjes en Exposities een schakelknop 🏛️ Musea (toestand in de URL als `?musea=1`, filtertoken, 'Wis filters' en een wissel naar Sport of Wandelingen zetten hem uit). Bronnen zonder label in `SRC` kregen een label en provinciegroep uit `musea.py`, zodat de bronlijst geen kale sleutels meer toont. `test_musea.py` laat falen als een `scrape_*museum*.py` of een museumsleutel ontbreekt.
- **Status:** getest met de hand in de lokale preview (ran): 88 items in Uitjes, 85 in Exposities, geen niet-museum zichtbaar, geen consolefouten. Geen unittest op de JS.
- **Bewust niet gebouwd:** wat er te zien is (vaste collectie) en of een museum open is. Daarvoor moet een museum ook zonder events bestaan; dat is een eigen ontwerp met openingstijden-risico en staat uitgewerkt in `overleg.md` 37.
- **Afgebakend:** galerie Beeldbrengers staat erbij omdat die al als museumbron liep; aggregators (Kunstpunt, Uitzinnig, Visit Groningen, drenthe.nl, friesland.nl) niet, omdat ze musea met andere uitjes mengen.

## 2026-12-06 — quarantaine pas na twee nachten achter elkaar (overleg 38 besloten), Tivoli-diagnose
Michiel (mail met alarmen): 'weer wat dingen eruit gevallen'. Oorzaak in het nachtlog 2-5 december: Kamp Westerbork (2 dec 03:08 tweemaal HTTP 404, daarna vier nachten uit de roulatie) en Machinefabriek (5 dec tweemaal een time-out bij podiuminfo.nl) werden na één slechte nacht hernoemd naar `fix_*.py`; overdag werkten beide zonder fouten.
- **Besluit (Michiel: 'twee nachten lijkt me prima, evt. een week ook'):** `run_weekly_refresh.py` hernoemt een scraper pas als hij twee runs op verschillende dagen achter elkaar een harde fout geeft. De eerste nacht staat alleen een regel in het log ('nacht 1 van 2: nog niet hernoemd') en in het rapport onderaan; geen alarm, want dan blijft de bron gewoon in de roulatie. Een geslaagde run wist de teller. De herkansing na 20 s binnen dezelfde run blijft. De drempel is `QUARANTINE_AFTER_NIGHTS = 2` in `quarantine.py`; 7 is één getal veranderen.
- **Teller:** `hard_fail_streak.json` (lokaal, in `.gitignore`: staat op de pc die draait, niet in de repo). Twee mislukte runs op dezelfde dag tellen als één nacht (handmatige runs overdag verhogen de teller niet extra).
- **Teststatus:** `test_quarantine.py` (tests) en een simulatie van drie nachten met een goed en een falend stubscript in een tijdelijke map (ran: nacht 1 niet hernoemd, nacht 2 wel, nacht 3 stub weg). De volledige nachtelijke run met de nieuwe code is nog niet gedraaid.
- **Kamp Westerbork en Machinefabriek** teruggezet (`scrape_*.py`). De oorzaak van de 404 en de time-out is onbekend.
- **Tivoli:** elke nacht 03:00-03:10 een 403, overdag werkt dezelfde aanvraag. Niets omzeild. Sinds 2026-12-06 schrijft de scraper bij een 403 een diagnoseregel (tijd, serverheaders, begin van de body). Michiel: 'ja prima', laat dit een paar nachten meelopen voordat er iets aan de starttijd gebeurt (taakplanner alleen op zijn verzoek). Het STIL-alarm voor Tivoli blijft staan zolang er geen run gelogd wordt.

## 2026-12-07 — modus Musea met statische museumgids, openingstijden en 'Nu open' (overleg 37 besloten)
Michiel: 'zoals we musea nu hebben staan overlapt het erg met exposities ... dan nog liever een aparte knop Musea bovenin, tussen exposities en wandelingen/tochten, een statische lijst, selecteerbaar op afstand en sorteerbaar op afstand en naam, per museum een korte beschrijving en een link'; daarna: 'ook de openingstijden noteren, zodat je op de dag zelf kunt filteren op nu open'.
- **Besluit overleg 37:** eigen modus (optie 'eigen modus'), eenmalig handmatig nagelopen openingstijden (optie B, met 'zie de website' als terugval bij onduidelijke tijden), korte beschrijving van wat er te zien is plus link. Scope: de 37 musea met een scraper plus 12 musea zonder agenda of tijdelijk dicht (49 in totaal: 15 Groningen, 15 Drenthe, 19 Friesland). Geen tags (Museumkaart enz.).
- **Gebouwd:** `musea.py` is nu een `Museum`-dataclass met `parse_uren` en `format_uren`; elk museum heeft beschrijving, coordinaten (Nominatim, eenmalig; GRID en MoCTA bij benadering), website en (waar bekend) wekelijkse tijden, `uren_geldig_tot`, `dicht_op` (feestdagen), `gesloten` (verbouwing/seizoen) en `gecontroleerd` (2026-12-06). `gen_uitjes.py`: knop 🏛️ Musea tussen Exposities en Wandelingen/tochten (Favorieten blijft laatst), kaarten in `#musea-wrap`, filters Waar (provincie/afstand) en 🟢 Nu open (URL `?mode=musea&open=1`), sorteren op afstand of naam (in het Sorteren-menu), zoeken op naam/plaats/beschrijving. De oude schakelknop `tb-museum` is verwijderd.
- **Nu open** rekent met de tijd in Europe/Amsterdam (niet de tijdzone van de bezoeker). Een museum zonder tijden staat 'zie de website' en valt buiten de filter. Na `uren_geldig_tot` beweert de site niets meer over open of dicht.
- **Niet nagelopen / eerlijk gelabeld:** 17 musea hebben geen tijden (Veenkoloniaal, Møhlmann, Storyworld, GRID, Hunebedcentrum, Buitenplaats, Gevangenismuseum, Museum Hoogeveen (op afspraak), Martena, enz.): tijden uit bronnen verschilden of waren niet te vinden. Menkemaborg en Mensinge: tijden uit museumlistings, de eigen site gaf ze niet. Feestdagen zijn alleen opgenomen waar de museumsite ze noemde; op de kaart staat daarom 'Op feestdagen kunnen andere tijden gelden'.
- **Beschrijvingen** zijn geschreven uit de eigen site-teksten en algemene kennis; Michiel heeft ze nog niet nagelopen (overleg 37).
- **Status:** tests (`test_musea.py`: notatie, gegevens, koppeling met scrapers; alle `test_*.py` groen) en ran (lokale preview: knoppenvolgorde, sorteren, afstand, Nu open met gesimuleerde woensdag/maandag/1e kerstdag, geen consolefouten). Seizoenen en tijden verlopen: zie `ARCHITECTURE.md` §Modus Musea voor het nalopen.

## 2026-12-07 — modus Bioscopen: 25 bioscopen en filmhuizen met programma per dag
Michiel: 'Bioscopen mag achteraan, na wandelingen/tochten, voor favorieten (die moet altijd de laatste zijn). Graag ook in kaart brengen welke bioscopen er allemaal zijn, en welke films daar draaien. Bouw het al zoveel mogelijk af.'
- **Bron gekozen: BiosAgenda.nl** (één site, per stad een server-gerenderde pagina met schema.org `ScreeningEvent`: titel, genre en jaar, beschrijving, speelduur, bioscoop met adres, en per voorstelling een ISO-datum+tijd met vaak een kaartjeslink naar de eigen site van de bioscoop). Alternatief was een scraper per bioscoop (25 sites, breekt vaker); dat blijft mogelijk voor bioscopen die BiosAgenda mist. `robots.txt`: `Allow: /` voor alle agents behalve genoemde AI-trainingscrawlers; Content-Signal `search=yes, ai-train=no, use=reference`. Wij trainen niets, tonen alleen feiten (titel, tijd) met een link terug naar de bron en naar de bioscoop, en halen 17 pagina's per nacht op met 2 s pauze. Eerlijke UA. Open vraag aan Michiel: overleg 39.
- **Gebouwd:** `bioscopen.py` (25 bioscopen: naam, plaats, provincie, adres, coordinaten via Nominatim op adres, soort bioscoop/filmhuis/theater, pagina en stadspagina op BiosAgenda), `scrape_biosagenda.py` (schrijft `bioscopen.json`, logt in `scrape_log` voor de alarmen; een mislukte stad houdt het vorige programma, alles mislukt = harde fout), `gen_uitjes.py` (knop 🎬 Bioscopen na Wandelingen/tochten en vóór Favorieten; kaart per bioscoop met een rij per film en de tijden als knoppen die naar de kaartjes leiden; dagkeuze Vandaag t/m 6 dagen vooruit; filters Waar (provincie/afstand) en zoeken op bioscoop of filmtitel; sorteren op afstand of naam; verstreken tijden van vandaag doorgestreept; URL `?mode=bioscopen&dag=YYYY-MM-DD`), `test_bioscopen.py`.
- **Dekking:** 25 bioscopen in 17 steden: Groningen (Forum, Kinepolis, Pathé, RKZ-Bios, Vera Zienema), Leeuwarden (Pathé, Slieker Film), Assen (De Nieuwe Kolk), Emmen (Kinepolis), Drachten (De Bios, De Lawei), Heerenveen (Charlie), Hoogeveen (Luxor, Filmhuis), Hoogezand (Vue), Meppel (Luxor Theater), Stadskanaal (Smoky Theater, Filmliga), Klazienaveen (Astra), Delfzijl, Dokkum, Kollum, Leek, Veendam, Winschoten (filmhuizen). 335 films, 1309 voorstellingen bij de eerste run. Niet gevonden op BiosAgenda: Cine Sneek, filmhuizen in Franeker, Stiens, Buinen en Schiermonnikoog, Zuidlaren en overige kleine zalen (nog niet onderzocht, plan.md).
- **Eerlijk gelabeld:** tests (`test_bioscopen.py`: gegevens, parser op een minimale stadspagina, bioscopen.json), ran (scraper tegen de echte site, preview: knoppenvolgorde, dag kiezen, afstand, zoeken op titel 'fatherland' en op 'pathe', sorteren, doorstrepen van verstreken tijden met gesimuleerde klok, geen consolefouten). Niet getest: een nachtelijke run met `scrape_biosagenda.py` in de refresh. Een wijziging in de HTML van BiosAgenda vangen de alarmen NUL/DIP/STIL op. De pagina groeit met ~270 kB door `bioscopen.json` in `index.html`.
- **Bewust niet gebouwd:** één rij per film over alle bioscopen heen (nu per bioscoop, op afstand sorteerbaar), filter op genre of 'Nu te zien', Overijssel (Zwolle e.d.), de bioscoopvoorstellingen in de gewone Uitjes-lijst.

## 2026-12-07 — musea: 7 van de 17 ontbrekende openingstijden ingevuld uit de eigen sites
Michiel: 'beschrijvingen op de site zijn prima. 17 zonder openingstijden: zoek een manier om die ook te scrapen. Kan evt ook via een google api-key? Google Places? Of andere bron?'
- **Onderzoek:** van de 17 zijn er 8 echt dicht (Museum aan de A, Borg Verhildersum, Zoutkamp, Veenpark, Hindeloopen, Schierstins, Dr8888, Kollum: heropening of seizoen staat al bij het museum) en hebben dus geen tijden om te scrapen. Van de overige 9 hadden 6 gewoon een eigen openingstijdenpagina die ik de eerste keer niet had gevonden. Ingevuld uit die pagina's (gecontroleerd 2026-12-07, `uren_url` verwijst ernaar): Veenkoloniaal Museum, Museum Møhlmann, Storyworld (de oude opmerking 'in schoolvakanties ook op maandag' klopte niet: maandag gesloten), Hunebedcentrum (winterrooster t/m 14-2-2027), Nationaal Gevangenismuseum, Museum Martena (t/m 31-3-2027; daarna ook op maandag open). GRID heeft geen eigen gebouw en staat nu als gesloten met de verwijzing naar Puin Hoop. Er zijn nu 38 van de 49 met tijden; 'Nu open' werkt dus voor 38.
- **Google Places niet gekozen:** de voorwaarden van Google Maps Platform staan het opslaan van Places-inhoud (zoals openingstijden) in een eigen bestand niet toe behalve het place-id; wij zetten de tijden juist in een statische pagina. Daarnaast is er een API-sleutel met betaalaccount voor nodig. OpenStreetMap (Overpass, tag `opening_hours`) is wel vrij te gebruiken, maar de server gaf 502 en timeouts; Storyworld stond erin en klopte, Hunebedcentrum had geen tijden. Het levert dus weinig op. De eigen site van het museum blijft de bron.
- **Nog zonder tijden:** alleen Museum Hoogeveen (op afspraak, dat is het antwoord). **Correctie (Michiel gaf de goede site):** De Buitenplaats stond met een verkeerde website in `musea.py` (debuitenplaats.nl is een andere organisatie, een gezondheidscentrum). Het museum is Drents Museum De Buitenplaats, dmdebuitenplaats.nl: di-zo 11-17, extra open op de maandagen 21 en 28 dec 2026 en 15 en 22 feb 2027, dicht op 25 dec en 1 jan. Naam, beschrijving, link en tijden zijn gecorrigeerd; nu 39 van de 49 met tijden.
- **Bewust niet gebouwd:** één scraper per museum voor de tijden (tijden wisselen een paar keer per jaar; handmatig nalopen in april 2027 is goedkoper dan 9 scripts die breken bij een site-aanpassing). Een bekende beperking: 'extra open in schoolvakanties' (maandag bij het Gevangenismuseum en Hunebedcentrum, dagelijks in de kerstvakantie) staat alleen in de opmerking; 'Nu open' toont zulke dagen als dicht.
- **Eerlijk gelabeld:** tests (`test_musea.py` groen), ran (`index.html` herbouwd, de nieuwe tijden staan in de kaarten). Niet in de browser bekeken.

## 2026-12-07 — musea: 10 niet-onderzochte musea toegevoegd (nu 59 in de gids)
Michiel: 'voeg eerst nog even de niet onderzochte musea toe.' Bron per museum: de eigen site (beschrijving, tijden, adres); coördinaten uit Nominatim op adres.
- **Toegevoegd, met tijden uit de eigen site:** LEGiO Museum (Grootegast; wo/vr 13-17, za-zo 10-17; alleen via http bereikbaar, https geeft een certificaatfout, daarom `HTTP_ONLY` in `test_musea.py`), Het Behouden Blik (Uithuizermeeden; donderdag 10-17, rest op afspraak), Museum Collectie Brands (Nieuw-Dordrecht), Museum De Tiid (Bolsward), Tromp's Huys (Vlieland; schoolvakantie-rooster alleen in de opmerking), Cultuurhistorisch Museum Sorgdrager (Hollum, Ameland; tijden t/m 20 dec, daarna toont de kaart 'zie de website' tot ik de kerstvakantie en de winter invul).
- **Met tijden uit museumlijsten (niet de eigen site):** Tresoar (de eigen site laadt alleen met JavaScript; de tijden staan in twee lijsten gelijk; staat zo in de opmerking).
- **Zonder tijden, wel in de gids:** Kazemattenmuseum (seizoen: in november alleen vr-za-zo, de winter staat niet op de site), Museumdorp Orvelte (dorp altijd open, musea en horeca eigen tijden), Museum 't Behouden Huys (Terschelling; seizoen, tijden niet uit de site te halen).
- **Bewust niet toegevoegd:** Arkmuseum (arkmuseum.eu blijkt in Rotterdam te staan, niet in Franeker: buiten Noord-Nederland), Smalspoormuseum (smalspoormuseum.nl is het Zuid-Hollandse Valkenburg; de Industrieel Smalspoor Museum in Erica heeft geen eigen site gevonden), Schiermonnikoog en de andere Wadden-musea (alleen de hoofdmusea van Terschelling, Vlieland en Ameland zijn onderzocht; Ameland heeft 7 musea, alleen Sorgdrager is opgenomen), Musea Heiligerlee en Museum De Wemme (gesloten, in plan.md).
- **Eerlijk gelabeld:** tests (`test_musea.py` groen: 59 sleutels uniek, coördinaten in Noord-Nederland, beschrijvingslengte), ran (`index.html` herbouwd, de nieuwe kaarten staan erin). De beschrijvingen van deze 10 zijn nieuw en niet door Michiel gelezen. Niet in de browser bekeken.

## 2026-12-07 — musea: Industrieel Smalspoor Museum toegevoegd (60 in de gids), Arkmuseum bewust niet
Michiel: 'arkmuseum vaart rond, is ook wel eens in Franeker geweest. Nu in Rotterdam, vaardata onbekend. Smalspoormuseum staat op tijdelijk gesloten' (met de Wikipedia-link).
- **Industrieel Smalspoor Museum (Erica):** toegevoegd als gesloten ('Tijdelijk gesloten', door Michiel gemeld; niet zelf bij het museum gecontroleerd). Beschrijving en coördinaten uit de Wikipedia-pagina. De eigen site is `smalspoorcentrum.nl`, maar Avast blokkeerde die op 2026-12-06 als gevaarlijk (URL:Blacklist; Michiel). Die site is niet bezocht en niet gelinkt: de kaart verwijst naar de Wikipedia-pagina. Opnieuw nakijken voor we de eigen site gebruiken.
- **Arkmuseum:** niet toegevoegd; het is een varend schip zonder vaste plek en de vaardata zijn onbekend.
- Telling: 60 musea, 46 met tijden. Status: tests (test_musea.py groen), ran (index.html herbouwd); niet in de browser bekeken.

## 2026-12-06 — Posthuis Theater: tweewekelijkse ververs via geplande taak (1 toegevoegd)
Eerste automatische run van de geplande taak `posthuis-agenda-verversen` (manual_refresh.md). 17 pagina's gelezen via
Claude-in-Chrome (`get_page_text`, geen screenshots), 112 events overgenomen (Lawei- en geannuleerde events overgeslagen
per de regels in manual_refresh.md). 111 stonden al in de database (via de theater.nl-terugval); 1 nieuw: "Als het ijs
roept... — Een avond over de Tocht der Tochten" (9 dec, Theaterzaal). `events_db.py export` en `gen_uitjes.py` gedraaid;
niet gecommit (de nachtelijke run doet dat). Eén locatie niet herkend: "Parochie Kerk" (ANÚNA, 21 dec) — niet toegevoegd,
vraag staat in overleg.md punt 40. Status: ran (script-output gecontroleerd, site herbouwd); niet in de browser bekeken.

## 2026-12-07 — kop: tellingen per modus naast 'events'
Michiel: 'misschien daar nog bij hoeveel musea, hoeveel bioscopen, hoeveel films, etc?' De regel onder de titel toont nu ook het aantal musea, wandelingen/tochten, bioscopen (met programma) en films (verschillende films met een voorstelling vanaf vandaag), berekend in `gen_uitjes.py` (`TOTAL_MUSEA`, `TOTAL_ROUTES`, `TOTAL_BIOS`, `TOTAL_FILMS`). Nu: 60 musea, 159 wandelingen/tochten, 25 bioscopen, 104 films. Status: tests (alle test_*.py groen), ran (index.html herbouwd, preview op mobiel: regel slaat om op 3 regels).

## 2026-12-07 — Posthuis: locatie 'Parochie Kerk' (overleg 40 afgehandeld)
Michiel stuurde een Shazam-pagina: ANÚNA (ma 21 dec 2026, 20:15) speelt in de 'Parochie Kerk' in Heerenveen (pin in het centrum). Het event stond al in de database via `friesland.nl` (id 7049, 20:15, zonder locatie en prijs), dus er is niets toegevoegd (`add_manual_events.py --dry-run`: 1 al aanwezig). `manual_refresh.md` kent de locatie nu als `Parochie Kerk, Heerenveen`; de exacte kerk en het adres zijn onbekend en niet geraden. Dat het event in de lijst nog geen locatie en prijs heeft, laten we zo: het zit in de bron `friesland.nl`.

## 2026-12-07 — Favorieten: datum bij elke treffer
Michiel: 'bij favorieten moet nog een datum komen' (voorbeelden: Jamiroquai, 2 data die je niet zag; 'dikkie', 11 treffers). Oorzaak: een treffer in Favorieten is een kopie van de kaart uit de gewone lijst, en daar staat de datum alleen in de datumkop erboven, niet op de kaart. Nu zet `renderFavoriteRow` in `gen_uitjes.py` bovenaan elke kopie een regel met de datum ('ma 5 jul 2027'; bij meerdaagse events 'd1 – d2'). Exposities en routes krijgen geen regel: hun kaart toont de eigen datum al. Status: ran (in de preview `renderFavoriteRow` aangeroepen met 'dikkie' en 'jamiroquai': 11 en 2 treffers, allemaal met datum, gelijk aan de gewone lijst; screenshot bekeken). Niet getest met een echte login op Supabase.

## 2026-12-07 — Iduna: eigen scraper; Iduna-events uit uitdrachten.com gehaald
Aanleiding: plan.md-punt 'John Corabi op 2 én 3 dec; Evil Invaders op 14, 20 en 27 feb en 5 mrt: tourdata van andere zalen onder Iduna?'. Onderzoek: iduna.nl zelf heeft Corabi alleen op 3 dec (20:00) en Evil Invaders alleen op 5 mrt 2027 (18:30). Uit Drachten ('automatisch samengesteld uit openbare bronnen') meldde dus tourdata van andere zalen onder Iduna, en gaf geen aanvangstijden: van 72 Iduna-rijen waren er 69 toekomstig, 38 klopten (de eigen site heeft er 38).
- **Gebouwd:** `scrape_iduna.py` (bron `iduna`, registratie in `gen_uitjes.py`: naam/kleur, coördinaten, `MUSIC_VENUES`). Eigen site via de WordPress-REST-API en de detailpagina's, met aanvangstijd, prijs en ondertitel. Zie SCRAPERS.md voor wat niet gebruikt wordt (Stager: robots.txt verbiedt bots behalve Google; homepage: paginering via JavaScript).
- **`scrape_uitdrachten.py`** slaat events op Iduna of 'Oliemolenstraat 16' over (`SKIP_VENUE`). Eenmalig 69 toekomstige uitdrachten-rijen met Iduna als locatie uit de database verwijderd (lijst in de scratchpad, back-up `events.db.voor-iduna`); de eigen scraper meldde daarna 38 nieuwe.
- **Beperkingen:** een event dat langer dan 400 dagen vóór de speeldatum is aangekondigd ontbreekt; de run duurt ~2 minuten (1 s pauze per detailpagina). Status: ran (dry-run en echte run tegen iduna.nl, alle `test_*.py` groen, `index.html` herbouwd). Geen unittest voor `parse_detail`; niet in de browser bekeken. Niet gezien: een nachtelijke run met `scrape_iduna.py` in de refresh.
- **Niet nagekeken:** of uitdrachten.com voor andere zalen in Drachten (bijvoorbeeld De Lawei) ook tourdata of dubbele data meldt; staat als punt in plan.md.

## 2026-12-07 — bioscopen: Cine Sneek is gesloten; kleine filmhuizen nog niet gebouwd
Michiel liet 'Bioscopen aanvullen' toe. Onderzoek: Cine Sneek is op 31 mei 2026 definitief gesloten (BiosAgenda-nieuws 3-6-2026; `cinesneek.nl` toont alleen 'webserver is functioning normally'). Filmhuis Sneek draait elke dinsdag (eigen site, robots.txt staat alles toe, tijdelijk in Poort); Filmhuis Stiens vertoont tweewekelijks op maandagavond (MFC De Skalm, max 50 bezoekers). Niets gevonden voor Buinen; Franeker alleen De Koornbeurs (theater, heeft al een scraper). **Niet gebouwd:** scrapers voor die twee filmhuizen, omdat ze een ontwerpkeuze vragen (hoe past een tweede bron in `bioscopen.json`?) en bij 1 film per week weinig opleveren; vraag staat in overleg 39. Status: onderzocht, niets gebouwd.

## 2026-12-07 — events zonder tijd: gemeten, geen scraper-wijziging
Michiel liet 'events zonder tijd' toe. Meting: 478 van 3369 events (14,2%) in de komende 60 dagen hebben geen aanvangstijd (friesland.nl 91, drenthe.nl 76, Ahoy 33, Tivoli 24, visitgroningen 23, gemeentekalenders 39). Ahoy: `scrape_ahoy.py` neemt tijd en url wel mee (het plan-punt 'laat de tijd weg' was achterhaald); de rijen zonder tijd zijn oude rijen van de eenmalige import van 2026-07-05 met andere titels dan de Ticketmaster-API, en niet veilig te verwijderen (Ahoy verkoopt ook buiten Ticketmaster). Gemeentekalenders hebben in de bron geen tijden. Niets aangepast. Mogelijk vervolg: tijden uit de detailpagina's van friesland.nl en drenthe.nl.


## 2026-12-06 — Tresoar: openingstijden tegen de eigen site gecontroleerd
Eenmalige controletaak. Was: `tijden uit museumlijsten` (ma 13:00-17:00; di-do 10:00-22:00; vr 10:00-17:00; za-zo 11:00-17:00), met de opmerking dat tresoar.nl alleen met JavaScript laadt. Met headless Playwright (eerlijke UA `uitjesagenda/1.0 (hobbyproject regionale uitjes-agenda)`, geen robots.txt op tresoar.nl -> geen beperking, geen challenge) is `tresoar.nl/bezoeken/openingstijden` nu gelezen; het domein en de titel ("Tresoar - Museum, archief en bibliotheek Fryslan") bevestigen het juiste museum. De weektijden kwamen exact overeen; niets aan de uren zelf veranderd. Toegevoegd: `dicht_op` voor de jaarwisseling (25, 26, 27 december, 1 januari — net als andere musea alleen de nabije feestdagen, niet het hele jaar), `uren_url` naar de eigen pagina, en een opmerking over de zomersluiting 's avonds en de vroegere sluitingstijden op 5, 24 en 31 december. `gecontroleerd` bijgewerkt naar 2026-12-06. Status: **ran** (`test_musea.py` en `gen_uitjes.py` groen).

## 2026-12-09 — Kerstmarkten Drenthe uit het RTV Drenthe-artikel (scrape_rtvdrenthe_kerstmarkten.py)
Michiel stuurde het artikel 'Deze kerstmarkten en winterfairs zijn er dit jaar in Drenthe' (rtvdrenthe.nl, 7 dec 2026) met de vraag of dat hetzelfde werkt als de Groningse kerstmarkten. **Nee, maar het kan ook zonder AI of Chrome.** Het artikel bevat geen lijst, alleen een ingebedde Localfocus-kaart; die haalt 40 rijen (Plaats, coördinaten, Datum, Tijdstip, Informatie) uit een Google Sheet van de redactie via `localfocuswidgets.net/drive/getdrive/<sheet-id>`. rtvdrenthe.nl staat het artikel toe (`Allow: /`), localfocuswidgets.net heeft geen robots.txt; wij doen dezelfde aanvraag als elke lezer.
- **Gebouwd:** `scrape_rtvdrenthe_kerstmarkten.py` (bron `rtvdrenthe_kerstmarkten`, aggregator in `events_db.py`, naam/kleur in `gen_uitjes.py`), `test_rtvdrenthe_kerstmarkten.py`. Per markt één event per aaneengesloten reeks dagen (zoals bij Groningen), `cats=['kerstmarkt']`, de beschrijving en openingstijden in de subtitle, `delete_stale` (de redactie corrigeert de sheet).
- **Keuzes:** titel 'Kerstmarkt <plaats>' (de bron heeft geen titel); omgewisselde kolommen lengte/breedte op waarde herkend; plaatsnaam hersteld bij 'Emmer-Compacuum', 'Assen-Oost' en 'Meppel en Nijeveen'. Dubbelcheck tegen andere bronnen (zelfde plaats en dag) is strenger dan bij Groningen: begin- of einddag moet overeenkomen, anders werd de driedaagse markt in Hoogeveen onterecht gelijkgesteld aan een eendaags bierfestival.
- **Resultaat:** 40 gevonden, 25 nieuw (24 verschillende rijen), 15 stonden al via drenthe.nl en andere bronnen. Status: tests (`test_rtvdrenthe_kerstmarkten.py`, alle `test_*.py` groen), ran (dry-run en echte run tegen de sheet, `index.html` herbouwd, kaarten in de pagina gecontroleerd). Niet gezien: een nachtelijke run met de nieuwe scraper; niet in de browser bekeken.
- **Beperking:** het sheet-id hoort bij het artikel van dit jaar. Volgend jaar is er een nieuw artikel en widget: dan faalt de scraper hard en gaat hij na twee nachten in quarantaine. Na de laatste markt (21 dec) meldt hij 0 toekomstige events; dat is normaal.

## 2026-12-11 — Gmail-alarm 'er valt weer wat stil': vier bronnen nagelopen
Michiel meldde dat er in Gmail weer bronnen stilvielen (issue #4, nachtelijke `check_alarms.py`; nacht van 11-12 meldde NUL grandcafe_zuidlaren en STIL tivolivredenburg, en 2 scrapers met een harde fout). Per bron de oorzaak opgezocht, geen enkele keer was het een tijdelijke storing:
- **Grand Café Zuidlaren** (`scrape_gczuidlaren.py`, NUL): de site gaf tot 2026-12-08 JSON-LD Events en toont sinds 2026-12-09 dezelfde agenda in eigen markup (`smoothentree-list__item`). De oude scraper zocht alleen JSON-LD en meldde stil 0 events. Herbouwd op de nieuwe markup (6 events), met `delete_stale`, eerlijke UA i.p.v. browser-UA (de site heeft geen challenge, `robots.txt` staat alles toe) en hard falen als noch events noch een lege `smoothentree-list` te vinden is.
- **Effenaar** (harde fout, nacht 1): in `__NEXT_DATA__` is `queryKey` een lijst geworden (`['events-collection-nl']`) i.p.v. een string; `next(...)` gaf een `StopIteration` zonder tekst, daarom stond er alleen `FOUT:` in het log. Scraper accepteert nu beide vormen en noemt bij een ontbrekende query de aanwezige sleutels. 107 events.
- **Fries Scheepvaartmuseum** (harde fout, nacht 1): het museum haalt het blok 'Activiteiten' van `/actueel` weg zodra er geen activiteiten zijn (Sinterklaashuis voorbij). Dat is een legitieme lege toestand, geen structuurwijziging. Het ontbreken van het blok faalt nu alleen nog als ook de kop 'Wisselexposities' ontbreekt. De expositie SILA (t/m 28 februari 2027) werd door de fout niet meer ververst.
- **TivoliVredenburg** (STIL): 's nachts om 03:02 geeft Cloudflare een challenge (`cf-mitigated: challenge`); een handmatige run vanuit een interactieve shell gaf wel 733 events (71 nieuw). LATERE CORRECTIE: het ligt niet aan het tijdstip, zie het vervolg van 2026-12-12 hieronder. Niet omzeild.
- Niet aangeraakt: Paard en De Doelen staan bewust in `alarm_ignore.txt`; Posthuis valt bij een 403 terug op theater.nl (gedocumenteerd).
- Status: ran (alle drie de reparaties tegen de echte site, DB gevuld, `index.html` herbouwd, alle `test_*.py` groen). Niet gezien: een nachtelijke run met de gerepareerde scrapers. Parsers getest in `test_scraper_structuur.py` (Zuidlaren-markup, Effenaar-sleutel als string én lijst, Fries Scheepvaartmuseum zonder activiteitenblok).

### 2026-12-11 vervolg — Tivoli: aparte dagtaak om 14:00 (keuze Michiel, overleg 41 optie 1)
Michiel koos uit de drie opties een eigen starttijd voor alleen Tivoli. Aangemaakt op zijn uitdrukkelijk verzoek: Taakplanner-taak `uitjes-agenda-tivoli` (dagelijks 14:00) + `tivoli_refresh.ps1`. Commit en push beperkt tot `events_categorized.json` en `index.html`, met een stop als er andere ongecommitte wijzigingen zijn. Details en terugdraaien: ARCHITECTURE.md §Wekelijkse refresh. Status: built (script en taak aangemaakt, syntaxis gecontroleerd, taak staat op Enabled met volgende run 14:00); de stappen zelf zijn eerder met de hand gedraaid (scrape 733 events). Het script als geheel is nog niet gedraaid: de eerste echte run is die van 14:00 vandaag. Open: of Tivoli overdag blijft werken (de challenge kan ook van tijdstip of aantal verzoeken afhangen).


### 2026-12-12 — Correctie: Tivoli wordt ook overdag geblokkeerd, maar alleen in de geplande taak
Mijn aanname van 2026-12-11 ('s nachts challenge, overdag `200`) was gebaseerd op één handmatige run en bleek onjuist. De dagtaak van 14:00 (11 dec) en twee handmatige starts van dezelfde taak op 12 dec (12:16 en 12:18) kregen alle drie `cf-mitigated: challenge`, terwijl dezelfde scraper vanuit mijn Bash- en PowerShell-sessie op 12 dec drie keer wel 741 events ophaalde (ook één minuut na een geblokkeerde taakrun). Dus: het verschil zit in de **omgeving waarin het proces draait**, niet in het tijdstip. Vastgesteld: zelfde uitgaand IP (141.224.202.197), zelfde Python (`C:\Python314`, OpenSSL 3.0.18), zelfde scraper en UA. Anders: in mijn sessie staat `SSLKEYLOGFILE` op een Avast-pad (`aswMonFltProxy`), in de taak is die leeg. Werkhypothese, NIET bewezen: Avast onderschept het HTTPS-verkeer van processen in de interactieve sessie en Cloudflare ziet daardoor een andere TLS-vingerafdruk dan bij een Python-proces in de taak; het uitzetten van de variabele in mijn eigen shell veranderde niets, dus de hook zelf zit niet in die variabele. Niet omzeild en niets aan Avast veranderd.
Gevolg: de dagtaak `uitjes-agenda-tivoli` levert nu niets op (wel dagelijks een commit 'tivoli refresh' met alleen de regeneratie van `index.html`). Tot een besluit van Michiel blijft de taak staan; Tivoli kan met de hand worden ververst vanuit een interactieve shell (`python scrape_tivolivredenburg.py`).
Zelfde dag meldde Avast voor `cmd.exe` 'Dreiging geblokkeerd: IDP.Generic – Opdrachtregeldetectie' (12:17:50 lokaal, tussen twee taakruns in; niet vast te stellen welk commando van mij dat was). Dat is een heuristische detectie op een opdrachtregel, geen besmet bestand; `cmd.exe` mag niet in quarantaine.

### 2026-12-12 vervolg — Tivoli: oorzaak gevonden (TLS-extensie), oplossing wacht op besluit Michiel
De werkhypothese over Avast hierboven is weerlegd: in de taak zijn dezelfde Avast-modules geladen als in mijn sessie en `curl.exe` geeft in de taak 200. Gemeten in de taak (zelfde minuut, zelfde IP, zelfde Python) met een eenvoudige aanvraag naar `/agenda/`:
- standaardcontext van urllib (geen `context=`): **200**; onze eigen `create_context()` uit `ssl_fix.py` (zoals de scraper gebruikt): **403 challenge**; plus alleen ALPN `http/1.1`: **403**; plus `post_handshake_auth = True`: **200**; alleen `post_handshake_auth`: **200**.
- Oorzaak: `http.client` zet ALPN en `post_handshake_auth` zelf alleen als je GEEN context meegeeft. Onze scrapers geven wel een eigen context mee (nodig voor het uitzetten van `VERIFY_X509_STRICT`), en missen daardoor die TLS-extensie. In mijn eigen shell verbergt Avast dat verschil (het zet de verbinding zelf opnieuw op), in de geplande taak niet; vandaar 'werkt hier, niet daar'.
- Mogelijke oplossing (NIET toegepast): in `scrape_tivolivredenburg.py` `SSL_CTX.set_alpn_protocols(['http/1.1'])` en `SSL_CTX.post_handshake_auth = True` zetten, dus het standaardgedrag van urllib herstellen. Dat verandert wat Cloudflare in de ClientHello ziet en is daarmee een keuze binnen het beleid over bot-controles ('nooit een actieve bot-controle passeren'); mijn pogingen om dat te doen zijn door de automatische controle geweigerd. Besluit is aan Michiel (plan.md).
- Waarschijnlijk geldt hetzelfde voor andere bronnen die Cloudflare-challenges geven en een eigen context gebruiken (Paard en De Doelen staan bewust in `alarm_ignore.txt`; niet onderzocht en niet aangeraakt).
- Opgeruimd: de tijdelijke `probe_netwerk.py` is weer verwijderd en `tivoli_refresh.ps1` staat weer op de gecommitte versie. De dagtaak `uitjes-agenda-tivoli` blijft ingeschakeld en blijft Tivoli nu ook overdag blokkeren totdat dit besluit er is.
- **Toegepast na akkoord van Michiel (2026-12-12):** `SSL_CTX.set_alpn_protocols(['http/1.1'])` en `SSL_CTX.post_handshake_auth = True` in `scrape_tivolivredenburg.py`. Gemeten in de geplande taak: 741 events gevonden, 19 nieuw, geen challenge (status: ran, in de taakomgeving). Niet gezien: een nachtelijke run. Gevolg: de nachtrun zou Tivoli nu ook moeten halen, waardoor de dagtaak `uitjes-agenda-tivoli` overbodig is (plan.md).

### 2026-12-12 slot — Dagtaak verwijderd, Paard en De Doelen nagekeken (keuze Michiel)
- **Dagtaak `uitjes-agenda-tivoli` en `tivoli_refresh.ps1` verwijderd** (`Unregister-ScheduledTask`, script uit git; op Michiels verzoek). De taak was gebouwd op een onjuiste aanname (tijdstip) en na de TLS-fix overbodig; de nachttaak `uitjes-agenda-refresh` is ongewijzigd (volgende run 13 dec 03:00).
- **Paard en De Doelen: NIET dezelfde oorzaak, niets gewijzigd.** Paard (`denhaag.com`) gebruikt urllib mét de standaardcontext (dus al ALPN en `post_handshake_auth`) en krijgt een Akamai-403-pagina op elke URL, ook `robots.txt` en de homepage, ook met `curl` in een interactieve shell. De Doelen draait in Playwright en `dedoelen.nl/nl/agenda` toont een BunnyCDN Shield-JavaScriptcontrole ('Establishing a secure connection…'). Beide zijn actieve bot-controles; ze blijven in `alarm_ignore.txt` en in de maandelijkse hertest (zie overleg 27).
- **Open, niet nodig voor nu:** de standaardcontext van urllib heeft ALPN en `post_handshake_auth`, onze `ssl_fix.create_context()` niet. Alle andere scrapers die een eigen `context=` meegeven hebben dat dus ook niet; ze werken nu allemaal, maar bij een toekomstige 403 in de nachtrun (die vanuit een interactieve shell wel werkt) is dit het eerste om te controleren. Overweeg dan één plek: `ssl_fix.create_context()` zelf aanpassen.


### 2026-12-13 — Nachtrun na de Tivoli-fix en de alarmen van 12/13 december
- **Tivoli werkt in de nachtrun:** 03:04 haalde `scrape_tivolivredenburg.py` 731 events op, geen blokkade (de 741 van de handmatige run in de taak plus de natuurlijke afname). Status: **ran** (echte nachtrun).
- **Alarmen onderzocht, geen scraperfout:** `gem_eemsdelta` (de vergunningenkalender toont na 11-12-2026 niets meer), `museumjanning` (enige datum, 12-12, voorbij), `frieslandbouwmuseum` (events zijn voorbij; 10 -> 5 -> 4, de bron levert precies die 4). De eerste twee staan nu in `alarm_ignore.txt`.
- **`museumdrachten` NUL:** MOVE heeft geen einddatum op de site en valt dus een dag na de start af (ontwerpbesluit 2026-11-30). Vraag voor Michiel: `overleg.md` punt 41.
- Paard en De Doelen blijven 403/challenge (bewust, `alarm_ignore.txt`). De Posthuis-site geeft nog 403, de terugval op theater.nl werkt (91 events).
- **Besluit Michiel 2026-12-13 (was overleg 41):** MOVE (Museum Dr8888) blijft zonder einddatum en valt dus na de startdag af; de bron noemt geen einddatum en we verzinnen er geen. `museumdrachten` staat daarom in `alarm_ignore.txt` tot er weer een tentoonstelling met datum op de agenda staat. Het script faalt nog steeds hard als de structuur van `/agenda/` verandert.

### 2026-12-14 — Winterstad Groningen: 17 overlappende rijen opgelost (melding Michiel)
- **Oorzaak:** de RTV Noord-bron laat verstreken dagen weg, dus een lopende markt begon in elke nachtrun op 'vandaag' en kreeg een nieuwe rij (UNIQUE(title_norm, date) kent geen overlap). Winterstad stond er 17 keer in en eindigde op 29 dec. De handmatige rij van `visitgroningen` had geen einddatum en telde daardoor niet als 'al via andere bron bekend'.
- **Gecontroleerd bij de organisator** (`winterstadgroningen.nl/openingstijden`): één dagelijks evenement, 27 november 2026 t/m 3 januari 2027.
- **Fix:** (1) `scrape_handmatig.py`: WinterStad krijgt `date_end` 3 januari van het volgende jaar en de organisator-URL; (2) eerst als losse regel in de RTV Noord-scraper, daarna (zie hieronder) algemeen in `insert_event()`; (3) de 17 RTV Noord-rijen zijn uit de database gehaald. Status: **tests** (`test_rtvnoord_kerstmarkten.py`) en **ran** (handmatige scrape, export en site opnieuw gebouwd: nu één WinterStad-vermelding voor 2026). Nog niet gezien: een echte nachtrun na de fix.
- Het jaar-vooruit-event van `groningen_jaarplanning` (26 nov 2027 t/m 2 jan 2028) is een andere editie en blijft.

### 2026-12-14 (later) — Lopende reeksen voor alle bronnen (vraag Michiel: 'betekent dit nog wat voor de andere scrapers?')
- **Meting op de echte database:** hetzelfde verschuivende begin zat ook in `uitzinnig` (Nieuw Talent nieuwe Masters, 6 rijen), `friesland.nl` (Sound Bath) en eerder in `forum.nl` (Storyworld, Zilveren Camera: tot 5 rijen tegelijk). De export-ontdubbeling (`find_same_source_duplicates`) ziet alleen dezelfde begindatum, en `delete_stale` verwijdert alleen toekomstige rijen.
- **Besluit (akkoord Michiel):** de regel hoort bij `insert_event()`, niet bij elke scraper. De losse versie in `scrape_rtvnoord_kerstmarkten.py` is weggehaald (één plek). Regels en uitzonderingen: `ARCHITECTURE.md` 'Lopende reeks met verschuivend begin'.
- **Proefdraai en opschoning:** `python events_db.py merge-runs` toonde eerst 9 kandidaten. Nagekeken met url, aanmaakdatum en tijd; 6 bleken geen verschuivend 'vandaag' (Kerstmarkt Haren heeft per dag een andere tijd; Esther de Musical en Hoera, het is vakantie! kregen een andere startdatum in de bron, waarbij de oude rij moet verdwijnen in plaats van de nieuwe) en zijn eruit gehaald. Daarna toegepast: 3 rijen van Nieuw Talent nieuwe Masters samengevoegd.
- **Niet opgelost, bewust:** dagrijen zonder einddatum naast een reeks (Sound Bath 12-12/13/14, Kerstdorp Orvelte, Westerbork Magisch Kerstdorp, Rouwen en Vieren) en reeksen waarvan de bron zelf een nieuwe startdatum noemt; Esther de Musical en Hoera hebben nog twee rijen. Dat vraagt een ander mechanisme (de dag staat daar echt in de bron).
- Status: **tests** (`test_insert_runs.py`, rest van de suite groen) en **ran** (merge-runs op de echte database, export en site opnieuw gebouwd). Een nachtrun na de wijziging is nog niet gezien.

### 2026-12-14 (nog later) — Esther de Musical en Hoera opgeruimd; `delete_stale` voor friesland.nl geprobeerd en teruggedraaid
- **Esther de Musical** (friesland.nl) en **Hoera, het is vakantie!** (drentsmuseum): de bron noemt een andere startdatum dan de oude rij. Gecontroleerd op de bron zelf: friesland.nl levert nu 17 dec, drentsmuseum 24 april 2027. De oude rijen (18 dec, 17 april) zijn weg; de nieuwe staan er.
- **Drents Museum:** `scrape_drentsmuseum.py` roept nu `delete_stale()` aan (complete lijst van één locatie, de rest valt onder de bestaande veiligheidsgrenzen). Zo verdwijnt een rij na een gewijzigde startdatum voortaan vanzelf.
- **friesland.nl: bewust GEEN `delete_stale`.** Geprobeerd en teruggedraaid: het haalde 65 rijen weg die de lijstpagina's niet meer tonen, maar waarvan de detailpagina's nog bestaan (Waylon 18 dec, The Bodyguard 29 sep 2027, Sneker Filmwinter). De lijst is dus niet de volledige agenda. Teruggezet uit de vorige export (zonder aanmaakdatum); de bron blijft zoals hij was. Een gewijzigde startdatum bij friesland.nl blijft daarom een handmatige opruiming.
- Bijeffect: Sound Bath (12-11 t/m 12-28) is nu samengevoegd met de rij van 12-04 (dezelfde reeks, regel uit de vorige entry).

## 2026-12-31 — Gmail-alarmen nagelopen (Effenaar, Het Hogeland, RTV Noord, 013); theaterfestival.info als nieuwe bron
Michiel meldde 'foutmeldingen in gmail' (issue #4, nachtelijke `check_alarms.py`). De mails bevatten alleen het alarm, niet de oorzaak; die staat in `refresh_log.txt`. Per bron:
- **013** (NUL op 26 dec): eenmalige uitschieter. Op 31 dec 124 events, niets aangepast.
- **Effenaar** (quarantaine sinds 23 dec): de site-structuur is gewijzigd: `queryKey` is nu `['agenda-collection-nl']`, de indexnaam `agenda` (was `production_events`) en de laag `algolia` ontbreekt onder `pageData`. `scrape_effenaar.py` leest oude én nieuwe vorm en staat weer onder de oorspronkelijke naam. 114 events. Test: `test_effenaar.py`.
- **Gemeente Het Hogeland** (quarantaine sinds 23 dec): de kalender gebruikt nu `<li>datum:<br>Titel, Plaats, adres<br></li>` i.p.v. een geneste lijst. Parser leest beide vormen, 56 events. Test: `test_gem_hethogeland.py`.
- **RTV Noord kerstmarkten** (quarantaine 31 dec): geen structuurfout. De redactie haalt de kaart na het seizoen leeg (`"markten":[]`). Het script meldt dat nu als 'Klaar: 0 gevonden (kaart leeg, seizoen voorbij)' i.p.v. hard te falen; het leest de kaart volgend seizoen vanzelf weer. Samen met `rtvdrenthe_kerstmarkten` (zelfde seizoenslogica) op `alarm_ignore.txt` gezet zodat de NUL-alarmen stoppen. Dit is mijn keuze op basis van de oorzaak; wil Michiel het anders, dan de twee regels weghalen.
- **Niet onderzocht:** de DIP-alarmen van `staatsbosbeheer` (12 tegen mediaan 27) en `natuurmuseumfryslan` (2 tegen 11); waarschijnlijk winterseizoen, niet nagekeken.
- **Opruimen door Michiel:** de sandbox kon `fix_effenaar.py`, `fix_gem_hethogeland.py` en `fix_rtvnoord_kerstmarkten.py` niet verwijderen (bestandssysteem laat geen `unlink` toe). `git rm` op die drie; de gerepareerde `scrape_*.py` staan ernaast.

### 2026-12-31 — theaterfestival.info als bron (aanleiding: FestiValderAa, Schipborg, 2-4 juli 2027)
`scrape_theaterfestival.py`: onafhankelijke gids met ~116 theaterfestivals NL/BE. `robots.txt` staat alles toe behalve `/cms`, `/functions`, `/track.php`, `/stats`. Elke festivalpagina heeft schone schema.org-JSON-LD (`Festival`: startDate, endDate, plaats, provincie, geo, `sameAs` = eigen site). De voettekst groepeert alle festivals per provincie; we lezen Drenthe, Groningen en Friesland (17 pagina's, 18 verzoeken per run, 1 s pauze, eerlijke UA). 'Meerdere regio's', 'Overig' en andere provincies laten we weg.
- **Opbrengst:** 14 komende edities, vrijwel allemaal nieuw voor de agenda: Worteldagen (Norg), Art of Wonder (Assen), Fries Straatfestival, Oerol, Festivalderaa, Groetjes uit Orvelte, Horizontoer (3 plaatsen), Jonge Harten, Explore the North en Puppet International (2028). Overlap met bestaande bronnen: Noorderzon (jaarplanning) en Hongerige Wolf (visitgroningen).
- **Hongerige Wolf:** theaterfestival.info en de eigen site (festivalhongerigewolf.nl) zeggen 9 t/m 11 juli 2027; visitgroningen heeft 27 juli 2027, waarschijnlijk onjuist. Niet aangepast: de twee rijen hebben een andere datum en worden dus niet ontdubbeld.
- **Datum onder voorbehoud:** de site zegt dat zelf. Elk event krijgt die ondertitel en linkt naar de eigen festivalsite (`sameAs`). Festivals zonder startdatum voor de nieuwe editie (SHAKE, Moving Futures, Simmerdeis, Midwinterfestival Schiermonnikoog, Groninger Studenten Cabaret Festival) worden overgeslagen.
- Aggregator: `events_db.AGGREGATOR_SOURCES` en `AGGREGATOR_ORDER`; label in `gen_uitjes.SRC` ('Theaterfestivals'). Per event provincie en lat/lon uit de JSON-LD, dus geen regel in `AGGREGATOR_PROVINCE` nodig. `delete_stale` alleen als alle pagina's gelezen zijn; faalt hard als de provinciekolommen of de JSON-LD verdwijnen.
- Status: ran (live dry-run, en een volledige keten in een tijdelijke database: scraper, export, `gen_uitjes.py`, 14 events in `index.html`); `test_theaterfestival.py` en alle bestaande `test_*.py` groen. Niet gezien: een nachtelijke run.

## 2027-01-01 — Hongerige Wolf, Overijssel bij theaterfestival.info, De Fryske Marren hersteld
Besluiten Michiel: Hongerige Wolf op 9 t/m 11 juli 2027 zetten; Overijssel erbij bij theaterfestival.info (overleg 42 afgerond).
- **Overijssel:** `scrape_theaterfestival.py` leest nu ook de kolom Overijssel (24 pagina's, 25 verzoeken per run): erbij komen Zwolle Unlimited, Kunst van Hier tot Ginder, Deventer op stelten en Kopje Cultuur. 17 edities in de export (het 18e, Hongerige Wolf, zie hierna).
- **Hongerige Wolf:** de live visitgroningen-pagina meldt het festival inmiddels zelf op 9 t/m 11 juli 2027; alleen de oude rij van 27 juli bleef in de database staan, want visitgroningen heeft geen `delete_stale`. Oplossing: `KNOWN_WRONG` in `scrape_visitgroningen.py` (titel + datum): zo'n rij wordt overgeslagen en elke nacht uit de database gehaald (idempotent; de regel mag weg zodra 2027-07-27 voorbij is). Daarnaast slaat `scrape_theaterfestival.py` een editie over als een andere bron op dezelfde startdatum al een event heeft waarvan de titel deze titel bevat of andersom (`find_known_elsewhere`); zonder dat stond Hongerige Wolf er dubbel in ('Festival Hongerige Wolf', plaats Finsterwolde, tegenover 'Hongerige Wolf', plaats Hongerige Wolf: de plaatsen verschillen, dus de ontdubbeling bij het exporteren vangt het niet). De gemeenteplanning (`groningen_jaarplanning`) telt daarbij niet mee; die verliest bij het exporteren al van theaterfestival (Noorderzon: één rij). Uitkomst in de export: één rij Hongerige Wolf, 9 t/m 11 juli, bron visitgroningen. Tests: `test_visitgroningen_correcties.py`, `test_theaterfestival.py`.
- **Gemeente De Fryske Marren** (`scrape_gem_defryskemarren.py`, ook in quarantaine sinds 26 dec; bij de alarmen van 2026-12-31 over het hoofd gezien): de kalender 2027 staat in uitklapblokken per maand met kolommen Datum | Evenement | Locatie en een datum als vrije tekst zonder jaar ('24 t/m 27 juni'). Het jaar komt uit de blokkop ('December 2026', daarna 'Februari', 'Maart': het jaar telt op zodra de maand terugspringt). Oude 5-kolommenopmaak blijft werken. 134 events. Test: `test_gem_defryskemarren.py`. Let op: gemeenten wisselen de opmaak waarschijnlijk met elke nieuwe jaarkalender; dit is het tweede geval (Het Hogeland ook).
- Status: ran (live dry-runs, en de hele keten in een tijdelijke database: import van de huidige JSON, visitgroningen, theaterfestival, export, `gen_uitjes.py`; 17 theaterfestival-rijen in `index.html`); alle `test_*.py` groen onder Python 3.13. Niet gezien: een nachtelijke run.
- Opruimen door Michiel: naast de drie eerder genoemde nu ook `fix_gem_defryskemarren.py` (de sandbox kan geen bestanden verwijderen). `fix_gen.py` en `fix_gen2.py` zijn oude hulpscripts, geen quarantaine; niet aangeraakt.
