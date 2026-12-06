"""
musea.py — de statische museumgids voor de modus 'Musea' in de site (gen_uitjes.py).

Eén bron van waarheid voor: de lijst musea (naam, plaats, provincie, website, beschrijving van wat er te zien is,
coördinaten voor de afstandsfilter en openingstijden voor de 'Nu open'-filter) én voor de bronlabels van de scrapers.
Sleutel = de `source` van de scraper; musea zonder agenda-scraper staan hier ook (sleutel vrij te kiezen).
Een nieuw museumscript komt hier bij (test_musea.py laat falen als een scrape_*museum*.py ontbreekt).
Aggregators (kunstpuntgroningen, uitzinnig, visitgroningen, drenthe.nl, friesland.nl) horen er niet in.

Openingstijden: tekst in de vorm 'di-zo 10:00-17:00; zo 12:00-17:00' (zie parse_uren). Handmatig nagelopen op de
museumsite en met `gecontroleerd` gedateerd; `uren_geldig_tot` (seizoen) zorgt dat de site na die datum niet meer
beweert dat een museum open is. `uren=None` betekent: tijden onbekend of wisselend, de kaart verwijst naar de site.
Opnieuw nalopen: zie ARCHITECTURE.md §Musea.
"""
from dataclasses import dataclass

DAGEN = ('ma', 'di', 'wo', 'do', 'vr', 'za', 'zo')


def _parse_dagen(tekst):
    dagen = []
    for deel in tekst.split(','):
        if '-' in deel:
            van, tot = (DAGEN.index(d) for d in deel.split('-'))
            if van > tot:
                raise ValueError(f'dagenreeks loopt achteruit: {deel!r}')
            dagen += range(van, tot + 1)
        else:
            dagen.append(DAGEN.index(deel))
    return dagen


def _parse_blokken(tekst):
    blokken = []
    for deel in tekst.split(','):
        open_, sep, dicht = deel.strip().partition('-')
        for tijd in (open_, dicht):
            if len(tijd) != 5 or tijd[2] != ':' or not (tijd[:2] + tijd[3:]).isdigit():
                raise ValueError(f'tijd moet HH:MM zijn: {deel!r}')
        if not sep or open_ >= dicht:
            raise ValueError(f'openingstijd moet voor de sluitingstijd liggen: {deel!r}')
        blokken.append((open_, dicht))
    return tuple(blokken)


def parse_uren(tekst):
    """'di-zo 10:00-17:00; zo 12:00-17:00' -> tuple van 7 dagen (ma..zo), elk een tuple van (open, dicht)-paren.
    Latere delen overschrijven eerdere; 'gesloten' haalt een dag leeg. Ongeldige invoer geeft ValueError."""
    week = [()] * 7
    for segment in tekst.split(';'):
        segment = segment.strip()
        if not segment:
            continue
        dagen_tekst, _, rest = segment.partition(' ')
        blokken = () if rest.strip() == 'gesloten' else _parse_blokken(rest.strip())
        for dag in _parse_dagen(dagen_tekst):
            week[dag] = blokken
    return tuple(week)


def format_uren(week):
    """Week -> [('ma', 'gesloten'), ('di–zo', '10:00–17:00')]: aaneengesloten dagen met dezelfde tijden worden samengevoegd."""
    groepen = []
    for dag, blokken in enumerate(week):
        if groepen and groepen[-1][2] == blokken:
            groepen[-1][1] = dag
        else:
            groepen.append([dag, dag, blokken])
    return [(DAGEN[a] if a == b else f'{DAGEN[a]}–{DAGEN[b]}',
             ', '.join(f'{o}–{c}' for o, c in blokken) or 'gesloten') for a, b, blokken in groepen]


@dataclass(frozen=True)
class Museum:
    key: str
    naam: str
    plaats: str
    provincie: str
    url: str
    lat: float
    lon: float
    beschrijving: str
    uren: tuple | None = None          # week van parse_uren, of None = onbekend/wisselend
    uren_geldig_tot: str = ''          # ISO-datum; daarna zegt de site niets meer over open/dicht
    uren_opmerking: str = ''
    uren_url: str = ''                 # pagina met de actuele tijden (anders url)
    gesloten: str = ''                 # tekst als het museum nu langere tijd dicht is (verbouwing, seizoen)
    dicht_op: tuple = ()               # ISO-data waarop het museum bij uitzondering dicht is (feestdagen)
    gecontroleerd: str = ''            # ISO-datum waarop de tijden zijn nagelopen


def _m(key, naam, plaats, provincie, url, lat, lon, beschrijving, uren=None, **extra):
    return Museum(key, naam, plaats, provincie, url, lat, lon, beschrijving,
                  parse_uren(uren) if uren else None, **extra)


NU = '2026-12-06'
KERST = ('2026-12-25', '2027-01-01')



_LIJST = [
    # ---------------- Groningen ----------------
    _m('groningermuseum', 'Groninger Museum', 'Groningen', 'Groningen', 'https://www.groningermuseum.nl', 53.21228, 6.56603,
       'Opvallend gebouw bij het station met kunst en design: moderne en hedendaagse kunst, mode, glas en keramiek, '
       'Groninger geschiedenis en wisselende grote tentoonstellingen.',
       'di-zo 10:00-17:00', dicht_op=KERST, gecontroleerd=NU, uren_url='https://www.groningermuseum.nl/plan-je-bezoek'),
    _m('universiteitsmuseum', 'Universiteitsmuseum Groningen', 'Groningen', 'Groningen', 'https://www.rug.nl/museum/', 53.21849, 6.56338,
       'Museum van de Rijksuniversiteit Groningen (opgericht 1614) over wetenschap en de geschiedenis van de universiteit, '
       'met wisselende tentoonstellingen.',
       'di-vr 11:00-17:00; za-zo 12:00-17:00', uren_opmerking='In schoolvakanties en in juli en augustus ook op maandag open.',
       gecontroleerd=NU, uren_url='https://www.rug.nl/museum/visitor-information/'),
    _m('fraeylemaborg', 'Fraeylemaborg', 'Slochteren', 'Groningen', 'https://fraeylemaborg.nl', 53.21545, 6.80964,
       'Historische borg met museum in een landgoed met park en tuin bij Slochteren: ingerichte vertrekken, '
       'collectie en wisselende tentoonstellingen.',
       'di-vr 10:00-17:00; za-zo 13:00-17:00', uren_opmerking='Feestdagen: zie de site.', gecontroleerd=NU),
    _m('menkemaborg', 'Menkemaborg', 'Uithuizen', 'Groningen', 'https://menkemaborg.nl', 53.40493, 6.68389,
       'Goed bewaard gebleven borg uit de 17e/18e eeuw met ingericht interieur, schilderijen, sierlijke tuinen en een singel.',
       'di-zo 10:00-16:00', uren_geldig_tot='2026-12-31',
       uren_opmerking='Winterseizoen oktober t/m december; in januari en februari gesloten. Tijden uit museumlistings, de eigen site gaf ze niet prijs.',
       gecontroleerd=NU, uren_url='https://menkemaborg.nl/bezoek/openingstijden/'),
    _m('veenkoloniaalmuseum', 'Veenkoloniaal Museum', 'Veendam', 'Groningen', 'https://www.veenkoloniaalmuseum.nl', 53.10716, 6.876,
       'Museum over het leven in de Veenkoloniën: vervening, scheepvaart en landbouw, met wisselende tentoonstellingen. '
       'Gevestigd bij Cultuurcentrum Van Beresteyn.',
       'di-vr 10:00-17:00; za-zo 13:00-17:00; ma 13:00-17:00', dicht_op=('2026-12-25', '2027-01-01'), gecontroleerd=NU,
       uren_opmerking='Feestdagen 13:00-17:00; gesloten op Koningsdag, 5 mei, eerste Kerstdag en Nieuwjaarsdag.',
       uren_url='https://www.veenkoloniaalmuseum.nl/bezoek-het-museum/plan-uw-bezoek'),
    _m('museumstadappingedam', 'Museum Stad Appingedam', 'Appingedam', 'Groningen', 'https://museumstadappingedam.nl', 53.32053, 6.85766,
       'Stadsmuseum in twee historische panden in het centrum van monumentenstad Appingedam, met de geschiedenis van de stad '
       'en wisselende exposities.',
       'di-vr 11:00-17:00; za-zo 13:00-17:00', dicht_op=('2026-12-25', '2026-12-31', '2027-01-01'),
       uren_opmerking='Feestdagen 13:00-17:00; gesloten op 1e kerstdag, oudejaarsdag en nieuwjaarsdag.', gecontroleerd=NU),
    _m('museummohlmann', 'Museum Møhlmann', 'Appingedam', 'Groningen', 'https://www.museummohlmann.nl', 53.32012, 6.8365,
       'Particulier museum voor realistische en figuratieve kunst uit heden en verleden, opgezet door schilder Rob Møhlmann '
       'en zijn vrouw.',
       'vr-zo 13:00-17:00', gecontroleerd=NU, uren_opmerking='Ook open op Tweede Paasdag (na 31 maart) en Tweede Pinksterdag.',
       uren_url='https://www.museummohlmann.nl/openingstijden'),
    _m('kloosterterapel', 'Museum Klooster Ter Apel', 'Ter Apel', 'Groningen', 'https://kloosterterapel.nl', 52.87619, 7.0751,
       'Voormalig kruisherenklooster uit 1465: ontdek de kloostergeschiedenis, de kloosterkerk en wisselende tentoonstellingen.',
       'di-zo 11:00-17:00', uren_opmerking='In juli en augustus ook op maandag open.', gecontroleerd=NU,
       uren_url='https://kloosterterapel.nl/bezoek/openingstijden/'),
    _m('museumnienoord', 'Museum Nienoord', 'Leek', 'Groningen', 'https://museumnienoord.nl', 53.16708, 6.39516,
       'Borg en Nationaal Rijtuigmuseum in Leek: koetsen en kastelen, de schatkamer van het Depot en de borg zelf met museumterrein.',
       'di-zo 11:00-16:00', uren_opmerking='Zomerseizoen (1 april t/m 1 november) tot 17:00; 24 december tot 14:00.',
       gecontroleerd=NU, uren_url='https://museumnienoord.nl/openingstijden/'),
    _m('gridgroningen', 'GRID Grafisch Museum', 'Groningen', 'Groningen', 'https://www.gridgroningen.nl', 53.21907, 6.56801,
       'Grafisch museum over drukkunst, typografie en grafische vormgeving, met wisselende tentoonstellingen.',
       gesloten='Geen eigen gebouw (gesloten voor publiek); tot en met 31 januari 2027 de expositie Puin Hoop in het Universiteitsmuseum', gecontroleerd=NU,
       uren_opmerking='Plek op de kaart is bij benadering.'),
    _m('storyworld', 'Storyworld', 'Groningen', 'Groningen', 'https://www.storyworld.nl', 53.21901, 6.57064,
       'Nederlands museum voor strips, animatie en games op de zesde verdieping van het Forum: hoe verhalen ontstaan, '
       'tekenstijlen en een speelhoek voor kinderen.',
       'di-zo 10:00-17:00', gecontroleerd=NU, uren_url='https://www.storyworld.nl/nl/plan-je-bezoek/openingstijden'),
    _m('muzeeaquarium', 'MuzeeAquarium', 'Delfzijl', 'Groningen', 'https://www.muzeeaquarium.nl', 53.33581, 6.92537,
       'Natuurhistorische en cultuurhistorische collectie met een aquarium vol vissen en zeedieren uit de Wadden- en Noordzee.',
       'ma-zo 10:00-17:00', uren_opmerking='Gesloten op Koningsdag.', gecontroleerd=NU,
       uren_url='https://www.muzeeaquarium.nl/openingstijden-prijzen'),
    _m('museumaandea', 'Museum aan de A', 'Groningen', 'Groningen', 'https://museumaandea.nl/', 53.21625, 6.56014,
       'Museum van, door en over Groningers, met wisselende tentoonstellingen over stad en provincie.',
       gesloten='Tijdelijk gesloten (heropening medio 2027)', gecontroleerd=NU),
    _m('borgverhildersum', 'Borg Verhildersum', 'Leens', 'Groningen', 'https://borgverhildersum.nl', 53.36254, 6.39306,
       'Historische borg in Leens met ingerichte vertrekken, een borgtuin en verhalen over het leven op een Groningse borg.',
       gesloten='Gesloten tot 1 april 2027', gecontroleerd=NU),
    _m('visserijmuseumzoutkamp', 'Visserijmuseum Zoutkamp', 'Zoutkamp', 'Groningen', 'https://visserijmuseumzoutkamp.nl', 53.33691, 6.29981,
       'Museum over de visserij en het vissersdorp Zoutkamp aan de Lauwersmeer.',
       gesloten='Winterstop (weer open vanaf het voorjaar van 2027)', gecontroleerd=NU),

    _m('legiomuseum', 'LEGiO Museum', 'Grootegast', 'Groningen', 'http://legiomuseum.nl', 53.21302, 6.26781,
       'Museum over de geschiedenis en wereld van LEGO in het voormalige pand van LEGO Nederland (1963-1998): sets, diorama\'s en vitrines, '
       'en veel LEGO om zelf mee te bouwen en te spelen. Eén toegangsbewijs geldt ook voor het Victory Museum (WOII) en het Vintage Motor Museum.',
       'wo 13:00-17:00; vr 13:00-17:00; za-zo 10:00-17:00', gecontroleerd=NU,
       uren_opmerking='Afwijkende openingstijden staan op de site.', uren_url='http://legiomuseum.nl'),
    _m('hetbehoudenblik', 'Het Behouden Blik', 'Uithuizermeeden', 'Groningen', 'https://www.hetbehoudenblik.nl', 53.41410, 6.72413,
       'Klein museum met een grote verzameling Nederlandse decoratieve verpakkingsblikken uit 1880-1980 van merken als Douwe Egberts, '
       'Van Houten en Verkade, die laten zien hoe de samenleving is veranderd.',
       'do 10:00-17:00', gecontroleerd=NU, uren_opmerking='Andere dagen alleen op afspraak.'),
    # ---------------- Drenthe ----------------
    _m('drentsmuseum', 'Drents Museum', 'Assen', 'Drenthe', 'https://drentsmuseum.nl', 52.9929, 6.56426,
       'Archeologie (met het Meisje van Yde), Drentse geschiedenis, kunst rond 1900 en hedendaags realisme, plus grote '
       'internationale tentoonstellingen.',
       'di-zo 10:00-17:00', dicht_op=('2027-01-01',), uren_opmerking='De museumtuin is dagelijks gratis open (nov-maart tot 16:00).',
       gecontroleerd=NU, uren_url='https://drentsmuseum.nl/plan-je-bezoek/openingstijden'),
    _m('debuitenplaats', 'Drents Museum De Buitenplaats', 'Eelde', 'Drenthe', 'https://dmdebuitenplaats.nl', 53.13381, 6.56323,
       'Museum in Eelde met halfjaarlijks wisselende tentoonstellingen over art nouveau en figuratieve kunst rond 1900 (nu Dora Hitz), '
       'het 17e-eeuwse Nijsinghhuis met wand- en plafondschilderingen en een gratis museumtuin met brasserie.',
       'di-zo 11:00-17:00', dicht_op=('2026-12-25', '2027-01-01'), gecontroleerd=NU,
       uren_opmerking='Tuin en brasserie 10:00-17:00. In schoolvakanties ook op maandag open (extra: 21 en 28 december 2026, 15 en 22 februari 2027).',
       uren_url='https://dmdebuitenplaats.nl/plan-je-bezoek/openingstijden'),
    _m('hunebedcentrum', 'Hunebedcentrum', 'Borger', 'Drenthe', 'https://www.hunebedcentrum.eu', 52.93125, 6.79896,
       'Museum over hunebedden, ijstijden en grafheuvels: duizenden jaren terug in de tijd, bij het grootste hunebed van Nederland.',
       'do-vr 10:00-17:00; za-zo 11:00-17:00', uren_geldig_tot='2027-02-14', dicht_op=('2026-12-25', '2026-12-31', '2027-01-01'), gecontroleerd=NU,
       uren_opmerking='Winterrooster t/m 14 februari 2027 (ma-wo gesloten). In de kerstvakantie dagelijks open; ook in andere schoolvakanties op maandag open.',
       uren_url='https://www.hunebedcentrum.eu/openingstijden-hunebedcentrum-schoolvakanties/'),
    _m('kampwesterbork', 'Herinneringscentrum Kamp Westerbork', 'Hooghalen', 'Drenthe', 'https://www.kampwesterbork.nl', 52.92108, 6.5697,
       'Herinneringscentrum bij het voormalige doorgangskamp: museum, kampterrein en het verhaal van de jodenvervolging.',
       'ma-vr 10:00-17:00; za-zo 11:00-17:00', uren_geldig_tot='2026-12-31',
       dicht_op=('2026-12-25', '2026-12-31', '2027-01-01'),
       uren_opmerking='Feestdagen 11:00-17:00. De eerste drie weken na de kerstvakantie gesloten wegens onderhoud.',
       gecontroleerd=NU, uren_url='https://www.kampwesterbork.nl/bezoek'),
    _m('gevangenismuseum', 'Nationaal Gevangenismuseum', 'Veenhuizen', 'Drenthe', 'https://gevangenismuseum.nl', 53.03322, 6.39637,
       'Museum in het koloniedorp Veenhuizen (UNESCO Werelderfgoed): bezoek een echte gevangenis en maak een rit met de Boevenbus.',
       'di-zo 10:00-17:00', dicht_op=('2026-12-25', '2026-12-31', '2027-01-01'), gecontroleerd=NU,
       uren_opmerking='In alle schoolvakanties ook op maandag open.', uren_url='https://gevangenismuseum.nl/plan_je_bezoek/openingstijden/'),
    _m('vangoghhuisdrenthe', 'Van Gogh Huis Drenthe', 'Nieuw-Amsterdam', 'Drenthe', 'https://www.vangogh-drenthe.nl', 52.71594, 6.84998,
       'Het enige openbaar toegankelijke pand in Nederland waar Vincent van Gogh woonde en werkte: zijn kamer, collectie en exposities.',
       'di-zo 13:00-17:00', gecontroleerd=NU),
    _m('museumvalsekunst', 'Museum Valse Kunst', 'Vledder', 'Drenthe', 'https://museumvalsekunst.nl', 52.85739, 6.21358,
       'Beroemde kunstvervalsingen en verrassende glaskunst: kunst die je op het verkeerde been zet.',
       'za-zo 11:00-17:00', uren_geldig_tot='2026-12-22',
       uren_opmerking='Kerstvakantie: open op 23, 24, 27, 30 en 31 december en 2 en 3 januari, steeds 11:00-17:00.',
       gecontroleerd=NU),
    _m('beeldbrengers', 'Galerie Beeldbrengers', 'Emmer-Compascuum', 'Drenthe', 'https://beeldbrengers.nl', 52.81026, 7.0461,
       'Galerie voor beeldende kunst in het centrum van Emmer-Compascuum, met wisselende exposities en creatieve materialen.',
       'vr-zo 13:00-17:00', uren_opmerking='Bezoek op afspraak is ook mogelijk.', gecontroleerd=NU),
    _m('mensinge', 'Museum Havezate Mensinge', 'Roden', 'Drenthe', 'https://www.mensinge.nl', 53.13525, 6.43568,
       'Havezate met museum: het werk van Cornelis Jetses (van Ot en Sien), Drentse schilders en wisselende tentoonstellingen.',
       'wo-zo 13:00-17:00', uren_opmerking='Tijden uit museumlistings, niet van de eigen site.', gecontroleerd=NU),
    _m('museumjanning', 'Museum Janning', 'Nieuw-Schoonebeek', 'Drenthe', 'https://museumjanning.nl', 52.64894, 6.9877,
       'Religieuze kunst, glas-in-loodramen, objecten en een historische fotocollectie over de streekgeschiedenis, in de oude pastorie.',
       'wo-za 10:00-16:00', uren_opmerking='Ook op afspraak.', gecontroleerd=NU),
    _m('museumhoogeveen', 'Museum Hoogeveen', 'Hoogeveen', 'Drenthe', 'https://www.museumhoogeveen.nl', 52.72785, 6.48413,
       'Terug in de tijd in veertien nagebouwde oude winkeltjes, bijeengebracht door een verzamelaar.',
       uren_opmerking='Alleen open op afspraak (rondleiding met koffie of thee en een koek, 15 euro p.p.).'),
    _m('mocta', 'MoCTA, Museum of Contemporary Tibetan Art', 'Emmen', 'Drenthe', 'https://mocta.org', 52.75287, 6.95251,
       'Museum voor hedendaagse Tibetaanse kunst in het centrum van Emmen, rond het werk van Tashi Norbu.',
       'wo-zo 11:00-17:00', dicht_op=('2026-12-25', '2026-12-26', '2026-12-31', '2027-01-01'), gecontroleerd=NU,
       uren_url='https://mocta.org/visit/'),
    _m('proefkolonie', 'Museum De Proefkolonie', 'Frederiksoord', 'Drenthe', 'https://proefkolonie.nl/', 52.84468, 6.18895,
       'Het verhaal van Johannes van den Bosch en de eerste kolonisten in de Vrije Koloniën van Weldadigheid.',
       'di-zo 10:00-17:00', uren_opmerking='In schoolvakanties ook op maandag open.', gecontroleerd=NU,
       uren_url='https://proefkolonie.nl/plan-je-bezoek/openingstijden/'),
    _m('speelgoedmuseumroden', 'Speelgoedmuseum Roden', 'Roden', 'Drenthe', 'https://speelgoedmuseumroden.nl/', 53.14054, 6.42752,
       'Grote speelgoedcollectie, een wisseltentoonstelling en buitenspelen: een wereld vol speelgoed.',
       'di-zo 11:00-17:00', gecontroleerd=NU),
    _m('veenpark', 'Veenpark', 'Barger-Compascuum', 'Drenthe', 'https://www.veenpark.nl', 52.75638, 7.02684,
       'Verhalen van het veen: openluchtmuseum bij Emmen over het leven en werken in het veen.',
       gesloten='Gesloten tot medio 2027 (onderhoud en vernieuwing)', gecontroleerd=NU),

    _m('smalspoormuseum', 'Industrieel Smalspoor Museum', 'Erica', 'Drenthe', 'https://nl.wikipedia.org/wiki/Industrieel_Smalspoor_Museum', 52.67793, 6.94904,
       'Smalspoormuseum op het terrein van een oude turfstrooiselfabriek (rijksmonument) in Amsterdamscheveld bij Erica, met veldspoorlocomotieven en rondritten op smalspoor.',
       gesloten='Tijdelijk gesloten', gecontroleerd=NU),

    _m('collectiebrands', 'Museum Collectie Brands', 'Nieuw-Dordrecht', 'Drenthe', 'https://collectie-brands.nl', 52.75022, 6.97027,
       'Museum rond de verzameling van Jans Brands, die in zijn boerderij in Nieuw-Dordrecht werkelijk alles bewaarde ("De wereld van Jans"), '
       'met Drentse geschiedenis en wisselende grote exposities (nu Iedereen Verzamelt, t/m 17 januari 2027).',
       'di-vr 11:00-17:00; za-zo 13:00-17:00', dicht_op=('2026-12-25', '2026-12-31', '2027-01-01'), gecontroleerd=NU,
       uren_opmerking='Feestdagen 13:00-17:00; op 24 december open tot 16:00.', uren_url='https://collectie-brands.nl/openingstijden/'),
    _m('orvelte', 'Museumdorp Orvelte', 'Orvelte', 'Drenthe', 'https://orvelte.nl', 52.84296, 6.65895,
       'Drents dorp met oude erven, rietgedekte boerderijen en klinkerstraatjes, met musea, winkels en horeca en wandel- en fietsroutes '
       'door het dorp en het omliggende landschap.',
       uren_opmerking='Het dorp is altijd te bezoeken; musea, winkels en horeca hebben eigen tijden (oktober t/m maart: woensdag, weekend en schoolvakanties).',
       uren_url='https://orvelte.nl/praktische-informatie/openingstijden/'),
    # ---------------- Friesland ----------------
    _m('princessehof', 'Keramiekmuseum Princessehof', 'Leeuwarden', 'Friesland', 'https://www.princessehof.nl', 53.20315, 5.7921,
       'Rijksmuseum voor keramiek in een 18e-eeuws stadspaleis, geboortehuis van M.C. Escher, met wisselende tentoonstellingen.',
       'di-zo 11:00-17:00', dicht_op=KERST, gecontroleerd=NU, uren_url='https://www.princessehof.nl/bezoekinfo'),
    _m('friesmuseum', 'Fries Museum', 'Leeuwarden', 'Friesland', 'https://www.friesmuseum.nl', 53.19945, 5.79435,
       'Het verhaal van Friesland in het hart van Leeuwarden: het zwaard van Grutte Pier, kunst en geschiedenis en '
       'wisselende tentoonstellingen.',
       'di-zo 11:00-17:00', dicht_op=KERST, gecontroleerd=NU, uren_url='https://www.friesmuseum.nl/bezoekinfo'),
    _m('natuurmuseumfryslan', 'Natuurmuseum Fryslân', 'Leeuwarden', 'Friesland', 'https://natuurmuseumfryslan.nl', 53.20415, 5.79595,
       'Museum voor het hele gezin over de natuur ver weg en dichtbij: onder water, in de lucht en op het land.',
       'di-vr 11:00-17:00; za-zo 10:00-17:00', dicht_op=KERST,
       uren_opmerking='In schoolvakanties dagelijks 10:00-17:00; op 24 december en oudejaarsdag tot 16:00.',
       gecontroleerd=NU, uren_url='https://natuurmuseumfryslan.nl/openingstijden/'),
    _m('frieslandbouwmuseum', 'Fries Landbouwmuseum', 'Leeuwarden', 'Friesland', 'https://landbouwmuseumfriesland.nl', 53.1793, 5.78955,
       'Museum over landbouw en voedsel: waar komt ons eten vandaan en hoe voeden we straks tien miljard mensen (Food for Thought).',
       'di-zo 13:00-17:00', gecontroleerd=NU, uren_url='https://landbouwmuseumfriesland.nl/bezoekersinfo'),
    _m('museumbelvedere', 'Museum Belvédère', 'Oranjewoud', 'Friesland', 'https://www.museumbelvedere.nl/nl/', 52.95746, 5.96455,
       'Kunstmuseum in Oranjewoud (Heerenveen) met wisselende tentoonstellingen en een eigen collectie.',
       'di-zo 10:00-17:00', uren_opmerking='Tweede kerstdag en oudejaarsdag open; eerste kerstdag: zie de site.',
       gecontroleerd=NU, uren_url='https://www.museumbelvedere.nl/nl/bezoekersinformatie/'),
    _m('museumheerenveen', 'Museum Heerenveen', 'Heerenveen', 'Friesland', 'https://www.museumheerenveen.frl', 52.95996, 5.92587,
       'Kunst en geschiedenis in Heerenveen: erfgoed, moderne kunst en Domela Nieuwenhuis, met steeds nieuwe tentoonstellingen.',
       'di-vr 11:00-17:00; za-zo 13:00-17:00', dicht_op=('2026-12-25', '2026-12-26', '2026-12-31', '2027-01-01'),
       uren_opmerking='Feestdagen 13:00-17:00.', gecontroleerd=NU, uren_url='https://www.museumheerenveen.frl/tickets-en-bezoek'),
    _m('hannemahuis', 'Gemeentemuseum Het Hannemahuis', 'Harlingen', 'Friesland', 'https://hannemahuis.nl', 53.17458, 5.41924,
       'Centrum voor Harlinger cultuur en geschiedenis: collectie en tentoonstellingen, nu over Harlingen en de Oostzeevaart.',
       'di-za 10:00-17:00; zo 12:00-17:00', gecontroleerd=NU),
    _m('museumdokkum', 'Museum Dokkum', 'Dokkum', 'Friesland', 'https://www.museumdokkum.nl', 53.3254, 6.00038,
       'Museum over Dokkum en omgeving met exposities, stadswandelingen, rondvaart en het Bonifatius Kloosterpad.',
       'ma-do 11:00-16:00; vr-za 10:00-17:00', uren_geldig_tot='2027-02-13',
       uren_opmerking='Winterrooster van 1 november 2026 t/m 13 februari 2027; in vakanties gelden andere tijden.',
       gecontroleerd=NU, uren_url='https://www.museumdokkum.nl/bezoekersinfo/openingstijden-prijzen'),
    _m('museumjoure', 'Museum Joure', 'Joure', 'Friesland', 'https://www.museumjoure.nl', 52.96799, 5.79695,
       'Maakmuseum op de bakermat van Douwe Egberts: de Metaalfabriek, de Drukkerij en de Friese Klokkenmakerij.',
       'di-za 10:00-17:00; zo 13:00-17:00', uren_opmerking='Op maandag alleen open van mei t/m oktober. Gesloten dagen: zie de site.',
       gecontroleerd=NU, uren_url='https://www.museumjoure.nl/algemeen/tijden-route-prijzen/'),
    _m('museumhindeloopen', 'Museum Hindeloopen', 'Hindeloopen', 'Friesland', 'https://www.museumhindeloopen.nl', 52.94332, 5.39867,
       'Museum over de geschiedenis en cultuur van Hindeloopen en omgeving.',
       gesloten='Winterstop: in december alleen op enkele dagen open',
       uren_opmerking='Seizoen 1 april t/m 1 december. December: za 12 dec 13:00-16:00, za 19 dec 11:00-20:00, zo 20 en 27 dec 12:00-17:00, ma 21 t/m do 24 dec 11:00-17:00.',
       gecontroleerd=NU),
    _m('museummartena', 'Museum Martena', 'Franeker', 'Friesland', 'https://www.museummartena.nl', 53.18642, 5.5422,
       'Historisch stadsmuseum in Franeker: een slow museum vol verhalen en portretten, met pronkkeuken, bel-etage en schilderijenzaal.',
       'di-zo 11:00-17:00', uren_geldig_tot='2027-03-31', dicht_op=('2026-12-25', '2027-01-01'), gecontroleerd=NU,
       uren_opmerking='Van 1 april t/m 31 oktober ook op maandag open.', uren_url='https://www.museummartena.nl/bezoekinformatie-museum/openingstijden'),
    _m('jopiehuismanmuseum', 'Jopie Huisman Museum', 'Workum', 'Friesland', 'https://www.jopiehuismanmuseum.nl', 52.97983, 5.44362,
       'Kunstmuseum in Workum met het werk van Jopie Huisman en wisselende exposities.',
       'ma-zo 11:00-17:00', dicht_op=('2026-12-25', '2026-12-31', '2027-01-01'), gecontroleerd=NU,
       uren_url='https://www.jopiehuismanmuseum.nl/over-je-bezoek'),
    _m('schierstins', 'De Schierstins', 'Feanwâlden', 'Friesland', 'https://www.schierstins.nl', 53.23954, 5.99069,
       'Cultureel-historisch centrum in een borg bij Feanwâlden, met tentoonstellingen en streekgeschiedenis.',
       gesloten='Tijdelijk gesloten wegens verbouwing (sinds 19 oktober 2026)', gecontroleerd=NU),
    _m('friesscheepvaartmuseum', 'Fries Scheepvaart Museum', 'Sneek', 'Friesland', 'https://www.friesscheepvaartmuseum.nl', 53.03235, 5.66327,
       'Skûtsjesilen, de Elfstedentocht en de Waterpoort van Sneek: scheepvaart, ijssport en stadsgeschiedenis.',
       'ma-zo 11:00-17:00', dicht_op=KERST, gecontroleerd=NU, uren_url='https://www.friesscheepvaartmuseum.nl/plan-je-bezoek'),
    _m('museumdrachten', 'Museum Dr8888', 'Drachten', 'Friesland', 'https://museumdrachten.nl', 53.10434, 6.09754,
       'Museum voor kunst, reflectie en verbeelding, rond de bijzondere geschiedenis van de Drachtster avant-garde.',
       gesloten='Museum tijdelijk gesloten (verbouwing); eerste expositie in de Goddelijke Verlosserkerk gepland vanaf 11 december',
       gecontroleerd=NU),
    _m('eiseeisinga', 'Eise Eisinga Planetarium', 'Franeker', 'Friesland', 'https://www.eisinga-planetarium.nl/', 53.18747, 5.54381,
       'Het oudste nog werkende planetarium ter wereld (1781), door Eise Eisinga gebouwd in zijn eigen woonkamer.',
       'di-za 10:00-17:00; zo 11:00-17:00', dicht_op=KERST, uren_opmerking='Van 1 april t/m 31 oktober ook op maandag open.',
       gecontroleerd=NU, uren_url='https://www.eisinga-planetarium.nl/plan-uw-bezoek/'),
    _m('friesverzetsmuseum', 'Fries Verzetsmuseum', 'Leeuwarden', 'Friesland', 'https://www.friesverzetsmuseum.nl', 53.19943, 5.79471,
       'Museum over Friesland in de Tweede Wereldoorlog en het verzet, in hetzelfde gebouw als het Fries Museum.',
       'di-zo 11:00-17:00', dicht_op=KERST, gecontroleerd=NU, uren_url='https://www.friesverzetsmuseum.nl/bezoekinfo'),
    _m('woudagemaal', 'Ir. D.F. Woudagemaal', 'Lemmer', 'Friesland', 'https://www.woudagemaal.nl', 52.84855, 5.68217,
       'Het grootste nog werkende stoomgemaal ter wereld (UNESCO Werelderfgoed): een beleving van stoom, architectuur en water.',
       'di-za 10:00-17:00; zo 13:00-17:00', uren_opmerking='Controleer in de wintermaanden de site voor afwijkende tijden.',
       gecontroleerd=NU),
    _m('kollumermuseum', 'Kollumer Museum Mr. Andreae', 'Kollum', 'Friesland', 'https://www.kollumermuseum.nl', 53.27916, 6.15064,
       'De geschiedenis van Kollum en omgeving in een historisch gebouw, met onder meer het Kollumer Oproer en een archeologisch steunpunt.',
       gesloten='Winterstop: open van april/mei t/m oktober (wo-za 14:00-17:00)', gecontroleerd=NU),
    _m('kazemattenmuseum', 'Kazemattenmuseum', 'Kornwerderzand', 'Friesland', 'https://www.kazemattenmuseum.nl', 53.07338, 5.33386,
       'De kazematten van de Stelling Kornwerderzand op de Afsluitdijk, waar in mei 1940 de Duitse opmars vastliep: het verhaal van de '
       'verdediging en van het dorp dat verdween.',
       uren_opmerking='Seizoensmuseum: in november alleen vr-za 10:00-16:00 en zo 11:00-16:00; de tijden voor de rest van de winter staan op de site.',
       uren_url='https://www.kazemattenmuseum.nl/bezoekersinformatie/'),
    _m('detiid', 'Museum De Tiid', 'Bolsward', 'Friesland', 'https://www.detiid.nl', 53.06202, 5.52319,
       'Huis van Verhalen in het hart van Bolsward: museum en gemeentearchief onder één dak, over de geschiedenis van Bolsward en omgeving.',
       'ma-za 10:00-17:00; zo 12:00-17:00', dicht_op=('2026-12-25', '2026-12-26', '2026-12-27', '2027-01-01'), gecontroleerd=NU,
       uren_opmerking='Kerstavond en Oudejaarsdag open tot 16:00; dinsdag 12 januari vanaf 13:00.', uren_url='https://www.detiid.nl/openingstijden-en-prijzen'),
    _m('tresoar', 'Tresoar', 'Leeuwarden', 'Friesland', 'https://www.tresoar.nl', 53.20364, 5.78972,
       'Fries historisch en letterkundig centrum met archief, bibliotheek en kleine tentoonstellingen over de Friese geschiedenis en taal.',
       'ma 13:00-17:00; di-do 10:00-22:00; vr 10:00-17:00; za-zo 11:00-17:00',
       dicht_op=('2026-12-25', '2026-12-26', '2026-12-27', '2027-01-01'), gecontroleerd=NU,
       uren_opmerking="In juli en augustus 's avonds gesloten, in de weekenden dan wel open. Ook dicht op 5 december (vanaf 17:00), "
                      '24 december (vanaf 17:00) en 31 december (vanaf 13:00).',
       uren_url='https://www.tresoar.nl/bezoeken/openingstijden'),
    _m('behoudenhuys', "Museum 't Behouden Huys", 'West-Terschelling', 'Friesland', 'https://www.behouden-huys.nl', 53.35767, 5.21440,
       'Cultuurhistorisch museum over Terschelling: boeren, vissers, koopvaarders en jutters, de ondergang van de Lutine in 1799 en '
       'Willem Barentsz, met projecties en animaties.',
       uren_opmerking='Seizoensmuseum: volgens museumlijsten van 1 april t/m 1 november; de site geeft de tijden.'),
    _m('trompshuys', "Museum Tromp's Huys", 'Vlieland', 'Friesland', 'https://trompshuys.nl', 53.29538, 5.06745,
       'Het oudste woonhuis van Vlieland (1575), ooit het huis van de Noorse zeeschilderes Betzy Akersloot-Berg: haar werk, oude zeekaarten, '
       'scheepsmodellen, herinneringen aan dichter J.J. Slauerhoff en wisselende exposities.',
       'di-do 14:00-17:00; vr 10:00-13:00; za 14:00-17:00', dicht_op=('2026-12-25', '2027-01-01'), gecontroleerd=NU,
       uren_opmerking='Buiten de schoolvakanties. Kerstvakantie (19 december t/m 2 januari): di-vr 10:00-13:00 en 14:00-17:00, za 14:00-17:00, zo 13:00-16:00; tweede kerstdag 13:00-16:00.',
       uren_url='https://trompshuys.nl/openingstijden/'),
    _m('sorgdrager', 'Cultuurhistorisch Museum Sorgdrager', 'Hollum', 'Friesland', 'https://www.amelandermusea.nl', 53.43798, 5.64120,
       'Museum over de cultuur, geschiedenis en gebruiken van Ameland, in Hollum (onderdeel van de Amelander Musea).',
       'wo 13:00-17:00; za-zo 13:00-17:00', uren_geldig_tot='2026-12-20', gecontroleerd=NU,
       uren_opmerking='Kerstvakantie t/m 3 januari: ma-vr 11:00-17:00, za-zo 13:00-17:00; 25 en 26 december en 1 januari gesloten.',
       uren_url='https://www.amelandermusea.nl/openingstijden/'),
]

MUSEA = {m.key: m for m in _LIJST}
