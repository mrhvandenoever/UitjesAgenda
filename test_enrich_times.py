"""
test_enrich_times.py — regressietests voor enrich_times.extract_time()

Gebruik:  python test_enrich_times.py    (exitcode 1 bij een mislukte test)
De HTML-stukjes zijn ingekort uit echte detailpagina's van 2026-11-29.
"""
import sys

from enrich_times import extract_time

FAILED = []


def check(name, got, expected):
    ok = got == expected
    print(f"{'OK  ' if ok else 'FAIL'} {name}" + ('' if ok else f"\n       verwacht {expected!r}, kreeg {got!r}"))
    if not ok:
        FAILED.append(name)


def ld(*starts):
    items = ','.join('{"@type":"Event","startDate":"%s"}' % s for s in starts)
    return f'<html><script type="application/ld+json">[{items}]</script><body>x</body></html>'


# Tivoli: startDate is de INLOOP, 'Aanvang' staat als tekst achter de tijd
tivoli = ('<script type="application/ld+json">{"startDate":"2026-11-29T19:00"}</script>'
          '<main>BENR 19:00 Deuren open 20:00 Aanvang 21:20 Verwachte eindtijd</main>')
check("Tivoli: '20:00 Aanvang' gaat voor de JSON-LD (inloop 19:00)", extract_time(tivoli, '2026-11-29', 'tivolivredenburg'), '20:00')
check("Label 'Aanvang: 20.15' achter het woord", extract_time('<p>Aanvang: 20.15 uur</p>', '2026-12-01', 'x'), '20:15')
check("Twee verschillende Aanvang-tijden -> val terug op JSON-LD van die dag",
      extract_time('<p>Aanvang 14:00</p><p>Aanvang 20:00</p>' + ld('2026-12-01T20:00:00'), '2026-12-01', 'x'), '20:00')
check("JSON-LD zonder label: tijd van die dag", extract_time(ld('2026-12-02T20:15:00+01:00'), '2026-12-02', 'paradiso'), '20:15')
check("JSON-LD met 'gepubliceerd'-stempel van een andere dag wordt genegeerd",
      extract_time(ld('2026-11-01T11:13:49+01:00', '2026-11-29T11:00:00'), '2026-11-29', 'drenthe.nl'), '11:00')
check("Meerdere voorstellingen op dezelfde dag -> geen tijd",
      extract_time(ld('2026-12-05T14:00:00', '2026-12-05T20:00:00'), '2026-12-05', 'x'), None)
check("Andere dagen in de lijst tellen niet mee", extract_time(ld('2026-12-06T20:00:00'), '2026-12-05', 'x'), None)
check("Middernacht (00:00) is geen tijd", extract_time(ld('2026-12-05T00:00:00'), '2026-12-05', 'x'), None)
check("Alleen een datum zonder tijd", extract_time(ld('2026-11-29'), '2026-11-29', 'uitdrachten'), None)
check("De Nieuwe Kolk: UTC 'Z' wordt lokale tijd (13:00Z = 14:00)",
      extract_time(ld('2026-11-29T13:00:00Z'), '2026-11-29', 'denieuwekolk.nl'), '14:00')
check("Zomertijd: 18:30Z = 20:30", extract_time(ld('2027-07-10T18:30:00Z'), '2027-07-10', 'denieuwekolk.nl'), '20:30')
check("Doornroosje: lokale tijd met +00:00-label blijft staan",
      extract_time(ld('2026-11-29T19:45:00+00:00'), '2026-11-29', 'doornroosje'), '19:45')
check("Forum: tijd met 7 decimalen", extract_time(ld('2026-11-29T20:30:00.0000000'), '2026-11-29', 'forum.nl'), '20:30')
check("Geen JSON-LD en geen label -> geen tijd", extract_time('<p>Kom langs! Open om 10.00</p>', '2026-11-29', 'x'), None)
check("Kapotte JSON-LD crasht niet", extract_time('<script type="application/ld+json">{kapot</script>', '2026-11-29', 'x'), None)

check("Simplon: 'Open 20:00 Start 20:45' -> start, niet open",
      extract_time('<p>Open 20:00 Start 20:45 Locatie Bovenzaal</p>', '2026-12-02', 'simplon'), '20:45')
check("Vera: 'doors: 20:00 - 20:30 | start: 20:30'",
      extract_time('<p>doors: 20:00 - 20:30 | start: 20:30 File under: Drama</p>', '2026-12-05', 'vera'), '20:30')
check("Grand Theatre: '19:00 Start programma' (niet de tijd erna)",
      extract_time('<p>Tijdschema 18:00 Diner 19:00 Start programma 21:30 Vertrek</p>', '2026-11-29', 'grandtheatregroningen'), '19:00')
check("Melkweg: tijd achter weekdag + datum", extract_time('<h1>Def & brittneySGAT zo 29 nov 19:30 OZ Uitverkocht</h1>', '2026-11-29', 'melkweg'), '19:30')
check("AFAS Live: 'Deuren open om 09:30uur'", extract_time('<p>EsDeeKid - Deuren open om 09:30uur 25 jaar</p>', '2026-12-05', 'afaslive'), '09:30')
check("Kielzog: tijd direct na de datum van het event",
      extract_time('<p>Kaarten Rang 1 Normaal Zo 29 nov 2026 16:00 - 17:00 De Grote Full</p>', '2026-11-29', 'kielzog'), '16:00')
check("Datum+tijd: een andere datum op dezelfde pagina telt niet",
      extract_time('<p>vrijdag, 4 dec 2026 04-12-2026 10:00 uur - 16:00 uur zaterdag, 5 dec 2026 05-12-2026 11:00 uur</p>', '2026-12-05', 'staatsbosbeheer'), '11:00')
check("Datum+tijd: twee tijden op dezelfde dag -> geen tijd",
      extract_time('<p>29-11-2026 10:00 uur 29-11-2026 14:00 uur</p>', '2026-11-29', 'staatsbosbeheer'), None)
check("Datum+tijd: '5 december' mag niet '15 december' pakken",
      extract_time('<p>Zondag 15 december 20:00</p>', '2026-12-05', 'forum.nl'), None)

print()
if FAILED:
    print(f'{len(FAILED)} test(s) mislukt: {FAILED}')
    sys.exit(1)
print('Alle tijd-tests geslaagd.')
