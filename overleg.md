# Overleg — UitjesAgenda

Werkdocument voor het plan-overleg: **alleen de nog openstaande keuzes** waar een besluit van Michiel voor nodig is.

**Structuur (aangescherpt 2026-11-29, Michiel)**: een punt dat is afgerond verdwijnt hier. De onderbouwing van het besluit staat dan
in `decisions.md` (op datum), de to-do in `plan.md`. Punt-nummers worden niet hergebruikt; code-comments en `decisions.md` verwijzen
nog op nummer naar afgeronde punten (bv. 'punt 13'): zoek dat nummer in `decisions.md`. De volledige oude tekst van overleg.md (inclusief het archief
van de punten 1-31) staat in git: `git show bf885a3:overleg.md`.

## Open vragen / te bespreken

### 34. Visit Groningen: regiopagina's als extra bron? (nieuw 2026-11-29)
- Oldambt verwijst voor evenementen naar `visitgroningen.nl/nl/plekken/oldambt/uitagenda-oldambt`. De meeste items stonden al in de agenda; 2x 'Film: Vier Minus Drei' staan alleen op de regiopagina, niet in de hoofdlijst `uitgaan` die wij lezen. *Voorstel:* alleen als je films/regio-extra's wilt: de regiopagina's (`/plekken/<regio>/uitagenda-<regio>`) als extra pagina's in `scrape_visitgroningen.py` meenemen. Anders laten staan.

### 33. Geblokkeerde zalen: mailen om een feed? (nieuw 2026-11-29)
- Posthuis Theater en De Lawei (BunnyCDN), De Doelen, Paard en 10 gemeenten staan achter een bot-controle. Een mail met de vraag om een feed/ICS of een allowlist voor onze bot is de enige structurele oplossing (Posthuis loopt nu via een 2-wekelijkse Chrome-ververs, De Lawei via theater.nl + Uit Drachten). *Voorstel:* ik schrijf een conceptmail aan info@posthuistheater.nl en De Lawei; jij verstuurt. Ja/nee?

### 32. Concertgebouw: popartiesten onder 'Klassiek' (nieuw 2026-11-29)
- Het Concertgebouw heeft 'klassiek' als terugval (378 events). Zo'n 10 losse popartiesten (Ben Folds, Salvador Sobral, Jorge Drexler, Karsu, Mariza, Silje Nergaard, ...) staan daardoor onterecht als klassiek; de pagina's geven geen genre. *Opties:* (a) laten staan, (b) een kleine lijst artiestnamen -> pop (onderhoud nodig). *Voorstel:* (a) tot het storend wordt. De Doelen en Tivoli zijn gemengd en houden 'pop' als terugval.

### 25. Tijd en beschrijving op de kaart: mobiel nog te controleren
- Gebouwd 2026-11-28 (starttijd vóór de plaats; beschrijving als tooltip). Desktop gezien (screenshot 2026-11-29). **Nog te doen: kijk op je telefoon** of de tijd er goed uitziet en of de tooltip bereikbaar is (hover bestaat niet op een telefoon). Werkt dat niet: tik-om-uit-te-klappen bouwen.

### 20. Account-systeem (Supabase) verder trekken? (klein, open)
- Supabase draait (Auth + `favorites`-tabel met RLS) voor Favorieten. Nog niet besloten: komt er ooit OAuth ('inloggen met Google'), en wordt het accountsysteem breder getrokken dan Favorieten (instellingen, of Admin, zie punt 11)? Open aanbeveling uit de advisor: 'Leaked Password Protection' in Supabase zelf aanzetten.

### 13. Exposities: scope (kern is gebouwd)
- Open: alleen Groningen stad (waar Kunstpunt vooral zit), of gerichter Drenthe/Friesland-musea en -galerieën apart zoeken (sluit aan bij punt 6)? Museum aan de A (voorheen Scheepvaartmuseum) is dicht tot medio 2027: pas relevant zodra het heropent (alleen een toekomstige trigger).

### 11. Admin-scherm (richting bepaald 2026-08-15, nog niet gebouwd)
- Scope: alleen een lokale/read-only weergave (scraper-status, event-aantallen per bron, laatste refresh), geen backend en geen bewerken via de site. Open: exacte inhoud en vormgeving, en hoe 'lokaal-only' technisch werkt (alleen localhost, een niet-gelinkte URL, of een los lokaal script). Supabase (punt 20) zou later een echte beheerdersweergave mogelijk maken; niet besloten.

### 6. Landelijke uitbreiding
- Ambitie: de tool op termijn landelijk maken (nu vooral Noord-Nederland + landelijke podia). Nader te bepalen: schaal, of de scraper-architectuur dat aankan, prioritering t.o.v. de rest. Zie ook punt 13 (dezelfde 'hoe ver breiden we uit'-vraag, concreet voor Exposities).

## Status

Laatste sessie: 2026-11-29. Samenvatting en de actuele open lijst: `plan.md`. Sessie-voor-sessie-geschiedenis: `decisions.md` (op datum) en git.
