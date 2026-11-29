"""
test_dedupe.py — regressietests voor events_db.find_cross_source_duplicates()

Gebruik:  python test_dedupe.py          (geeft exitcode 1 bij een mislukte test)

De gevallen komen uit echte data van 2026-11-28: elk 'moet weg'-geval is een echt
duplicaat dat we wilden vangen, elk 'moet blijven'-geval een valse match die we bij het
bouwen (Michiel: 'goed de dubbelcheck inbouwen') tegenkwamen. Draai dit na elke wijziging
aan de ontdubbelregels of de bron-prioriteit (SOURCE_TIER_OVERRIDE, AGGREGATOR_ORDER).
"""

import sys

from events_db import find_cross_source_duplicates, find_same_source_duplicates

_next_id = [0]


def row(source, title, date='2027-01-01', time=None, venue=None, city=None, location=None):
    _next_id[0] += 1
    return {'id': _next_id[0], 'source': source, 'title': title, 'date': date,
            'time': time, 'venue': venue, 'city': city, 'location': location}


def removed(*rows):
    gone = find_cross_source_duplicates(list(rows))
    return {r['title'] for r in rows if r['id'] in gone}


FAILED = []


def check(name, got, expected):
    ok = got == set(expected)
    print(f"{'OK  ' if ok else 'FAIL'} {name}" + ('' if ok else f"\n       verwacht weg: {set(expected)}\n       kreeg weg:    {got}"))
    if not ok:
        FAILED.append(name)


# ---- moet WEG --------------------------------------------------------------------------
agg = row('visitgroningen', 'Amerikaanse rockband TOTO komt naar Stadspark Groningen', city='Groningen')
direct = row('summerstage', 'TOTO', time='18:00', venue='Stadspark Groningen (Summerstage)', city='Groningen')
check('TOTO: korte naam + gedeeld venuewoord (Stadspark)', removed(agg, direct), {agg['title']})

agg = row('friesland.nl', 'KAMELEON - Sadettin K.', time='20:15', city='Heerenveen')
direct = row('posthuistheater', 'Kameleon', time='20:15', venue='Posthuis Theater, Heerenveen', city='Heerenveen')
check('Korte naam + zelfde starttijd (Kameleon)', removed(agg, direct), {agg['title']})

agg = row('visitgroningen', 'Robbie Williams komt naar Stadspark Groningen', city='Groningen')
direct = row('summerstage', 'Robbie Williams', time='18:00', venue='Stadspark Groningen (Summerstage)', city='Groningen')
check('Lange kern (>= 10 tekens) als heel woord', removed(agg, direct), {agg['title']})

v1 = row('visitgroningen', 'Heideroosjes + support', city='Groningen')
v2 = row('visitgroningen', 'Heideroosjes (NL) + Tim Vantol (NL)', city='Groningen')
d = row('vera', 'Heideroosjes', city='Groningen')
check('Twee aggregator-rijen van dezelfde directe bron (zelfde kern)', removed(v1, v2, d), {v1['title'], v2['title']})

hv = row('visitgroningen', 'Matthäus Passion', time='20:00')
fr = row('friesland.nl', 'Matthäus Passion', time='20:00')
check('Twee aggregators, exact gelijke titel: de lagere bron (friesland.nl) valt weg', removed(hv, fr), {fr['title']})

jp = row('groningen_jaarplanning', 'Hullabaloo Festival', city='Groningen')
hv = row('visitgroningen', 'Hullabaloo Festival 2027', city='Groningen')
check('Planning verliest van aggregator', removed(jp, hv), {jp['title']})

# ---- moet BLIJVEN -----------------------------------------------------------------------
a = row('drenthe.nl', 'Kerstmarkt | Wezup', city='Wezup')
d = row('rtvnoord_kerstmarkten', 'Kerstmarkt', city='Siddeburen', time='16:00')
check('Zelfde woord, andere plaats -> geen duplicaat', removed(a, d), set())

a = row('friesland.nl', 'De grote Sinterklaasshow', city='Sneek')
d = row('ontdekpoort', 'Sinterklaas', city='Sneek', time='16:00')
check("'sinterklaas' zit niet als heel woord in 'sinterklaasshow'", removed(a, d), set())

a = row('visitgroningen', 'Rock the Block', city='Groningen', venue='Oosterpoort')
d = row('vera', 'Rock', city='Groningen', venue='Vera')
check('Korte naam zonder extra bewijs', removed(a, d), set())

a = row('drenthe.nl', 'Nationaal Theaterweekend 2027 - Blind date Toneel')
b = row('visitgroningen', 'Nationaal Theaterweekend 2027')
check('Twee aggregators: titel bevat de andere -> NIET ontdubbelen', removed(a, b), set())

a = row('friesland.nl', 'Kerstconcert', city='Leeuwarden')
d1 = row('lawei', 'Kerstconcert', city='Leeuwarden')
d2 = row('posthuistheater', 'Kerstconcert Noord', city='Leeuwarden')
check('Dubbelzinnig (matcht twee verschillende winnaars) -> niets verwijderen', removed(a, d1, d2), set())

d1 = row('vera', 'Zelfde Naam Hier', city='Groningen')
d2 = row('simplon', 'Zelfde Naam Hier', city='Groningen')
check('Direct tegen direct wordt nooit aangeraakt', removed(d1, d2), set())

d1 = row('vera', 'Library Card', date='2026-12-04')
a = row('visitgroningen', 'Library Card (NL) + support', date='2026-12-05')
check('Andere datum -> geen duplicaat', removed(d1, a), set())

a = row('gem_achtkarspelen', 'Kerstmarkt Augustinusga', date='2026-12-11', time='09:00')
d = row('rtvnoord_kerstmarkten', 'Kerstmarkt', date='2026-12-11', time='16:00', city='Siddeburen')
check("Algemeen woord ('Kerstmarkt') zonder bewijs van dezelfde plek -> blijven allebei", removed(a, d), set())

a = row('gem_tytsjerksteradiel', 'Winterfair', date='2026-12-19', city=None)
d = row('drenthe.nl', 'Winterfair in de Hoolten Klinte Appelsch', date='2026-12-19', city='Appelscha')
check("Algemeen woord ('Winterfair') in een andere plek -> blijven allebei", removed(a, d), set())

a = row('gem_hethogeland', 'Kerstmarkt', date='2026-12-11', time='16:00', city='Leek')
d = row('rtvnoord_kerstmarkten', 'Kerstmarkt Leek', date='2026-12-11', time='16:00', city='Leek')
check('Algemeen woord MET zelfde plaats en tijd -> wel ontdubbeld (gemeente verliest)', removed(a, d), {a['title']})

a = row('gem_tytsjerksteradiel', 'Oliebollenloop', date='2026-12-31')
d = row('friesland.nl', 'Oliebollenloop Burgum', date='2026-12-31', city='Burgum')
check('Eigenaardige naam (niet algemeen) -> ontdubbeld ook zonder plaats', removed(a, d), {a['title']})

# ---- omgekeerde titelvolgorde, zaalnaam in de titel, varianten van één voorstelling (2026-11-29) ----
a = row('drenthe.nl', 'Liefdesbrieven - Anne Wil Blankers en Hans Croiset', date='2026-12-06')
d = row('atlastheater', 'Anne Wil Blankers en Hans Croiset - Liefdesbrieven', date='2026-12-06', time='14:30')
check("Omgekeerde titelvolgorde ('A - B' = 'B - A') -> ontdubbeld", removed(a, d), {a['title']})

a = row('uitdrachten', 'Kerstdiner in De Lawei', date='2026-12-27', venue='De Lawei', city='Drachten')
d = row('lawei', 'Kerstdiner - 5-gangen onbezorgd genieten', date='2026-12-27', venue='Schouwburg De Lawei', city='Drachten')
check("Gedeelde zaalnaam in de titel ('... in De Lawei') telt niet mee -> ontdubbeld", removed(a, d), {a['title']})

a = row('drenthe.nl', 'Kerstavond met Urker Gemengd Koor Immanuel', date='2026-12-24')
d = row('concertgebouw', 'Kerstavond in Het Concertgebouw', date='2026-12-24', venue='Het Concertgebouw')
check("Zaalnaam alleen bij de ene rij weghalen mag niet: 'Kerstavond' blijft algemeen -> blijven", removed(a, d), set())

a = row('friesland.nl', 'De grote Sinterklaasshow', date='2026-11-29')
d = row('kielzog', 'De Grote Full Minties Sinterklaasshow', date='2026-11-29')
check("Niet-aaneengesloten woorden uit een algemene titel -> blijven allebei", removed(a, d), set())

a1 = row('drenthe.nl', 'De Notenkraker', date='2026-12-08', city='Hoogeveen')
a2 = row('drenthe.nl', 'De Notenkraker - Staatsopera van Stara Zagora', date='2026-12-08', city='Hoogeveen')
d = row('detamboer', 'De Notenkraker Ballet van Staatsopera Stara Zagora', date='2026-12-08', time='19:30', venue='De Tamboer, Hoogeveen')
check("Twee titelvarianten van dezelfde voorstelling uit één bron -> beide weg", removed(a1, a2, d), {a1['title'], a2['title']})

a = row('visitgroningen', 'Nikola Meeuwsen - + support: Nikola Meeuwsen', date='2026-12-18')
d1 = row('spotgroningen.nl', 'Nikola Meeuwsen', date='2026-12-18', venue='Spot Groningen')
d2 = row('spotgroningen.nl', 'Nikola Meeuwsen + support: Liam Nassereddine', date='2026-12-18', venue='Oosterpoort, Groningen', time='19:45')
check("Winnaar-bron meldt dezelfde show onder twee titels -> geen dubbelzinnigheid", removed(a, d1, d2), {a['title']})

a = row('drenthe.nl', 'Nieuwjaarsconcert Noord Nederlands Orkest', date='2027-01-07', venue='Theater De Tamboer')
d = row('spotgroningen.nl', 'Noord Nederlands Orkest Hanzevast Nieuwjaarsconcert', date='2027-01-07', time='20:15', venue='Oosterpoort, Groningen')
d['province'] = 'Groningen'
check("Aggregator van een andere provincie dan de directe bron (zelfde orkest, dezelfde dag) -> blijven allebei", removed(a, d), set())

# ---- twee rijen van DEZELFDE bron voor één event (2026-11-29) ----
def removed_same(*rows):
    gone = find_same_source_duplicates(list(rows))
    return {r['title'] for r in rows if r['id'] in gone}


def urlrow(source, title, url, **kw):
    r = row(source, title, **kw)
    r['url'] = url
    return r


a = urlrow('grandtheatregroningen', 'The Grand Pillow Society -', 'https://x/pillow-november', date='2026-11-29')
b = urlrow('grandtheatregroningen', 'The Grand Pillow Society - United We Stand, open mic special', 'https://x/pillow-november', date='2026-11-29')
check("Zelfde bron + zelfde url, titel is begin van de andere -> korte valt weg", removed_same(a, b), {a['title']})

a = urlrow('x', 'Hamlet', 'https://x/hamlet', date='2027-01-05', time='14:00')
b = urlrow('x', 'Hamlet - matinee', 'https://x/hamlet', date='2027-01-05', time='20:15')
check("Zelfde url, titelbegin maar twee verschillende tijden -> blijven allebei", removed_same(a, b), set())

a = urlrow('rtvnoord_kerstmarkten', 'Kerstmarkt', 'https://rtv/lijst', date='2026-12-11', city='Siddeburen')
b = urlrow('rtvnoord_kerstmarkten', 'Kerstmarkt Meeden', 'https://rtv/lijst', date='2026-12-11', city='Meeden')
check("Zelfde lijst-url maar twee plaatsen ('Kerstmarkt' / 'Kerstmarkt Meeden') -> blijven allebei", removed_same(a, b), set())

a = urlrow('rtvnoord_kerstmarkten', 'Kerstmarkt', 'https://rtv/lijst', date='2026-12-11')
b = urlrow('rtvnoord_kerstmarkten', 'Kerstmarkt Bellingwolde', 'https://rtv/lijst', date='2026-12-11')
check("Algemene titel zonder plaats, zelfde lijst-url -> blijft (kan een ander dorp zijn)", removed_same(a, b), set())

print()
if FAILED:
    print(f'{len(FAILED)} test(s) mislukt: {FAILED}')
    sys.exit(1)
print('Alle ontdubbel-tests geslaagd.')
