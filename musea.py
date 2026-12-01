"""
museums.py — welke bronnen een museum (of museale galerie) zijn.

Eén bron van waarheid voor de 'Musea'-knop in de site (gen_uitjes.py) en voor de labels in de bronlijst.
Sleutel = de `source` van de scraper; waarde = (label, provincie). Een nieuw museumscript komt hier bij,
anders krijgt het geen 🏛️-filter (test_museums.py laat falen als een scrape_*museum*.py hier ontbreekt).
Aggregators (kunstpuntgroningen, uitzinnig, visitgroningen, drenthe.nl, friesland.nl) horen er niet in:
die mengen musea met andere uitjes.
"""

MUSEUMS = {
    # Groningen
    'groningermuseum': ('Groninger Museum', 'Groningen'),
    'universiteitsmuseum': ('Universiteitsmuseum', 'Groningen'),
    'fraeylemaborg': ('Fraeylemaborg (Slochteren)', 'Groningen'),
    'menkemaborg': ('Menkemaborg (Uithuizen)', 'Groningen'),
    'veenkoloniaalmuseum': ('Veenkoloniaal Museum (Veendam)', 'Groningen'),
    'museumstadappingedam': ('Museum Stad Appingedam', 'Groningen'),
    'museummohlmann': ('Museum Møhlmann (Appingedam)', 'Groningen'),
    'kloosterterapel': ('Museum Klooster Ter Apel', 'Groningen'),
    'museumnienoord': ('Museum Nienoord (Leek)', 'Groningen'),
    'gridgroningen': ('GRID Groningen', 'Groningen'),
    'storyworld': ('Storyworld (Forum)', 'Groningen'),
    'muzeeaquarium': ('MuzeeAquarium Delfzijl', 'Groningen'),
    # Drenthe
    'drentsmuseum': ('Drents Museum (Assen)', 'Drenthe'),
    'debuitenplaats': ('De Buitenplaats (Eelde)', 'Drenthe'),
    'hunebedcentrum': ('Hunebedcentrum (Borger)', 'Drenthe'),
    'kampwesterbork': ('Kamp Westerbork', 'Drenthe'),
    'gevangenismuseum': ('Nationaal Gevangenismuseum (Veenhuizen)', 'Drenthe'),
    'vangoghhuisdrenthe': ('Van Gogh Huis Drenthe (Veenoord)', 'Drenthe'),
    'museumvalsekunst': ('Museum Valse Kunst (Vledder)', 'Drenthe'),
    'beeldbrengers': ('Galerie Beeldbrengers (Emmer-Compascuum)', 'Drenthe'),
    'mensinge': ('Museum Havezate Mensinge (Roden)', 'Drenthe'),
    'museumjanning': ('Museum Janning (Nieuw-Schoonebeek)', 'Drenthe'),
    # Friesland
    'princessehof': ('Keramiekmuseum Princessehof (Leeuwarden)', 'Friesland'),
    'friesmuseum': ('Fries Museum (Leeuwarden)', 'Friesland'),
    'natuurmuseumfryslan': ('Natuurmuseum Fryslân (Leeuwarden)', 'Friesland'),
    'frieslandbouwmuseum': ('Fries Landbouwmuseum (Leeuwarden)', 'Friesland'),
    'museumbelvedere': ('Museum Belvédère (Oranjewoud)', 'Friesland'),
    'museumheerenveen': ('Museum Heerenveen', 'Friesland'),
    'hannemahuis': ('Hannemahuis (Harlingen)', 'Friesland'),
    'museumdokkum': ('Museum Dokkum', 'Friesland'),
    'museumjoure': ('Museum Joure', 'Friesland'),
    'museumhindeloopen': ('Museum Hindeloopen', 'Friesland'),
    'museummartena': ('Museum Martena (Franeker)', 'Friesland'),
    'jopiehuismanmuseum': ('Jopie Huisman Museum (Workum)', 'Friesland'),
    'schierstins': ('De Schierstins (Feanwâlden)', 'Friesland'),
    'friesscheepvaartmuseum': ('Fries Scheepvaart Museum (Sneek)', 'Friesland'),
    'museumdrachten': ('Museum Dr8888 (Drachten)', 'Friesland'),
}
