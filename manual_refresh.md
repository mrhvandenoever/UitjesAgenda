# Handmatige ververs: bronnen die een script niet kan lezen

Besluit Michiel 2026-11-29 (decisions.md): Claude leest als persoonlijk assistent een pagina in Michiels eigen
Chrome (Claude-in-Chrome-extensie) en voegt toe wat ontbreekt. Volgorde blijft: scripts eerst, dan goedkope AI,
dan dure AI; streef altijd naar zo veel mogelijk in scripts. Dit hoort daarom alleen bij bronnen achter een
bot-challenge (`blocked_sources.txt`).

## Grenzen (niet onderhandelbaar)
- Lees alleen via de browser-tools (tabblad openen, pagina's lezen). Geen cookie of toegangsbewijs overnemen in
  een script, geen Playwright of onzichtbare browser, geen User-Agent vervalsen.
- Verschijnt er een CAPTCHA, vinkje of "verifieer dat je een mens bent"? STOP. Michiel klikt zelf. Meld het in
  het eindbericht en voeg niets toe.
- Chrome niet verbonden of pagina laadt niet? Probeer één keer opnieuw, stop dan en meld het. Niet blijven proberen.
- Sluit het tabblad dat je opende. Raak Michiels eigen tabs niet aan.

## Posthuis Theater (Heerenveen), elke 2 weken (1e en 15e van de maand)
1. Haal de eerste pagina op: `https://www.posthuistheater.nl/agenda`. Onderaan staat "van N" (aantal pagina's).
2. Lees pagina 1 t/m N met `https://www.posthuistheater.nl/agenda?p54_page=K`. NIET `?page=K`: dat geeft steeds
   pagina 1. Gebruik `get_page_text` (geen screenshots), meerdere pagina's per `browser_batch`.
3. Zet elk event in een JSON-lijst `{"title","date","time","venue","price"}`:
   - `title` = "Artiest - Productie" (zoals de site: eerste regel, tweede regel). Datum met jaar uit het
     seizoen (dec = huidig jaar, jan-jun = volgend jaar). `time` leeg bij "Speeldata".
   - Locatie op de site -> `venue`: Theaterzaal of geen locatie = `Posthuis Theater, Heerenveen`; Jachtweide =
     `Posthuis Theater (Jachtweide), Heerenveen`; Sociëteitszaal = `Posthuis Theater (Sociëteitszaal), Heerenveen`;
     Terbandster Tsjerke = `Terbandster Tsjerke, Terband`; Parkhotel Tjaarda = `Parkhotel Tjaarda, Oranjewoud`;
     Parochie Kerk = `Parochie Kerk, Heerenveen` (Michiel 2026-12-07, via Shazam/Bandsintown: kerk in het centrum van Heerenveen; precieze naam en adres onbekend).
   - SLAAF OVER: events met zaal "... Lawei" (Dans/Klassiek in de Lawei: die horen bij De Lawei), events met
     status "geannuleerd".
   - Prijs als `€ 28,00` (bereik: `€ 10,00–15,00`); geen prijs = weglaten.
   - Bij "Speeldata" met meer dan één datum: elke zichtbare datum een eigen event.
4. Sla de JSON op in de scratchpad of `%TEMP%` (niet in de repo) en draai:
   `python add_manual_events.py <bestand.json> --source posthuistheater --dry-run`, controleer de uitvoer en draai
   dan zonder `--dry-run`. Het script slaat events over die er al zijn (zelfde dag, overlappende titelwoorden).
5. Draai `python events_db.py export` en `python gen_uitjes.py`; de nachtelijke run commit en pusht.
6. Meld in het eindbericht: aantal pagina's gelezen, toegevoegd, al aanwezig, en iets opvallends.

Stand eerste volledige ververs (2026-11-29): 18 pagina's, ruim 120 events (zonder Lawei), 13 toegevoegd, de rest stond al
in de DB via de theater.nl-terugval.

## Andere bronnen
De Lawei, De Doelen en Paard staan ook in `blocked_sources.txt`. Voor die bronnen geldt dezelfde werkwijze, maar
alleen na een expliciet verzoek van Michiel; De Lawei komt via theater.nl en uitdrachten al goed binnen.
