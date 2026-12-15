"""The search categories of the Prospector.

One entry per Google Maps search term. `wave` 1 = a ServiceMarket calculator
exists for the trade, 2 = same quote → job → invoice flow without a calculator
yet, 9 = on hold (kept, not sourced). Terms differ between AT and DE where the
trade is named differently (Tischler / Schreiner, Spengler / Klempner).
"""

CATEGORIES = [
    # key, label, group, wave, term AT, term DE
    ("maler",        "Maler & Lackierer",            "Maler",        1, "Malerbetrieb",          "Malerbetrieb"),
    ("fliesen",      "Fliesenleger",                 "Boden",        1, "Fliesenleger",          "Fliesenleger"),
    ("boden",        "Boden- & Parkettleger",        "Boden",        1, "Bodenleger",            "Bodenleger"),
    ("elektrik",     "Elektriker",                   "Elektrik",     1, "Elektriker",            "Elektriker"),
    ("sanitaer",     "Installateur / Sanitär",       "Sanitär",      1, "Installateur",          "Sanitärinstallateur"),
    ("heizung",      "Heizung",                      "Sanitär",      1, "Heizungstechnik",       "Heizungsbauer"),
    ("garten",       "Garten- & Landschaftsbau",     "Garten",       1, "Gartengestaltung",      "Garten- und Landschaftsbau"),
    ("reinigung",    "Gebäudereinigung",             "Reinigung",    1, "Gebäudereinigung",      "Gebäudereinigung"),
    ("hausmeister",  "Hausmeister & Montage",        "Montage",      1, "Hausbetreuung",         "Hausmeisterservice"),
    ("folierung",    "Folierung / Car Wrapping",     "Folierung",    1, "Autofolierung",         "Autofolierung"),
    ("werbetechnik", "Werbetechnik",                 "Folierung",    1, "Werbetechnik",          "Werbetechnik"),
    ("trockenbau",   "Trockenbau",                   "Ausbau",       2, "Trockenbau",            "Trockenbau"),
    ("stuck",        "Stuckateur & Verputzer",       "Ausbau",       2, "Verputzer",             "Stuckateur"),
    ("dach",         "Dachdecker",                   "Dach",         2, "Dachdecker",            "Dachdecker"),
    ("spengler",     "Spengler / Klempner",          "Dach",         2, "Spenglerei",            "Klempnerei Dach"),
    ("zimmerer",     "Zimmerei",                     "Dach",         2, "Zimmerei",              "Zimmerei"),
    ("tischler",     "Tischler / Schreiner",         "Holz",         2, "Tischlerei",            "Schreinerei"),
    ("fenster",      "Fenster & Türen",              "Holz",         2, "Fensterbau",            "Fensterbau"),
    ("sonnenschutz", "Sonnenschutz & Rollladen",     "Holz",         2, "Sonnenschutz",          "Rollladenbau"),
    ("pv",           "Photovoltaik",                 "Energie",      2, "Photovoltaik",          "Photovoltaik"),
    ("klima",        "Klima- & Kältetechnik",        "Energie",      2, "Klimatechnik",          "Klimatechnik"),
    ("entruempelung","Entrümpelung",                 "Räumung",      2, "Entrümpelung",          "Entrümpelung"),
    ("umzug",        "Umzug",                        "Räumung",      2, "Umzugsunternehmen",     "Umzugsunternehmen"),
    ("schaedling",   "Schädlingsbekämpfung",         "Notdienst",    2, "Schädlingsbekämpfung",  "Schädlingsbekämpfung"),
    ("rohr",         "Rohrreinigung",                "Notdienst",    2, "Rohrreinigung",         "Rohrreinigung"),
    ("schluessel",   "Schlüsseldienst",              "Notdienst",    2, "Schlüsseldienst",       "Schlüsseldienst"),
    ("pflaster",     "Pflasterer",                   "Außen",        2, "Pflasterer",            "Pflasterarbeiten"),
    ("zaun",         "Zaunbau",                      "Außen",        2, "Zaunbau",               "Zaunbau"),
    ("geruest",      "Gerüstbau",                    "Außen",        2, "Gerüstbau",             "Gerüstbau"),
    ("aufbereitung", "Autoaufbereitung",             "Fahrzeug",     2, "Autoaufbereitung",      "Autoaufbereitung"),
    ("lack",         "Autolackiererei",              "Fahrzeug",     2, "Autolackiererei",       "Autolackiererei"),
]

# Trades that are in the list (from the OSM import) but are not sourced.
HOLD = [
    ("kfz",        "KFZ-Werkstatt",          "Fahrzeug"),
    ("zweirad",    "Fahrrad & Motorrad",     "Fahrzeug"),
    ("metallbau",  "Metallbau",              "Bau"),
    ("bau",        "Bauunternehmen",         "Bau"),
    ("entsorgung", "Entsorgung",             "Räumung"),
    ("planer",     "Architekt & Gutachter",  "Partner"),
    ("sonstige",   "Sonstige",               "Sonstige"),
]

BY_KEY = {c[0]: {"key": c[0], "label": c[1], "group": c[2], "wave": c[3]} for c in CATEGORIES}
BY_KEY.update({h[0]: {"key": h[0], "label": h[1], "group": h[2], "wave": 9} for h in HOLD})

# business_directory.segment → category key (for the OSM rows copied into prospects)
OSM_SEGMENT = {
    "Maler & Lackierer": "maler", "Fliesenleger": "fliesen", "Boden- & Estrichleger": "boden",
    "Parkettleger": "boden", "Elektriker": "elektrik", "Techniker für Haushaltsgeräte": "sonstige",
    "Sanitär- / Klempner": "sanitaer", "Rohrreinigung": "rohr", "Heizungsinstallateur": "heizung",
    "Kaminbau": "heizung", "Garten- & Landschaftsbau": "garten", "Poolbau": "garten",
    "Pflaster- & Straßenbau": "pflaster", "Gebäudereiniger": "reinigung",
    "Schädlingsbekämpfung": "schaedling", "Hausmeisterservice": "hausmeister",
    "Montageservice & Allroundhandwerker": "hausmeister", "Trockenbauer": "trockenbau",
    "Stuckateur & Verputzer": "stuck", "Dachdecker": "dach", "Spengler / Klempner": "spengler",
    "Schornsteinfeger": "sonstige", "Tischler & Schreiner": "tischler", "Küchenbau": "tischler",
    "Glaser": "fenster", "Türen- & Fensterbau": "fenster", "Sonnenschutz & Markisen": "sonnenschutz",
    "Rolladenbau": "sonnenschutz", "Solarteur": "pv", "Umzugsunternehmen": "umzug",
    "Transportunternehmen": "sonstige", "Schlüsseldienst": "schluessel", "Gerüstbau": "geruest",
    "KFZ-Werkstatt": "kfz", "Fahrradwerkstatt": "zweirad", "Motorradwerkstatt": "zweirad",
    "Metallbau": "metallbau", "Bauunternehmen": "bau", "Maurer & Betonbau": "bau",
    "Abrissunternehmen": "bau", "Steinmetz": "bau", "Entsorgung": "entsorgung",
    "Architekt": "planer", "Innenarchitekt / Raumausstatter": "planer",
    "Bausachverständiger / Gutachter": "planer", "Polsterei": "sonstige", "Sattlerei": "sonstige",
    "SG7": "sonstige",
}
