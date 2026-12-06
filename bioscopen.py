"""
bioscopen.py — de bioscopen en filmhuizen in Groningen, Drenthe en Friesland voor de modus 'Bioscopen'.

Statische gegevens (naam, plaats, provincie, adres, coordinaten voor de afstandsfilter). Het programma (welke films,
welke tijden) komt uit `bioscopen.json`, dat `scrape_biosagenda.py` elke nacht ververst. Sleutel = het id van de
bioscoop op biosagenda.nl; `stad_url` is de stadspagina waarop de bioscoop met zijn programma staat.

Ontbreekt hier (niet op biosagenda.nl of niet gevonden): Cine Sneek, filmhuizen in Franeker, Stiens, Buinen, Schiermonnikoog
en andere kleine zalen. Een nieuwe bioscoop komt hier bij; `test_bioscopen.py` bewaakt de gegevens.
Coordinaten komen eenmalig uit Nominatim (OpenStreetMap) op adres, gecontroleerd op 2026-12-06.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Bioscoop:
    key: str
    naam: str
    plaats: str
    provincie: str
    adres: str
    lat: float
    lon: float
    soort: str          # 'bioscoop' | 'filmhuis' | 'theater'
    url: str            # pagina van de bioscoop op biosagenda.nl
    stad_url: str       # stadspagina met het programma


def _b(key, naam, plaats, provincie, adres, lat, lon, soort, url, stad_url):
    return Bioscoop(key, naam, plaats, provincie, adres, lat, lon, soort, url, stad_url)


_LIJST = [
    _b('127', 'Forum Groningen', 'Groningen', 'Groningen', 'Nieuwe Markt 1', 53.21888, 6.56978, 'filmhuis',
       'https://www.biosagenda.nl/films-bioscoop_forum-groningen_127.html', 'https://www.biosagenda.nl/films-bioscoop-bioscopen_groningen_58.html'),
    _b('628', 'Kinepolis Groningen', 'Groningen', 'Groningen', 'Boumaboulevard 53', 53.20577, 6.59049, 'bioscoop',
       'https://www.biosagenda.nl/films-bioscoop_kinepolis-groningen_628.html', 'https://www.biosagenda.nl/films-bioscoop-bioscopen_groningen_58.html'),
    _b('128', 'Pathé Groningen', 'Groningen', 'Groningen', 'Gedempte Zuiderdiep 78', 53.21431, 6.56628, 'bioscoop',
       'https://www.biosagenda.nl/films-bioscoop_pathe-groningen_128.html', 'https://www.biosagenda.nl/films-bioscoop-bioscopen_groningen_58.html'),
    _b('129', 'RKZ-Bios', 'Groningen', 'Groningen', 'Emmastraat 15', 53.19755, 6.58196, 'filmhuis',
       'https://www.biosagenda.nl/films-bioscoop_rkz-bios_129.html', 'https://www.biosagenda.nl/films-bioscoop-bioscopen_groningen_58.html'),
    _b('132', 'Vera Zienema', 'Groningen', 'Groningen', 'Oosterstraat 44', 53.21705, 6.57009, 'filmhuis',
       'https://www.biosagenda.nl/films-bioscoop_vera-zienema_132.html', 'https://www.biosagenda.nl/films-bioscoop-bioscopen_groningen_58.html'),
    _b('1048', 'Pathé Leeuwarden', 'Leeuwarden', 'Friesland', 'Ruiterskwartier 6a', 53.20004, 5.79131, 'bioscoop',
       'https://www.biosagenda.nl/films-bioscoop_pathe-leeuwarden_1048.html', 'https://www.biosagenda.nl/films-bioscoop-bioscopen_leeuwarden_85.html'),
    _b('175', 'Slieker Film', 'Leeuwarden', 'Friesland', 'Wilhelminaplein 92', 53.19945, 5.79435, 'filmhuis',
       'https://www.biosagenda.nl/films-bioscoop_slieker-film_175.html', 'https://www.biosagenda.nl/films-bioscoop-bioscopen_leeuwarden_85.html'),
    _b('47', 'Theater De Nieuwe Kolk', 'Assen', 'Drenthe', 'Weiersstraat 1', 52.99459, 6.55884, 'theater',
       'https://www.biosagenda.nl/films-bioscoop_theater-de-nieuwe-kolk_47.html', 'https://www.biosagenda.nl/films-bioscoop-bioscopen_assen_15.html'),
    _b('610', 'Kinepolis Emmen', 'Emmen', 'Drenthe', 'Westeind 70', 52.78816, 6.88783, 'bioscoop',
       'https://www.biosagenda.nl/films-bioscoop_kinepolis-emmen_610.html', 'https://www.biosagenda.nl/films-bioscoop-bioscopen_emmen_49.html'),
    _b('342', 'De Bios Drachten', 'Drachten', 'Friesland', 'Noorderdwarsvaart 25', 53.10809, 6.10708, 'bioscoop',
       'https://www.biosagenda.nl/films-bioscoop_de-bios-drachten_342.html', 'https://www.biosagenda.nl/films-bioscoop-bioscopen_drachten_42.html'),
    _b('991', 'Schouwburg De Lawei', 'Drachten', 'Friesland', 'Laweiplein 1', 53.10284, 6.09749, 'theater',
       'https://www.biosagenda.nl/films-bioscoop_schouwburg-de-lawei_991.html', 'https://www.biosagenda.nl/films-bioscoop-bioscopen_drachten_42.html'),
    _b('143', 'Charlie', 'Heerenveen', 'Friesland', 'Burgemeester Kuperusplein 52', 52.95758, 5.92713, 'bioscoop',
       'https://www.biosagenda.nl/films-bioscoop_charlie_143.html', 'https://www.biosagenda.nl/films-bioscoop-bioscopen_heerenveen_64.html'),
    _b('567', 'Filmhuis Hoogeveen', 'Hoogeveen', 'Drenthe', 'Grote Kerkstraat 32', 52.72606, 6.47948, 'filmhuis',
       'https://www.biosagenda.nl/films-bioscoop_filmhuis-hoogeveen_567.html', 'https://www.biosagenda.nl/films-bioscoop-bioscopen_hoogeveen_72.html'),
    _b('159', 'Luxor Cinemas Hoogeveen', 'Hoogeveen', 'Drenthe', 'Van Echtenstraat 35', 52.72547, 6.4798, 'bioscoop',
       'https://www.biosagenda.nl/films-bioscoop_luxor-cinemas-hoogeveen_159.html', 'https://www.biosagenda.nl/films-bioscoop-bioscopen_hoogeveen_72.html'),
    _b('607', 'Vue Hoogezand', 'Hoogezand', 'Groningen', 'Gorecht Oost 70', 53.15465, 6.75586, 'bioscoop',
       'https://www.biosagenda.nl/films-bioscoop_vue-hoogezand_607.html', 'https://www.biosagenda.nl/films-bioscoop-bioscopen_hoogezand_73.html'),
    _b('1028', 'Luxor Theater Meppel', 'Meppel', 'Drenthe', 'Kruisstraat 20', 52.69963, 6.19017, 'theater',
       'https://www.biosagenda.nl/films-bioscoop_luxor-theater-meppel_1028.html', 'https://www.biosagenda.nl/films-bioscoop-bioscopen_meppel_92.html'),
    _b('245', 'Filmliga Stadskanaal', 'Stadskanaal', 'Groningen', 'Menistenplein 9', 52.98954, 6.95143, 'filmhuis',
       'https://www.biosagenda.nl/films-bioscoop_filmliga-stadskanaal_245.html', 'https://www.biosagenda.nl/films-bioscoop-bioscopen_stadskanaal_124.html'),
    _b('246', 'Smoky Theater (Service Bioscoop)', 'Stadskanaal', 'Groningen', 'Menistenplein 9', 52.98954, 6.95143, 'bioscoop',
       'https://www.biosagenda.nl/films-bioscoop_service-bioscoop-smoky-theater_246.html', 'https://www.biosagenda.nl/films-bioscoop-bioscopen_stadskanaal_124.html'),
    _b('170', 'Astra Theater', 'Klazienaveen', 'Drenthe', 'Jhr. de Jongestraat 15', 52.72386, 6.98988, 'bioscoop',
       'https://www.biosagenda.nl/films-bioscoop_astra-theater_170.html', 'https://www.biosagenda.nl/films-bioscoop-bioscopen_klazienaveen_81.html'),
    _b('69', 'Bioscoop De Molenberg', 'Delfzijl', 'Groningen', 'Molenberg 11', 53.33032, 6.92633, 'bioscoop',
       'https://www.biosagenda.nl/films-bioscoop_bioscoop-c-c-de-molenberg_69.html', 'https://www.biosagenda.nl/films-bioscoop-bioscopen_delfzijl_30.html'),
    _b('606', 'Filmhuis Dokkum', 'Dokkum', 'Friesland', 'Hogedijken 18', 53.32243, 6.01031, 'filmhuis',
       'https://www.biosagenda.nl/films-bioscoop_filmhuis-dokkum_606.html', 'https://www.biosagenda.nl/films-bioscoop-bioscopen_dokkum_39.html'),
    _b('437', 'Filmhuis Kollum', 'Kollum', 'Friesland', 'Oostenburgstraat 2', 53.27924, 6.15066, 'filmhuis',
       'https://www.biosagenda.nl/films-bioscoop_filmhuis-kollum_437.html', 'https://www.biosagenda.nl/films-bioscoop-bioscopen_kollum_188.html'),
    _b('635', 'Filmhuis Nienoord', 'Leek', 'Groningen', 'Nienoord 20', 53.16658, 6.3963, 'filmhuis',
       'https://www.biosagenda.nl/films-bioscoop_filmhuis-nienoord_635.html', 'https://www.biosagenda.nl/films-bioscoop-bioscopen_leek_210.html'),
    _b('602', 'Theater Van Beresteyn', 'Veendam', 'Groningen', 'Museumplein 5a', 53.1076, 6.87602, 'theater',
       'https://www.biosagenda.nl/films-bioscoop_van-beresteyn_602.html', 'https://www.biosagenda.nl/films-bioscoop-bioscopen_veendam_245.html'),
    _b('397', 'Filmhuis De Klinker', 'Winschoten', 'Groningen', 'Mr. D.U. Stikkerlaan 251', 53.14723, 7.03371, 'filmhuis',
       'https://www.biosagenda.nl/films-bioscoop_filmhuis-de-klinker_397.html', 'https://www.biosagenda.nl/films-bioscoop-bioscopen_winschoten_147.html'),
]

BIOSCOPEN = {b.key: b for b in _LIJST}
STAD_URLS = sorted({b.stad_url for b in _LIJST})
