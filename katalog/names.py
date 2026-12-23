"""Catalogue labels for whole, explicitly indexed styles and place names.

Aliases describe words in a record. They are not new attributions, geocodes,
or a mapping from historical boundaries to modern countries.
"""

import re


def aliases(rows):
    """Use English as the stable filter key. Never silently overwrite a spelling."""
    index = {}
    for en, nn, *variants in rows:
        for text in (en, nn, *variants):
            key = text.casefold()
            if index.setdefault(key, (en, nn)) != (en, nn):
                raise ValueError("Ambiguous label " + text)
    return index


STYLES = aliases((
    ("Aesthetic Movement", "estetismen"),
    ("Art Deco", "art deco"),
    ("Art Nouveau", "art nouveau", "Art Nouveau (Jugend)", "jugend", "jugendstil"),
    ("Arts and Crafts", "Arts and Crafts", "Arts and Crafts (movement)", "Arts and Crafts Movement"),
    ("Baroque", "barokk", "barokki"),
    ("Baroque Revival", "nybarokk", "uusbarokki"),
    ("Biedermeier", "biedermeier"),
    ("Directory and Consulate", "direktoriet og konsulatet", "Directoire - Consulat"),
    ("Chinoiserie", "kineseri"),
    ("Classicism", "klassisisme"),
    ("Contemporary", "samtidsstil"),
    ("Dragon Style", "dragestil"),
    ("Early Rococo", "tidleg rokokko", "varhaisrokokoo"),
    ("Empire", "empire"),
    ("Empire Revival", "nyempire", "uusempire"),
    ("Folk style", "folkeleg stil", "kansanomainen"),
    ("French Restoration", "fransk restaurasjonsstil", "Restauration"),
    ("Functionalism", "funksjonalisme", "funktionalismi"),
    ("Georgian Revival", "nygeorgiansk stil", "neo georgian"),
    ("Gothic", "gotikk"),
    ("Gothic Revival", "nygotikk"),
    ("Greek Revival", "nygresk stil"),
    ("Gustavian", "gustaviansk stil", "kustavilaisuus"),
    ("Historicism", "historisme"),
    ("Japonisme", "japonisme"),
    ("Late Baroque", "seinbarokk"),
    ("Late Empire", "seinempire", "myöhäisempire"),
    ("Louis Philippe", "Louis-Philippe"),
    ("Napoleon III", "Napoléon III"),
    ("Mannerist", "manierisme"),
    ("Medieval", "mellomalder", "Middelalder"),
    ("Modern", "moderne"),
    ("Modernism", "modernisme", "modernist"),
    ("National Romanticism", "nasjonalromantikk"),
    ("Neoclassicism", "nyklassisisme", "Neo-classicism", "Neo-classical", "Neoclassical", "uusklassismi"),
    ("New Functionalism", "nyfunksjonalisme"),
    ("Peasant style", "bondestil", "talonpoikainen"),
    ("Pop", "pop"),
    ("Postmodernism", "postmodernisme", "Post-Modern", "Postmodern", "post modern"),
    ("Postwar Modernism", "etterkrigsmodernisme"),
    ("Régence", "régence", "Regence"),
    ("Renaissance", "renessanse"),
    ("Renaissance Revival", "nyrenessanse", "Neo-Renaissance", "uusrenessanssi"),
    ("Revival style", "gjenopptaking av eldre stil", "kertaustyylinen"),
    ("Rococo", "rokokko", "rokokoo"),
    ("Rococo Revival", "nyrokokko", "uusrokokoo"),
    ("Rustic", "rustikk"),
    ("Scandinavian", "skandinavisk"),
    ("Scandinavian Design", "skandinavisk design"),
    ("Scandinavian Modern", "skandinavisk modernisme"),
    ("Secession", "sesesjon", "Secession Movement"),
    ("Vienna Secession", "Wiener-secesjonen"),
    ("Viking Style", "vikingstil"),
    ("Wiener Werkstätte", "Wiener Werkstätte", "Viennese Workshops"),
    *((name, name) for name in (
        "Carolean", "Chippendale", "De Stijl", "Federal", "Georgian", "Guatemalan Chippendale",
        "Hepplewhite", "Jacobean", "Louis XIV", "Louis XV", "Louis XVI", "Martha Washington",
        "Neo-Grec", "Palladian", "Queen Anne", "Regency", "Regency Revival", "Restoration",
        "Restoration (British)", "Shaker", "Sheraton", "Stuart", "Utility", "Victorian", "William and Mary",
    )),
))

# Keep England, Great Britain and the United Kingdom separate, as well as
# Holland, the Netherlands, the historical Netherlands and the Low Countries.
PLACES = aliases((
    ("Africa", "Afrika", "Afrikka"),
    ("Antwerp", "Antwerpen"),
    ("Asia", "Asia"),
    ("Austria", "Austerrike", "Østerrike", "Itävalta"),
    ("Belgium", "Belgia"),
    ("Berlin", "Berlin", "Berlin (city)"),
    ("Brussels", "Brussel"),
    ("Cameroon", "Kamerun"),
    ("Canton (city)", "Kanton (by)", "Kanton (stad)"),
    ("China", "Kina"),
    ("Copenhagen", "København"),
    ("Czechoslovakia", "Tsjekkoslovakia"),
    ("Delhi", "Delhi", "Delhi (City)"),
    ("Democratic Republic of the Congo", "Den demokratiske republikken Kongo"),
    ("Denmark", "Danmark"),
    ("Dresden", "Dresden", "Dresden (city)"),
    ("East Frisia", "Aust-Friesland", "Oost-Friesland"),
    ("Egypt", "Egypt"),
    ("England", "England"),
    ("Europe", "Europa", "Eurooppa"),
    ("Finland", "Finland", "Suomi"),
    ("Flanders", "Flandern"),
    ("Florence", "Firenze"),
    ("France", "Frankrike", "Ranska"),
    ("Genoa", "Genova", "Genua"),
    ("Germany", "Tyskland"),
    ("Great Britain", "Storbritannia", "Grand Bretagne"),
    ("Helsinki", "Helsinki", "Helsingfors"),
    ("Hungary", "Ungarn"),
    ("Ireland", "Irland"),
    ("Italy", "Italia"),
    ("Leicester", "Leicester", "Leicester (city)"),
    ("Lombardy", "Lombardia"),
    ("Low Countries", "Nederlanda"),
    ("Mexico", "Mexico"),
    ("Milan", "Milano", "Milan (city)", "Mailand"),
    ("Moluccas", "Molukkane", "Molukken"),
    ("Munich", "München"),
    ("Naples", "Napoli", "Naples (city)"),
    ("Netherlands", "Nederland", "The Netherlands"),
    ("New York City", "New York (by)", "New York (City)"),
    ("Nordic countries", "Norden", "Pohjoismaat"),
    ("Normandy", "Normandie", "Normandië"),
    ("Northern Germany", "Nord-Tyskland", "Noord-Duitsland"),
    ("Northern Italy", "Nord-Italia", "Noord-Italië"),
    ("Northern Netherlands", "Nord-Nederland"),
    ("Norway", "Noreg", "Norge"),
    ("Paris", "Paris", "Pariisi"),
    ("Philippines", "Filippinane"),
    ("Poland", "Polen"),
    ("Republic of Ireland", "Republikken Irland"),
    ("Rome", "Roma"),
    ("Russia", "Russland", "Venäjä"),
    ("Saint Petersburg", "St. Petersburg", "Pietari"),
    ("Scandinavia", "Skandinavia"),
    ("Scotland", "Skottland"),
    ("Southern Netherlands", "Sør-Nederland"),
    ("Spain", "Spania", "Espanja"),
    ("Stockholm", "Stockholm", "Tukholma"),
    ("Stuttgart", "Stuttgart", "Stuttgart (city)"),
    ("Sweden", "Sverige", "Ruotsi"),
    ("Switzerland", "Sveits"),
    ("The Hague", "Haag"),
    ("Thebes", "Teben"),
    ("Tokyo", "Tokyo", "Tokyo (city)"),
    ("Turin", "Torino"),
    ("Tuscany", "Toscana", "Toscane"),
    ("United Kingdom", "Det sameinte kongeriket", "UK"),
    ("United States", "USA", "United States of America"),
    ("Upper Egypt", "Øvre Egypt"),
    ("Venice", "Venezia", "Venice (city)"),
    ("Vienna", "Wien", "Vienna (city)", "Wien (Stadt)"),
    ("Washington DC", "Washington D.C."),
))


def named_terms(row):
    """Use only a source's styles and places, never its legacy style, culture or maker nationality."""
    for style in row.get("styles", ()):
        # Only map an explicit whole label. Periods and uncertain attributions
        # that occur in some style fields stay in the museum's original list.
        match = STYLES.get(style.casefold())
        if match:
            yield "style", match, "styles", style
    for place in row.get("places", ()):
        # A location hierarchy is often written out in one string. Preserve
        # that full string as the evidence, including any uncertainty.
        if re.search(r"\b(?:or|tai)\b", place, re.I):
            continue
        for word in re.split(r"[,;:]\s+", place):
            code = re.sub(r"^(?:possibly|probably) ", "", word, flags=re.I).removesuffix("?").casefold()
            match = PLACES.get(code)
            if match:
                yield "place", match, "places", place
            elif (word == place and len(word) <= 70 and not re.search(r"\d|\?", word)
                  and word not in {"outside entrance", "Keravan Puusepäntehdas", "British", "Southern", "Nord"}):
                # Retain a locality as written when no translation is needed.
                yield "place", (word, word), "places", place
