"""The catalogue in the other three languages.

The interface has been translated into four languages since it was built, and
the catalogue has been in one. So an English-speaking tradesperson opening the
estimator got English chrome around German data: *How much · 400 m2 · our
figure*, then **Zustand der Fläche · Bestand, gepflegt**, then *in the price*.
Every label the API sends — job titles, question labels, answer options, quote
line descriptions, assumption notes — carried a single `label_de` and nothing
else. 1,453 distinct strings, none of them translated.

**Keyed by the German string, not by an id.** The catalogue is generated from
`tools/catalogue/`, and its keys are internal (`renovierung_leer`,
`stage.c1`); the German text is the thing a translator is actually translating.
Keying on it also means a shared label — `Zugang zum Grundstück` appears on
twenty garden templates — is translated once and stays consistent. And when a
German label is reworded, its translation drops out rather than silently
staying attached to text that no longer says the same thing;
`test_catalogue_i18n.py` fails on the gap.

**German is not stored here.** It lives in the catalogue, which is the source.
`translate` returns the German unchanged when a string has no entry yet, so an
untranslated label degrades to the language the whole product is written in
rather than to a key or a blank.
"""
from __future__ import annotations

LANGS = ("en", "tr", "es")

# ── The two shared questions ────────────────────────────────────────────
#
# Asked on every job, so they are the most-read strings in the catalogue and
# the first that had to be right. See `tools/catalogue/axes.py` for why each
# trade asks them in different words.

AXES: dict[str, dict[str, str]] = {
    'Zustand des Bewuchses': {
        "en": 'State of the growth', "tr": 'Bitki örtüsünün durumu',
        "es": 'Estado de la vegetación'},
    'Kurz, regelmäßig gepflegt': {
        "en": 'Short, regularly maintained', "tr": 'Kısa, düzenli bakımlı',
        "es": 'Corta, con mantenimiento regular'},
    'Normal aufgewachsen': {
        "en": 'Normal growth', "tr": 'Normal büyümüş',
        "es": 'Crecimiento normal'},
    'Hoch, länger nicht gemacht': {
        "en": 'Tall, not done for a while', "tr": 'Uzamış, bir süredir yapılmamış',
        "es": 'Alta, sin cortar desde hace tiempo'},
    'Verwildert, verholzt': {
        "en": 'Overgrown and woody', "tr": 'Yabanileşmiş, odunlaşmış',
        "es": 'Descuidada y leñosa'},
    'Zustand der Räumfläche': {
        "en": 'State of the area to clear', "tr": 'Temizlenecek alanın durumu',
        "es": 'Estado de la superficie a despejar'},
    'Eben, frei, maschinell räumbar': {
        "en": 'Level, clear, machine-clearable', "tr": 'Düz, açık, makineyle temizlenebilir',
        "es": 'Llana, despejada, despejable a máquina'},
    'Überwiegend maschinell, einzelne Hindernisse': {
        "en": 'Mostly by machine, a few obstacles', "tr": 'Ağırlıklı olarak makineyle, birkaç engel',
        "es": 'Sobre todo a máquina, con algunos obstáculos'},
    'Verwinkelt, Stufen und Kanten': {
        "en": 'Awkward, with steps and kerbs', "tr": 'Girintili çıkıntılı, basamak ve kenarlar',
        "es": 'Con recovecos, escalones y bordillos'},
    'Eng, überwiegend Handarbeit': {
        "en": 'Tight, mostly by hand', "tr": 'Dar, ağırlıklı olarak elle',
        "es": 'Estrecha, sobre todo a mano'},
    # Question labels
    "Zustand des Objekts": {
        "en": "Condition of the property", "tr": "Nesnenin durumu",
        "es": "Estado del inmueble"},
    "Zustand der Wohnung": {
        "en": "Condition of the flat", "tr": "Konutun durumu",
        "es": "Estado de la vivienda"},
    "Zustand der Fläche": {
        "en": "Condition of the ground", "tr": "Alanın durumu",
        "es": "Estado del terreno"},
    "Umfeld am Gebäude": {
        "en": "Surroundings of the building", "tr": "Bina çevresi",
        "es": "Entorno del edificio"},
    "Zustand des Fahrzeugs": {
        "en": "Condition of the vehicle", "tr": "Aracın durumu",
        "es": "Estado del vehículo"},
    "Verschmutzungsgrad": {
        "en": "Level of soiling", "tr": "Kirlilik derecesi",
        "es": "Grado de suciedad"},
    "Zustand des Möbels": {
        "en": "Condition of the piece", "tr": "Mobilyanın durumu",
        "es": "Estado del mueble"},
    "Zugang": {"en": "Access", "tr": "Erişim", "es": "Acceso"},
    "Zugang zum Grundstück": {
        "en": "Access to the property", "tr": "Arsaya erişim",
        "es": "Acceso a la parcela"},
    "Zugang zur Arbeitsfläche": {
        "en": "Access to the work area", "tr": "Çalışma alanına erişim",
        "es": "Acceso a la zona de trabajo"},
    "Wo wird gearbeitet": {
        "en": "Where the work happens", "tr": "Çalışma nerede yapılacak",
        "es": "Dónde se trabaja"},

    # Condition options — building
    "Neubau, besenrein": {
        "en": "New build, broom-clean", "tr": "Yeni yapı, süpürülmüş",
        "es": "Obra nueva, limpieza de escoba"},
    "Renovierung, leerstehend": {
        "en": "Renovation, unoccupied", "tr": "Tadilat, boş",
        "es": "Reforma, desocupado"},
    "Renovierung, bewohnt": {
        "en": "Renovation, occupied", "tr": "Tadilat, oturuluyor",
        "es": "Reforma, ocupado"},
    "Altbau, bewohnt": {
        "en": "Period building, occupied", "tr": "Eski yapı, oturuluyor",
        "es": "Edificio antiguo, ocupado"},
    "Neubau, leer": {
        "en": "New build, empty", "tr": "Yeni yapı, boş",
        "es": "Obra nueva, vacío"},
    "Renovierung, Wohnung leer": {
        "en": "Renovation, flat empty", "tr": "Tadilat, konut boş",
        "es": "Reforma, vivienda vacía"},

    # Condition options — ground
    "Neuanlage, frei": {
        "en": "New planting, clear", "tr": "Yeni düzenleme, açık",
        "es": "Obra nueva, despejado"},
    "Bestand, gepflegt": {
        "en": "Established and maintained", "tr": "Mevcut, bakımlı",
        "es": "Existente y cuidado"},
    "Bestand, verwildert": {
        "en": "Established, overgrown", "tr": "Mevcut, bakımsız",
        "es": "Existente, descuidado"},
    "Stark verwildert, Wurzelwerk": {
        "en": "Badly overgrown, roots", "tr": "Çok bakımsız, kök yapısı",
        "es": "Muy invadido, raíces"},

    # Condition options — building envelope
    "Baustelle, frei": {
        "en": "Building site, clear", "tr": "Şantiye, açık",
        "es": "Obra, despejado"},
    "Bestand, frei zugänglich": {
        "en": "Existing, freely accessible", "tr": "Mevcut, serbest erişimli",
        "es": "Existente, de libre acceso"},
    "Bewohnt, Balkone und Fenster in Nutzung": {
        "en": "Occupied, balconies and windows in use",
        "tr": "Oturuluyor, balkon ve pencereler kullanımda",
        "es": "Ocupado, balcones y ventanas en uso"},
    "Altbestand, empfindliches Umfeld": {
        "en": "Old fabric, sensitive surroundings",
        "tr": "Eski yapı, hassas çevre",
        "es": "Construcción antigua, entorno delicado"},

    # Condition options — vehicle
    "Neuwertig": {"en": "As new", "tr": "Sıfır ayarında", "es": "Como nuevo"},
    "Gepflegt, normaler Zustand": {
        "en": "Well kept, normal condition", "tr": "Bakımlı, normal durumda",
        "es": "Cuidado, estado normal"},
    "Ältere Ausführung, Verschleiß sichtbar": {
        "en": "Older model, visible wear", "tr": "Eski model, aşınma görünür",
        "es": "Modelo antiguo, desgaste visible"},
    "Stark korrodiert oder festgefahren": {
        "en": "Badly corroded or seized", "tr": "Ağır korozyonlu veya sıkışmış",
        "es": "Muy corroído o agarrotado"},

    # Condition options — soiling
    "Leicht, regelmäßig gepflegt": {
        "en": "Light, regularly cleaned", "tr": "Hafif, düzenli temizlenen",
        "es": "Ligera, con limpieza regular"},
    "Normal, üblicher Gebrauch": {
        "en": "Normal, ordinary use", "tr": "Normal, olağan kullanım",
        "es": "Normal, uso corriente"},
    "Stark verschmutzt": {
        "en": "Heavily soiled", "tr": "Çok kirli", "es": "Muy sucio"},
    "Extrem, Verkrustung, Ruß oder Fett": {
        "en": "Extreme — encrusted, soot or grease",
        "tr": "Aşırı — kabuklaşma, is veya yağ",
        "es": "Extrema: incrustaciones, hollín o grasa"},

    # Condition options — furniture
    "Neuwertig, nur neuer Bezug": {
        "en": "As new, cover only", "tr": "Sıfır ayarında, sadece kılıf",
        "es": "Como nuevo, solo tapizado"},
    "Gebraucht, Polsterung intakt": {
        "en": "Used, padding intact", "tr": "Kullanılmış, dolgu sağlam",
        "es": "Usado, relleno intacto"},
    "Stark abgenutzt, Polsterung ergänzen": {
        "en": "Heavily worn, padding to be replaced",
        "tr": "Çok yıpranmış, dolgu tamamlanacak",
        "es": "Muy desgastado, hay que reponer relleno"},
    "Antik oder Gestell locker": {
        "en": "Antique, or frame loose", "tr": "Antika veya iskelet gevşek",
        "es": "Antiguo o armazón suelto"},

    # Access options — building
    "Erdgeschoss oder Lift": {
        "en": "Ground floor or lift", "tr": "Zemin kat veya asansör",
        "es": "Planta baja o ascensor"},
    "Obergeschoss ohne Lift": {
        "en": "Upper floor, no lift", "tr": "Üst kat, asansörsüz",
        "es": "Planta alta sin ascensor"},
    "Enge Treppe": {
        "en": "Narrow staircase", "tr": "Dar merdiven",
        "es": "Escalera estrecha"},

    # Access options — plot
    "Direkt befahrbar": {
        "en": "Drive straight up", "tr": "Doğrudan araçla girilebilir",
        "es": "Acceso rodado directo"},
    "Nur über Gehweg oder Tor": {
        "en": "Only via a path or gate", "tr": "Sadece yaya yolu veya kapıdan",
        "es": "Solo por acera o portón"},
    "Nur über Treppe oder Durchgang": {
        "en": "Only via steps or a passage",
        "tr": "Sadece merdiven veya geçitten",
        "es": "Solo por escalera o pasaje"},

    # Access options — height
    "Vom Boden oder von der Leiter erreichbar": {
        "en": "Reachable from the ground or a ladder",
        "tr": "Yerden veya merdivenden erişilebilir",
        "es": "Accesible desde el suelo o con escalera"},
    "Anleiterung oder Hubsteiger nötig": {
        "en": "Needs a ladder rig or a platform",
        "tr": "Merdiven kurulumu veya platform gerekir",
        "es": "Requiere escalera de apoyo o plataforma"},
    "Nur über Gerüst erreichbar": {
        "en": "Only reachable from scaffolding",
        "tr": "Sadece iskeleden erişilebilir",
        "es": "Solo accesible desde andamio"},

    # Condition options — clearance (svc-05)
    "Füllgrad der Räume": {
        "en": "How full the rooms are", "tr": "Odaların doluluk durumu",
        "es": "Grado de ocupación de las habitaciones"},
    "Wenig Inhalt, frei zugänglich": {
        "en": "Little in them, easy to reach", "tr": "Az eşya, rahat erişim",
        "es": "Poco contenido, de fácil acceso"},
    "Normal möbliert": {
        "en": "Normally furnished", "tr": "Normal eşyalı",
        "es": "Amueblado con normalidad"},
    "Voll, dicht gestellt": {
        "en": "Full, tightly packed", "tr": "Dolu, sıkışık yerleştirilmiş",
        "es": "Lleno, muy abarrotado"},
    "Überfüllt, Messie-Haushalt": {
        "en": "Overfilled, hoarder household", "tr": "Aşırı dolu, istifçi hanesi",
        "es": "Desbordado, vivienda con acumulación compulsiva"},

    # Access options — roof (geb-08)
    "Dachneigung und Zugang": {
        "en": "Roof pitch and access", "tr": "Çatı eğimi ve erişim",
        "es": "Pendiente del tejado y acceso"},
    "Normal geneigt, vom Gerüst aus begehbar": {
        "en": "Normal pitch, walkable from the scaffold",
        "tr": "Normal eğimli, iskeleden üzerinde yürünebilir",
        "es": "Pendiente normal, transitable desde el andamio"},
    "Steil, Arbeiten mit Dachhaken und Seilsicherung": {
        "en": "Steep, working with roof hooks and a rope harness",
        "tr": "Dik, çatı kancası ve halat emniyetiyle çalışma",
        "es": "Empinado, trabajo con ganchos de tejado y cuerda de seguridad"},
    "Sehr steil (über 45°) oder viele Gauben und Anschlüsse": {
        "en": "Very steep (over 45°) or many dormers and junctions",
        "tr": "Çok dik (45° üzeri) veya çok sayıda çatı penceresi ve birleşim",
        "es": "Muy empinado (más de 45°) o muchas buhardas y encuentros"},

    # Access options — workshop
    "In der Werkstatt": {
        "en": "At the workshop", "tr": "Atölyede", "es": "En el taller"},
    "Beim Kunden vor Ort": {
        "en": "At the customer's place", "tr": "Müşterinin yerinde",
        "es": "En casa del cliente"},
    "Vor Ort und beengt (Tiefgarage, Hof)": {
        "en": "On site and cramped (underground car park, yard)",
        "tr": "Yerinde ve dar (kapalı otopark, avlu)",
        "es": "In situ y con poco espacio (garaje subterráneo, patio)"},
}


# ── Job titles ──────────────────────────────────────────────────────────
#
# What the picker shows, and what a customer reads at the top of the quote.

JOB_TITLES: dict[str, dict[str, str]] = {
    'Einbauküche montieren (Möbel und Arbeitsplatte bauseits)': {
        "en": 'Fit a fitted kitchen (units and worktop supplied by the client)', "tr": 'Ankastre mutfak montajı (dolaplar ve tezgâh müşteriden)',
        "es": 'Montar una cocina integrada (muebles y encimera los aporta el cliente)'},
    'Küche montieren inkl. Arbeitsplatte (Möbel bauseits)': {
        "en": 'Fit a kitchen including the worktop (units supplied by the client)', "tr": 'Tezgâh dahil mutfak montajı (dolaplar müşteriden)',
        "es": 'Montar una cocina con encimera incluida (muebles a cargo del cliente)'},
    'Innentür montieren (Tür wird beigestellt)': {
        "en": 'Hang an internal door (door supplied by the client)', "tr": 'İç kapı montajı (kapı müşteriden)',
        "es": 'Colocar una puerta interior (puerta aportada por el cliente)'},
    'Innentür liefern und montieren (inkl. Zarge)': {
        "en": 'Supply and hang an internal door (frame included)', "tr": 'İç kapı temini ve montajı (kasa dahil)',
        "es": 'Suministrar e instalar una puerta interior (marco incluido)'},
    'Markise montieren (Markise wird beigestellt)': {
        "en": 'Fit an awning (awning supplied by the client)', "tr": 'Tente montajı (tente müşteriden)',
        "es": 'Montar un toldo (toldo aportado por el cliente)'},
    'Gelenkarmmarkise liefern und montieren': {
        "en": 'Supply and fit a folding-arm awning', "tr": 'Mafsallı kol tenteyi temin et ve mont et',
        "es": 'Suministrar e instalar un toldo de brazos articulados'},
    'Steckdose setzen (Unterputz, Bestand)': {
        "en": 'Fit a socket (flush, existing circuit)', "tr": 'Priz montajı (sıva altı, mevcut hat)',
        "es": 'Instalar un enchufe (empotrado, circuito existente)'},
    'Leitung verlegen (Unterputz)': {
        "en": 'Run cable (chased in)', "tr": 'Kablo çekimi (sıva altı)',
        "es": 'Tender cable (empotrado)'},
    'Verteiler erneuern (Wohnung)': {
        "en": 'Replace the consumer unit (flat)', "tr": 'Sigorta panosu yenileme (daire)',
        "es": 'Renovar el cuadro eléctrico (vivienda)'},
    'Störungssuche und Behebung': {
        "en": 'Fault finding and repair', "tr": 'Arıza arama ve giderme',
        "es": 'Localización y reparación de averías'},
    'E-Befund / Anlagenüberprüfung': {
        "en": 'Electrical inspection certificate', "tr": 'Elektrik raporu / tesisat kontrolü',
        "es": 'Certificado de inspección eléctrica'},
    'Prüfung ortsveränderlicher Geräte': {
        "en": 'Portable appliance testing', "tr": 'Taşınabilir cihaz testi',
        "es": 'Comprobación de aparatos portátiles'},
    'Schalter oder Steckdose tauschen': {
        "en": 'Replace a switch or socket', "tr": 'Anahtar veya priz değişimi',
        "es": 'Cambiar interruptor o enchufe'},
    'Leuchte montieren': {
        "en": 'Fit a light fitting', "tr": 'Aydınlatma montajı',
        "es": 'Montar una luminaria'},
    'Rauchwarnmelder montieren': {
        "en": 'Fit smoke alarms', "tr": 'Duman dedektörü montajı',
        "es": 'Instalar detectores de humo'},
    'Außensteckdose setzen (IP44)': {
        "en": 'Fit an outdoor socket (IP44)', "tr": 'Dış mekan prizi (IP44)',
        "es": 'Instalar enchufe exterior (IP44)'},
    'Herd- oder Kochfeldanschluss': {
        "en": 'Cooker or hob connection', "tr": 'Ocak veya set üstü bağlantısı',
        "es": 'Conexión de cocina o placa'},
    'Netzwerkdose setzen (Cat 6a)': {
        "en": 'Fit a network outlet (Cat 6a)', "tr": 'Ağ prizi montajı (Cat 6a)',
        "es": 'Instalar toma de red (Cat 6a)'},
    'Wallbox installieren (11 kW)': {
        "en": 'Install a wallbox (11 kW)', "tr": 'Wallbox kurulumu (11 kW)',
        "es": 'Instalar wallbox (11 kW)'},
    'Verteiler erweitern (einzelne Stromkreise)': {
        "en": 'Extend the consumer unit (individual circuits)', "tr": 'Pano genişletme (tekil devreler)',
        "es": 'Ampliar el cuadro (circuitos sueltos)'},
    'Elektroinstallation Wohnung komplett': {
        "en": 'Full rewire of a flat', "tr": 'Dairenin komple elektrik tesisatı',
        "es": 'Instalación eléctrica completa de vivienda'},
    'Smart-Home-Nachrüstung (Schalter/Jalousie)': {
        "en": 'Smart-home retrofit (switches / blinds)', "tr": 'Akıllı ev dönüşümü (anahtar/panjur)',
        "es": 'Domótica añadida (interruptores/persianas)'},
    'Gegensprech-/Videoanlage tauschen': {
        "en": 'Replace the intercom or video entry system', "tr": 'İnterkom/görüntülü sistem değişimi',
        "es": 'Sustituir portero automático o videoportero'},
    'Fliesen entfernen (Dünnbett)': {
        "en": 'Remove tiles (thin-bed)', "tr": 'Fayans sökümü (ince yataklı)',
        "es": 'Retirar azulejos (capa fina)'},
    'Fliesen entfernen (Dickbett, Altbau)': {
        "en": 'Remove tiles (thick-bed, period building)', "tr": 'Fayans sökümü (kalın yataklı, eski yapı)',
        "es": 'Retirar azulejos (capa gruesa, edificio antiguo)'},
    'Bodenfliesen verlegen': {
        "en": 'Lay floor tiles', "tr": 'Yer karosu döşeme',
        "es": 'Colocar baldosas de suelo'},
    'Wandfliesen verlegen': {
        "en": 'Lay wall tiles', "tr": 'Duvar karosu döşeme',
        "es": 'Colocar azulejos de pared'},
    'Großformatfliesen verlegen (ab 60x120)': {
        "en": 'Lay large-format tiles (from 60x120)', "tr": 'Büyük ebat karo döşeme (60x120 ve üzeri)',
        "es": 'Colocar gran formato (desde 60x120)'},
    'Mosaik verlegen': {
        "en": 'Lay mosaic', "tr": 'Mozaik döşeme',
        "es": 'Colocar mosaico'},
    'Treppe fliesen': {
        "en": 'Tile a staircase', "tr": 'Merdiven kaplama',
        "es": 'Alicatar una escalera'},
    'Terrasse fliesen (frostsicher)': {
        "en": 'Tile a terrace (frost-proof)', "tr": 'Teras kaplama (dona dayanıklı)',
        "es": 'Alicatar una terraza (resistente a heladas)'},
    'Verbundabdichtung Nassbereich': {
        "en": 'Tanking to wet areas', "tr": 'Islak hacim su yalıtımı',
        "es": 'Impermeabilización de zonas húmedas'},
    'Fugen erneuern': {
        "en": 'Renew grout', "tr": 'Derz yenileme',
        "es": 'Renovar juntas'},
    'Silikonfugen erneuern': {
        "en": 'Renew silicone joints', "tr": 'Silikon derz yenileme',
        "es": 'Renovar juntas de silicona'},
    'Einzelne Fliesen ersetzen': {
        "en": 'Replace individual tiles', "tr": 'Tekil fayans değişimi',
        "es": 'Sustituir azulejos sueltos'},
    'Fliesensockel setzen': {
        "en": 'Fit tile skirting', "tr": 'Süpürgelik karo montajı',
        "es": 'Colocar rodapié cerámico'},
    'Rasen mähen (pro Einsatz)': {
        "en": 'Mow the lawn (per visit)', "tr": 'Çim biçme (ziyaret başına)',
        "es": 'Cortar el césped (por visita)'},
    'Hecke schneiden': {
        "en": 'Trim a hedge', "tr": 'Çit budama',
        "es": 'Recortar seto'},
    'Baumschnitt / Kronenpflege': {
        "en": 'Tree pruning / crown care', "tr": 'Ağaç budama / taç bakımı',
        "es": 'Poda de árbol / cuidado de copa'},
    'Baum fällen inkl. Entsorgung': {
        "en": 'Fell a tree, disposal included', "tr": 'Ağaç kesimi, bertaraf dahil',
        "es": 'Talar un árbol, retirada incluida'},
    'Winterdienst (Saison)': {
        "en": 'Winter gritting (season)', "tr": 'Kış hizmeti (sezonluk)',
        "es": 'Servicio invernal (temporada)'},
    'Rasen neu anlegen (Saat)': {
        "en": 'New lawn from seed', "tr": 'Tohumdan yeni çim',
        "es": 'Césped nuevo por siembra'},
    'Rollrasen verlegen': {
        "en": 'Lay turf', "tr": 'Hazır çim serme',
        "es": 'Colocar césped en rollo'},
    'Beet anlegen und bepflanzen': {
        "en": 'Create and plant a bed', "tr": 'Tarh yapımı ve dikim',
        "es": 'Crear y plantar un arriate'},
    'Hecke pflanzen': {
        "en": 'Plant a hedge', "tr": 'Çit dikimi',
        "es": 'Plantar un seto'},
    'Bewässerungsanlage einbauen': {
        "en": 'Install an irrigation system', "tr": 'Sulama sistemi kurulumu',
        "es": 'Instalar sistema de riego'},
    'Pflasterung (Betonstein)': {
        "en": 'Paving (concrete block)', "tr": 'Beton parke döşeme',
        "es": 'Pavimentado (adoquín de hormigón)'},
    'Holz- oder WPC-Terrasse bauen': {
        "en": 'Build a timber or WPC deck', "tr": 'Ahşap veya WPC teras yapımı',
        "es": 'Construir tarima de madera o WPC'},
    'Zaun setzen (Doppelstabmatte)': {
        "en": 'Erect a fence (twin-wire mesh)', "tr": 'Çit kurulumu (çift telli panel)',
        "es": 'Instalar valla (malla de doble varilla)'},
    'Sichtschutzwand montieren': {
        "en": 'Fit a privacy screen', "tr": 'Paravan montajı',
        "es": 'Montar panel de privacidad'},
    'Drainage verlegen': {
        "en": 'Lay drainage', "tr": 'Drenaj döşeme',
        "es": 'Instalar drenaje'},
    'Außentreppe bauen': {
        "en": 'Build outdoor steps', "tr": 'Dış merdiven yapımı',
        "es": 'Construir escalera exterior'},
    'Pool einbauen (GFK-Becken, Standard)': {
        "en": 'Install a pool (GRP shell, standard)', "tr": 'Havuz kurulumu (CTP havuz, standart)',
        "es": 'Instalar piscina (vaso de PRFV, estándar)'},
    'Innenanstrich Wände, 2 Anstriche': {
        "en": 'Interior walls, two coats', "tr": 'İç duvar boyası, iki kat',
        "es": 'Pintura interior de paredes, dos manos'},
    'Deckenanstrich, 2 Anstriche': {
        "en": 'Ceiling, two coats', "tr": 'Tavan boyası, iki kat',
        "es": 'Pintura de techo, dos manos'},
    'Wohnung komplett streichen': {
        "en": 'Paint a whole flat', "tr": 'Dairenin komple boyanması',
        "es": 'Pintar una vivienda completa'},
    'Spachteln Q3 (glatt, streiffrei)': {
        "en": 'Skim to Q3 (smooth, streak-free)', "tr": 'Q3 alçı (düz, izsiz)',
        "es": 'Enlucido Q3 (liso, sin marcas)'},
    'Spachteln Q4 (streiflichttauglich)': {
        "en": 'Skim to Q4 (raking-light finish)', "tr": 'Q4 alçı (yalıcı ışığa uygun)',
        "es": 'Enlucido Q4 (apto a luz rasante)'},
    'Tapete entfernen': {
        "en": 'Strip wallpaper', "tr": 'Duvar kağıdı sökümü',
        "es": 'Retirar papel pintado'},
    'Raufaser tapezieren und streichen': {
        "en": 'Hang and paint woodchip', "tr": 'Kabartmalı kağıt kaplama ve boyama',
        "es": 'Empapelar en fibra y pintar'},
    'Vlies- oder Designtapete verlegen': {
        "en": 'Hang fleece or designer wallpaper', "tr": 'Duvar kağıdı (flizelin/desenli) kaplama',
        "es": 'Colocar papel tejido o de diseño'},
    'Innentür lackieren (Blatt und Zarge)': {
        "en": 'Paint an internal door (leaf and frame)', "tr": 'İç kapı boyama (kanat ve kasa)',
        "es": 'Pintar puerta interior (hoja y marco)'},
    'Heizkörper lackieren': {
        "en": 'Paint radiators', "tr": 'Radyatör boyama',
        "es": 'Pintar radiadores'},
    'Holzfenster streichen': {
        "en": 'Paint timber windows', "tr": 'Ahşap pencere boyama',
        "es": 'Pintar ventanas de madera'},
    'Struktur- oder Dekorputz innen': {
        "en": 'Textured or decorative plaster, interior', "tr": 'İç mekan dekoratif sıva',
        "es": 'Revoco decorativo o texturado interior'},
    'Risse sanieren': {
        "en": 'Repair cracks', "tr": 'Çatlak onarımı',
        "es": 'Reparar fisuras'},
    'Fassadenanstrich': {
        "en": 'Facade painting', "tr": 'Cephe boyama',
        "es": 'Pintura de fachada'},
    'Wärmedämmverbundsystem (WDVS)': {
        "en": 'External wall insulation (EWI)', "tr": 'Dış cephe ısı yalıtım sistemi',
        "es": 'Sistema de aislamiento exterior (SATE)'},
    'Holzfassade oder Zaun lasieren': {
        "en": 'Stain a timber facade or fence', "tr": 'Ahşap cephe veya çit vernikleme',
        "es": 'Lasurar fachada de madera o valla'},
    'Bodenbeschichtung Garage oder Keller': {
        "en": 'Floor coating, garage or cellar', "tr": 'Garaj veya bodrum zemin kaplaması',
        "es": 'Revestimiento de suelo, garaje o sótano'},
    # ── Wave C, Maler: one block for the family (job titles, questions,
    # options, quote lines and notes added by the Maler re-coefficient). ──
    'Schimmelsanierung oberflächlich': {
        "en": 'Mould remediation, surface only', "tr": 'Yüzeysel küf sanasyonu',
        "es": 'Tratamiento de moho superficial'},
    'Schimmelsanierung mit Putzerneuerung': {
        "en": 'Mould remediation with new plaster', "tr": 'Sıva yenilemeli küf sanasyonu',
        "es": 'Saneamiento de moho con revoco nuevo'},
    'Fassade reinigen': {
        "en": 'Clean the facade', "tr": 'Cephe temizliği',
        "es": 'Limpiar la fachada'},
    'Wandfläche (nicht Bodenfläche)': {
        "en": 'Wall area (not floor area)', "tr": 'Duvar alanı (zemin alanı değil)',
        "es": 'Superficie de pared (no de suelo)'},
    'Fenstertyp': {
        "en": 'Window type', "tr": 'Pencere tipi',
        "es": 'Tipo de ventana'},
    'Seiten': {
        "en": 'Sides', "tr": 'Yüzler',
        "es": 'Caras'},
    'Türblatt': {
        "en": 'Door leaf', "tr": 'Kapı kanadı',
        "es": 'Hoja de la puerta'},
    'Beidseitig': {
        "en": 'Both sides', "tr": 'İki yüz',
        "es": 'Ambas caras'},
    'Einseitig': {
        "en": 'One side', "tr": 'Tek yüz',
        "es": 'Una cara'},
    'Nur außen': {
        "en": 'Outside only', "tr": 'Yalnızca dış',
        "es": 'Solo exterior'},
    'Nur innen': {
        "en": 'Inside only', "tr": 'Yalnızca iç',
        "es": 'Solo interior'},
    'Einflügelig, Standardgröße': {
        "en": 'Single sash, standard size', "tr": 'Tek kanatlı, standart ölçü',
        "es": 'De una hoja, tamaño estándar'},
    'Zweiflügelig': {
        "en": 'Two sashes', "tr": 'Çift kanatlı',
        "es": 'De dos hojas'},
    'Kastenfenster (Altbau)': {
        "en": 'Box window (period building)', "tr": 'Kutu pencere (eski bina)',
        "es": 'Ventana doble de cajón (edificio antiguo)'},
    'Glattes Türblatt': {
        "en": 'Flush door leaf', "tr": 'Düz kapı kanadı',
        "es": 'Hoja lisa'},
    'Kassetten- oder Glasausschnitt': {
        "en": 'Panelled or with glazing', "tr": 'Kasetli veya camlı',
        "es": 'Con cuarterones o acristalada'},
    'Bis 1 m lang': {
        "en": 'Up to 1 m long', "tr": '1 m\'ye kadar',
        "es": 'Hasta 1 m de largo'},
    'Über 1 m lang': {
        "en": 'Over 1 m long', "tr": '1 m\'den uzun',
        "es": 'Más de 1 m de largo'},
    'Befallenen Anstrich abtragen': {
        "en": 'Remove the affected paint', "tr": 'Küflü boyanın kazınması',
        "es": 'Retirar la pintura afectada'},
    'Befallenen Putz abschlagen und entsorgen': {
        "en": 'Strip and dispose of the affected plaster', "tr": 'Küflü sıvanın kırılması ve bertarafı',
        "es": 'Picar y retirar el revoco afectado'},
    'Sanier- bzw. Kalkputz auftragen': {
        "en": 'Apply renovation or lime plaster', "tr": 'Sanasyon veya kireç sıvası uygulama',
        "es": 'Aplicar revoco de saneamiento o de cal'},
    'Grundierung und Neuanstrich': {
        "en": 'Primer and new paint', "tr": 'Astar ve yeni boya',
        "es": 'Imprimación y pintura nueva'},
    'Schimmelentferner, Grundierung, Farbe': {
        "en": 'Mould remover, primer, paint', "tr": 'Küf giderici, astar, boya',
        "es": 'Antimoho, imprimación, pintura'},
    'Fenster, Türen und Boden abdecken': {
        "en": 'Cover windows, doors and ground', "tr": 'Pencere, kapı ve zeminin örtülmesi',
        "es": 'Cubrir ventanas, puertas y suelo'},
    'Algen- und Biozidbehandlung': {
        "en": 'Algae and biocide treatment', "tr": 'Yosun ve biyosit uygulaması',
        "es": 'Tratamiento antialgas y biocida'},
    'Reiniger und Algizid': {
        "en": 'Cleaner and algicide', "tr": 'Temizleyici ve yosun önleyici',
        "es": 'Limpiador y alguicida'},
    'Streiflichtkontrolle und Nacharbeit': {
        "en": 'Raking-light check and touch-up', "tr": 'Yan ışık kontrolü ve rötuş',
        "es": 'Control con luz rasante y retoques'},
    'Ausbesserungen an Putzschäden und Rissen sind nicht enthalten; sie werden nach Aufmaß vor Ort gesondert angeboten.': {
        "en": 'Repairs to damaged render and cracks are not included; they are quoted separately after measuring on site.', "tr": 'Sıva hasarları ve çatlakların onarımı dahil değildir; yerinde ölçümden sonra ayrıca teklif edilir.',
        "es": 'Las reparaciones de revoco dañado y grietas no están incluidas; se presupuestan aparte tras medir in situ.'},
    'Bei größerflächigem Befall ist eine fachgerechte Sanierung mit Abschottung erforderlich. Ursachenklärung, Trocknung und ggf. Raumluftmessung sind nicht enthalten.': {
        "en": 'Larger infestations require professional remediation with containment. Finding the cause, drying and any indoor-air measurement are not included.', "tr": 'Geniş alanlı küflenmede bölme ile uzman sanasyonu gerekir. Neden tespiti, kurutma ve gerekirse iç hava ölçümü dahil değildir.',
        "es": 'Una afectación extensa requiere un saneamiento profesional con confinamiento. No se incluyen la determinación de la causa, el secado ni, en su caso, la medición del aire interior.'},
    'Das Angebot gilt für Befall an der Oberfläche des Anstrichs. Ist der Putz durchwachsen, muss er abgeschlagen und neu aufgebaut werden; das ist eine eigene Position.': {
        "en": 'The quote covers growth on the surface of the paint. If the plaster is penetrated, it has to be stripped and rebuilt; that is a separate item.', "tr": 'Teklif, boya yüzeyindeki küf için geçerlidir. Sıvanın içine işlemişse sıva kırılıp yeniden yapılmalıdır; bu ayrı bir kalemdir.',
        "es": 'El presupuesto cubre el moho en la superficie de la pintura. Si ha penetrado en el revoco, hay que picarlo y rehacerlo; eso es una partida aparte.'},
    'Das Nachspachteln von Löchern und Fehlstellen im Untergrund nach dem Entfernen ist nicht enthalten und wird gesondert angeboten.': {
        "en": 'Filling holes and defects in the substrate after removal is not included and is quoted separately.', "tr": 'Söküm sonrası alttaki delik ve kusurların macunlanması dahil değildir ve ayrıca teklif edilir.',
        "es": 'El emplastecido de agujeros y defectos del soporte tras la retirada no está incluido y se presupuesta aparte.'},
    'Die sanierten Risse bleiben sichtbar, bis die Wandfläche gestrichen ist. Der Anstrich ist nicht enthalten und wird gesondert angeboten.': {
        "en": 'The repaired cracks stay visible until the wall is painted. Painting is not included and is quoted separately.', "tr": 'Onarılan çatlaklar duvar boyanana kadar görünür kalır. Boya dahil değildir ve ayrıca teklif edilir.',
        "es": 'Las grietas reparadas siguen viéndose hasta que se pinta la pared. La pintura no está incluida y se presupuesta aparte.'},
    'Baulänge': {
        "en": 'Length', "tr": 'Uzunluk',
        "es": 'Longitud'},
    # ── end Wave C, Maler ──
    'Türöffnung (zugefallen)': {
        "en": 'Door opening (latched shut)', "tr": 'Kapı açma (çarparak kapanmış)',
        "es": 'Apertura de puerta (cerrada de golpe)'},
    'Allround-Handwerker (Regiestunde)': {
        "en": 'General handyman (by the hour)', "tr": 'Çok yönlü usta (saat başı)',
        "es": 'Manitas general (por horas)'},
    'Fliegengitter montieren': {
        "en": 'Fit insect screens', "tr": 'Sineklik montajı',
        "es": 'Instalar mosquiteras'},
    'Möbel montieren (Schrank, Kommode)': {
        "en": 'Assemble furniture (wardrobe, chest)', "tr": 'Mobilya kurulumu (dolap, komodin)',
        "es": 'Montar muebles (armario, cómoda)'},
    'Regal oder Hängeschrank montieren': {
        "en": 'Fit shelving or a wall unit', "tr": 'Raf veya asma dolap montajı',
        "es": 'Montar estantería o mueble alto'},
    'Schließzylinder tauschen': {
        "en": 'Replace a lock cylinder', "tr": 'Kilit göbeği değişimi',
        "es": 'Sustituir el bombín'},
    'TV-Wandhalterung montieren': {
        "en": 'Fit a TV wall mount', "tr": 'TV duvar askısı montajı',
        "es": 'Instalar soporte de TV'},
    'Grundreinigung Wohnung': {
        "en": 'Deep clean of a flat', "tr": 'Daire genel temizliği',
        "es": 'Limpieza a fondo de vivienda'},
    'Fensterreinigung': {
        "en": 'Window cleaning', "tr": 'Cam temizliği',
        "es": 'Limpieza de cristales'},
    'Schädlingsbekämpfung (Erstbehandlung)': {
        "en": 'Pest control (first treatment)', "tr": 'Haşere mücadelesi (ilk uygulama)',
        "es": 'Control de plagas (primer tratamiento)'},
    'Bauendreinigung nach Umbau': {
        "en": "Builders' clean after works", "tr": 'İnşaat sonrası temizlik',
        "es": 'Limpieza final de obra'},
    'Graffiti entfernen': {
        "en": 'Remove graffiti', "tr": 'Grafiti temizliği',
        "es": 'Eliminar grafitis'},
    'Tiefgaragen- und Parkflächenreinigung': {
        "en": 'Underground car park and parking area cleaning', "tr": 'Kapalı otopark ve park alanı temizliği',
        "es": 'Limpieza de garaje y aparcamiento'},
    'Unterhaltsreinigung Büro (pro Einsatz)': {
        "en": 'Office maintenance clean (per visit)', "tr": 'Ofis rutin temizliği (ziyaret başına)',
        "es": 'Limpieza de mantenimiento de oficina (por visita)'},
    'WC tauschen (wandhängend)': {
        "en": 'Replace a WC (wall-hung)', "tr": 'Klozet değişimi (asma)',
        "es": 'Sustituir inodoro (suspendido)'},
    'Waschtisch mit Armatur tauschen': {
        "en": 'Replace a basin and tap', "tr": 'Lavabo ve armatür değişimi',
        "es": 'Sustituir lavabo y grifo'},
    'Gastherme tauschen': {
        "en": 'Replace a gas boiler', "tr": 'Kombi değişimi',
        "es": 'Sustituir caldera de gas'},
    'Rohrbruch orten und reparieren': {
        "en": 'Trace and repair a burst pipe', "tr": 'Boru patlağı tespiti ve onarımı',
        "es": 'Localizar y reparar una fuga'},
    'Notdienst-Anfahrt und Erstdiagnose': {
        "en": 'Emergency call-out and first diagnosis', "tr": 'Acil servis gelişi ve ilk teşhis',
        "es": 'Desplazamiento de urgencia y diagnóstico'},
    'Verstopfung Waschbecken/Dusche lösen': {
        "en": 'Clear a blocked basin or shower', "tr": 'Lavabo/duş tıkanıklığı açma',
        "es": 'Desatascar lavabo o ducha'},
    'Verstopfung WC/Fallstrang lösen': {
        "en": 'Clear a blocked WC or soil stack', "tr": 'Klozet/kolon tıkanıklığı açma',
        "es": 'Desatascar inodoro o bajante'},
    'Kanal-Kamerabefahrung mit Protokoll': {
        "en": 'Drain camera survey with report', "tr": 'Kanal kamera incelemesi ve raporu',
        "es": 'Inspección de saneamiento con cámara e informe'},
    'Armatur tauschen': {
        "en": 'Replace a tap', "tr": 'Armatür değişimi',
        "es": 'Sustituir un grifo'},
    'Spülkasten reparieren (UP)': {
        "en": 'Repair a cistern (concealed)', "tr": 'Rezervuar onarımı (gömme)',
        "es": 'Reparar cisterna (empotrada)'},
    'Badewanne tauschen': {
        "en": 'Replace a bath', "tr": 'Küvet değişimi',
        "es": 'Sustituir bañera'},
    'Wanne raus, bodengleiche Dusche rein': {
        "en": 'Bath out, level-access shower in', "tr": 'Küvet çıkar, zemin hizası duş',
        "es": 'Quitar bañera, poner ducha a ras'},
    'Duschkabine montieren': {
        "en": 'Fit a shower enclosure', "tr": 'Duşakabin montajı',
        "es": 'Instalar mampara de ducha'},
    'Warmwasserspeicher tauschen': {
        "en": 'Replace a hot water cylinder', "tr": 'Termosifon değişimi',
        "es": 'Sustituir acumulador de agua caliente'},
    'Wasserleitung erneuern (Strang)': {
        "en": 'Renew a water riser', "tr": 'Su hattı yenileme (kolon)',
        "es": 'Renovar montante de agua'},
    'Waschmaschinenanschluss setzen': {
        "en": 'Fit a washing machine connection', "tr": 'Çamaşır makinesi bağlantısı',
        "es": 'Instalar toma para lavadora'},
    'Thermenwartung (jährlich)': {
        "en": 'Boiler service (annual)', "tr": 'Kombi bakımı (yıllık)',
        "es": 'Mantenimiento de caldera (anual)'},
    'Sanitärerneuerung (WC, Waschtisch, Dusche)': {
        "en": 'Sanitaryware renewal (WC, basin, shower)', "tr": 'Vitrifiye yenileme (klozet, lavabo, duş)',
        "es": 'Renovación de sanitarios (inodoro, lavabo, ducha)'},
    # ── Wave C, Sanitär: new and reworded strings of the sanitaer.* jobs
    # (job titles, questions, answers, quote lines and notes in one block).
    'Druckprobe Trinkwasserleitung mit Protokoll': {
        "en": 'Drinking-water pipe pressure test with certificate', "tr": 'İçme suyu hattı basınç testi ve raporu',
        "es": 'Prueba de presión de la red de agua potable con informe'},
    'Wer liefert das Produkt?': {
        "en": 'Who supplies the product?', "tr": 'Ürünü kim temin ediyor?',
        "es": '¿Quién suministra el producto?'},
    'Installateur liefert': {
        "en": 'Installer supplies', "tr": 'Tesisatçı temin eder',
        "es": 'Lo suministra el instalador'},
    'Kunde stellt bei': {
        "en": 'Customer supplies', "tr": 'Müşteri temin eder',
        "es": 'Lo aporta el cliente'},
    'WC-Keramik inkl. WC-Sitz': {
        "en": 'WC pan incl. seat', "tr": 'Klozet seramiği, kapak dahil',
        "es": 'Inodoro cerámico con asiento'},
    'Waschtisch inkl. Befestigung': {
        "en": 'Washbasin incl. fixings', "tr": 'Lavabo, bağlantı elemanları dahil',
        "es": 'Lavabo con fijaciones'},
    'Waschtischarmatur': {
        "en": 'Basin tap', "tr": 'Lavabo bataryası',
        "es": 'Grifo de lavabo'},
    'Kondensatanschluss und Neutralisation': {
        "en": 'Condensate connection and neutralisation', "tr": 'Yoğuşma suyu bağlantısı ve nötralizasyon',
        "es": 'Conexión de condensados y neutralización'},
    'Absichern und Provisorium (Notdienst)': {
        "en": 'Make safe and temporary repair (emergency)', "tr": 'Emniyete alma ve geçici onarım (acil servis)',
        "es": 'Asegurar y reparación provisional (urgencia)'},
    'Armatur (Einhebelmischer)': {
        "en": 'Tap (single-lever mixer)', "tr": 'Batarya (tek kollu)',
        "es": 'Grifo (monomando)'},
    'Fliesen im Anschlussbereich beiarbeiten?': {
        "en": 'Make good the tiles around the joint?', "tr": 'Bağlantı çevresindeki fayanslar onarılsın mı?',
        "es": '¿Se reparan los azulejos del encuentro?'},
    'Fliesen im Anschlussbereich beiarbeiten': {
        "en": 'Make good the tiles around the joint', "tr": 'Bağlantı çevresindeki fayansları onarma',
        "es": 'Reparar los azulejos del encuentro'},
    'Ablauf': {
        "en": 'Drain', "tr": 'Gider',
        "es": 'Desagüe'},
    'Punktablauf': {
        "en": 'Point drain', "tr": 'Noktasal gider',
        "es": 'Sumidero puntual'},
    'Duschrinne': {
        "en": 'Shower channel', "tr": 'Duş kanalı',
        "es": 'Canaleta de ducha'},
    'Fliesenfläche Boden und Wand': {
        "en": 'Tiled area, floor and walls', "tr": 'Zemin ve duvar fayans alanı',
        "es": 'Superficie alicatada, suelo y paredes'},
    'Fliesen durch Folgegewerk?': {
        "en": 'Tiling by a following trade?', "tr": 'Fayans başka bir ekip tarafından mı yapılacak?',
        "es": '¿Alicatado por otro gremio?'},
    'Gefälleestrich herstellen': {
        "en": 'Lay a sloped screed', "tr": 'Eğimli şap yapımı',
        "es": 'Hacer recrecido con pendiente'},
    'Fliesen verlegen und verfugen (Dusche)': {
        "en": 'Lay and grout tiles (shower)', "tr": 'Fayans döşeme ve derz (duş)',
        "es": 'Colocar y rejuntar azulejos (ducha)'},
    'Alte Duschabtrennung ausbauen?': {
        "en": 'Remove the old shower screen?', "tr": 'Eski duş kabini sökülsün mü?',
        "es": '¿Desmontar la mampara antigua?'},
    'Alte Duschabtrennung ausbauen': {
        "en": 'Remove the old shower screen', "tr": 'Eski duş kabinini sökme',
        "es": 'Desmontar la mampara antigua'},
    'Duschabtrennung (Standardmaß)': {
        "en": 'Shower screen (standard size)', "tr": 'Duş kabini (standart ölçü)',
        "es": 'Mampara de ducha (medida estándar)'},
    'Bis 30 l (Kleinspeicher)': {
        "en": 'Up to 30 l (small heater)', "tr": "30 l'ye kadar (küçük termosifon)",
        "es": 'Hasta 30 l (termo pequeño)'},
    '50 bis 120 l': {
        "en": '50 to 120 l', "tr": '50-120 l',
        "es": 'De 50 a 120 l'},
    '150 bis 200 l': {
        "en": '150 to 200 l', "tr": '150-200 l',
        "es": 'De 150 a 200 l'},
    'Warmwasserspeicher': {
        "en": 'Hot-water cylinder', "tr": 'Sıcak su deposu',
        "es": 'Acumulador de agua caliente'},
    'Sicherheitsgruppe und Kleinteile': {
        "en": 'Safety set and small parts', "tr": 'Emniyet grubu ve küçük parçalar',
        "es": 'Grupo de seguridad y piezas pequeñas'},
    'Deckendurchführungen (Geschosse)': {
        "en": 'Floor penetrations (storeys)', "tr": 'Döşeme geçişleri (kat)',
        "es": 'Pasos de forjado (plantas)'},
    'Brandschutz-Abschottung Deckendurchführung': {
        "en": 'Fire-stopping at a floor penetration', "tr": 'Döşeme geçişinde yangın yalıtımı',
        "es": 'Sellado cortafuegos en paso de forjado'},
    'Das Produkt wird vom Auftraggeber beigestellt; der Produktpreis entfällt. Der Preis umfasst Montage sowie Anschluss- und Dichtmaterial. Für Eignung und Mängel beigestellter Ware wird nicht gehaftet.': {
        "en": 'The customer supplies the product, so its price is not included. The price covers fitting plus connection and sealing material. No liability is accepted for the suitability or defects of goods the customer supplies.', "tr": 'Ürün iş sahibi tarafından temin edilir; ürün bedeli fiyata dahil değildir. Fiyat montajı ve bağlantı ile sızdırmazlık malzemesini kapsar. Müşterinin temin ettiği ürünün uygunluğu ve kusurları için sorumluluk kabul edilmez.',
        "es": 'El cliente aporta el producto; su precio no está incluido. El precio comprende el montaje y el material de conexión y sellado. No se asume responsabilidad por la idoneidad ni los defectos de la mercancía aportada por el cliente.'},
    'Das Wasser ist noch nicht abgestellt. Bitte schließen Sie bis zum Eintreffen den Haupt- oder Wohnungsabsperrhahn, sofern er erreichbar ist.': {
        "en": 'The water is not yet shut off. Until we arrive, please close the main or flat stopcock if you can reach it.', "tr": 'Su henüz kapatılmadı. Ekip gelene kadar, erişilebiliyorsa lütfen ana vanayı veya daire vanasını kapatın.',
        "es": 'El agua aún no está cortada. Hasta nuestra llegada, cierre la llave de paso general o de la vivienda si está accesible.'},
    'Außerhalb der regulären Arbeitszeit wird die Schadensstelle abgesichert und provisorisch abgedichtet. Die Reparatur und, soweit nötig, Leckortung und Öffnen erfolgen am nächsten Werktag und sind zum regulären Stundensatz kalkuliert.': {
        "en": 'Outside normal working hours the leak is made safe and temporarily sealed. The repair and, where needed, leak detection and opening up follow on the next working day and are priced at the normal hourly rate.', "tr": 'Normal çalışma saatleri dışında hasarlı yer emniyete alınır ve geçici olarak sızdırmaz hale getirilir. Onarım ve gerekirse kaçak tespiti ile açma bir sonraki iş gününde yapılır ve normal saat ücretiyle hesaplanır.',
        "es": 'Fuera del horario normal se asegura el punto dañado y se sella de forma provisional. La reparación y, si hace falta, la localización de la fuga y la apertura se hacen el siguiente día laborable y se calculan a la tarifa horaria normal.'},
    # ── end Wave C, Sanitär ──
    'Badsanierung komplett (inkl. Fliesen und Heizkörper)': {
        "en": 'Full bathroom refit (tiles and radiator included)', "tr": 'Komple banyo yenileme (fayans ve radyatör dahil)',
        "es": 'Reforma integral de baño (azulejos y radiador incl.)'},
    'Estrich entfernen': {
        "en": 'Remove screed', "tr": 'Şap sökümü',
        "es": 'Retirar solera'},
    'Nichttragende Wand abbrechen': {
        "en": 'Demolish a non-load-bearing wall', "tr": 'Taşıyıcı olmayan duvar yıkımı',
        "es": 'Derribar tabique no portante'},
    'Alten Bodenbelag entfernen': {
        "en": 'Lift the old floor covering', "tr": 'Eski zemin kaplaması sökümü',
        "es": 'Retirar el pavimento antiguo'},
    'Untergrund spachteln und ausgleichen': {
        "en": 'Skim and level the subfloor', "tr": 'Zemin şap ve tesviye',
        "es": 'Nivelar y alisar el soporte'},
    'Laminat verlegen': {
        "en": 'Lay laminate', "tr": 'Laminat döşeme',
        "es": 'Colocar laminado'},
    'Vinyl oder Designbelag verlegen': {
        "en": 'Lay vinyl or LVT', "tr": 'Vinil veya LVT döşeme',
        "es": 'Colocar vinilo o LVT'},
    'Parkett verlegen': {
        "en": 'Lay parquet', "tr": 'Parke döşeme',
        "es": 'Colocar parqué'},
    'Parkett oder Dielen abschleifen und versiegeln': {
        "en": 'Sand and seal parquet or boards', "tr": 'Parke veya döşeme zımpara ve verniği',
        "es": 'Acuchillar y barnizar parqué o tarima'},
    'Teppichboden verlegen': {
        "en": 'Lay carpet', "tr": 'Halıfleks döşeme',
        "es": 'Colocar moqueta'},
    'Dach umdecken (Ziegel, inkl. Lattung)': {
        "en": 'Re-roof (tiles, battens included)', "tr": 'Çatı yenileme (kiremit, lata dahil)',
        "es": 'Retejar (tejas, rastreles incluidos)'},
    'Dachrinne erneuern': {
        "en": 'Renew guttering', "tr": 'Oluk yenileme',
        "es": 'Renovar canalón'},
    'Kaminkehrung und Messung': {
        "en": 'Chimney sweep and flue test', "tr": 'Baca temizliği ve ölçümü',
        "es": 'Deshollinado y medición'},
    'Fenster tauschen (Kunststoff, 2-flg)': {
        "en": 'Replace a window (uPVC, two-leaf)', "tr": 'Pencere değişimi (PVC, çift kanat)',
        "es": 'Sustituir ventana (PVC, dos hojas)'},
    'Isolierglasscheibe tauschen': {
        "en": 'Replace a double-glazed unit', "tr": 'Isıcam değişimi',
        "es": 'Sustituir vidrio aislante'},
    'Fassadengerüst (Auf-/Abbau + 4 Wochen)': {
        "en": 'Facade scaffold (erect, dismantle + 4 weeks)', "tr": 'Cephe iskelesi (kurulum/söküm + 4 hafta)',
        "es": 'Andamio de fachada (montaje/desmontaje + 4 semanas)'},
    'Bauschadengutachten': {
        "en": 'Building defects report', "tr": 'Yapı hasarı bilirkişi raporu',
        "es": 'Informe pericial de patologías'},
    'Heizkörper tauschen': {
        "en": 'Replace a radiator', "tr": 'Radyatör değişimi',
        "es": 'Sustituir radiador'},
    'Fußbodenheizung verlegen (Nass)': {
        "en": 'Lay underfloor heating (wet system)', "tr": 'Yerden ısıtma döşeme (ıslak sistem)',
        "es": 'Instalar suelo radiante (sistema húmedo)'},
    'Luft-Wasser-Wärmepumpe einbauen': {
        "en": 'Install an air-to-water heat pump', "tr": 'Hava-su ısı pompası kurulumu',
        "es": 'Instalar bomba de calor aerotérmica'},
    'Kaminofen anschließen': {
        "en": 'Connect a wood-burning stove', "tr": 'Soba bağlantısı',
        "es": 'Conectar estufa de leña'},
    'Kleines Service (Öl und Filter)': {
        "en": 'Minor service (oil and filters)', "tr": 'Küçük bakım (yağ ve filtre)',
        "es": 'Revisión menor (aceite y filtros)'},
    'Alte Küche demontieren und entsorgen': {
        "en": 'Strip out and dispose of an old kitchen', "tr": 'Eski mutfak sökümü ve bertarafı',
        "es": 'Desmontar y retirar cocina antigua'},
    'Wanddurchbruch mit Sturz': {
        "en": 'Form an opening with a lintel', "tr": 'Lentolu duvar açıklığı',
        "es": 'Abrir hueco con dintel'},
    'Wand mauern (nichttragend)': {
        "en": 'Build a wall (non-load-bearing)', "tr": 'Duvar örme (taşıyıcı olmayan)',
        "es": 'Levantar tabique (no portante)'},
    'Fensterbank Naturstein tauschen': {
        "en": 'Replace a natural stone sill', "tr": 'Doğal taş denizlik değişimi',
        "es": 'Sustituir alféizar de piedra natural'},
    'Geländer fertigen und montieren': {
        "en": 'Fabricate and fit a balustrade', "tr": 'Korkuluk imalatı ve montajı',
        "es": 'Fabricar e instalar barandilla'},
    'Sofa neu beziehen (3-Sitzer)': {
        "en": 'Reupholster a sofa (three-seater)', "tr": "Koltuk kaplama (3'lü)",
        "es": 'Retapizar un sofá (tres plazas)'},
    'PV-Anlage Schrägdach': {
        "en": 'PV system, pitched roof', "tr": 'Eğimli çatı GES',
        "es": 'Instalación fotovoltaica en cubierta inclinada'},
    'Einbauschrank nach Maß': {
        "en": 'Made-to-measure fitted wardrobe', "tr": 'Ölçüye göre gömme dolap',
        "es": 'Armario empotrado a medida'},
    'Möbelmontage (Kaufmöbel)': {
        "en": 'Furniture assembly (flat-pack)', "tr": 'Mobilya montajı (hazır mobilya)',
        "es": 'Montaje de muebles (comprados)'},
    'Ständerwand (doppelt beplankt)': {
        "en": 'Stud wall (double-boarded)', "tr": 'Alçıpan duvar (çift kat)',
        "es": 'Tabique de perfiles (doble placa)'},
    'Wohnungsumzug': {
        "en": 'House move', "tr": 'Ev taşıma',
        "es": 'Mudanza de vivienda'},
    'Entrümpelung': {
        "en": 'House clearance', "tr": 'Ev boşaltma',
        "es": 'Vaciado de vivienda'},
}


# ── Question labels ─────────────────────────────────────────────────────
#
# What the form asks. Shared across templates wherever the wording is.

QUESTIONS: dict[str, dict[str, str]] = {
    'Bezugsstoff wird beigestellt': {
        "en": 'Fabric supplied by the customer', "tr": 'Döşemelik kumaş müşteri tarafından sağlanıyor',
        "es": 'El cliente aporta la tela de tapicería'},
    'Raumhöhe': {
        "en": 'Room height', "tr": 'Tavan yüksekliği',
        "es": 'Altura del techo'},
    'Platz im Verteiler frei?': {
        "en": 'Space free in the board?', "tr": 'Panoda yer var mı?',
        "es": '¿Hay espacio libre en el cuadro?'},
    'Platz im Verteiler?': {
        "en": 'Space in the board?', "tr": 'Panoda yer var mı?',
        "es": '¿Espacio en el cuadro?'},
    'Prüfmedium': {
        "en": 'Test medium', "tr": 'Test ortamı',
        "es": 'Medio de prueba'},
    'Rahmen und Falz mitreinigen': {
        "en": 'Clean frames and rebates too', "tr": 'Çerçeve ve fitil de temizlensin',
        "es": 'Limpiar también marcos y galces'},
    'Rasenfläche': {
        "en": 'Lawn area', "tr": 'Çim alanı',
        "es": 'Superficie de césped'},
    # ── Garten, catalogue Wave C (questions, options, lines and notes) ──
    'Rasen vertikutieren': {
        "en": 'Scarify the lawn', "tr": 'Çimi havalandırma',
        "es": 'Escarificar el césped'},
    'Laub beseitigen (pro Einsatz)': {
        "en": 'Clear leaves (per visit)', "tr": 'Yaprak temizliği (ziyaret başına)',
        "es": 'Retirar hojas (por visita)'},
    'Hecke schneiden (pro Schnitt)': {
        "en": 'Trim a hedge (per cut)', "tr": 'Çit budama (kesim başına)',
        "es": 'Recortar seto (por corte)'},
    'Gabionenmauer': {
        "en": 'Gabion wall', "tr": 'Gabion duvar',
        "es": 'Muro de gaviones'},
    'Mit Nachsaat und Startdünger': {
        "en": 'With overseeding and starter fertiliser', "tr": 'Tohum takviyesi ve başlangıç gübresiyle',
        "es": 'Con resiembra y abono inicial'},
    'Über 10 m, Hubarbeitsbühne oder Seilklettertechnik': {
        "en": 'Over 10 m, access platform or rope access', "tr": '10 m üzeri, platform veya halatla tırmanma',
        "es": 'Más de 10 m, plataforma elevadora o trepa con cuerda'},
    'Hubarbeitsbühne, ein Miettag': {
        "en": 'Access platform, one day hire', "tr": 'Platform, bir günlük kira',
        "es": 'Plataforma elevadora, un día de alquiler'},
    'Bleibt als Brennholz vor Ort': {
        "en": 'Stays on site as firewood', "tr": 'Yakacak odun olarak yerinde kalır',
        "es": 'Se queda en la finca como leña'},
    'Bereitschaftspauschale 24 h, November bis März': {
        "en": '24-hour standby fee, November to March', "tr": '24 saat hazır bekleme ücreti, Kasım–Mart',
        "es": 'Tarifa de guardia 24 h, de noviembre a marzo'},
    'Heckenpflanze': {
        "en": 'Hedge plant', "tr": 'Çit bitkisi',
        "es": 'Planta de seto'},
    'Hainbuche': {
        "en": 'Hornbeam', "tr": 'Gürgen',
        "es": 'Carpe'},
    'Zypresse': {
        "en": 'Cypress', "tr": 'Selvi',
        "es": 'Ciprés'},
    'Kirschlorbeer': {
        "en": 'Cherry laurel', "tr": 'Karayemiş',
        "es": 'Laurel cerezo'},
    'Eibe': {
        "en": 'Yew', "tr": 'Porsuk',
        "es": 'Tejo'},
    'Steuergerät und Ventilbox, montiert': {
        "en": 'Controller and valve box, installed', "tr": 'Kontrol ünitesi ve vana kutusu, monte edilmiş',
        "es": 'Programador y arqueta de válvulas, instalados'},
    'Alter Belag': {
        "en": 'Existing surface', "tr": 'Eski kaplama',
        "es": 'Pavimento existente'},
    'Keiner, unbefestigter Boden': {
        "en": 'None, unpaved ground', "tr": 'Yok, kaplamasız zemin',
        "es": 'Ninguno, terreno sin pavimentar'},
    'Altes Pflaster oder Platten': {
        "en": 'Old paving or slabs', "tr": 'Eski parke taşı veya plaka',
        "es": 'Adoquín o losas antiguas'},
    'Asphalt oder Beton': {
        "en": 'Asphalt or concrete', "tr": 'Asfalt veya beton',
        "es": 'Asfalto u hormigón'},
    'Randeinfassung': {
        "en": 'Edging', "tr": 'Kenar bordürü',
        "es": 'Bordillo'},
    'Neue Randsteine setzen': {
        "en": 'Set new kerb stones', "tr": 'Yeni bordür taşları döşensin',
        "es": 'Colocar bordillos nuevos'},
    'Vorhanden, bleibt': {
        "en": 'Existing, stays', "tr": 'Mevcut, kalıyor',
        "es": 'Existente, se mantiene'},
    'Aushub mit Minibagger': {
        "en": 'Excavation with mini digger', "tr": 'Mini ekskavatörle kazı',
        "es": 'Excavación con miniexcavadora'},
    'Minibagger und Rüttelplatte': {
        "en": 'Mini digger and plate compactor', "tr": 'Mini ekskavatör ve titreşimli plaka',
        "es": 'Miniexcavadora y placa vibrante'},
    'Randeinfassung setzen (ca. 0,5 lfm je m² Fläche)': {
        "en": 'Set edging (approx. 0.5 linear m per m² of area)', "tr": 'Kenar bordürü döşeme (alanın m² başına yakl. 0,5 mtül)',
        "es": 'Colocar bordillo (aprox. 0,5 m lineales por m² de superficie)'},
    'Altpflaster aufnehmen und entsorgen': {
        "en": 'Lift and dispose of old paving', "tr": 'Eski parke taşını sökme ve bertaraf',
        "es": 'Levantar y retirar el adoquín antiguo'},
    'Asphalt oder Beton aufbrechen und entsorgen': {
        "en": 'Break out and dispose of asphalt or concrete', "tr": 'Asfalt veya betonu kırma ve bertaraf',
        "es": 'Romper y retirar asfalto u hormigón'},
    'Erdreich, wird hergestellt': {
        "en": 'Soil, base to be built', "tr": 'Toprak, zemin hazırlanacak',
        "es": 'Tierra, se prepara la base'},
    'Bestehende Betonplatte': {
        "en": 'Existing concrete slab', "tr": 'Mevcut beton plaka',
        "es": 'Losa de hormigón existente'},
    'Tor oder Gartentür': {
        "en": 'Gate or garden door', "tr": 'Kapı veya bahçe kapısı',
        "es": 'Portón o puerta de jardín'},
    'Kein Tor': {
        "en": 'No gate', "tr": 'Kapı yok',
        "es": 'Sin portón'},
    'Gartentür, einflügelig': {
        "en": 'Garden door, single leaf', "tr": 'Bahçe kapısı, tek kanatlı',
        "es": 'Puerta de jardín, una hoja'},
    'Tor, zweiflügelig': {
        "en": 'Gate, double leaf', "tr": 'Kapı, çift kanatlı',
        "es": 'Portón, dos hojas'},
    'Schiebetor': {
        "en": 'Sliding gate', "tr": 'Sürgülü kapı',
        "es": 'Portón corredero'},
    'Gartentür einflügelig, handbetätigt': {
        "en": 'Garden door, single leaf, manual', "tr": 'Bahçe kapısı tek kanatlı, elle',
        "es": 'Puerta de jardín de una hoja, manual'},
    'Tor zweiflügelig, handbetätigt': {
        "en": 'Gate, double leaf, manual', "tr": 'Çift kanatlı kapı, elle',
        "es": 'Portón de dos hojas, manual'},
    'Schiebetor, handbetätigt': {
        "en": 'Sliding gate, manual', "tr": 'Sürgülü kapı, elle',
        "es": 'Portón corredero, manual'},
    'Kontroll- und Spülschacht': {
        "en": 'Inspection and flushing chamber', "tr": 'Kontrol ve yıkama bacası',
        "es": 'Arqueta de inspección y limpieza'},
    'Legestufen aus Betonstein': {
        "en": 'Concrete paver steps', "tr": 'Beton taş basamaklar',
        "es": 'Peldaños de piezas de hormigón'},
    'Blockstufen aus Beton': {
        "en": 'Solid concrete block steps', "tr": 'Beton blok basamaklar',
        "es": 'Peldaños macizos de hormigón'},
    'Stufenbreite': {
        "en": 'Step width', "tr": 'Basamak genişliği',
        "es": 'Ancho del peldaño'},
    '100 bis 150 cm': {
        "en": '100 to 150 cm', "tr": '100 ile 150 cm arası',
        "es": 'De 100 a 150 cm'},
    'Über 150 cm': {
        "en": 'Over 150 cm', "tr": '150 cm üzeri',
        "es": 'Más de 150 cm'},
    'Anfahrt und Rüstzeit fallen je Einsatz unabhängig von der Flächengröße an; bei kleinen Flächen machen sie den Großteil des Preises aus.': {
        "en": 'Travel and set-up time arise on every visit whatever the size of the area; on small areas they make up most of the price.', "tr": 'Yol ve hazırlık süresi alan büyüklüğünden bağımsız olarak her ziyarette oluşur; küçük alanlarda fiyatın büyük kısmını oluşturur.',
        "es": 'El desplazamiento y la preparación se producen en cada visita, sea cual sea la superficie; en superficies pequeñas son la mayor parte del precio.'},
    'Arbeiten in der Krone erfolgen mit Seilklettertechnik oder Hubarbeitsbühne durch qualifiziertes Personal. Ein Miettag Hubarbeitsbühne ist kalkuliert; die Stellplatzgenehmigung ist bauseits einzuholen.': {
        "en": 'Crown work is carried out by qualified staff using rope access or an access platform. One day of platform hire is included; the client obtains any parking permit.', "tr": 'Taçtaki işler nitelikli personel tarafından halatla tırmanma veya platformla yapılır. Bir günlük platform kirası hesaba katılmıştır; park izni müşteri tarafından alınır.',
        "es": 'Los trabajos en copa los realiza personal cualificado con trepa o plataforma elevadora. Se incluye un día de alquiler de plataforma; el permiso de ocupación lo gestiona el cliente.'},
    'Das Tor ist als handbetätigtes Standardtor kalkuliert; Antrieb, Sondermaße und Sonderanfertigung werden gesondert angeboten.': {
        "en": 'The gate is priced as a standard manual gate; a motor, non-standard sizes and custom builds are quoted separately.', "tr": 'Kapı, elle çalışan standart kapı olarak hesaplanmıştır; motor, özel ölçüler ve özel imalat ayrıca teklif edilir.',
        "es": 'El portón se calcula como portón estándar manual; motor, medidas especiales y fabricación a medida se ofertan aparte.'},
    'Stammholz und Häckselgut verbleiben vor Ort; der Entsorgungsanteil entfällt.': {
        "en": 'Trunk wood and chippings stay on site; the disposal share does not apply.', "tr": 'Gövde odunu ve talaş yerinde kalır; bertaraf payı düşer.',
        "es": 'La madera del tronco y la astilla se quedan en la finca; se suprime la parte de eliminación.'},
    'Die Fällgenehmigung liegt laut Auftraggeber vor. Auflagen aus dem Bescheid, etwa eine Ersatzpflanzung, sind nicht im Angebot enthalten.': {
        "en": 'According to the client the felling permit has been granted. Conditions in the permit, such as replacement planting, are not included in the quote.', "tr": 'Müşteriye göre kesim izni mevcuttur. İzindeki şartlar, örneğin yerine dikim, teklife dahil değildir.',
        "es": 'Según el cliente, el permiso de tala está concedido. Las condiciones de la resolución, como una plantación de reposición, no están incluidas en la oferta.'},
    'Eine Bewässerungsanlage am Trinkwassernetz ist nach ÖNORM EN 1717 bzw. DIN EN 1717 gegen Rückfließen abzusichern (Flüssigkeitskategorie 5). Die Sicherungseinrichtung ist nicht im Angebot enthalten.': {
        "en": 'An irrigation system on the drinking-water supply must be protected against backflow under ÖNORM EN 1717 / DIN EN 1717 (fluid category 5). The protection device is not included in the quote.', "tr": 'İçme suyu şebekesine bağlı sulama sistemi ÖNORM EN 1717 / DIN EN 1717 uyarınca geri akışa karşı korunmalıdır (sıvı kategorisi 5). Koruma düzeneği teklife dahil değildir.',
        "es": 'Un sistema de riego conectado a la red de agua potable debe protegerse contra el retorno según ÖNORM EN 1717 / DIN EN 1717 (categoría de fluido 5). El dispositivo de protección no está incluido en la oferta.'},
    'Für Brunnen- oder Zisternenwasser ist eine Pumpe bzw. ein Hauswasserwerk erforderlich; sie ist nicht im Angebot enthalten. Eine Wasseranalyse wird empfohlen: eisenhaltiges Wasser verfärbt Beläge und setzt Düsen zu.': {
        "en": 'Well or tank water needs a pump or a domestic water unit, which is not included in the quote. A water analysis is advisable: iron-rich water stains surfaces and blocks nozzles.', "tr": 'Kuyu veya sarnıç suyu için pompa ya da hidrofor gerekir; teklife dahil değildir. Su analizi önerilir: demirli su yüzeyleri boyar ve memeleri tıkar.',
        "es": 'El agua de pozo o aljibe requiere una bomba o un grupo de presión, que no está incluido en la oferta. Se recomienda un análisis: el agua ferruginosa mancha los pavimentos y obtura los difusores.'},
    'Ein Sickerschacht ist nicht im Angebot enthalten und wird gesondert angeboten. Die Versickerung ist bauseits zu klären.': {
        "en": 'A soakaway is not included in the quote and is quoted separately. The client clarifies how the water may soak away.', "tr": 'Sızdırma kuyusu teklife dahil değildir, ayrıca teklif edilir. Sızdırma imkânını müşteri netleştirir.',
        "es": 'El pozo de infiltración no está incluido en la oferta y se oferta aparte. La infiltración la aclara el cliente.'},
    'Das Angebot gilt für eine Drainage im Garten. Eine Dränung zum Schutz von Gebäuden erfordert eine eigene Planung und Bemessung.': {
        "en": 'The quote covers a garden drain. Drainage protecting a building needs its own design and sizing.', "tr": 'Teklif bahçe drenajı içindir. Binaları korumaya yönelik drenaj ayrı planlama ve boyutlandırma gerektirir.',
        "es": 'La oferta es para un drenaje de jardín. Un drenaje para proteger edificios requiere su propio proyecto y dimensionado.'},
    'Das Angebot gilt für eine Drainage im Garten. Eine Dränung zum Schutz von Gebäuden ist nach DIN 4095 zu planen und zu bemessen.': {
        "en": 'The quote covers a garden drain. Drainage protecting a building is designed and sized to DIN 4095.', "tr": 'Teklif bahçe drenajı içindir. Binaları korumaya yönelik drenaj DIN 4095 uyarınca planlanır ve boyutlandırılır.',
        "es": 'La oferta es para un drenaje de jardín. Un drenaje para proteger edificios se proyecta y dimensiona según DIN 4095.'},
    # ── end Garten, catalogue Wave C ──
    # ── Fliesen und Boden (also Trockenbau, Abriss, Maurer, Steinmetz), catalogue Wave C ──
    'Fußbodenheizung im Boden': {
        "en": 'Underfloor heating in the floor', "tr": 'Zeminde yerden ısıtma',
        "es": 'Suelo radiante en el suelo'},
    'Davon abzudichten (Spritzwasserbereich)': {
        "en": 'Of which to waterproof (splash zone)', "tr": 'Bunun su yalıtımı yapılacak kısmı (sıçrama bölgesi)',
        "es": 'De ello, a impermeabilizar (zona de salpicaduras)'},
    'Kantenprofile an Außenecken': {
        "en": 'Edge trims on external corners', "tr": 'Dış köşelerde kenar profilleri',
        "es": 'Perfiles de canto en esquinas exteriores'},
    'Bohrungen und Ausschnitte': {
        "en": 'Holes and cut-outs', "tr": 'Delikler ve kesimler',
        "es": 'Taladros y recortes'},
    'Fugenmaterial': {
        "en": 'Grout type', "tr": 'Derz malzemesi',
        "es": 'Material de junta'},
    'Treppenform': {
        "en": 'Shape of the stairs', "tr": 'Merdiven şekli',
        "es": 'Forma de la escalera'},
    'Fliesenformat': {
        "en": 'Tile size', "tr": 'Fayans ebadı',
        "es": 'Formato de la baldosa'},
    'Parkettart': {
        "en": 'Type of parquet', "tr": 'Parke türü',
        "es": 'Tipo de parquet'},
    'Sockelleisten ab- und wieder anbauen': {
        "en": 'Remove and refit the skirting boards', "tr": 'Süpürgelikleri söküp yeniden takma',
        "es": 'Desmontar y volver a montar los rodapiés'},
    'Beplankung': {
        "en": 'Boarding', "tr": 'Kaplama',
        "es": 'Placado'},
    'Oberflächengüte': {
        "en": 'Finish level', "tr": 'Yüzey kalitesi',
        "es": 'Nivel de acabado'},
    'Türöffnungen': {
        "en": 'Door openings', "tr": 'Kapı boşlukları',
        "es": 'Huecos de puerta'},
    'Wandart': {
        "en": 'Type of wall', "tr": 'Duvar türü',
        "es": 'Tipo de muro'},
    'Wand im Spritzwasserbereich': {
        "en": 'Wall in the splash zone', "tr": 'Sıçrama bölgesindeki duvar',
        "es": 'Pared en zona de salpicaduras'},
    'Bodengleiche Dusche': {
        "en": 'Level-access shower', "tr": 'Zemin hizası duş',
        "es": 'Ducha a ras de suelo'},
    'Öffentlich, gewerblich oder Dampfbad': {
        "en": 'Public, commercial or steam room', "tr": 'Umumi, ticari veya buhar odası',
        "es": 'Público, comercial o baño de vapor'},
    'Zementfuge': {
        "en": 'Cement grout', "tr": 'Çimento derz',
        "es": 'Junta de cemento'},
    'Epoxidharzfuge': {
        "en": 'Epoxy grout', "tr": 'Epoksi derz',
        "es": 'Junta epoxi'},
    'Gerade': {
        "en": 'Straight', "tr": 'Düz',
        "es": 'Recta'},
    'Viertelgewendelt': {
        "en": 'Quarter-turn', "tr": 'Çeyrek dönüşlü',
        "es": 'Con giro de un cuarto'},
    'Halb- oder ganz gewendelt': {
        "en": 'Half-turn or spiral', "tr": 'Yarım dönüşlü veya döner',
        "es": 'Con giro de media vuelta o helicoidal'},
    'Klein, bis 15 x 15': {
        "en": 'Small, up to 15 x 15', "tr": 'Küçük, 15 x 15’e kadar',
        "es": 'Pequeño, hasta 15 x 15'},
    'Mittel, 20 x 20 bis 30 x 30': {
        "en": 'Medium, 20 x 20 to 30 x 30', "tr": 'Orta, 20 x 20 ile 30 x 30 arası',
        "es": 'Mediano, de 20 x 20 a 30 x 30'},
    'Groß, ab 30 x 60': {
        "en": 'Large, from 30 x 60', "tr": 'Büyük, 30 x 60 ve üzeri',
        "es": 'Grande, desde 30 x 60'},
    'Am zweiten Termin': {
        "en": 'On a second visit', "tr": 'İkinci ziyarette',
        "es": 'En una segunda visita'},
    'Am selben Tag, mit Schnellkleber': {
        "en": 'The same day, with rapid-set adhesive', "tr": 'Aynı gün, hızlı priz alan yapıştırıcıyla',
        "es": 'El mismo día, con adhesivo rápido'},
    'Fertigparkett, oberflächenfertig': {
        "en": 'Engineered parquet, factory-finished', "tr": 'Hazır parke, yüzeyi bitmiş',
        "es": 'Parquet multicapa, con acabado de fábrica'},
    'Massiv- oder Stabparkett, wird geschliffen': {
        "en": 'Solid or strip parquet, sanded on site', "tr": 'Masif veya lamel parke, yerinde zımparalanır',
        "es": 'Parquet macizo o de tablillas, se lija en obra'},
    'Doppelt beplankt': {
        "en": 'Double-boarded', "tr": 'Çift kat kaplı',
        "es": 'Doble placa'},
    'Einfach beplankt': {
        "en": 'Single-boarded', "tr": 'Tek kat kaplı',
        "es": 'Placa sencilla'},
    'Q2, für Fliesen oder Raufaser': {
        "en": 'Q2, for tiles or woodchip', "tr": 'Q2, fayans veya kaba duvar kağıdı için',
        "es": 'Q2, para alicatado o papel de fibra'},
    'Q3, für glatte Anstriche': {
        "en": 'Q3, for smooth paint finishes', "tr": 'Q3, düz boya yüzeyleri için',
        "es": 'Q3, para pinturas lisas'},
    'Q4, für Streiflicht und Glanz': {
        "en": 'Q4, for grazing light and gloss', "tr": 'Q4, yan ışık ve parlaklık için',
        "es": 'Q4, para luz rasante y brillo'},
    'Schwimmend, auf Dämmung': {
        "en": 'Floating, on insulation', "tr": 'Yüzer, yalıtım üzerinde',
        "es": 'Flotante, sobre aislamiento'},
    'Verbundestrich, auf Beton': {
        "en": 'Bonded screed, on concrete', "tr": 'Yapışık şap, beton üzerinde',
        "es": 'Solera adherida, sobre hormigón'},
    'Mauerwerk, Ziegel oder Porenbeton': {
        "en": 'Masonry, brick or aerated concrete', "tr": 'Kagir, tuğla veya gazbeton',
        "es": 'Fábrica, ladrillo u hormigón celular'},
    'Gipskarton-Ständerwand': {
        "en": 'Plasterboard stud wall', "tr": 'Alçıpan bölme duvar',
        "es": 'Tabique de pladur'},
    'Tragende Wand': {
        "en": 'Load-bearing wall', "tr": 'Taşıyıcı duvar',
        "es": 'Muro de carga'},
    'Nichttragende Wand': {
        "en": 'Non-load-bearing wall', "tr": 'Taşıyıcı olmayan duvar',
        "es": 'Tabique no portante'},
    'Mörtelbett abstemmen': {
        "en": 'Chisel off the mortar bed', "tr": 'Harç yatağını kırma',
        "es": 'Picar el lecho de mortero'},
    'Silikonfugen an Wand und Einbauten': {
        "en": 'Silicone joints at walls and fittings', "tr": 'Duvar ve donanım kenarlarında silikon derzler',
        "es": 'Juntas de silicona en paredes y elementos'},
    'Entkopplungsmatte verlegen': {
        "en": 'Lay an uncoupling membrane', "tr": 'Ayırıcı membran serme',
        "es": 'Colocar lámina de desolidarización'},
    'Kantenprofil setzen': {
        "en": 'Fit edge trim', "tr": 'Kenar profili takma',
        "es": 'Colocar perfil de canto'},
    'Bohrung oder Ausschnitt': {
        "en": 'Hole or cut-out', "tr": 'Delik veya kesim',
        "es": 'Taladro o recorte'},
    'Trittstufe zuschneiden und setzen': {
        "en": 'Cut and set the tread', "tr": 'Basamak yüzeyini kesip yerleştirme',
        "es": 'Cortar y colocar la huella'},
    'Setzstufe zuschneiden und setzen': {
        "en": 'Cut and set the riser', "tr": 'Rıhtı kesip yerleştirme',
        "es": 'Cortar y colocar la contrahuella'},
    'Gefälleestrich herstellen': {
        "en": 'Lay a screed to falls', "tr": 'Eğimli şap yapma',
        "es": 'Ejecutar recrecido con pendiente'},
    'Drainmörtel, Bettung 4-5 cm': {
        "en": 'Drainage mortar, 4-5 cm bed', "tr": 'Drenaj harcı, 4-5 cm yatak',
        "es": 'Mortero drenante, lecho de 4-5 cm'},
    'Fuge, Haftschlämme bzw. Lager': {
        "en": 'Grout, bonding slurry or pedestals', "tr": 'Derz, yapıştırma şerbeti veya takozlar',
        "es": 'Junta, lechada de adherencia o plots'},
    'Zweiter Termin zum Verfugen': {
        "en": 'Second visit to grout', "tr": 'Derz için ikinci ziyaret',
        "es": 'Segunda visita para rejuntar'},
    'Ersatzfliese': {
        "en": 'Replacement tile', "tr": 'Yedek fayans',
        "es": 'Baldosa de repuesto'},
    'Kleber und Fuge': {
        "en": 'Adhesive and grout', "tr": 'Yapıştırıcı ve derz',
        "es": 'Adhesivo y junta'},
    'Fertigsockel liefern': {
        "en": 'Supply ready-made skirting', "tr": 'Hazır süpürgelik temini',
        "es": 'Suministrar rodapié prefabricado'},
    'Zusatzspachtelung Q3': {
        "en": 'Additional filling to Q3', "tr": 'Q3 için ek macun',
        "es": 'Emplastecido adicional Q3'},
    'Vollflächig spachteln Q4': {
        "en": 'Full-surface skim to Q4', "tr": 'Q4 tam yüzey macun',
        "es": 'Emplastecido total Q4'},
    'Türöffnung mit UA-Profil': {
        "en": 'Door opening with UA profile', "tr": 'UA profilli kapı boşluğu',
        "es": 'Hueco de puerta con perfil UA'},
    'Ständerwand rückbauen': {
        "en": 'Dismantle the stud wall', "tr": 'Bölme duvarı sökme',
        "es": 'Desmontar el tabique'},
    'Auf Holzdielen ist eine Entkopplungsmatte enthalten. Das Befestigen oder Ersetzen schadhafter Dielen ist nicht enthalten.': {
        "en": 'On floorboards an uncoupling membrane is included. Fixing or replacing damaged boards is not included.', "tr": 'Ahşap döşeme üzerinde ayırıcı membran dahildir. Hasarlı tahtaların sabitlenmesi veya değiştirilmesi dahil değildir.',
        "es": 'Sobre tarima se incluye una lámina de desolidarización. Fijar o sustituir tablas dañadas no está incluido.'},
    'Bei Bauteilen vor 1990 kann der Kleber bzw. Bodenbelag Asbest enthalten. Vor Abbruch ist eine Materialanalyse erforderlich; eine Asbestsanierung ist nicht im Angebot enthalten.': {
        "en": 'In buildings from before 1990 the adhesive or floor covering may contain asbestos. A material analysis is required before removal; asbestos remediation is not included in the quote.', "tr": '1990 öncesi yapı elemanlarında yapıştırıcı veya zemin kaplaması asbest içerebilir. Sökümden önce malzeme analizi gerekir; asbest sanasyonu teklife dahil değildir.',
        "es": 'En elementos anteriores a 1990 el adhesivo o el revestimiento puede contener amianto. Antes de la demolición se requiere un análisis del material; el saneamiento de amianto no está incluido en el presupuesto.'},
    'Fliesen bzw. Bodenbelag werden beigestellt. Der Preis umfasst Verlegung und Verlegematerial (Kleber, Fuge, Dämmung).': {
        "en": 'The tiles or floor covering are supplied by the customer. The price covers laying and laying materials (adhesive, grout, underlay).', "tr": 'Fayans veya zemin kaplaması müşteri tarafından sağlanır. Fiyat döşeme işçiliğini ve döşeme malzemesini (yapıştırıcı, derz, yalıtım) kapsar.',
        "es": 'Las baldosas o el revestimiento los aporta el cliente. El precio incluye la colocación y el material de colocación (adhesivo, junta, aislamiento).'},
    'Stufenanzahl und Stufenmaße werden vor Ort aufgemessen. Abweichungen von den Angaben ändern den Preis.': {
        "en": 'The number and size of the steps are measured on site. Differences from the details given change the price.', "tr": 'Basamak sayısı ve ölçüleri yerinde ölçülür. Verilen bilgilerden sapmalar fiyatı değiştirir.',
        "es": 'El número y las medidas de los peldaños se miden en obra. Las diferencias respecto a lo indicado modifican el precio.'},
    'Verbundabdichtung im Nassbereich nach DIN 18534 ist enthalten.': {
        "en": 'Bonded waterproofing in the wet area to DIN 18534 is included.', "tr": 'Islak alanda DIN 18534’e göre yapışık su yalıtımı dahildir.',
        "es": 'Se incluye la impermeabilización adherida en zona húmeda según DIN 18534.'},
    'Verbundabdichtung im Nassbereich nach ÖNORM B 3407 ist enthalten.': {
        "en": 'Bonded waterproofing in the wet area to ÖNORM B 3407 is included.', "tr": 'Islak alanda ÖNORM B 3407’ye göre yapışık su yalıtımı dahildir.',
        "es": 'Se incluye la impermeabilización adherida en zona húmeda según ÖNORM B 3407.'},
    'Über der Fußbodenheizung wird langsamer und von Hand abgetragen; der Mehraufwand ist berücksichtigt. Lage und Tiefe der Heizrohre sind vor Beginn bekanntzugeben.': {
        "en": 'Above underfloor heating the removal is slower and by hand; the extra work is included. The position and depth of the heating pipes must be given before work starts.', "tr": 'Yerden ısıtmanın üzerinde söküm daha yavaş ve elle yapılır; ek iş fiyata dahildir. Isıtma borularının konumu ve derinliği başlamadan önce bildirilmelidir.',
        "es": 'Sobre el suelo radiante se retira más despacio y a mano; el trabajo adicional está incluido. La posición y profundidad de los tubos deben comunicarse antes de empezar.'},
    # ── end Fliesen und Boden, catalogue Wave C ──
    'Raum': {
        "en": 'Room', "tr": 'Mekan',
        "es": 'Estancia'},
    'Raumhöhe über 3 m?': {
        "en": 'Ceiling height over 3 m?', "tr": "Tavan yüksekliği 3 m'den fazla mı?",
        "es": '¿Altura libre mayor de 3 m?'},
    'Rissbreite': {
        "en": 'Crack width', "tr": 'Çatlak genişliği',
        "es": 'Ancho de fisura'},
    'Risslänge gesamt': {
        "en": 'Total length of cracks', "tr": 'Toplam çatlak uzunluğu',
        "es": 'Longitud total de fisuras'},
    'Rollladenkasten': {
        "en": 'Shutter box', "tr": 'Panjur kutusu',
        "es": 'Cajón de persiana'},
    'Sanitäranlagen': {
        "en": 'Sanitary facilities', "tr": 'Saniter tesisler',
        "es": 'Aseos'},
    'Schimmel in der Fuge': {
        "en": 'Mould in the joint', "tr": 'Derzde küf',
        "es": 'Moho en la junta'},
    'Schnitt': {
        "en": 'Cut', "tr": 'Kesim',
        "es": 'Corte'},
    'Schutzbeschichtung vorhanden': {
        "en": 'Protective coating present', "tr": 'Koruyucu kaplama mevcut',
        "es": 'Hay recubrimiento protector'},
    'Schädling': {
        "en": 'Pest', "tr": 'Haşere',
        "es": 'Plaga'},
    'Seit wann?': {
        "en": 'Since when?', "tr": 'Ne zamandır?',
        "es": '¿Desde cuándo?'},
    'Speichergröße': {
        "en": 'Cylinder size', "tr": 'Depo hacmi',
        "es": 'Capacidad del acumulador'},
    'Spülkasten': {
        "en": 'Cistern', "tr": 'Rezervuar',
        "es": 'Cisterna'},
    'Standort': {
        "en": 'Location', "tr": 'Konum',
        "es": 'Ubicación'},
    'Starke Kalk- oder Urinsteinablagerungen': {
        "en": 'Heavy limescale or urine scale', "tr": 'Yoğun kireç veya idrar taşı',
        "es": 'Fuerte cal o sarro de orina'},
    'Starker Moosbefall': {
        "en": 'Heavy moss', "tr": 'Yoğun yosun',
        "es": 'Musgo abundante'},
    'Stellplätze': {
        "en": 'Parking bays', "tr": 'Park yerleri',
        "es": 'Plazas de aparcamiento'},
    'Steuerung': {
        "en": 'Control', "tr": 'Kontrol',
        "es": 'Control'},
    'Streumittel': {
        "en": 'Grit material', "tr": 'Serpme malzemesi',
        "es": 'Material fundente'},
    'Symptom': {
        "en": 'Symptom', "tr": 'Belirti',
        "es": 'Síntoma'},
    'System': {
        "en": 'System', "tr": 'Sistem',
        "es": 'Sistema'},
    'Tapete wird beigestellt': {
        "en": 'Wallpaper supplied by the customer', "tr": 'Duvar kağıdını müşteri temin eder',
        "es": 'El papel lo aporta el cliente'},
    'Technik': {
        "en": 'Equipment', "tr": 'Teknik donanım',
        "es": 'Equipamiento'},
    'Türblätter müssen gekürzt werden': {
        "en": 'Door leaves have to be trimmed', "tr": 'Kapı kanatları kısaltılmalı',
        "es": 'Hay que recortar las hojas de puerta'},
    'Umfang': {
        "en": 'Scope', "tr": 'Kapsam',
        "es": 'Alcance'},
    'Umfang je Besuch': {
        "en": 'Scope per visit', "tr": 'Ziyaret başına kapsam',
        "es": 'Alcance por visita'},
    'Umfeld': {
        "en": 'Surroundings', "tr": 'Çevre',
        "es": 'Entorno'},
    'Untergrund': {
        "en": 'Substrate', "tr": 'Zemin',
        "es": 'Soporte'},
    'Untergrund der Stufen': {
        "en": 'Substrate of the steps', "tr": 'Basamak zemini',
        "es": 'Soporte de los peldaños'},
    'Unterkonstruktion': {
        "en": 'Sub-structure', "tr": 'Alt konstrüksiyon',
        "es": 'Subestructura'},
    'Ursache': {
        "en": 'Cause', "tr": 'Neden',
        "es": 'Causa'},
    'Verfahren': {
        "en": 'Method', "tr": 'Yöntem',
        "es": 'Método'},
    'Verlegeart': {
        "en": 'Laying pattern', "tr": 'Döşeme deseni',
        "es": 'Patrón de colocación'},
    'Verlegeart des Bestands': {
        "en": 'How the existing was laid', "tr": 'Mevcudun döşeme şekli',
        "es": 'Cómo se colocó lo existente'},
    'Verlegung': {
        "en": 'Laying', "tr": 'Döşeme',
        "es": 'Colocación'},
    'Vermutete Schadensstelle': {
        "en": 'Suspected location of the fault', "tr": 'Şüphelenilen hasar yeri',
        "es": 'Ubicación probable del daño'},
    'Verschmutzung': {
        "en": 'Soiling', "tr": 'Kirlilik',
        "es": 'Suciedad'},
    'Vorher spülen erforderlich': {
        "en": 'Flushing needed beforehand', "tr": 'Öncesinde yıkama gerekli',
        "es": 'Hace falta limpieza previa'},
    'Wand- oder Deckendurchbrüche nötig': {
        "en": 'Wall or ceiling penetrations needed', "tr": 'Duvar veya tavan delme gerekli',
        "es": 'Se necesitan pasos en muro o techo'},
    'Wandaufbau': {
        "en": 'Wall construction', "tr": 'Duvar yapısı',
        "es": 'Construcción del muro'},
    'Wanddurchführung nötig?': {
        "en": 'Wall penetration needed?', "tr": 'Duvar geçişi gerekli mi?',
        "es": '¿Se necesita paso de muro?'},
    'Wannenschürze': {
        "en": 'Bath panel', "tr": 'Küvet eteği',
        "es": 'Faldón de bañera'},
    'Was ist defekt': {
        "en": 'What is broken', "tr": 'Ne arızalı',
        "es": 'Qué está averiado'},
    'Was ist passiert': {
        "en": 'What has happened', "tr": 'Ne oldu',
        "es": 'Qué ha pasado'},
    'Was ist verstopft?': {
        "en": 'What is blocked?', "tr": 'Ne tıkalı?',
        "es": '¿Qué está atascado?'},
    'Wasser ist abgestellt': {
        "en": 'Water is shut off', "tr": 'Su kapatıldı',
        "es": 'El agua está cortada'},
    'Wasserquelle': {
        "en": 'Water source', "tr": 'Su kaynağı',
        "es": 'Fuente de agua'},
    'Wechsel des Energieträgers geplant': {
        "en": 'Change of fuel planned', "tr": 'Enerji kaynağı değişimi planlı',
        "es": 'Se plantea cambiar de combustible'},
    'Wohnfläche': {
        "en": 'Floor area', "tr": 'Konut alanı',
        "es": 'Superficie habitable'},
    'Wände lot- und fluchtgerecht?': {
        "en": 'Walls plumb and true?', "tr": 'Duvarlar şakulünde ve düzgün mü?',
        "es": '¿Paredes a plomo y alineadas?'},
    'Zarge': {
        "en": 'Door frame', "tr": 'Kapı kasası',
        "es": 'Marco de puerta'},
    'Zaunlänge': {
        "en": 'Length of fence', "tr": 'Çit uzunluğu',
        "es": 'Longitud de valla'},
    'Zeitfenster': {
        "en": 'Time slot', "tr": 'Zaman aralığı',
        "es": 'Franja horaria'},
    'Zement- oder Mörtelreste auf dem Boden': {
        "en": 'Cement or mortar residue on the floor', "tr": 'Zeminde çimento veya harç kalıntısı',
        "es": 'Restos de cemento o mortero en el suelo'},
    'Zu befahrende Länge': {
        "en": 'Length to survey', "tr": 'İncelenecek uzunluk',
        "es": 'Longitud a inspeccionar'},
    'Zu bewässernde Fläche': {
        "en": 'Area to be irrigated', "tr": 'Sulanacak alan',
        "es": 'Superficie a regar'},
    'Zu räumende Fläche': {
        "en": 'Area to be cleared', "tr": 'Temizlenecek alan',
        "es": 'Superficie a despejar'},
    'Zugang zum Kanal': {
        "en": 'Access to the drain', "tr": 'Kanala erişim',
        "es": 'Acceso al saneamiento'},
    'Zuleitung': {
        "en": 'Supply cable', "tr": 'Besleme hattı',
        "es": 'Alimentación'},
    'Zustand': {
        "en": 'Condition', "tr": 'Durum',
        "es": 'Estado'},
    'Zustand der Bestandsanlage': {
        "en": 'Condition of the existing installation', "tr": 'Mevcut tesisatın durumu',
        "es": 'Estado de la instalación existente'},
    'Zustand des Holzes': {
        "en": 'Condition of the timber', "tr": 'Ahşabın durumu',
        "es": 'Estado de la madera'},
    'Zustand des Schlosses': {
        "en": 'Condition of the lock', "tr": 'Kilidin durumu',
        "es": 'Estado de la cerradura'},
    'Zweites Bad/WC vorhanden?': {
        "en": 'Second bathroom or WC available?', "tr": 'İkinci banyo/WC var mı?',
        "es": '¿Hay un segundo baño o aseo?'},
    'Öffnung ohne Beschädigung erforderlich': {
        "en": 'Opening must be non-destructive', "tr": 'Hasarsız açılması gerekli',
        "es": 'La apertura debe ser sin daños'},
    'Ölflecken vorhanden': {
        "en": 'Oil stains present', "tr": 'Yağ lekesi mevcut',
        "es": 'Hay manchas de aceite'},
    'Abfluss': {
        "en": 'Waste outlet', "tr": 'Gider',
        "es": 'Desagüe'},
    'Abgasführung': {
        "en": 'Flue routing', "tr": 'Baca çıkışı',
        "es": 'Salida de humos'},
    'Abgasmessung mit Protokoll': {
        "en": 'Flue gas test with certificate', "tr": 'Baca gazı ölçümü ve raporu',
        "es": 'Medición de gases con informe'},
    'Ableitung': {
        "en": 'Discharge', "tr": 'Tahliye',
        "es": 'Evacuación'},
    'Absperrventil vorhanden und dicht': {
        "en": 'Isolating valve present and sound', "tr": 'Ara musluk mevcut ve sızdırmaz',
        "es": 'Llave de corte presente y estanca'},
    'Alte Küche muss zuerst raus': {
        "en": 'Old kitchen has to come out first', "tr": 'Önce eski mutfak sökülmeli',
        "es": 'Hay que retirar antes la cocina antigua'},
    'Alter': {
        "en": 'Age', "tr": 'Yaşı',
        "es": 'Antigüedad'},
    'Altmaterial': {
        "en": 'Existing material', "tr": 'Mevcut malzeme',
        "es": 'Material existente'},
    'Anlass': {
        "en": 'Reason', "tr": 'Gerekçe',
        "es": 'Motivo'},
    'Anschlüsse': {
        "en": 'Connections', "tr": 'Bağlantılar',
        "es": 'Conexiones'},
    'Ansichtsfläche': {
        "en": 'Face area', "tr": 'Görünen yüzey',
        "es": 'Superficie vista'},
    'Anstriche': {
        "en": 'Coats', "tr": 'Kat sayısı',
        "es": 'Manos'},
    'Anzahl': {
        "en": 'Quantity', "tr": 'Adet',
        "es": 'Cantidad'},
    'Anzahl Bäume': {
        "en": 'Number of trees', "tr": 'Ağaç sayısı',
        "es": 'Número de árboles'},
    'Anzahl Dosen': {
        "en": 'Number of outlets', "tr": 'Kutu sayısı',
        "es": 'Número de cajas'},
    'Anzahl Fenster': {
        "en": 'Number of windows', "tr": 'Pencere sayısı',
        "es": 'Número de ventanas'},
    'Anzahl Fensterflügel': {
        "en": 'Number of window leaves', "tr": 'Pencere kanadı sayısı',
        "es": 'Número de hojas'},
    'Anzahl Fliesen': {
        "en": 'Number of tiles', "tr": 'Fayans sayısı',
        "es": 'Número de azulejos'},
    'Anzahl Geräte': {
        "en": 'Number of appliances', "tr": 'Cihaz sayısı',
        "es": 'Número de aparatos'},
    'Anzahl Heizkörper': {
        "en": 'Number of radiators', "tr": 'Radyatör sayısı',
        "es": 'Número de radiadores'},
    'Anzahl Möbelstücke': {
        "en": 'Number of items', "tr": 'Mobilya sayısı',
        "es": 'Número de muebles'},
    'Anzahl Parteien': {
        "en": 'Number of dwellings', "tr": 'Daire sayısı',
        "es": 'Número de viviendas'},
    'Anzahl Punkte': {
        "en": 'Number of points', "tr": 'Nokta sayısı',
        "es": 'Número de puntos'},
    'Anzahl Rollläden': {
        "en": 'Number of roller shutters', "tr": 'Panjur sayısı',
        "es": 'Número de persianas'},
    'Anzahl Räume': {
        "en": 'Number of rooms', "tr": 'Oda sayısı',
        "es": 'Número de estancias'},
    'Anzahl Steckdosen': {
        "en": 'Number of sockets', "tr": 'Priz sayısı',
        "es": 'Número de enchufes'},
    'Anzahl Stromkreise': {
        "en": 'Number of circuits', "tr": 'Devre sayısı',
        "es": 'Número de circuitos'},
    'Anzahl Stufen': {
        "en": 'Number of steps', "tr": 'Basamak sayısı',
        "es": 'Número de peldaños'},
    'Anzahl Türen': {
        "en": 'Number of doors', "tr": 'Kapı sayısı',
        "es": 'Número de puertas'},
    'Anzahl WCs': {
        "en": 'Number of WCs', "tr": 'Klozet sayısı',
        "es": 'Número de inodoros'},
    'Anzahl Waschtische': {
        "en": 'Number of basins', "tr": 'Lavabo sayısı',
        "es": 'Número de lavabos'},
    'Anzahl Zylinder': {
        "en": 'Number of cylinders', "tr": 'Göbek sayısı',
        "es": 'Número de bombines'},
    'Arbeitsplatte': {
        "en": 'Worktop', "tr": 'Tezgah',
        "es": 'Encimera'},
    'Art': {
        "en": 'Type', "tr": 'Tür',
        "es": 'Tipo'},
    'Art der Armatur': {
        "en": 'Type of tap', "tr": 'Armatür türü',
        "es": 'Tipo de grifo'},
    'Art der Geräte': {
        "en": 'Type of appliances', "tr": 'Cihaz türü',
        "es": 'Tipo de aparatos'},
    'Art der Tapete': {
        "en": 'Type of wallpaper', "tr": 'Duvar kağıdı türü',
        "es": 'Tipo de papel'},
    'Art des Risses': {
        "en": 'Type of crack', "tr": 'Çatlak türü',
        "es": 'Tipo de fisura'},
    'Aufbau': {
        "en": 'Build-up', "tr": 'Yapı katmanı',
        "es": 'Sistema constructivo'},
    'Aufbau der alten Fliesen': {
        "en": 'Build-up of the old tiles', "tr": 'Eski fayans katmanı',
        "es": 'Sistema del alicatado antiguo'},
    'Aufbauhöhe für Ablauf ausreichend?': {
        "en": 'Enough build-up height for the waste?', "tr": 'Gider için yükseklik yeterli mi?',
        "es": '¿Altura suficiente para el desagüe?'},
    'Aufsteigende Feuchte bekannt': {
        "en": 'Rising damp known', "tr": 'Yükselen nem biliniyor',
        "es": 'Humedad por capilaridad conocida'},
    'Aufstellung': {
        "en": 'Mounting', "tr": 'Yerleşim',
        "es": 'Instalación'},
    'Ausführung': {
        "en": 'Version', "tr": 'Uygulama',
        "es": 'Ejecución'},
    'Ausgangslage': {
        "en": 'Starting condition', "tr": 'Başlangıç durumu',
        "es": 'Situación de partida'},
    'Ausgleichshöhe': {
        "en": 'Levelling depth', "tr": 'Tesviye kalınlığı',
        "es": 'Espesor de nivelación'},
    'Aushub': {
        "en": 'Spoil', "tr": 'Kazı malzemesi',
        "es": 'Tierra excavada'},
    'Ausmaß': {
        "en": 'Extent', "tr": 'Kapsam',
        "es": 'Alcance'},
    'Ausstattungsgrad': {
        "en": 'Specification level', "tr": 'Donanım seviyesi',
        "es": 'Nivel de equipamiento'},
    'Badgröße': {
        "en": 'Bathroom size', "tr": 'Banyo büyüklüğü',
        "es": 'Tamaño del baño'},
    'Barrierefrei nach ÖNORM B 1600?': {
        "en": 'Step-free to ÖNORM B 1600?', "tr": "ÖNORM B 1600'e göre erişilebilir mi?",
        "es": '¿Accesible según ÖNORM B 1600?'},
    'Bauart': {
        "en": 'Design', "tr": 'Yapı tipi',
        "es": 'Tipología'},
    'Bauart der neuen Wanne': {
        "en": 'Type of the new bath', "tr": 'Yeni küvetin tipi',
        "es": 'Tipo de la nueva bañera'},
    'Baujahr': {
        "en": 'Year built', "tr": 'Yapım yılı',
        "es": 'Año de construcción'},
    'Baujahr der Altanlage': {
        "en": 'Year the old unit was built', "tr": 'Eski cihazın yılı',
        "es": 'Año del equipo antiguo'},
    'Baujahr des Gebäudes': {
        "en": 'Year the building was built', "tr": 'Binanın yapım yılı',
        "es": 'Año del edificio'},
    'Baumgröße': {
        "en": 'Tree size', "tr": 'Ağaç boyu',
        "es": 'Tamaño del árbol'},
    'Bauphase': {
        "en": 'Stage of works', "tr": 'İnşaat aşaması',
        "es": 'Fase de obra'},
    'Bauteil': {
        "en": 'Element', "tr": 'Yapı elemanı',
        "es": 'Elemento'},
    'Beanspruchungsklasse': {
        "en": 'Exposure class', "tr": 'Maruziyet sınıfı',
        "es": 'Clase de exposición'},
    'Beckengröße': {
        "en": 'Pool size', "tr": 'Havuz boyutu',
        "es": 'Tamaño del vaso'},
    'Beetfläche': {
        "en": 'Bed area', "tr": 'Tarh alanı',
        "es": 'Superficie del arriate'},
    'Befallene Fläche': {
        "en": 'Affected area', "tr": 'Etkilenen alan',
        "es": 'Superficie afectada'},
    'Befestigungsgrund': {
        "en": 'Fixing substrate', "tr": 'Sabitleme zemini',
        "es": 'Soporte de fijación'},
    'Beheizung': {
        "en": 'Heating', "tr": 'Isıtma',
        "es": 'Calentamiento'},
    'Belag': {
        "en": 'Covering', "tr": 'Kaplama',
        "es": 'Revestimiento'},
    'Belag wird beigestellt': {
        "en": 'Covering supplied by the customer', "tr": 'Kaplamayı müşteri temin eder',
        "es": 'El revestimiento lo aporta el cliente'},
    'Belastung': {
        "en": 'Loading', "tr": 'Yük sınıfı',
        "es": 'Carga'},
    'Bepflanzung': {
        "en": 'Planting', "tr": 'Bitkilendirme',
        "es": 'Plantación'},
    'Bereits Wasserschaden sichtbar': {
        "en": 'Water damage already visible', "tr": 'Su hasarı halihazırda görünür',
        "es": 'Ya hay daños por agua visibles'},
    'Bestandsleitung nutzbar?': {
        "en": 'Existing cable usable?', "tr": 'Mevcut hat kullanılabilir mi?',
        "es": '¿Se puede usar el cableado existente?'},
    'Bestehender Lack': {
        "en": 'Existing paintwork', "tr": 'Mevcut boya',
        "es": 'Pintura existente'},
    'Betroffen ist': {
        "en": 'What is affected', "tr": 'Etkilenen',
        "es": 'Qué está afectado'},
    'Bisheriger Belag': {
        "en": 'Previous covering', "tr": 'Önceki kaplama',
        "es": 'Revestimiento anterior'},
    'Breite': {
        "en": 'Width', "tr": 'Genişlik',
        "es": 'Anchura'},
    'Bürofläche': {
        "en": 'Office area', "tr": 'Ofis alanı',
        "es": 'Superficie de oficina'},
    'Deckenaufbau': {
        "en": 'Ceiling construction', "tr": 'Tavan yapısı',
        "es": 'Construcción del techo'},
    'Deutlicher Farbwechsel': {
        "en": 'Marked change of colour', "tr": 'Belirgin renk değişimi',
        "es": 'Cambio de color marcado'},
    'Dokumentation': {
        "en": 'Documentation', "tr": 'Belgeleme',
        "es": 'Documentación'},
    'Durchschnittliche Leitungslänge': {
        "en": 'Average cable run', "tr": 'Ortalama hat uzunluğu',
        "es": 'Longitud media de cable'},
    'Dämmstoff': {
        "en": 'Insulation material', "tr": 'Yalıtım malzemesi',
        "es": 'Material aislante'},
    'Dämmstärke': {
        "en": 'Insulation thickness', "tr": 'Yalıtım kalınlığı',
        "es": 'Espesor del aislamiento'},
    'Einsatzzeit': {
        "en": 'Time of call-out', "tr": 'Müdahale zamanı',
        "es": 'Franja de intervención'},
    'Elektroanschluss vorhanden und ausreichend?': {
        "en": 'Power supply present and adequate?', "tr": 'Elektrik bağlantısı var ve yeterli mi?',
        "es": '¿Toma eléctrica presente y suficiente?'},
    'Elektrogeräte': {
        "en": 'Appliances', "tr": 'Beyaz eşya',
        "es": 'Electrodomésticos'},
    'Entfernung Verteiler zur Wallbox': {
        "en": 'Distance from board to wallbox', "tr": "Panodan wallbox'a mesafe",
        "es": 'Distancia del cuadro al wallbox'},
    'Entfernung zur nächsten Leitung': {
        "en": 'Distance to the nearest pipe', "tr": 'En yakın hatta mesafe',
        "es": 'Distancia a la tubería más cercana'},
    'Entwässerung vorhanden': {
        "en": 'Drainage present', "tr": 'Drenaj mevcut',
        "es": 'Drenaje existente'},
    'Erdleitungen im Bereich bekannt': {
        "en": 'Buried services in the area known', "tr": 'Bölgedeki yeraltı hatları biliniyor',
        "es": 'Se conocen las conducciones enterradas'},
    'Ersatzfliesen vorhanden': {
        "en": 'Spare tiles available', "tr": 'Yedek fayans mevcut',
        "es": 'Hay azulejos de repuesto'},
    'FI Typ A/B vorhanden?': {
        "en": 'Type A/B RCD present?', "tr": 'A/B tipi kaçak akım rölesi var mı?',
        "es": '¿Hay diferencial tipo A/B?'},
    'FI-Schutzschalter vorhanden': {
        "en": 'RCD present', "tr": 'Kaçak akım rölesi mevcut',
        "es": 'Diferencial presente'},
    'Fenster und Rahmen enthalten': {
        "en": 'Windows and frames included', "tr": 'Pencere ve çerçeve dahil',
        "es": 'Ventanas y marcos incluidos'},
    'Fensterart': {
        "en": 'Type of window', "tr": 'Pencere türü',
        "es": 'Tipo de ventana'},
    'Flecken': {
        "en": 'Stains', "tr": 'Lekeler',
        "es": 'Manchas'},
    'Fläche': {
        "en": 'Area', "tr": 'Alan',
        "es": 'Superficie'},
    'Form': {
        "en": 'Layout', "tr": 'Biçim',
        "es": 'Distribución'},
    'Format': {
        "en": 'Format', "tr": 'Ebat',
        "es": 'Formato'},
    'Fugenbreite': {
        "en": 'Joint width', "tr": 'Derz genişliği',
        "es": 'Ancho de junta'},
    'Fugenlänge': {
        "en": 'Length of joint', "tr": 'Derz uzunluğu',
        "es": 'Longitud de junta'},
    'Funktion': {
        "en": 'Function', "tr": 'İşlev',
        "es": 'Función'},
    'Funktionierendes Absperrventil vorhanden?': {
        "en": 'Working isolating valve present?', "tr": 'Çalışan ara musluk var mı?',
        "es": '¿Hay llave de corte operativa?'},
    'Funkvernetzt?': {
        "en": 'Radio-linked?', "tr": 'Kablosuz bağlantılı mı?',
        "es": '¿Interconectados por radio?'},
    'Fußbodenheizung vorhanden': {
        "en": 'Underfloor heating present', "tr": 'Yerden ısıtma mevcut',
        "es": 'Suelo radiante presente'},
    'Fällgenehmigung': {
        "en": 'Felling permit', "tr": 'Kesim izni',
        "es": 'Permiso de tala'},
    'Gebäudehöhe': {
        "en": 'Building height', "tr": 'Bina yüksekliği',
        "es": 'Altura del edificio'},
    'Gefälle vorhanden': {
        "en": 'Fall present', "tr": 'Eğim mevcut',
        "es": 'Hay pendiente'},
    'Gerätetyp': {
        "en": 'Appliance type', "tr": 'Cihaz tipi',
        "es": 'Tipo de aparato'},
    'Gerüst': {
        "en": 'Scaffolding', "tr": 'İskele',
        "es": 'Andamio'},
    'Geschosse': {
        "en": 'Storeys', "tr": 'Kat sayısı',
        "es": 'Plantas'},
    'Geschätzte Stunden': {
        "en": 'Estimated hours', "tr": 'Tahmini saat',
        "es": 'Horas estimadas'},
    'Grabentiefe': {
        "en": 'Trench depth', "tr": 'Hendek derinliği',
        "es": 'Profundidad de zanja'},
    'Größe': {
        "en": 'Size', "tr": 'Boyut',
        "es": 'Tamaño'},
    'Grünschnitt': {
        "en": 'Green waste', "tr": 'Yeşil atık',
        "es": 'Restos vegetales'},
    'Halterung': {
        "en": 'Bracket', "tr": 'Askı',
        "es": 'Soporte'},
    'Heckenlänge': {
        "en": 'Length of hedge', "tr": 'Çit uzunluğu',
        "es": 'Longitud del seto'},
    'Heizkörper abnehmen': {
        "en": 'Take the radiators off the wall', "tr": 'Radyatörleri sökmek',
        "es": 'Descolgar los radiadores'},
    'Herdanschlussdose vorhanden?': {
        "en": 'Cooker outlet box present?', "tr": 'Ocak bağlantı kutusu var mı?',
        "es": '¿Hay caja de conexión de cocina?'},
    'Hersteller bekannt?': {
        "en": 'Manufacturer known?', "tr": 'Üretici biliniyor mu?',
        "es": '¿Se conoce el fabricante?'},
    'Häufigkeit': {
        "en": 'Frequency', "tr": 'Sıklık',
        "es": 'Frecuencia'},
    'Höhe': {
        "en": 'Height', "tr": 'Yükseklik',
        "es": 'Altura'},
    'Imprägnierung gewünscht': {
        "en": 'Protective treatment wanted', "tr": 'Emprenye isteniyor',
        "es": 'Se desea impregnación'},
    'Imprägnierung im Anschluss': {
        "en": 'Seal afterwards', "tr": 'Ardından emprenye',
        "es": 'Hidrofugado posterior'},
    'Kabelführung': {
        "en": 'Cable routing', "tr": 'Kablo geçişi',
        "es": 'Recorrido del cable'},
    'Küche stark verfettet': {
        "en": 'Kitchen heavily greased', "tr": 'Mutfak çok yağlı',
        "es": 'Cocina muy engrasada'},
    'Küchenzeile gesamt': {
        "en": 'Total run of units', "tr": 'Toplam mutfak uzunluğu',
        "es": 'Longitud total de la cocina'},
    'Laubmenge': {
        "en": 'Amount of leaves', "tr": 'Yaprak miktarı',
        "es": 'Cantidad de hojas'},
    'Leitungen erneuern?': {
        "en": 'Renew the pipework?', "tr": 'Tesisat yenilensin mi?',
        "es": '¿Renovar las tuberías?'},
    'Leitungslänge': {
        "en": 'Cable run', "tr": 'Hat uzunluğu',
        "es": 'Longitud de cable'},
    'Letzte Wartung': {
        "en": 'Last service', "tr": 'Son bakım',
        "es": 'Último mantenimiento'},
    'Länge': {
        "en": 'Length', "tr": 'Uzunluk',
        "es": 'Longitud'},
    'Material': {
        "en": 'Material', "tr": 'Malzeme',
        "es": 'Material'},
    'Maß': {
        "en": 'Size', "tr": 'Ölçü',
        "es": 'Medida'},
    'Maß des alten Zylinders bekannt': {
        "en": 'Size of the old cylinder known', "tr": 'Eski göbeğin ölçüsü biliniyor',
        "es": 'Se conoce la medida del bombín antiguo'},
    'Maße': {
        "en": 'Dimensions', "tr": 'Ölçüler',
        "es": 'Medidas'},
    'Mehr als 0,5 m² befallen': {
        "en": 'More than 0.5 m² affected', "tr": "0,5 m²'den fazla etkilenmiş",
        "es": 'Más de 0,5 m² afectados'},
    'Mit Geländer': {
        "en": 'With a balustrade', "tr": 'Korkuluklu',
        "es": 'Con barandilla'},
    'Mit Motor und Funk': {
        "en": 'With motor and remote', "tr": 'Motorlu ve kumandalı',
        "es": 'Con motor y mando'},
    'Mit Setzstufe': {
        "en": 'With risers', "tr": 'Rıht dahil',
        "es": 'Con contrahuella'},
    'Mit Unkrautvlies und Mulch': {
        "en": 'With weed fabric and mulch', "tr": 'Yabani ot örtüsü ve malç ile',
        "es": 'Con malla antihierba y mantillo'},
    'Montageart': {
        "en": 'Type of installation', "tr": 'Montaj şekli',
        "es": 'Tipo de montaje'},
    'Montageort': {
        "en": 'Mounting location', "tr": 'Montaj yeri',
        "es": 'Lugar de montaje'},
    'Muss an der Wand gesichert werden': {
        "en": 'Must be anchored to the wall', "tr": 'Duvara sabitlenmeli',
        "es": 'Debe anclarse a la pared'},
    'Musteransatz': {
        "en": 'Pattern match', "tr": 'Desen eşleşmesi',
        "es": 'Casado del dibujo'},
    'Möblierung': {
        "en": 'Furnishing', "tr": 'Eşya durumu',
        "es": 'Amueblado'},
    'Nach Bauarbeiten (Zement- und Farbreste)': {
        "en": 'After building work (cement and paint residue)', "tr": 'İnşaat sonrası (çimento ve boya kalıntısı)',
        "es": 'Tras obra (restos de cemento y pintura)'},
    'Neue Beschläge und Drücker': {
        "en": 'New ironmongery and handles', "tr": 'Yeni donanım ve kollar',
        "es": 'Herrajes y manillas nuevos'},
    'Neue Oberfläche': {
        "en": 'New finish', "tr": 'Yeni yüzey',
        "es": 'Nuevo acabado'},
    'Neue Stromkreise': {
        "en": 'New circuits', "tr": 'Yeni devreler',
        "es": 'Circuitos nuevos'},
    'Neutralleiter in der Dose vorhanden?': {
        "en": 'Neutral present in the back box?', "tr": 'Kutuda nötr var mı?',
        "es": '¿Hay neutro en la caja?'},
    'Nikotin- oder Wasserflecken': {
        "en": 'Nicotine or water stains', "tr": 'Nikotin veya su lekesi',
        "es": 'Manchas de nicotina o agua'},
    'Objekt': {
        "en": 'Property', "tr": 'Nesne',
        "es": 'Inmueble'},
    'Patchfeld vorhanden': {
        "en": 'Patch panel present', "tr": 'Patch paneli mevcut',
        "es": 'Hay panel de parcheo'},
    'Pflanzhöhe': {
        "en": 'Planting height', "tr": 'Dikim boyu',
        "es": 'Altura de plantación'},
    # ── Wave C, family Reinigung, Umzug, Polster, Schlüssel (svc-06..svc-16) ──
    # Questions, answers, lines and notes of this family, kept in one block.
    '1. oder 2. Stock': {
        "en": '1st or 2nd floor', "tr": '1. veya 2. kat',
        "es": '1.ª o 2.ª planta'},
    '3. oder 4. Stock': {
        "en": '3rd or 4th floor', "tr": '3. veya 4. kat',
        "es": '3.ª o 4.ª planta'},
    '5. Stock oder höher': {
        "en": '5th floor or higher', "tr": '5. kat veya üstü',
        "es": '5.ª planta o superior'},
    'Erdgeschoss oder mit Lift': {
        "en": 'Ground floor or with a lift', "tr": 'Zemin kat veya asansörlü',
        "es": 'Planta baja o con ascensor'},
    'Auszug: Stockwerk ohne Lift': {
        "en": 'Moving out: floor without a lift', "tr": 'Taşınılan yer: asansörsüz kat',
        "es": 'Mudanza de salida: planta sin ascensor'},
    'Einzug: Stockwerk ohne Lift': {
        "en": 'Moving in: floor without a lift', "tr": 'Taşınılacak yer: asansörsüz kat',
        "es": 'Mudanza de entrada: planta sin ascensor'},
    'Umzugsgut': {
        "en": 'Volume to move', "tr": 'Taşınacak eşya hacmi',
        "es": 'Volumen de la mudanza'},
    'Wer packt die Kartons?': {
        "en": 'Who packs the boxes?', "tr": 'Kolileri kim paketliyor?',
        "es": '¿Quién embala las cajas?'},
    'Ich packe selbst': {
        "en": 'I pack myself', "tr": 'Kendim paketliyorum',
        "es": 'Embalo yo mismo'},
    'Die Umzugsfirma packt ein': {
        "en": 'The removal company packs', "tr": 'Nakliye firması paketliyor',
        "es": 'Embala la empresa de mudanzas'},
    'Einpacken und Kartons durch die Firma': {
        "en": 'Packing and boxes by the company', "tr": 'Firma tarafından paketleme ve koliler',
        "es": 'Embalaje y cajas a cargo de la empresa'},
    'Umzugstag': {
        "en": 'Moving day', "tr": 'Taşınma günü',
        "es": 'Día de la mudanza'},
    'Montag bis Freitag': {
        "en": 'Monday to Friday', "tr": 'Pazartesiden cumaya',
        "es": 'De lunes a viernes'},
    'Samstag': {
        "en": 'Saturday', "tr": 'Cumartesi',
        "es": 'Sábado'},
    'Sonn- oder Feiertag': {
        "en": 'Sunday or public holiday', "tr": 'Pazar veya resmî tatil',
        "es": 'Domingo o festivo'},
    'Halteverbotszone': {
        "en": 'No-parking zone', "tr": 'Park yasağı bölgesi',
        "es": 'Zona de prohibición de aparcar'},
    'Nicht nötig oder selbst beantragt': {
        "en": 'Not needed, or applied for by me', "tr": 'Gerekmiyor veya kendim başvurdum',
        "es": 'No hace falta o la solicito yo'},
    'Die Firma beantragt sie an einer Adresse': {
        "en": 'The company applies for it at one address', "tr": 'Firma bir adres için başvuruyor',
        "es": 'La empresa la solicita en una dirección'},
    'Die Firma beantragt sie an beiden Adressen': {
        "en": 'The company applies for it at both addresses', "tr": 'Firma her iki adres için başvuruyor',
        "es": 'La empresa la solicita en ambas direcciones'},
    'Halteverbotszone (erste Adresse)': {
        "en": 'No-parking zone (first address)', "tr": 'Park yasağı bölgesi (birinci adres)',
        "es": 'Zona de prohibición de aparcar (primera dirección)'},
    'Halteverbotszone (zweite Adresse)': {
        "en": 'No-parking zone (second address)', "tr": 'Park yasağı bölgesi (ikinci adres)',
        "es": 'Zona de prohibición de aparcar (segunda dirección)'},
    'Die Halteverbotszone an den angegebenen Adressen wird beantragt und aufgestellt; die Gebühr ist enthalten.': {
        "en": 'The no-parking zone at the addresses given is applied for and set up; the fee is included.', "tr": 'Belirtilen adreslerdeki park yasağı bölgesi için başvurulur ve tabelalar kurulur; harç dahildir.',
        "es": 'Se solicita y se señaliza la zona de prohibición de aparcar en las direcciones indicadas; la tasa está incluida.'},
    'Tragen ohne Aufzug ist für die angegebenen Stockwerke kalkuliert.': {
        "en": 'Carrying without a lift is priced for the floors given.', "tr": 'Asansörsüz taşıma belirtilen katlar için hesaplanmıştır.',
        "es": 'El acarreo sin ascensor está calculado para las plantas indicadas.'},
    'Teppichreinigung (Sprühextraktion)': {
        "en": 'Carpet cleaning (hot water extraction)', "tr": 'Halı temizliği (püskürtmeli ekstraksiyon)',
        "es": 'Limpieza de moquetas (inyección-extracción)'},
    'Teppichfläche': {
        "en": 'Carpet area', "tr": 'Halı alanı',
        "es": 'Superficie de moqueta'},
    'Teppich sprühextrahieren': {
        "en": 'Clean carpet by hot water extraction', "tr": 'Halıyı püskürtmeli ekstraksiyonla temizleme',
        "es": 'Limpiar la moqueta por inyección-extracción'},
    'Polstermöbelreinigung (je Sitzplatz)': {
        "en": 'Upholstery cleaning (per seat)', "tr": 'Döşemeli mobilya temizliği (oturma yeri başına)',
        "es": 'Limpieza de tapicerías (por plaza)'},
    'Anzahl Sitzplätze': {
        "en": 'Number of seats', "tr": 'Oturma yeri sayısı',
        "es": 'Número de plazas'},
    'Polster sprühextrahieren, je Sitzplatz': {
        "en": 'Clean upholstery by hot water extraction, per seat', "tr": 'Döşemeyi püskürtmeli ekstraksiyonla temizleme, oturma yeri başına',
        "es": 'Limpiar la tapicería por inyección-extracción, por plaza'},
    'Grobreinigung (Baustaub, Mörtel- und Farbreste)': {
        "en": 'Rough clean (building dust, mortar and paint residue)', "tr": 'Kaba temizlik (inşaat tozu, harç ve boya kalıntıları)',
        "es": 'Limpieza gruesa (polvo de obra, restos de mortero y pintura)'},
    'Treppenhausreinigung (Stiegenhaus, pro Besuch)': {
        "en": 'Stairwell cleaning (per visit)', "tr": 'Merdiven boşluğu temizliği (ziyaret başına)',
        "es": 'Limpieza de escaleras (por visita)'},
    'Treppenhaus reinigen': {
        "en": 'Clean the stairwell', "tr": 'Merdiven boşluğunu temizleme',
        "es": 'Limpiar la escalera'},
    'Preis je Besuch. Im Monat ergibt sich bei wöchentlicher Reinigung rund das 4,3-Fache, bei 14-täglicher Reinigung rund das 2,2-Fache.': {
        "en": 'Price per visit. Per month, weekly cleaning comes to about 4.3 times this, fortnightly cleaning to about 2.2 times.', "tr": 'Ziyaret başına fiyat. Aylık olarak haftalık temizlikte yaklaşık 4,3 katı, iki haftada bir temizlikte yaklaşık 2,2 katı eder.',
        "es": 'Precio por visita. Al mes, la limpieza semanal supone unas 4,3 veces esta cifra y la quincenal unas 2,2 veces.'},
    'Neuer Schließzylinder nach Aufbohren': {
        "en": 'New lock cylinder after drilling out', "tr": 'Delindikten sonra yeni kilit silindiri',
        "es": 'Bombín nuevo tras taladrar'},
    # ── end of Wave C block: Reinigung, Umzug, Polster, Schlüssel ──
}


# ── Answer options ──────────────────────────────────────────────────────
#
# What a tap on the form actually says.

OPTIONS: dict[str, dict[str, str]] = {
    'Bis 12': {
        "en": 'Up to 12', "tr": "12'ye kadar",
        "es": 'Hasta 12'},
    '13 bis 24': {
        "en": '13 to 24', "tr": '13 ile 24 arası',
        "es": 'De 13 a 24'},
    'Mehr als 24': {
        "en": 'More than 24', "tr": "24'ten fazla",
        "es": 'Más de 24'},
    'Bis 2,60 m': {
        "en": 'Up to 2.60 m', "tr": "2,60 m'ye kadar", "es": 'Hasta 2,60 m'},
    'Bis 3,20 m': {
        "en": 'Up to 3.20 m', "tr": "3,20 m'ye kadar", "es": 'Hasta 3,20 m'},
    'Über 3,20 m': {
        "en": 'Over 3.20 m', "tr": "3,20 m'den yüksek", "es": 'Más de 3,20 m'},
    'Teil einer Schließanlage': {
        "en": 'Part of a master-key system', "tr": 'Bir kilit sisteminin parçası',
        "es": 'Parte de un amaestramiento'},
    'Teilausfall': {
        "en": 'Partial outage', "tr": 'Kısmi kesinti',
        "es": 'Fallo parcial'},
    'Teilweise belegt': {
        "en": 'Partly occupied', "tr": 'Kısmen dolu',
        "es": 'Parcialmente ocupado'},
    'Teilweise geräumt': {
        "en": 'Partly cleared', "tr": 'Kısmen boşaltılmış',
        "es": 'Parcialmente despejado'},
    'Teppich, geklebt': {
        "en": 'Carpet, bonded', "tr": 'Halı, yapıştırılmış',
        "es": 'Moqueta, encolada'},
    'Thermostatarmatur': {
        "en": 'Thermostatic mixer', "tr": 'Termostatik armatür',
        "es": 'Grifo termostático'},
    'Täglich': {
        "en": 'Daily', "tr": 'Günlük',
        "es": 'A diario'},
    'Täglich inkl. Wochenende': {
        "en": 'Daily, weekends included', "tr": 'Hafta sonu dahil günlük',
        "es": 'A diario, fines de semana incluidos'},
    'U-Form': {
        "en": 'U-shape', "tr": 'U şekli',
        "es": 'En U'},
    'Unbekannt': {
        "en": 'Unknown', "tr": 'Bilinmiyor',
        "es": 'Se desconoce'},
    'Undicht, Wasser läuft nach': {
        "en": 'Leaking, water keeps running', "tr": 'Sızdırıyor, su akmaya devam ediyor',
        "es": 'Con fuga, el agua sigue corriendo'},
    'Unterputz': {
        "en": 'Flush-mounted', "tr": 'Sıva altı',
        "es": 'Empotrado'},
    'Unterputz (Vorwand)': {
        "en": 'Concealed (stud wall)', "tr": 'Sıva altı (ön duvar)',
        "es": 'Empotrada (trasdosado)'},
    'Unterputz (stemmen)': {
        "en": 'Flush (chasing)', "tr": 'Sıva altı (kırma)',
        "es": 'Empotrado (rozas)'},
    'Unterputz, Schlitz fräsen': {
        "en": 'Flush, chase to be cut', "tr": 'Sıva altı, kanal açma',
        "es": 'Empotrado, con roza'},
    'Unterputz, Wand aufstemmen': {
        "en": 'Flush, wall to be chased', "tr": 'Sıva altı, duvar kırma',
        "es": 'Empotrado, con roza en pared'},
    'Unterputz, bleibt': {
        "en": 'Concealed, stays', "tr": 'Sıva altı, kalıyor',
        "es": 'Empotrada, se conserva'},
    'Unterputz, wird getauscht': {
        "en": 'Concealed, to be replaced', "tr": 'Sıva altı, değişecek',
        "es": 'Empotrada, se sustituye'},
    'Verbleibt am Grundstück': {
        "en": 'Stays on the plot', "tr": 'Arsada kalıyor',
        "es": 'Se queda en la parcela'},
    'Verbleibt vor Ort': {
        "en": 'Stays on site', "tr": 'Yerinde kalıyor',
        "es": 'Se queda en obra'},
    'Vereinzelt': {
        "en": 'Occasional', "tr": 'Yer yer',
        "es": 'Puntuales'},
    'Vergraut oder abblätternd': {
        "en": 'Greyed or flaking', "tr": 'Grileşmiş veya kabarmış',
        "es": 'Agrisada o descascarillada'},
    'Verkauf/Vermietung': {
        "en": 'Sale or letting', "tr": 'Satış/kiralama',
        "es": 'Venta o alquiler'},
    'Verputzt, gestrichen, intakt': {
        "en": 'Rendered, painted, sound', "tr": 'Sıvalı, boyalı, sağlam',
        "es": 'Revocado, pintado, en buen estado'},
    'Versetzter Ansatz': {
        "en": 'Offset match', "tr": 'Kaydırmalı ek',
        "es": 'Casado a salto'},
    'Versiegelung': {
        "en": 'Lacquer seal', "tr": 'Vernik',
        "es": 'Barnizado'},
    'Verstopfung': {
        "en": 'Blockage', "tr": 'Tıkanıklık',
        "es": 'Atasco'},
    'Verwittert, Altanstrich lose': {
        "en": 'Weathered, old coat loose', "tr": 'Yıpranmış, eski boya gevşek',
        "es": 'Deteriorada, pintura vieja suelta'},
    'Verzinkter Stahl': {
        "en": 'Galvanised steel', "tr": 'Galvanizli çelik',
        "es": 'Acero galvanizado'},
    'Vlies, trocken abziehbar': {
        "en": 'Fleece, strips off dry', "tr": 'Flizelin, kuru soyulabilir',
        "es": 'Tejido, se retira en seco'},
    'Voll belegt, in Etappen': {
        "en": 'Fully occupied, in phases', "tr": 'Tam dolu, etaplı',
        "es": 'Totalmente ocupado, por fases'},
    'Voll möbliert': {
        "en": 'Fully furnished', "tr": 'Tam eşyalı',
        "es": 'Totalmente amueblado'},
    'Vollflächig geklebt': {
        "en": 'Fully bonded', "tr": 'Tam yüzey yapıştırma',
        "es": 'Encolado a toda superficie'},
    'Vollflächig verklebt': {
        "en": 'Fully bonded', "tr": 'Tam yüzey yapıştırma',
        "es": 'Encolado a toda superficie'},
    'Von innen zugänglich': {
        "en": 'Accessible from inside', "tr": 'İçeriden erişilebilir',
        "es": 'Accesible desde dentro'},
    'Vor unter 2 Jahren': {
        "en": 'Less than 2 years ago', "tr": '2 yıldan az önce',
        "es": 'Hace menos de 2 años'},
    'Vor über 2 Jahren / unbekannt': {
        "en": 'More than 2 years ago / unknown', "tr": '2 yıldan fazla önce / bilinmiyor',
        "es": 'Hace más de 2 años / se desconoce'},
    'Vorhanden und nutzbar': {
        "en": 'Present and usable', "tr": 'Mevcut ve kullanılabilir',
        "es": 'Presente y utilizable'},
    'Vorhanden und passend': {
        "en": 'Present and in the right place', "tr": 'Mevcut ve uygun',
        "es": 'Presentes y en su sitio'},
    'Vorhanden, abzweigbar': {
        "en": 'Present, can be spurred off', "tr": 'Mevcut, dallandırılabilir',
        "es": 'Presente, se puede derivar'},
    'WLAN': {
        "en": 'Wi-Fi', "tr": 'Wi-Fi',
        "es": 'Wi-Fi'},
    'WPC': {
        "en": 'WPC', "tr": 'WPC',
        "es": 'WPC'},
    'Walk-in': {
        "en": 'Walk-in', "tr": 'Walk-in',
        "es": 'Walk-in'},
    'Wand': {
        "en": 'Wall', "tr": 'Duvar',
        "es": 'Pared'},
    'Wand mit Wärmedämmung': {
        "en": 'Wall with external insulation', "tr": 'Isı yalıtımlı duvar',
        "es": 'Pared con aislamiento'},
    'Wand und Boden': {
        "en": 'Wall and floor', "tr": 'Duvar ve zemin',
        "es": 'Pared y suelo'},
    'Wandhängend, Vorwand vorhanden': {
        "en": 'Wall-hung, stud wall present', "tr": 'Asma, ön duvar mevcut',
        "es": 'Suspendido, con trasdosado'},
    'Wandmontage': {
        "en": 'Wall mounted', "tr": 'Duvara montaj',
        "es": 'De pared'},
    'Warmwasser-Wärmepumpe': {
        "en": 'Hot water heat pump', "tr": 'Sıcak su ısı pompası',
        "es": 'Bomba de calor para ACS'},
    'Waschbecken': {
        "en": 'Basin', "tr": 'Lavabo',
        "es": 'Lavabo'},
    'Waschtisch': {
        "en": 'Basin', "tr": 'Lavabo',
        "es": 'Lavabo'},
    'Wasser': {
        "en": 'Water', "tr": 'Su',
        "es": 'Agua'},
    'Wasser tritt aus': {
        "en": 'Water is escaping', "tr": 'Su sızıyor',
        "es": 'Sale agua'},
    'Wasserschaden': {
        "en": 'Water damage', "tr": 'Su hasarı',
        "es": 'Daño por agua'},
    'Welle oder Lager': {
        "en": 'Barrel or bearings', "tr": 'Mil veya yatak',
        "es": 'Eje o rodamientos'},
    'Wenige Tage': {
        "en": 'A few days', "tr": 'Birkaç gün',
        "es": 'Pocos días'},
    'Werkstatt und Maschinen': {
        "en": 'Workshop and machines', "tr": 'Atölye ve makineler',
        "es": 'Taller y máquinas'},
    'Werktag': {
        "en": 'Weekday', "tr": 'Hafta içi',
        "es": 'Día laborable'},
    'Werktag 7-17 Uhr': {
        "en": 'Weekday, 7am to 5pm', "tr": 'Hafta içi 07:00-17:00',
        "es": 'Laborable, de 7 a 17 h'},
    'Werktags': {
        "en": 'Weekdays', "tr": 'Hafta içi',
        "es": 'Días laborables'},
    'Wespen oder Hornissen': {
        "en": 'Wasps or hornets', "tr": 'Arı veya eşek arısı',
        "es": 'Avispas o avispones'},
    'Wiederkehrend': {
        "en": 'Recurring', "tr": 'Tekrarlayan',
        "es": 'Recurrente'},
    'Wird abtransportiert': {
        "en": 'Taken away', "tr": 'Uzaklaştırılacak',
        "es": 'Se retira'},
    'Wird bauseits gestellt': {
        "en": 'Provided by the customer', "tr": 'Müşteri temin eder',
        "es": 'Lo aporta el cliente'},
    'Wird benötigt': {
        "en": 'Needed', "tr": 'Gerekli',
        "es": 'Se necesita'},
    'Wohnraum': {
        "en": 'Living space', "tr": 'Yaşam alanı',
        "es": 'Zona de estar'},
    'Wohnung': {
        "en": 'Flat', "tr": 'Daire',
        "es": 'Vivienda'},
    'Während der Bürozeit': {
        "en": 'During office hours', "tr": 'Mesai saatlerinde',
        "es": 'En horario de oficina'},
    'Wärmebrücke': {
        "en": 'Thermal bridge', "tr": 'Isı köprüsü',
        "es": 'Puente térmico'},
    'Wöchentlich': {
        "en": 'Weekly', "tr": 'Haftalık',
        "es": 'Semanal'},
    'Zaun oder Sichtschutz': {
        "en": 'Fence or screen', "tr": 'Çit veya paravan',
        "es": 'Valla o panel'},
    'Zeitsteuerung': {
        "en": 'Timer control', "tr": 'Zaman kontrolü',
        "es": 'Programador'},
    'Ziegel': {
        "en": 'Brick', "tr": 'Tuğla',
        "es": 'Ladrillo'},
    'Ziegel oder Beton': {
        "en": 'Brick or concrete', "tr": 'Tuğla veya beton',
        "es": 'Ladrillo u hormigón'},
    'Ziegel oder Putz': {
        "en": 'Brick or render', "tr": 'Tuğla veya sıva',
        "es": 'Ladrillo o revoco'},
    'Zisterne': {
        "en": 'Rainwater tank', "tr": 'Sarnıç',
        "es": 'Aljibe'},
    'Zugeputzt oder verbaut': {
        "en": 'Plastered over or boxed in', "tr": 'Sıvanmış veya kapatılmış',
        "es": 'Tapiado o encerrado'},
    'Zusätzlich Außenflächen und Müllplatz': {
        "en": 'Plus outdoor areas and bin store', "tr": 'Ek olarak dış alanlar ve çöp yeri',
        "es": 'Además zonas exteriores y cuarto de basuras'},
    'Zusätzlich Fenster innen': {
        "en": 'Plus windows inside', "tr": 'Ek olarak iç pencereler',
        "es": 'Además ventanas por dentro'},
    'Zusätzlich Glas, Geländer, Müllraum': {
        "en": 'Plus glass, handrails, bin room', "tr": 'Ek olarak cam, korkuluk, çöp odası',
        "es": 'Además cristales, barandillas, cuarto de basuras'},
    'Zusätzlich Schränke innen und Fenster': {
        "en": 'Plus inside cupboards and windows', "tr": 'Ek olarak dolap içleri ve pencereler',
        "es": 'Además interior de armarios y ventanas'},
    'Zweimal': {
        "en": 'Twice', "tr": 'İki kez',
        "es": 'Dos manos'},
    'Älter als ein Monat': {
        "en": 'More than a month old', "tr": 'Bir aydan eski',
        "es": 'De más de un mes'},
    'Älter, aber mit Schutzleiter': {
        "en": 'Older, but with an earth', "tr": 'Eski ama topraklı',
        "es": 'Antigua, pero con toma de tierra'},
    'Öl oder Hartwachs': {
        "en": 'Oil or hard wax', "tr": 'Yağ veya sert mum',
        "es": 'Aceite o cera dura'},
    'Über 100 cm': {
        "en": 'Over 100 cm', "tr": '100 cm üzeri',
        "es": 'Más de 100 cm'},
    'Über 15 m': {
        "en": 'Over 15 m', "tr": '15 m üzeri',
        "es": 'Más de 15 m'},
    'Über 15 mm': {
        "en": 'Over 15 mm', "tr": '15 mm üzeri',
        "es": 'Más de 15 mm'},
    'Über 175 cm': {
        "en": 'Over 175 cm', "tr": '175 cm üzeri',
        "es": 'Más de 175 cm'},
    'Über 2,5 m': {
        "en": 'Over 2.5 m', "tr": '2,5 m üzeri',
        "es": 'Más de 2,5 m'},
    'Über 3 mm': {
        "en": 'Over 3 mm', "tr": '3 mm üzeri',
        "es": 'Más de 3 mm'},
    'Über 5 m': {
        "en": 'Over 5 m', "tr": '5 m üzeri',
        "es": 'Más de 5 m'},
    'Über 8 x 4 m': {
        "en": 'Over 8 x 4 m', "tr": '8 x 4 m üzeri',
        "es": 'Más de 8 x 4 m'},
    'Über WC oder Ablauf': {
        "en": 'Via the WC or a waste outlet', "tr": 'Klozet veya giderden',
        "es": 'Por el inodoro o un desagüe'},
    'Massivwand': {
        "en": 'Solid wall', "tr": 'Masif duvar',
        "es": 'Muro macizo'},
    'Mehr als 4 Geschosse': {
        "en": 'More than 4 storeys', "tr": '4 kattan fazla',
        "es": 'Más de 4 plantas'},
    'Mehr als 6': {
        "en": 'More than 6', "tr": "6'dan fazla",
        "es": 'Más de 6'},
    'Mehrere Abläufe': {
        "en": 'Several outlets', "tr": 'Birden fazla gider',
        "es": 'Varios desagües'},
    'Mehrere Anlagen': {
        "en": 'Several facilities', "tr": 'Birden fazla tesis',
        "es": 'Varias instalaciones'},
    'Mehrere Einheiten oder Gebäude': {
        "en": 'Several units or buildings', "tr": 'Birden fazla birim veya bina',
        "es": 'Varias unidades o edificios'},
    'Mineralwolle': {
        "en": 'Mineral wool', "tr": 'Taş yünü',
        "es": 'Lana mineral'},
    'Mit Heizung': {
        "en": 'With heating', "tr": 'Isıtmalı',
        "es": 'Con calefacción'},
    'Mit Hohlkehle': {
        "en": 'With a cove', "tr": 'İç bükey pahlı',
        "es": 'Con media caña'},
    'Mit Kochinsel': {
        "en": 'With an island', "tr": 'Ada mutfaklı',
        "es": 'Con isla'},
    'Mit Video': {
        "en": 'With video', "tr": 'Görüntülü',
        "es": 'Con vídeo'},
    'Modern, mit FI': {
        "en": 'Modern, with RCD', "tr": 'Modern, kaçak akım röleli',
        "es": 'Moderna, con diferencial'},
    'Motor defekt': {
        "en": 'Motor faulty', "tr": 'Motor arızalı',
        "es": 'Motor averiado'},
    'Muss erst geöffnet werden': {
        "en": 'Has to be opened up first', "tr": 'Önce açılması gerekiyor',
        "es": 'Hay que abrirlo antes'},
    'Muster, Fischgrät oder Bordüre': {
        "en": 'Pattern, herringbone or border', "tr": 'Desen, balıksırtı veya bordür',
        "es": 'Dibujo, espiga o cenefa'},
    'Möbelwaschtisch mit Unterschrank': {
        "en": 'Vanity basin with unit', "tr": 'Dolaplı lavabo',
        "es": 'Lavabo con mueble'},
    'Müssen versetzt werden': {
        "en": 'Have to be moved', "tr": 'Kaydırılmalı',
        "es": 'Hay que desplazarlas'},
    'Nach Schaden': {
        "en": 'After damage', "tr": 'Hasar sonrası',
        "es": 'Tras un siniestro'},
    'Nacht oder Sonn-/Feiertag': {
        "en": 'Night, Sunday or public holiday', "tr": 'Gece veya pazar/resmi tatil',
        "es": 'Noche, domingo o festivo'},
    'Nacht/Sonntag': {
        "en": 'Night / Sunday', "tr": 'Gece/pazar',
        "es": 'Noche/domingo'},
    'Nachts': {
        "en": 'At night', "tr": 'Geceleyin',
        "es": 'De noche'},
    'Nass reinigen mit Aufsitzmaschine': {
        "en": 'Wet clean with ride-on machine', "tr": 'Binicili makineyle ıslak temizlik',
        "es": 'Fregado con máquina conductor sentado'},
    'Naturstein': {
        "en": 'Natural stone', "tr": 'Doğal taş',
        "es": 'Piedra natural'},
    'Naturstein oder Keramik, bauseits aufgemessen': {
        "en": 'Natural stone or ceramic, measured on site', "tr": 'Doğal taş veya seramik, yerinde ölçülü',
        "es": 'Piedra o cerámica, medida in situ'},
    'Neigbar': {
        "en": 'Tilting', "tr": 'Eğilebilir',
        "es": 'Inclinable'},
    'Nein': {
        "en": 'No', "tr": 'Hayır',
        "es": 'No'},
    'Nein / unbekannt': {
        "en": 'No / unknown', "tr": 'Hayır / bilinmiyor',
        "es": 'No / se desconoce'},
    'Nein, muss nachgerüstet werden': {
        "en": 'No, has to be retrofitted', "tr": 'Hayır, sonradan eklenmeli',
        "es": 'No, hay que instalarlo'},
    'Neu an bestehende Leitung': {
        "en": 'New, onto the existing pipe', "tr": 'Mevcut hatta yeni bağlantı',
        "es": 'Nuevo, a la tubería existente'},
    'Neu erforderlich': {
        "en": 'New one needed', "tr": 'Yenisi gerekli',
        "es": 'Se necesita nuevo'},
    'Neu gemauert und gefliest': {
        "en": 'Newly built and tiled', "tr": 'Yeni örülmüş ve kaplanmış',
        "es": 'De obra nueva y alicatado'},
    'Neu herzustellen': {
        "en": 'To be newly formed', "tr": 'Yeniden yapılacak',
        "es": 'A ejecutar de nuevo'},
    'Neu, unbehandelt': {
        "en": 'New, untreated', "tr": 'Yeni, işlemsiz',
        "es": 'Nueva, sin tratar'},
    'Neue Holzzarge': {
        "en": 'New timber frame', "tr": 'Yeni ahşap kasa',
        "es": 'Marco de madera nuevo'},
    'Neue Zuleitung erforderlich': {
        "en": 'New supply cable needed', "tr": 'Yeni besleme hattı gerekli',
        "es": 'Se necesita nueva alimentación'},
    'Neues Fertigelement': {
        "en": 'New ready-made panel', "tr": 'Yeni hazır eleman',
        "es": 'Nuevo panel prefabricado'},
    'Nicht enthalten': {
        "en": 'Not included', "tr": 'Dahil değil',
        "es": 'No incluido'},
    'Nicht erforderlich': {
        "en": 'Not required', "tr": 'Gerekli değil',
        "es": 'No necesario'},
    'Nicht nötig, Leiter reicht': {
        "en": 'Not needed, a ladder will do', "tr": 'Gerek yok, merdiven yeterli',
        "es": 'No hace falta, basta una escalera'},
    'Niederdruck mit Reiniger': {
        "en": 'Low pressure with detergent', "tr": 'Deterjanlı düşük basınç',
        "es": 'Baja presión con detergente'},
    'Nischentür': {
        "en": 'Recess door', "tr": 'Niş kapısı',
        "es": 'Puerta de nicho'},
    'Noch unklar': {
        "en": 'Not yet clear', "tr": 'Henüz belirsiz',
        "es": 'Aún no está claro'},
    'Noch zu klären': {
        "en": 'Still to be settled', "tr": 'Henüz netleşmedi',
        "es": 'Pendiente de aclarar'},
    'Nur Audio': {
        "en": 'Audio only', "tr": 'Sadece sesli',
        "es": 'Solo audio'},
    'Nur ein WC': {
        "en": 'One WC only', "tr": 'Sadece bir klozet',
        "es": 'Solo un inodoro'},
    'Nur eine Seite': {
        "en": 'One side only', "tr": 'Sadece bir taraf',
        "es": 'Solo un lado'},
    'Nur von außen': {
        "en": 'From outside only', "tr": 'Sadece dışarıdan',
        "es": 'Solo desde fuera'},
    'Nur zugefallen': {
        "en": 'Just latched shut', "tr": 'Sadece çarparak kapanmış',
        "es": 'Solo cerrada de golpe'},
    'Obstbaum, vom Boden erreichbar': {
        "en": 'Fruit tree, reachable from the ground', "tr": 'Meyve ağacı, yerden erişilebilir',
        "es": 'Frutal, accesible desde el suelo'},
    'PKW-Stellplatz oder Einfahrt': {
        "en": 'Parking bay or driveway', "tr": 'Otopark yeri veya giriş',
        "es": 'Plaza de aparcamiento o entrada'},
    'PVC oder Linoleum, geklebt': {
        "en": 'PVC or linoleum, bonded', "tr": 'PVC veya linolyum, yapıştırılmış',
        "es": 'PVC o linóleo, encolado'},
    'Panzer beschädigt': {
        "en": 'Curtain damaged', "tr": 'Panjur lamelleri hasarlı',
        "es": 'Lamas dañadas'},
    'Parkett, geklebt': {
        "en": 'Parquet, bonded', "tr": 'Parke, yapıştırılmış',
        "es": 'Parqué, encolado'},
    'Periodisch': {
        "en": 'Periodic', "tr": 'Periyodik',
        "es": 'Periódica'},
    'Plissee oder Rollo': {
        "en": 'Pleated or roller screen', "tr": 'Plise veya stor',
        "es": 'Plisada o enrollable'},
    'Porenbeton oder Altbauputz': {
        "en": 'Aerated block or old render', "tr": 'Gazbeton veya eski sıva',
        "es": 'Hormigón celular o revoco antiguo'},
    'Prüfliste': {
        "en": 'Checklist', "tr": 'Kontrol listesi',
        "es": 'Lista de comprobación'},
    'Punktfundamente': {
        "en": 'Pad foundations', "tr": 'Nokta temeller',
        "es": 'Zapatas aisladas'},
    'Putz oder Beton': {
        "en": 'Render or concrete', "tr": 'Sıva veya beton',
        "es": 'Revoco u hormigón'},
    'Putz oder Mauerwerk, tragfähig': {
        "en": 'Render or masonry, sound', "tr": 'Sıva veya duvar, taşıyıcı',
        "es": 'Revoco o fábrica, con resistencia'},
    'Putz, intakt gestrichen': {
        "en": 'Render, soundly painted', "tr": 'Sıva, sağlam boyalı',
        "es": 'Revoco, pintado y en buen estado'},
    'Putz, kreidend': {
        "en": 'Render, chalking', "tr": 'Sıva, tebeşirlenmiş',
        "es": 'Revoco, pulverulento'},
    'Ratten oder Mäuse': {
        "en": 'Rats or mice', "tr": 'Fare veya sıçan',
        "es": 'Ratas o ratones'},
    'Raufaser, einmal gestrichen': {
        "en": 'Woodchip, painted once', "tr": 'Kabartmalı kağıt, bir kez boyalı',
        "es": 'Fibra, pintada una vez'},
    'Raufaser, gestrichen': {
        "en": 'Woodchip, painted', "tr": 'Kabartmalı kağıt, boyalı',
        "es": 'Fibra, pintada'},
    'Raufaser, mehrfach überstrichen': {
        "en": 'Woodchip, painted several times', "tr": 'Kabartmalı kağıt, defalarca boyalı',
        "es": 'Fibra, pintada varias veces'},
    'Reibeputz': {
        "en": 'Float-finish render', "tr": 'Serpme sıva',
        "es": 'Revoco raspado'},
    'Revisionsschacht vorhanden': {
        "en": 'Inspection chamber present', "tr": 'Rögar mevcut',
        "es": 'Hay arqueta de registro'},
    'Rippenheizkörper': {
        "en": 'Column radiator', "tr": 'Dilimli radyatör',
        "es": 'Radiador de elementos'},
    'Rissig oder abblätternd': {
        "en": 'Cracked or flaking', "tr": 'Çatlak veya kabarmış',
        "es": 'Agrietado o descascarillado'},
    'Rohrreinigungsspirale': {
        "en": 'Drain auger', "tr": 'Kanal açma spirali',
        "es": 'Sonda de desatasco'},
    'Rollputz': {
        "en": 'Roll-on render', "tr": 'Rulo sıva',
        "es": 'Revoco a rodillo'},
    'Runddusche': {
        "en": 'Quadrant enclosure', "tr": 'Yuvarlak duş',
        "es": 'Ducha curva'},
    'Schaben': {
        "en": 'Cockroaches', "tr": 'Hamamböceği',
        "es": 'Cucarachas'},
    'Schadhafte Fugen': {
        "en": 'Damaged joints', "tr": 'Hasarlı derzler',
        "es": 'Juntas dañadas'},
    'Schrankwand oder Eckschrank': {
        "en": 'Wall unit or corner wardrobe', "tr": 'Duvar ünitesi veya köşe dolabı',
        "es": 'Mueble de pared o armario rinconero'},
    'Schwenkarm': {
        "en": 'Swing arm', "tr": 'Hareketli kol',
        "es": 'Brazo articulado'},
    'Schwerlast': {
        "en": 'Heavy duty', "tr": 'Ağır yük',
        "es": 'Tráfico pesado'},
    'Seit heute': {
        "en": 'Since today', "tr": 'Bugünden beri',
        "es": 'Desde hoy'},
    'Senkrecht- oder Fallarmmarkise': {
        "en": 'Vertical or drop-arm awning', "tr": 'Dikey veya düşer kollu tente',
        "es": 'Toldo vertical o de brazos caídos'},
    'Setzriss, durchgehend': {
        "en": 'Settlement crack, through', "tr": 'Oturma çatlağı, boydan boya',
        "es": 'Fisura de asiento, pasante'},
    'Sicherheitsschloss oder Mehrfachverriegelung': {
        "en": 'Security lock or multipoint', "tr": 'Güvenlik kilidi veya çoklu kilit',
        "es": 'Cerradura de seguridad o multipunto'},
    'Sicherheitszylinder mit Karte': {
        "en": 'Security cylinder with card', "tr": 'Kartlı güvenlik göbeği',
        "es": 'Bombín de seguridad con tarjeta'},
    'Sichtbar': {
        "en": 'Surface run', "tr": 'Görünür',
        "es": 'A la vista'},
    'Sichtbar zugänglich': {
        "en": 'Visibly accessible', "tr": 'Görünür şekilde erişilebilir',
        "es": 'Accesible a la vista'},
    'Sichtbeton': {
        "en": 'Fair-faced concrete', "tr": 'Brüt beton',
        "es": 'Hormigón visto'},
    'Sickerschacht': {
        "en": 'Soakaway', "tr": 'Sızdırma kuyusu',
        "es": 'Pozo filtrante'},
    'Siphon öffnen und reinigen': {
        "en": 'Open and clean the trap', "tr": 'Sifonu açıp temizlemek',
        "es": 'Abrir y limpiar el sifón'},
    'Sondermaß, Zuschnitt nötig': {
        "en": 'Special size, cutting needed', "tr": 'Özel ölçü, kesim gerekli',
        "es": 'Medida especial, hay que cortar'},
    'Sondermaß, muss angepasst werden': {
        "en": 'Special size, has to be adapted', "tr": 'Özel ölçü, uyarlanmalı',
        "es": 'Medida especial, hay que adaptarla'},
    'Spannrahmen im Fensterfalz': {
        "en": 'Tension frame in the rebate', "tr": 'Pencere fitilinde gergi çerçeve',
        "es": 'Marco a presión en el galce'},
    'Splitt': {
        "en": 'Grit', "tr": 'Mıcır',
        "es": 'Gravilla'},
    'Splittbett': {
        "en": 'Grit bed', "tr": 'Mıcır yatağı',
        "es": 'Cama de gravilla'},
    'Sprossenfenster': {
        "en": 'Muntin window', "tr": 'Kayıtlı pencere',
        "es": 'Ventana con cuarterones'},
    'Spülventil': {
        "en": 'Flush valve', "tr": 'Boşaltma valfi',
        "es": 'Válvula de descarga'},
    'Stahl-Email, Standardmaß': {
        "en": 'Enamelled steel, standard size', "tr": 'Emaye çelik, standart ölçü',
        "es": 'Acero esmaltado, medida estándar'},
    'Stahlzarge, einputzen': {
        "en": 'Steel frame, to be rendered in', "tr": 'Çelik kasa, sıvaya gömme',
        "es": 'Marco de acero, a empotrar'},
    'Stand-WC auf wandhängend umbauen': {
        "en": 'Convert floor WC to wall-hung', "tr": 'Ayaklı klozeti asmaya çevirmek',
        "es": 'Pasar de inodoro a suelo a suspendido'},
    'Stand-WC gegen Stand-WC': {
        "en": 'Floor WC for floor WC', "tr": 'Ayaklı klozet yerine ayaklı',
        "es": 'Inodoro a suelo por otro igual'},
    'Standard': {
        "en": 'Standard', "tr": 'Standart',
        "es": 'Estándar'},
    'Standard-Waschtisch': {
        "en": 'Standard basin', "tr": 'Standart lavabo',
        "es": 'Lavabo estándar'},
    'Standardfenster': {
        "en": 'Standard window', "tr": 'Standart pencere',
        "es": 'Ventana estándar'},
    'Standardgeräte einbauen': {
        "en": 'Fit standard appliances', "tr": 'Standart cihazları takmak',
        "es": 'Instalar electrodomésticos estándar'},
    'Standardmaß ab Lager': {
        "en": 'Standard size from stock', "tr": 'Stoktan standart ölçü',
        "es": 'Medida estándar de almacén'},
    'Standardschalter oder Steckdose': {
        "en": 'Standard switch or socket', "tr": 'Standart anahtar veya priz',
        "es": 'Interruptor o enchufe estándar'},
    'Standardzylinder': {
        "en": 'Standard cylinder', "tr": 'Standart göbek',
        "es": 'Bombín estándar'},
    'Standspeicher': {
        "en": 'Floor-standing cylinder', "tr": 'Ayaklı depo',
        "es": 'Acumulador de pie'},
    'Standsäule im Garten': {
        "en": 'Bollard in the garden', "tr": 'Bahçede sütun',
        "es": 'Columna en el jardín'},
    'Stark abgenutzt, tiefe Kratzer': {
        "en": 'Heavily worn, deep scratches', "tr": 'Çok yıpranmış, derin çizikler',
        "es": 'Muy desgastado, arañazos profundos'},
    'Stark, Tierhaare oder Urin': {
        "en": 'Heavy, pet hair or urine', "tr": 'Yoğun, hayvan tüyü veya idrar',
        "es": 'Fuerte, pelo de mascota u orina'},
    'Stark, mehrere Bäume': {
        "en": 'Heavy, several trees', "tr": 'Yoğun, birden fazla ağaç',
        "es": 'Abundante, varios árboles'},
    'Starr': {
        "en": 'Fixed', "tr": 'Sabit',
        "es": 'Fijo'},
    'Staub und Flugschmutz': {
        "en": 'Dust and airborne dirt', "tr": 'Toz ve uçucu kir',
        "es": 'Polvo y suciedad ambiental'},
    'Staudenbeet': {
        "en": 'Perennial bed', "tr": 'Çok yıllık bitki tarhı',
        "es": 'Arriate de vivaces'},
    'Stelzlager': {
        "en": 'Pedestals', "tr": 'Ayak takozu',
        "es": 'Plots regulables'},
    'Stelzlager, lose': {
        "en": 'Pedestals, loose laid', "tr": 'Ayak takozu, serbest',
        "es": 'Plots, colocación suelta'},
    'Stufen bereits ausgeglichen': {
        "en": 'Steps already levelled', "tr": 'Basamaklar tesviye edilmiş',
        "es": 'Peldaños ya nivelados'},
    'Stützmauer, Geländesprung': {
        "en": 'Retaining wall, change of level', "tr": 'İstinat duvarı, kot farkı',
        "es": 'Muro de contención, desnivel'},
    'Ganze Wohnung': {
        "en": 'The whole flat', "tr": 'Tüm daire',
        "es": 'Toda la vivienda'},
    'Ganzes Haus': {
        "en": 'The whole house', "tr": 'Tüm ev',
        "es": 'Toda la casa'},
    'Gastherme': {
        "en": 'Gas boiler', "tr": 'Kombi',
        "es": 'Caldera de gas'},
    'Gehölze und Solitäre': {
        "en": 'Shrubs and specimens', "tr": 'Çalı ve soliter bitki',
        "es": 'Arbustos y ejemplares'},
    'Gelenkarmmarkise': {
        "en": 'Folding-arm awning', "tr": 'Mafsallı kol tente',
        "es": 'Toldo de brazos articulados'},
    'Gerade / im Verband': {
        "en": 'Straight / stretcher bond', "tr": 'Düz / şaşırtmalı',
        "es": 'Recto / a matajunta'},
    'Gerader Ansatz': {
        "en": 'Straight match', "tr": 'Düz ek',
        "es": 'Casado recto'},
    'Gestaltung, frei stehend': {
        "en": 'Decorative, free-standing', "tr": 'Dekoratif, serbest duran',
        "es": 'Ornamental, exento'},
    'Gewerbeobjekt': {
        "en": 'Commercial property', "tr": 'Ticari mülk',
        "es": 'Local comercial'},
    'Gipskarton': {
        "en": 'Plasterboard', "tr": 'Alçıpan',
        "es": 'Placa de yeso'},
    'Gipskarton / Hohlwand': {
        "en": 'Plasterboard / hollow wall', "tr": 'Alçıpan / boşluklu duvar',
        "es": 'Placa de yeso / tabique hueco'},
    'Gipskarton oder Gipsfaser': {
        "en": 'Plasterboard or fibreboard', "tr": 'Alçıpan veya alçı lif levha',
        "es": 'Placa de yeso o fibra-yeso'},
    'Gipskarton oder Hohlwand': {
        "en": 'Plasterboard or hollow wall', "tr": 'Alçıpan veya boşluklu duvar',
        "es": 'Placa de yeso o tabique hueco'},
    'Gipskarton oder Holz': {
        "en": 'Plasterboard or timber', "tr": 'Alçıpan veya ahşap',
        "es": 'Placa de yeso o madera'},
    'Gipskarton, neu gespachtelt': {
        "en": 'Plasterboard, newly filled', "tr": 'Alçıpan, yeni alçılı',
        "es": 'Placa de yeso, recién enlucida'},
    'Glas oder Alu': {
        "en": 'Glass or aluminium', "tr": 'Cam veya alüminyum',
        "es": 'Vidrio o aluminio'},
    'Glatter Lack, Glas oder Metall': {
        "en": 'Smooth paint, glass or metal', "tr": 'Düz boya, cam veya metal',
        "es": 'Pintura lisa, vidrio o metal'},
    'Graffiti': {
        "en": 'Graffiti', "tr": 'Grafiti',
        "es": 'Grafitis'},
    'Grobreinigung, noch Rohbau': {
        "en": 'Rough clean, still shell', "tr": 'Kaba temizlik, henüz kaba yapı',
        "es": 'Limpieza gruesa, aún en bruto'},
    'Großflächiges Glaselement': {
        "en": 'Large glazed unit', "tr": 'Büyük cam eleman',
        "es": 'Gran paño acristalado'},
    'Gurt gerissen': {
        "en": 'Strap has snapped', "tr": 'Kayış kopmuş',
        "es": 'Cinta rota'},
    'Gurtwickler defekt': {
        "en": 'Strap winder faulty', "tr": 'Kayış sarıcı arızalı',
        "es": 'Recogedor averiado'},
    'Gut, nur anschleifen': {
        "en": 'Good, just needs a sand', "tr": 'İyi, sadece zımpara',
        "es": 'Bien, solo lijar'},
    'Haarriss im Putz': {
        "en": 'Hairline crack in the render', "tr": 'Sıvada kılcal çatlak',
        "es": 'Fisura capilar en el revoco'},
    'Hausanschluss': {
        "en": 'Mains supply', "tr": 'Şebeke bağlantısı',
        "es": 'Acometida'},
    'Hebeanlage erforderlich': {
        "en": 'Lifting station needed', "tr": 'Terfi ünitesi gerekli',
        "es": 'Se necesita bomba de elevación'},
    'Heizung, Abdeckung, Gegenstromanlage': {
        "en": 'Heating, cover, counter-current unit', "tr": 'Isıtma, örtü, karşı akım ünitesi',
        "es": 'Calefacción, cubierta, contracorriente'},
    'Heißwasser oder Dampf': {
        "en": 'Hot water or steam', "tr": 'Sıcak su veya buhar',
        "es": 'Agua caliente o vapor'},
    'Hochdruck': {
        "en": 'High pressure', "tr": 'Yüksek basınç',
        "es": 'Alta presión'},
    'Hochdruck mit Schmutzwasseraufnahme': {
        "en": 'High pressure with waste pick-up', "tr": 'Atık su toplamalı yüksek basınç',
        "es": 'Alta presión con recogida de agua'},
    'Hochdruckspülung': {
        "en": 'High-pressure jetting', "tr": 'Yüksek basınçlı yıkama',
        "es": 'Hidrolimpieza a presión'},
    'Holz': {
        "en": 'Timber', "tr": 'Ahşap',
        "es": 'Madera'},
    'Holzdielen': {
        "en": 'Floorboards', "tr": 'Ahşap döşeme',
        "es": 'Entarimado'},
    'Holzfaser': {
        "en": 'Wood fibre', "tr": 'Ahşap lif',
        "es": 'Fibra de madera'},
    'Holzfassade': {
        "en": 'Timber facade', "tr": 'Ahşap cephe',
        "es": 'Fachada de madera'},
    'Holzschäden sichtbar': {
        "en": 'Timber damage visible', "tr": 'Ahşap hasarı görünür',
        "es": 'Daños en la madera visibles'},
    'Holztreppe': {
        "en": 'Timber stairs', "tr": 'Ahşap merdiven',
        "es": 'Escalera de madera'},
    'Hängeleuchte': {
        "en": 'Pendant light', "tr": 'Sarkıt armatür',
        "es": 'Lámpara colgante'},
    'Hängeschrank oder schwere Last': {
        "en": 'Wall unit or heavy load', "tr": 'Asma dolap veya ağır yük',
        "es": 'Mueble alto o carga pesada'},
    'Im Boden oder Estrich': {
        "en": 'In the floor or screed', "tr": 'Zeminde veya şapta',
        "es": 'En el suelo o la solera'},
    'Im Hohlraum oder Kabelkanal': {
        "en": 'In a void or trunking', "tr": 'Boşlukta veya kablo kanalında',
        "es": 'En hueco o canaleta'},
    'Im Kabelkanal': {
        "en": 'In trunking', "tr": 'Kablo kanalında',
        "es": 'En canaleta'},
    'In der Wand': {
        "en": 'In the wall', "tr": 'Duvarda',
        "es": 'En la pared'},
    'Indirekt über Heizung': {
        "en": 'Indirect from the heating', "tr": 'Isıtmadan dolaylı',
        "es": 'Indirecto por la calefacción'},
    'Inkl. Kochfeld, Dunstabzug, Geschirrspüler': {
        "en": 'Incl. hob, extractor, dishwasher', "tr": 'Ocak, davlumbaz, bulaşık makinesi dahil',
        "es": 'Incl. placa, campana, lavavajillas'},
    'Intakt, nur anschleifen': {
        "en": 'Sound, just needs a sand', "tr": 'Sağlam, sadece zımpara',
        "es": 'En buen estado, solo lijar'},
    'Ja': {
        "en": 'Yes', "tr": 'Evet',
        "es": 'Sí'},
    'Ja, > 12 cm': {
        "en": 'Yes, more than 12 cm', "tr": 'Evet, > 12 cm',
        "es": 'Sí, más de 12 cm'},
    'Ja, eingemessen': {
        "en": 'Yes, surveyed', "tr": 'Evet, ölçülmüş',
        "es": 'Sí, replanteadas'},
    'Jalousieschalter': {
        "en": 'Blind switch', "tr": 'Panjur anahtarı',
        "es": 'Interruptor de persiana'},
    'Kabelkanal': {
        "en": 'Trunking', "tr": 'Kablo kanalı',
        "es": 'Canaleta'},
    'Kanalanschluss': {
        "en": 'Connection to the sewer', "tr": 'Kanal bağlantısı',
        "es": 'Conexión al alcantarillado'},
    'Kassettenmarkise': {
        "en": 'Cassette awning', "tr": 'Kaset tente',
        "es": 'Toldo cofre'},
    'Kehren und Wischen': {
        "en": 'Sweeping and mopping', "tr": 'Süpürme ve silme',
        "es": 'Barrido y fregado'},
    'Kein Ansatz / uni': {
        "en": 'No match / plain', "tr": 'Ek yok / düz',
        "es": 'Sin casado / liso'},
    'Kein Strom in einem Raum': {
        "en": 'No power in one room', "tr": 'Bir odada elektrik yok',
        "es": 'Sin corriente en una estancia'},
    'Kein Warmwasser oder Heizung aus': {
        "en": 'No hot water, or heating off', "tr": 'Sıcak su yok veya ısıtma kapalı',
        "es": 'Sin agua caliente o calefacción parada'},
    'Keine': {
        "en": 'None', "tr": 'Yok',
        "es": 'Ninguno'},
    'Keine bekannt': {
        "en": 'None known', "tr": 'Bilinen yok',
        "es": 'Ninguna conocida'},
    'Keine besonderen': {
        "en": 'Nothing particular', "tr": 'Özel bir şey yok',
        "es": 'Ninguna en particular'},
    'Keller': {
        "en": 'Cellar', "tr": 'Bodrum',
        "es": 'Sótano'},
    'Klassische Nullung / kein PE': {
        "en": 'Classic unearthed / no CPC', "tr": 'Klasik nötrleme / topraksız',
        "es": 'Neutralización clásica / sin PE'},
    'Kleiderschrank, 2 bis 3 Türen': {
        "en": 'Wardrobe, 2 to 3 doors', "tr": 'Gardırop, 2-3 kapılı',
        "es": 'Armario, 2 a 3 puertas'},
    'Klick, schwimmend': {
        "en": 'Click, floating', "tr": 'Tık, yüzer',
        "es": 'Clic, flotante'},
    'Klinker oder Naturstein': {
        "en": 'Brick or natural stone', "tr": 'Klinker veya doğal taş',
        "es": 'Ladrillo visto o piedra natural'},
    'Knaufzylinder': {
        "en": 'Thumbturn cylinder', "tr": 'Topuzlu göbek',
        "es": 'Bombín con pomo'},
    'Kommode, Nachttisch, Stuhl': {
        "en": 'Chest, bedside table, chair', "tr": 'Komodin, sehpa, sandalye',
        "es": 'Cómoda, mesilla, silla'},
    'Kondensat / Lüftungsverhalten': {
        "en": 'Condensation / ventilation habits', "tr": 'Yoğuşma / havalandırma alışkanlığı',
        "es": 'Condensación / hábitos de ventilación'},
    'Kunststoff': {
        "en": 'Plastic', "tr": 'Plastik',
        "es": 'Plástico'},
    'Kupfer': {
        "en": 'Copper', "tr": 'Bakır',
        "es": 'Cobre'},
    'Küche': {
        "en": 'Kitchen', "tr": 'Mutfak',
        "es": 'Cocina'},
    'Küchenarmatur': {
        "en": 'Kitchen tap', "tr": 'Mutfak armatürü',
        "es": 'Grifo de cocina'},
    'Küchenspüle': {
        "en": 'Kitchen sink', "tr": 'Mutfak eviyesi',
        "es": 'Fregadero'},
    'L-Form': {
        "en": 'L-shape', "tr": 'L şekli',
        "es": 'En L'},
    'Laminat, schwimmend': {
        "en": 'Laminate, floating', "tr": 'Laminat, yüzer',
        "es": 'Laminado, flotante'},
    'Laminat, werkseitig zugeschnitten': {
        "en": 'Laminate, cut to size at works', "tr": 'Laminat, fabrikada kesilmiş',
        "es": 'Laminado, cortado en fábrica'},
    'Lasiert, intakt': {
        "en": 'Stained, sound', "tr": 'Verniklenmiş, sağlam',
        "es": 'Lasurada, en buen estado'},
    'Leer': {
        "en": 'Empty', "tr": 'Boş',
        "es": 'Vacío'},
    'Leicht': {
        "en": 'Light', "tr": 'Hafif',
        "es": 'Ligera'},
    'Leichte Gebrauchsspuren': {
        "en": 'Light wear', "tr": 'Hafif kullanım izi',
        "es": 'Ligeras marcas de uso'},
    'Liegt vor': {
        "en": 'Already granted', "tr": 'Mevcut',
        "es": 'Ya concedido'},
    'Lose verlegt': {
        "en": 'Loose laid', "tr": 'Serbest serilmiş',
        "es": 'Colocado suelto'},
    'Luft': {
        "en": 'Air', "tr": 'Hava',
        "es": 'Aire'},
    'Lärche': {
        "en": 'Larch', "tr": 'Melez çamı',
        "es": 'Alerce'},
    'Manuell': {
        "en": 'Manual', "tr": 'Manuel',
        "es": 'Manual'},
    'Maschinell kehren': {
        "en": 'Machine sweeping', "tr": 'Makineyle süpürme',
        "es": 'Barrido mecánico'},
    'Massivholz, vor Ort anpassen': {
        "en": 'Solid timber, cut on site', "tr": 'Masif ahşap, yerinde uyarlama',
        "es": 'Madera maciza, ajuste in situ'},
    '1 bis 3 mm': {
        "en": '1 to 3 mm', "tr": '1 ila 3 mm',
        "es": 'De 1 a 3 mm'},
    '1,5 bis 2,5 m': {
        "en": '1.5 to 2.5 m', "tr": '1,5 ila 2,5 m',
        "es": 'De 1,5 a 2,5 m'},
    '100 bis 175 cm': {
        "en": '100 to 175 cm', "tr": '100 ila 175 cm',
        "es": 'De 100 a 175 cm'},
    '100 cm': {
        "en": '100 cm', "tr": '100 cm',
        "es": '100 cm'},
    '100 x 100': {
        "en": '100 x 100', "tr": '100 x 100',
        "es": '100 x 100'},
    '12 cm': {
        "en": '12 cm', "tr": '12 cm',
        "es": '12 cm'},
    '16 cm': {
        "en": '16 cm', "tr": '16 cm',
        "es": '16 cm'},
    '20 cm': {
        "en": '20 cm', "tr": '20 cm',
        "es": '20 cm'},
    '150 cm': {
        "en": '150 cm', "tr": '150 cm',
        "es": '150 cm'},
    '180 cm': {
        "en": '180 cm', "tr": '180 cm',
        "es": '180 cm'},
    '200 cm': {
        "en": '200 cm', "tr": '200 cm',
        "es": '200 cm'},
    '60 x 120': {
        "en": '60 x 120', "tr": '60 x 120',
        "es": '60 x 120'},
    '120 x 240 oder größer': {
        "en": '120 x 240 or larger', "tr": '120 x 240 veya daha büyük',
        "es": '120 x 240 o mayor'},
    '14-tägig in der Saison': {
        "en": 'Fortnightly in season', "tr": 'Sezonda iki haftada bir',
        "es": 'Quincenal en temporada'},
    '24-Stunden-Bereitschaft': {
        "en": '24-hour standby', "tr": '24 saat nöbet',
        "es": 'Disponibilidad 24 horas'},
    '3 bis 4 Geschosse': {
        "en": '3 to 4 storeys', "tr": '3 ila 4 kat',
        "es": 'De 3 a 4 plantas'},
    '3 bis 5 m': {
        "en": '3 to 5 m', "tr": '3 ila 5 m',
        "es": 'De 3 a 5 m'},
    '3x pro Woche': {
        "en": 'Three times a week', "tr": 'Haftada 3 kez',
        "es": 'Tres veces por semana'},
    '4 bis 6': {
        "en": '4 to 6', "tr": '4 ila 6',
        "es": 'De 4 a 6'},
    '5 bis 15 mm': {
        "en": '5 to 15 mm', "tr": '5 ila 15 mm',
        "es": 'De 5 a 15 mm'},
    '6 x 3 bis 8 x 4 m': {
        "en": '6 x 3 to 8 x 4 m', "tr": '6 x 3 ila 8 x 4 m',
        "es": 'De 6 x 3 a 8 x 4 m'},
    '60 bis 100 cm': {
        "en": '60 to 100 cm', "tr": '60 ila 100 cm',
        "es": 'De 60 a 100 cm'},
    '8 bis 15 m': {
        "en": '8 to 15 m', "tr": '8 ila 15 m',
        "es": 'De 8 a 15 m'},
    'Abblätternd': {
        "en": 'Flaking', "tr": 'Kabarmış',
        "es": 'Descascarillada'},
    'Abend oder Samstag': {
        "en": 'Evening or Saturday', "tr": 'Akşam veya cumartesi',
        "es": 'Tarde o sábado'},
    'Abend/Samstag': {
        "en": 'Evening / Saturday', "tr": 'Akşam/cumartesi',
        "es": 'Tarde/sábado'},
    'Abgesperrt': {
        "en": 'Deadlocked', "tr": 'Kilitli',
        "es": 'Cerrada con llave'},
    'Acryl mit Wannenträger': {
        "en": 'Acrylic with support tray', "tr": 'Küvet taşıyıcılı akrilik',
        "es": 'Acrílico con bastidor'},
    'Algen und Grünbelag': {
        "en": 'Algae and green growth', "tr": 'Yosun ve yeşil tabaka',
        "es": 'Algas y verdín'},
    'Alle Fugen ausfräsen': {
        "en": 'Rake out all joints', "tr": 'Tüm derzleri açmak',
        "es": 'Fresar todas las juntas'},
    'Altbau, Leim- oder Kalkfarbe': {
        "en": 'Period building, distemper or limewash', "tr": 'Eski yapı, tutkal veya kireç boya',
        "es": 'Edificio antiguo, temple o cal'},
    'Alte Papiertapete, mehrlagig': {
        "en": 'Old paper wallpaper, several layers', "tr": 'Eski kağıt duvar kağıdı, çok katlı',
        "es": 'Papel antiguo, varias capas'},
    'Alter Gussradiator': {
        "en": 'Old cast-iron radiator', "tr": 'Eski döküm radyatör',
        "es": 'Radiador antiguo de fundición'},
    'Alter Lack, mehrlagig': {
        "en": 'Old varnish, several layers', "tr": 'Eski vernik, çok katlı',
        "es": 'Barniz antiguo, varias capas'},
    'Alter Rasen vorhanden': {
        "en": 'Existing old lawn', "tr": 'Mevcut eski çim',
        "es": 'Césped viejo existente'},
    'Ameisen': {
        "en": 'Ants', "tr": 'Karınca',
        "es": 'Hormigas'},
    'An der Fassade': {
        "en": 'On the facade', "tr": 'Cephede',
        "es": 'En la fachada'},
    'Anschlussfuge Wand/Decke': {
        "en": 'Wall-to-ceiling joint', "tr": 'Duvar/tavan birleşim derzi',
        "es": 'Junta pared-techo'},
    'App- und wettergesteuert': {
        "en": 'App and weather controlled', "tr": 'Uygulama ve hava durumu kontrollü',
        "es": 'Control por app y meteorología'},
    'Auf Splitt und Platten': {
        "en": 'On grit and slabs', "tr": 'Mıcır ve plaka üzerine',
        "es": 'Sobre gravilla y losas'},
    'Aufputz': {
        "en": 'Surface-mounted', "tr": 'Sıva üstü',
        "es": 'De superficie'},
    'Aufputz / Kabelkanal': {
        "en": 'Surface / trunking', "tr": 'Sıva üstü / kablo kanalı',
        "es": 'De superficie / canaleta'},
    'Aufputz / Vorwand': {
        "en": 'Surface / stud wall', "tr": 'Sıva üstü / ön duvar',
        "es": 'De superficie / trasdosado'},
    'Aufsatzbecken': {
        "en": 'Countertop basin', "tr": 'Çanak lavabo',
        "es": 'Lavabo sobre encimera'},
    'Auftausalz': {
        "en": 'De-icing salt', "tr": 'Buz çözücü tuz',
        "es": 'Sal fundente'},
    'Aus der Fliese geschnitten': {
        "en": 'Cut from the tile', "tr": 'Fayanstan kesilmiş',
        "es": 'Cortado del azulejo'},
    'Außenbereich': {
        "en": 'Outdoors', "tr": 'Dış mekan',
        "es": 'Exterior'},
    'Bad oder Dusche': {
        "en": 'Bathroom or shower', "tr": 'Banyo veya duş',
        "es": 'Baño o ducha'},
    'Bad oder Küche': {
        "en": 'Bathroom or kitchen', "tr": 'Banyo veya mutfak',
        "es": 'Baño o cocina'},
    'Bangkirai': {
        "en": 'Bangkirai', "tr": 'Bangkirai',
        "es": 'Bangkirai'},
    'Bauendreinigung vor Übergabe': {
        "en": "Builders' clean before handover", "tr": 'Teslim öncesi inşaat temizliği',
        "es": 'Limpieza final antes de la entrega'},
    'Baustellenfläche, verdichtet': {
        "en": 'Compacted site ground', "tr": 'Sıkışmış şantiye zemini',
        "es": 'Terreno de obra compactado'},
    'Baustellengeräte': {
        "en": 'Site equipment', "tr": 'Şantiye ekipmanı',
        "es": 'Equipos de obra'},
    'Beengt, Stückfällung nötig': {
        "en": 'Confined, sectional felling needed', "tr": 'Dar alan, parçalı kesim gerekli',
        "es": 'Espacio reducido, tala por tramos'},
    'Beidseitig und Oberkante': {
        "en": 'Both sides and the top', "tr": 'İki taraf ve üst',
        "es": 'Ambos lados y la parte superior'},
    'Bereits beschichtet': {
        "en": 'Already coated', "tr": 'Halihazırda kaplı',
        "es": 'Ya revestido'},
    'Bestand bleibt': {
        "en": 'Existing stays', "tr": 'Mevcut kalıyor',
        "es": 'Se conserva lo existente'},
    'Bestand weiter nutzbar': {
        "en": 'Existing still usable', "tr": 'Mevcut kullanılabilir',
        "es": 'Lo existente sigue siendo utilizable'},
    'Bestandszarge bleibt, nur Türblatt': {
        "en": 'Existing frame stays, leaf only', "tr": 'Mevcut kasa kalır, sadece kanat',
        "es": 'Se conserva el marco, solo la hoja'},
    'Bestehende Fliesen': {
        "en": 'Existing tiles', "tr": 'Mevcut fayans',
        "es": 'Azulejos existentes'},
    'Bestehendes WDVS': {
        "en": 'Existing external insulation', "tr": 'Mevcut dış cephe yalıtımı',
        "es": 'SATE existente'},
    'Beton': {
        "en": 'Concrete', "tr": 'Beton',
        "es": 'Hormigón'},
    'Beton, alt': {
        "en": 'Concrete, old', "tr": 'Beton, eski',
        "es": 'Hormigón, antiguo'},
    'Beton, neu': {
        "en": 'Concrete, new', "tr": 'Beton, yeni',
        "es": 'Hormigón, nuevo'},
    'Betontreppe, roh': {
        "en": 'Concrete stairs, bare', "tr": 'Ham beton merdiven',
        "es": 'Escalera de hormigón, en bruto'},
    'Bettwanzen': {
        "en": 'Bedbugs', "tr": 'Tahtakurusu',
        "es": 'Chinches'},
    'Bewegungsmelder': {
        "en": 'Motion sensor', "tr": 'Hareket sensörü',
        "es": 'Detector de movimiento'},
    'Bis 1 mm': {
        "en": 'Up to 1 mm', "tr": "1 mm'ye kadar",
        "es": 'Hasta 1 mm'},
    'Bis 1,5 m': {
        "en": 'Up to 1.5 m', "tr": "1,5 m'ye kadar",
        "es": 'Hasta 1,5 m'},
    'Bis 10 m, Leiter oder Hubsteiger': {
        "en": 'Up to 10 m, ladder or platform', "tr": "10 m'ye kadar, merdiven veya platform",
        "es": 'Hasta 10 m, escalera o plataforma'},
    'Bis 100 cm': {
        "en": 'Up to 100 cm', "tr": "100 cm'ye kadar",
        "es": 'Hasta 100 cm'},
    'Bis 2 Geschosse': {
        "en": 'Up to 2 storeys', "tr": '2 kata kadar',
        "es": 'Hasta 2 plantas'},
    'Bis 3': {
        "en": 'Up to 3', "tr": "3'e kadar",
        "es": 'Hasta 3'},
    'Bis 3 m': {
        "en": 'Up to 3 m', "tr": "3 m'ye kadar",
        "es": 'Hasta 3 m'},
    'Bis 3 mm': {
        "en": 'Up to 3 mm', "tr": "3 mm'ye kadar",
        "es": 'Hasta 3 mm'},
    'Bis 5 mm': {
        "en": 'Up to 5 mm', "tr": "5 mm'ye kadar",
        "es": 'Hasta 5 mm'},
    'Bis 6 x 3 m': {
        "en": 'Up to 6 x 3 m', "tr": "6 x 3 m'ye kadar",
        "es": 'Hasta 6 x 3 m'},
    'Bis 60 cm': {
        "en": 'Up to 60 cm', "tr": "60 cm'ye kadar",
        "es": 'Hasta 60 cm'},
    'Bis 8 m': {
        "en": 'Up to 8 m', "tr": "8 m'ye kadar",
        "es": 'Hasta 8 m'},
    'Blei': {
        "en": 'Lead', "tr": 'Kurşun',
        "es": 'Plomo'},
    'Boden': {
        "en": 'Floor', "tr": 'Zemin',
        "es": 'Suelo'},
    'Bodendecker': {
        "en": 'Ground cover', "tr": 'Yer örtücü',
        "es": 'Tapizantes'},
    'Brennwertgerät': {
        "en": 'Condensing boiler', "tr": 'Yoğuşmalı cihaz',
        "es": 'Caldera de condensación'},
    'Brunnen': {
        "en": 'Well', "tr": 'Kuyu',
        "es": 'Pozo'},
    'Böden, Bad, Küche, Staubflächen': {
        "en": 'Floors, bathroom, kitchen, dusting', "tr": 'Zeminler, banyo, mutfak, toz alma',
        "es": 'Suelos, baño, cocina, superficies'},
    'Bücher oder Geschirr': {
        "en": 'Books or crockery', "tr": 'Kitap veya tabak',
        "es": 'Libros o vajilla'},
    'Bürogeräte': {
        "en": 'Office equipment', "tr": 'Ofis cihazları',
        "es": 'Equipos de oficina'},
    'Carport oder Gartenhaus': {
        "en": 'Carport or garden shed', "tr": 'Otopark sundurması veya bahçe evi',
        "es": 'Cochera o caseta de jardín'},
    'Dachboden': {
        "en": 'Loft', "tr": 'Çatı arası',
        "es": 'Buhardilla'},
    'Dachfenster': {
        "en": 'Roof window', "tr": 'Çatı penceresi',
        "es": 'Ventana de tejado'},
    'Dachsparren oder Balkonplatte': {
        "en": 'Rafters or balcony slab', "tr": 'Çatı merteği veya balkon plağı',
        "es": 'Cabios o losa de balcón'},
    'Datenbank mit Historie': {
        "en": 'Database with history', "tr": 'Geçmişli veritabanı',
        "es": 'Base de datos con histórico'},
    'Deckenleuchte': {
        "en": 'Ceiling light', "tr": 'Tavan armatürü',
        "es": 'Plafón'},
    'Dekoration': {
        "en": 'Decorative items', "tr": 'Dekorasyon',
        "es": 'Decoración'},
    'Dekorspachtel / Beton-Optik': {
        "en": 'Decorative skim / concrete look', "tr": 'Dekoratif alçı / beton görünüm',
        "es": 'Microcemento / efecto hormigón'},
    'Diagonal': {
        "en": 'Diagonal', "tr": 'Diyagonal',
        "es": 'En diagonal'},
    'Dickbett': {
        "en": 'Thick-bed', "tr": 'Kalın yatak',
        "es": 'Capa gruesa'},
    'Dickbett, Mörtelbett 15-40 mm': {
        "en": 'Thick-bed, 15-40 mm mortar', "tr": 'Kalın yatak, 15-40 mm harç',
        "es": 'Capa gruesa, mortero de 15-40 mm'},
    'Dimmer': {
        "en": 'Dimmer', "tr": 'Dimmer',
        "es": 'Regulador'},
    'Drainmörtel, gebunden': {
        "en": 'Drainage mortar, bonded', "tr": 'Drenaj harcı, bağlı',
        "es": 'Mortero drenante, adherido'},
    'Drehrahmen für Türen': {
        "en": 'Hinged frame for doors', "tr": 'Kapılar için menteşeli çerçeve',
        "es": 'Marco abatible para puertas'},
    'Drückerplatte oder Gestänge': {
        "en": 'Flush plate or linkage', "tr": 'Basma plakası veya mekanizma',
        "es": 'Pulsador o varillaje'},
    'Dusche oder Wanne, Aufputz': {
        "en": 'Shower or bath, surface-mounted', "tr": 'Duş veya küvet, sıva üstü',
        "es": 'Ducha o bañera, de superficie'},
    'Dusche oder Wanne, Unterputz': {
        "en": 'Shower or bath, concealed', "tr": 'Duş veya küvet, ankastre',
        "es": 'Ducha o bañera, empotrado'},
    'Dusche/Wanne': {
        "en": 'Shower / bath', "tr": 'Duş/küvet',
        "es": 'Ducha/bañera'},
    'Dünnbett': {
        "en": 'Thin-bed', "tr": 'İnce yatak',
        "es": 'Capa fina'},
    'Dünnbett, Kleber sichtbar': {
        "en": 'Thin-bed, adhesive visible', "tr": 'İnce yatak, yapıştırıcı görünür',
        "es": 'Capa fina, adhesivo visible'},
    'EPS': {
        "en": 'EPS', "tr": 'EPS',
        "es": 'EPS'},
    'Eckeinstieg': {
        "en": 'Corner entry', "tr": 'Köşe giriş',
        "es": 'Entrada en esquina'},
    'Ein Raum': {
        "en": 'One room', "tr": 'Bir oda',
        "es": 'Una estancia'},
    'Eine Anlage': {
        "en": 'One facility', "tr": 'Bir tesis',
        "es": 'Una instalación'},
    'Einfamilienhaus': {
        "en": 'Detached house', "tr": 'Müstakil ev',
        "es": 'Vivienda unifamiliar'},
    'Einmal': {
        "en": 'Once', "tr": 'Bir kez',
        "es": 'Una mano'},
    'Einmalig': {
        "en": 'One-off', "tr": 'Tek seferlik',
        "es": 'Puntual'},
    'Einzeilig': {
        "en": 'Single run', "tr": 'Tek sıra',
        "es": 'En línea'},
    'Elektrisch': {
        "en": 'Electric', "tr": 'Elektrikli',
        "es": 'Eléctrico'},
    'Erdplanum vorhanden': {
        "en": 'Formation level ready', "tr": 'Zemin kotu hazır',
        "es": 'Explanada preparada'},
    'Erdverlegt (Garage separat)': {
        "en": 'Buried (garage separate)', "tr": 'Yeraltı (garaj ayrı)',
        "es": 'Enterrado (garaje aparte)'},
    'Estrich': {
        "en": 'Screed', "tr": 'Şap',
        "es": 'Solera'},
    'Estrich oder Betonboden': {
        "en": 'Screed or concrete floor', "tr": 'Şap veya beton zemin',
        "es": 'Solera o suelo de hormigón'},
    'Estrich, alt aber eben': {
        "en": 'Screed, old but level', "tr": 'Şap, eski ama düz',
        "es": 'Solera, antigua pero plana'},
    'Estrich, neu': {
        "en": 'Screed, new', "tr": 'Şap, yeni',
        "es": 'Solera, nueva'},
    'FI fällt': {
        "en": 'RCD trips', "tr": 'Kaçak akım rölesi atıyor',
        "es": 'Salta el diferencial'},
    'Feinreinigung, bezugsfertig': {
        "en": 'Fine clean, ready to occupy', "tr": 'İnce temizlik, taşınmaya hazır',
        "es": 'Limpieza fina, listo para entrar'},
    'Fertigsockel': {
        "en": 'Ready-made skirting', "tr": 'Hazır süpürgelik',
        "es": 'Rodapié prefabricado'},
    'Filter und Pumpe': {
        "en": 'Filter and pump', "tr": 'Filtre ve pompa',
        "es": 'Filtro y bomba'},
    'Flachheizkörper': {
        "en": 'Panel radiator', "tr": 'Panel radyatör',
        "es": 'Radiador de panel'},
    'Flackern': {
        "en": 'Flickering', "tr": 'Titreme',
        "es": 'Parpadeo'},
    'Frei geräumt': {
        "en": 'Cleared', "tr": 'Boşaltılmış',
        "es": 'Despejado'},
    'Freier Fallraum': {
        "en": 'Clear felling space', "tr": 'Serbest devrilme alanı',
        "es": 'Espacio libre de caída'},
    'Freies Gefälle': {
        "en": 'Free fall to ground', "tr": 'Serbest eğim',
        "es": 'Vertido libre por gravedad'},
    'Freistehend': {
        "en": 'Freestanding', "tr": 'Ayaklı',
        "es": 'Exenta'},
    'Früh oder abends': {
        "en": 'Early or late', "tr": 'Sabah erken veya akşam',
        "es": 'A primera o última hora'},
    'Funk, herstellergebunden': {
        "en": 'Radio, manufacturer-tied', "tr": 'Kablosuz, üreticiye bağlı',
        "es": 'Radio, ligado al fabricante'},
    'Furnier oder roh': {
        "en": 'Veneer or bare', "tr": 'Kaplama veya ham',
        "es": 'Chapa o en bruto'},
    'Fußweg oder Terrasse': {
        "en": 'Footpath or terrace', "tr": 'Yaya yolu veya teras',
        "es": 'Acera o terraza'},
    'Füllventil': {
        "en": 'Fill valve', "tr": 'Dolum valfi',
        "es": 'Válvula de llenado'},
    # ── Wave C: Montage, Küche, Tischler, Fenster, Glaser ───────────────
    # Titles, questions, answers, quote lines and notes of this family in one
    # block (translate() searches every table, so the kind does not matter).
    'Vorbaurollladen (Rollbalken) nachrüsten, elektrisch': {
        "en": 'Retrofit an external roller shutter (electric)', "tr": 'Dış panjur ekleme (elektrikli)',
        "es": 'Añadir persiana exterior (eléctrica)'},
    'Rollladen (Rollbalken) reparieren oder Gurt tauschen': {
        "en": 'Repair a roller shutter or replace the strap', "tr": 'Panjur onarımı veya kayış değişimi',
        "es": 'Reparar persiana o cambiar la cinta'},
    'Anzahl Markisen': {
        "en": 'Number of awnings', "tr": 'Tente sayısı',
        "es": 'Número de toldos'},
    'Anzahl Scheiben': {
        "en": 'Number of panes', "tr": 'Cam sayısı',
        "es": 'Número de cristales'},
    'Fenstergröße': {
        "en": 'Window size', "tr": 'Pencere boyutu',
        "es": 'Tamaño de la ventana'},
    'Klein, bis ca. 1 m² (z. B. Keller- oder Badfenster)': {
        "en": 'Small, up to about 1 m² (e.g. cellar or bathroom window)',
        "tr": 'Küçük, yaklaşık 1 m²’ye kadar (ör. bodrum veya banyo penceresi)',
        "es": 'Pequeña, hasta aprox. 1 m² (p. ej. ventana de sótano o baño)'},
    'Standard, ca. 1,2 × 1,3 m': {
        "en": 'Standard, about 1.2 × 1.3 m', "tr": 'Standart, yaklaşık 1,2 × 1,3 m',
        "es": 'Estándar, aprox. 1,2 × 1,3 m'},
    'Groß oder Balkontür, über 2 m²': {
        "en": 'Large or balcony door, over 2 m²', "tr": 'Büyük veya balkon kapısı, 2 m² üzeri',
        "es": 'Grande o puerta de balcón, más de 2 m²'},
    'Rahmenmaterial': {
        "en": 'Frame material', "tr": 'Kasa malzemesi',
        "es": 'Material del marco'},
    'Holz-Alu': {
        "en": 'Wood-aluminium', "tr": 'Ahşap-alüminyum',
        "es": 'Madera-aluminio'},
    'Aluminium': {
        "en": 'Aluminium', "tr": 'Alüminyum',
        "es": 'Aluminio'},
    'Verglasung': {
        "en": 'Glazing', "tr": 'Camlama',
        "es": 'Acristalamiento'},
    '3-fach (Standard bei neuen Fenstern)': {
        "en": 'Triple (standard for new windows)', "tr": 'Üçlü (yeni pencerelerde standart)',
        "es": 'Triple (estándar en ventanas nuevas)'},
    '2-fach': {
        "en": 'Double', "tr": 'Çift',
        "es": 'Doble'},
    'Neue Fensterbänke innen und außen': {
        "en": 'New sills inside and outside', "tr": 'İç ve dış yeni denizlik',
        "es": 'Alféizares nuevos interior y exterior'},
    'Altes Kastenfenster (zwei Flügelebenen)': {
        "en": 'Old box-type window (two sash layers)', "tr": 'Eski çift kanatlı kutu pencere (iki kanat katmanı)',
        "es": 'Ventana antigua de cajón (dos hojas)'},
    'Antrieb': {
        "en": 'Drive', "tr": 'Tahrik',
        "es": 'Accionamiento'},
    'Elektrisch mit Motor': {
        "en": 'Electric with motor', "tr": 'Motorlu, elektrikli',
        "es": 'Eléctrico con motor'},
    'Gurt oder Kurbel, ohne Motor': {
        "en": 'Strap or crank, no motor', "tr": 'Kayış veya kol, motorsuz',
        "es": 'Cinta o manivela, sin motor'},
    'Panzer': {
        "en": 'Slat curtain', "tr": 'Panjur lameli',
        "es": 'Lamas'},
    'Öffnung': {
        "en": 'Opening', "tr": 'Açıklık',
        "es": 'Hueco'},
    'Fenster bis ca. 1,6 m²': {
        "en": 'Window up to about 1.6 m²', "tr": 'Yaklaşık 1,6 m²’ye kadar pencere',
        "es": 'Ventana hasta aprox. 1,6 m²'},
    'Balkon- oder Terrassentür': {
        "en": 'Balcony or patio door', "tr": 'Balkon veya teras kapısı',
        "es": 'Puerta de balcón o terraza'},
    'Scheibengröße': {
        "en": 'Pane size', "tr": 'Cam boyutu',
        "es": 'Tamaño del cristal'},
    'Bis ca. 0,6 m²': {
        "en": 'Up to about 0.6 m²', "tr": 'Yaklaşık 0,6 m²’ye kadar',
        "es": 'Hasta aprox. 0,6 m²'},
    'Ca. 1,2 m²': {
        "en": 'About 1.2 m²', "tr": 'Yaklaşık 1,2 m²',
        "es": 'Aprox. 1,2 m²'},
    'Über 2 m²': {
        "en": 'Over 2 m²', "tr": '2 m² üzeri',
        "es": 'Más de 2 m²'},
    'Glasaufbau': {
        "en": 'Glass build-up', "tr": 'Cam yapısı',
        "es": 'Composición del vidrio'},
    '2-fach Isolierglas': {
        "en": 'Double glazing', "tr": 'Çift ısıcam',
        "es": 'Doble acristalamiento'},
    '3-fach Isolierglas': {
        "en": 'Triple glazing', "tr": 'Üçlü ısıcam',
        "es": 'Triple acristalamiento'},
    'Arbeitsbühne oder Gerüst nötig': {
        "en": 'Platform or scaffold needed', "tr": 'Çalışma platformu veya iskele gerekli',
        "es": 'Se necesita plataforma o andamio'},
    'Schränke kommen': {
        "en": 'Cabinets arrive', "tr": 'Dolaplar nasıl geliyor',
        "es": 'Los muebles llegan'},
    'Als Bausatz, müssen aufgebaut werden': {
        "en": 'Flat-packed, need assembling', "tr": 'Demonte, kurulması gerekiyor',
        "es": 'Desmontados, hay que montarlos'},
    'Fertig montiert': {
        "en": 'Ready assembled', "tr": 'Monte edilmiş',
        "es": 'Ya montados'},
    'Fensterelement (3-fach verglast)': {
        "en": 'Window unit (triple glazed)', "tr": 'Pencere elemanı (üçlü cam)',
        "es": 'Unidad de ventana (triple acristalamiento)'},
    'Fensterbank innen und außen': {
        "en": 'Window sills inside and outside', "tr": 'İç ve dış denizlik',
        "es": 'Alféizares interior y exterior'},
    'Vorbaurollladen (Kasten, Panzer, Antrieb)': {
        "en": 'External roller shutter (box, curtain, drive)', "tr": 'Dış panjur (kutu, lamel, tahrik)',
        "es": 'Persiana exterior (cajón, lamas, accionamiento)'},
    'Führungsschienen und Kasten montieren': {
        "en": 'Fit the guide rails and box', "tr": 'Kılavuz rayları ve kutuyu monte etme',
        "es": 'Montar las guías y el cajón'},
    'Motor anschließen und Endlagen einstellen': {
        "en": 'Connect the motor and set the end positions', "tr": 'Motoru bağlama ve son konumları ayarlama',
        "es": 'Conectar el motor y ajustar los finales de carrera'},
    'Konsolen setzen und montieren (zwei Monteure)': {
        "en": 'Fit and mount the brackets (two fitters)', "tr": 'Konsolları takıp monte etme (iki montajcı)',
        "es": 'Colocar y montar los soportes (dos montadores)'},
    'Motor anschließen und einstellen': {
        "en": 'Connect and set up the motor', "tr": 'Motoru bağlama ve ayarlama',
        "es": 'Conectar y ajustar el motor'},
    'Isolierglas nach Maß inkl. Zuschnitt': {
        "en": 'Made-to-measure insulating glass incl. cutting', "tr": 'Kesim dahil ölçüye göre ısıcam',
        "es": 'Vidrio aislante a medida, corte incluido'},
    'Bohren, dübeln, ausrichten (zwei Monteure)': {
        "en": 'Drill, plug, align (two fitters)', "tr": 'Delme, dübelleme, hizalama (iki montajcı)',
        "es": 'Taladrar, tacar, alinear (dos montadores)'},
    'Markise in der gewählten Ausführung': {
        "en": 'Awning in the chosen version', "tr": 'Seçilen modelde tente',
        "es": 'Toldo en la versión elegida'},
    'Alte Küche abbauen': {
        "en": 'Take out the old kitchen', "tr": 'Eski mutfağı sökme',
        "es": 'Desmontar la cocina antigua'},
    'Korpusse aus dem Bausatz aufbauen': {
        "en": 'Assemble the flat-pack carcasses', "tr": 'Demonte gövdeleri kurma',
        "es": 'Montar los módulos desde el kit'},
    'Ausbau und Entsorgung der alten Bauteile sind enthalten.': {
        "en": 'Removal and disposal of the old parts are included.',
        "tr": 'Eski parçaların sökülmesi ve bertarafı dahildir.',
        "es": 'Se incluyen el desmontaje y la eliminación de las piezas antiguas.'},
    'Der Motor wird an einen vorhandenen, abgesicherten Stromanschluss an geeigneter Stelle angeschlossen. Ein neuer fester 230-V-Anschluss ist Arbeit einer Elektrofachkraft und nicht enthalten.': {
        "en": 'The motor is connected to an existing, fused power point in a suitable place. A new fixed 230 V connection is work for a qualified electrician and is not included.',
        "tr": 'Motor, uygun bir yerdeki mevcut ve sigortalı bir elektrik bağlantısına bağlanır. Yeni bir sabit 230 V bağlantısı yetkili bir elektrikçinin işidir ve dahil değildir.',
        "es": 'El motor se conecta a una toma eléctrica existente y protegida en un lugar adecuado. Una nueva conexión fija de 230 V es trabajo de un electricista cualificado y no está incluida.'},
    'Der Anschluss von Elektroherd oder Kochfeld an den Drehstromanschluss (400 V) ist Arbeit einer Elektrofachkraft und nicht enthalten.': {
        "en": 'Connecting an electric cooker or hob to the three-phase supply (400 V) is work for a qualified electrician and is not included.',
        "tr": 'Elektrikli ocağın veya ocak tablasının üç fazlı bağlantıya (400 V) bağlanması yetkili bir elektrikçinin işidir ve dahil değildir.',
        "es": 'La conexión de la cocina eléctrica o la placa a la toma trifásica (400 V) es trabajo de un electricista cualificado y no está incluida.'},
}


# ── Quote line descriptions ─────────────────────────────────────────────
#
# What the customer reads on the quote and the invoice.

QUOTE_LINES: dict[str, dict[str, str]] = {
    # Wave B: the night call-out fee and the per-piece disposal lines.
    'Notdienst-Anfahrt': {
        "en": 'Emergency call-out fee', "tr": 'Acil servis gidiş ücreti',
        "es": 'Tarifa de desplazamiento de urgencia'},
    'Entsorgung Altfenster': {
        "en": 'Disposal of the old window', "tr": 'Eski pencerenin bertarafı',
        "es": 'Eliminación de la ventana antigua'},
    'Entsorgung Altglas': {
        "en": 'Disposal of the old glass', "tr": 'Eski camın bertarafı',
        "es": 'Eliminación del vidrio antiguo'},
    'Entsorgung Alttür und Zarge': {
        "en": 'Disposal of the old door and frame', "tr": 'Eski kapı ve kasanın bertarafı',
        "es": 'Eliminación de la puerta y el marco antiguos'},
    'Entsorgung Alttür': {
        "en": 'Disposal of the old door', "tr": 'Eski kapının bertarafı',
        "es": 'Eliminación de la puerta antigua'},
    'Abholung und Rücklieferung (Werkstatt)': {
        "en": 'Collection and return delivery (workshop)', "tr": 'Teslim alma ve geri teslim (atölye)',
        "es": 'Recogida y devolución (taller)'},
    'Absicherung (LS) im Verteiler': {
        "en": 'Circuit breaker (MCB) in the distribution board', "tr": 'Dağıtım panosunda otomatik sigorta',
        "es": 'Magnetotérmico en el cuadro eléctrico'},
    'FI-Schutzschalter Typ A EV bzw. Typ B': {
        "en": 'RCD type A EV or type B', "tr": 'Kaçak akım rölesi Tip A EV veya Tip B',
        "es": 'Interruptor diferencial tipo A EV o tipo B'},
    'Riss öffnen und entstauben': {
        "en": 'Open out and dust off the crack', "tr": 'Çatlağı açıp tozunu alma',
        "es": 'Abrir la fisura y desempolvar'},
    'Rohinstallation Wasser/Abwasser': {
        "en": 'First-fix water and waste', "tr": 'Su/atık su kaba tesisat',
        "es": 'Instalación en bruto de agua y desagüe'},
    'Rohr reparieren, Dichtheitsprüfung': {
        "en": 'Repair the pipe, pressure test', "tr": 'Boru onarımı, sızdırmazlık testi',
        "es": 'Reparar la tubería y probar estanqueidad'},
    'Rohr verlegen und pressen': {
        "en": 'Lay and press the pipe', "tr": 'Boru döşeme ve presleme',
        "es": 'Tender y prensar la tubería'},
    'Rohr, Vlies und Filterkies einbringen': {
        "en": 'Place pipe, fleece and filter gravel', "tr": 'Boru, keçe ve filtre çakılı serme',
        "es": 'Colocar tubo, geotextil y grava filtrante'},
    'Rohre und Regner setzen': {
        "en": 'Set the pipes and sprinklers', "tr": 'Boru ve fıskiyeleri yerleştirme',
        "es": 'Colocar tuberías y aspersores'},
    'Rohrmaterial, Fittings': {
        "en": 'Pipework and fittings', "tr": 'Boru malzemesi, fitings',
        "es": 'Tubería y accesorios'},
    'Rohrspirale einsetzen': {
        "en": 'Run the drain auger', "tr": 'Kanal spiralini kullanma',
        "es": 'Introducir la sonda de desatasco'},
    'Räumen und tragen': {
        "en": 'Clear and carry', "tr": 'Boşaltma ve taşıma',
        "es": 'Vaciar y transportar'},
    'Räumen über die Saison': {
        "en": 'Clearing through the season', "tr": 'Sezon boyunca temizleme',
        "es": 'Retirada durante la temporada'},
    'Saat ausbringen und walzen': {
        "en": 'Sow and roll', "tr": 'Tohum atma ve silindirleme',
        "es": 'Sembrar y rodillar'},
    'Sanitärobjekte und Armaturen': {
        "en": 'Sanitaryware and taps', "tr": 'Vitrifiye ve armatürler',
        "es": 'Sanitarios y grifería'},
    'Sanitärobjekte, Armaturen, Heizkörper': {
        "en": 'Sanitaryware, taps, radiator', "tr": 'Vitrifiye, armatür, radyatör',
        "es": 'Sanitarios, grifería y radiador'},
    'Sanitärsilikon und Vorlegeband': {
        "en": 'Sanitary silicone and backing strip', "tr": 'Saniter silikon ve fitil bandı',
        "es": 'Silicona sanitaria y cinta de respaldo'},
    'Schalter, Steckdosen, Auslässe': {
        "en": 'Switches, sockets, outlets', "tr": 'Anahtar, priz, çıkışlar',
        "es": 'Interruptores, enchufes, salidas'},
    'Schimmelentferner, Sperrgrund, Farbe': {
        "en": 'Mould remover, blocking primer, paint', "tr": 'Küf temizleyici, izolasyon astarı, boya',
        "es": 'Antimoho, imprimación bloqueante, pintura'},
    'Schleifen und ausbessern': {
        "en": 'Sand and make good', "tr": 'Zımpara ve onarım',
        "es": 'Lijar y repasar'},
    'Schleifen und entstauben': {
        "en": 'Sand and dust off', "tr": 'Zımpara ve tozunu alma',
        "es": 'Lijar y desempolvar'},
    'Schleifen und versiegeln': {
        "en": 'Sand and seal', "tr": 'Zımpara ve vernik',
        "es": 'Acuchillar y barnizar'},
    'Schlitz fräsen': {
        "en": 'Cut the chase', "tr": 'Kanal frezeleme',
        "es": 'Fresar la roza'},
    'Schlitz verschließen': {
        "en": 'Make good the chase', "tr": 'Kanalı kapatma',
        "es": 'Cerrar la roza'},
    'Schlitze stemmen': {
        "en": 'Cut the chases', "tr": 'Kanal kırma',
        "es": 'Abrir las rozas'},
    'Schlitze und Dosen': {
        "en": 'Chases and back boxes', "tr": 'Kanallar ve kutular',
        "es": 'Rozas y cajas'},
    'Schlitze verschließen': {
        "en": 'Make good the chases', "tr": 'Kanalları kapatma',
        "es": 'Cerrar las rozas'},
    'Schnittgut aufnehmen': {
        "en": 'Collect the clippings', "tr": 'Kesilen otları toplama',
        "es": 'Recoger los restos de siega'},
    'Sichtprüfung': {
        "en": 'Visual inspection', "tr": 'Gözle muayene',
        "es": 'Inspección visual'},
    'Sockel, Laibungen und Anschlüsse': {
        "en": 'Plinth, reveals and junctions', "tr": 'Sokle, söve ve birleşimler',
        "es": 'Zócalo, mochetas y encuentros'},
    'Sockelleisten demontieren': {
        "en": 'Remove the skirting', "tr": 'Süpürgelikleri sökme',
        "es": 'Retirar los rodapiés'},
    'Sockelleisten montieren': {
        "en": 'Fit the skirting', "tr": 'Süpürgelik montajı',
        "es": 'Colocar los rodapiés'},
    'Spachtelmasse und Grundierung': {
        "en": 'Filler and primer', "tr": 'Macun ve astar',
        "es": 'Masilla e imprimación'},
    'Spachtelmasse, Fein- und Grundierung': {
        "en": 'Filler, fine coat and primer', "tr": 'Macun, ince kat ve astar',
        "es": 'Masilla, capa fina e imprimación'},
    'Spachteln Q2': {
        "en": 'Filling to Q2', "tr": 'Q2 macun',
        "es": 'Enlucido Q2'},
    'Sperrgrund und Neuanstrich': {
        "en": 'Blocking primer and repaint', "tr": 'İzolasyon astarı ve yeni boya',
        "es": 'Imprimación bloqueante y repintado'},
    'Splittbettung': {
        "en": 'Grit bedding', "tr": 'Mıcır yataklama',
        "es": 'Cama de gravilla'},
    'Spülventil/Füllventil tauschen': {
        "en": 'Replace flush or fill valve', "tr": 'Boşaltma/dolum valfi değişimi',
        "es": 'Sustituir válvula de descarga o llenado'},
    'Steinplatte nach Maß': {
        "en": 'Made-to-measure stone slab', "tr": 'Ölçüye göre taş plaka',
        "es": 'Losa de piedra a medida'},
    'Streuen über die Saison': {
        "en": 'Gritting through the season', "tr": 'Sezon boyunca serpme',
        "es": 'Esparcido durante la temporada'},
    'Stufen setzen und ausrichten': {
        "en": 'Set and align the steps', "tr": 'Basamakları yerleştirip hizalama',
        "es": 'Colocar y alinear los peldaños'},
    'Sturz einbauen': {
        "en": 'Install the lintel', "tr": 'Lento yerleştirme',
        "es": 'Colocar el dintel'},
    'Ständerwerk stellen': {
        "en": 'Erect the studwork', "tr": 'Profil iskeleti kurma',
        "es": 'Levantar la estructura de perfiles'},
    'Substrat und Dünger': {
        "en": 'Substrate and fertiliser', "tr": 'Harç ve gübre',
        "es": 'Sustrato y abono'},
    'System konfigurieren': {
        "en": 'Configure the system', "tr": 'Sistemi yapılandırma',
        "es": 'Configurar el sistema'},
    'Tapete ansetzen und verlegen': {
        "en": 'Set out and hang the paper', "tr": 'Duvar kağıdını yerleştirip kaplama',
        "es": 'Replantear y colocar el papel'},
    'Tapete lösen und abziehen': {
        "en": 'Soak and strip the paper', "tr": 'Duvar kağıdını ıslatıp sökme',
        "es": 'Reblandecer y retirar el papel'},
    'Teppich zuschneiden und verlegen': {
        "en": 'Cut and lay the carpet', "tr": 'Halıyı kesip döşeme',
        "es": 'Cortar y colocar la moqueta'},
    'Tiefengrund': {
        "en": 'Penetrating primer', "tr": 'Derin astar',
        "es": 'Imprimación penetrante'},
    'Transport': {
        "en": 'Transport', "tr": 'Nakliye',
        "es": 'Transporte'},
    'Trittschalldämmung verlegen': {
        "en": 'Lay the acoustic underlay', "tr": 'Darbe sesi yalıtımı döşeme',
        "es": 'Colocar el aislamiento acústico'},
    'Tür zerstörungsfrei öffnen': {
        "en": 'Open the door without damage', "tr": 'Kapıyı hasarsız açma',
        "es": 'Abrir la puerta sin daños'},
    'Türblatt und Zarge': {
        "en": 'Door leaf and frame', "tr": 'Kapı kanadı ve kasa',
        "es": 'Hoja y marco de puerta'},
    'Untergrund herstellen': {
        "en": 'Form the base', "tr": 'Zemin oluşturma',
        "es": 'Ejecutar la base'},
    'Untergrund nacharbeiten': {
        "en": 'Make good the substrate', "tr": 'Zemini düzeltme',
        "es": 'Repasar el soporte'},
    'Untergrund prüfen und nivellieren': {
        "en": 'Check and level the substrate', "tr": 'Zemini kontrol edip tesviye etme',
        "es": 'Comprobar y nivelar el soporte'},
    'Untergrund prüfen und vorbereiten': {
        "en": 'Check and prepare the substrate', "tr": 'Zemini kontrol edip hazırlama',
        "es": 'Comprobar y preparar el soporte'},
    'Untergrund reinigen und grundieren': {
        "en": 'Clean and prime the substrate', "tr": 'Zemini temizleyip astarlama',
        "es": 'Limpiar e imprimar el soporte'},
    'Untergrund spachteln': {
        "en": 'Fill the substrate', "tr": 'Zemini macunlama',
        "es": 'Enlucir el soporte'},
    'Untergrund und Gefälle prüfen': {
        "en": 'Check substrate and fall', "tr": 'Zemin ve eğim kontrolü',
        "es": 'Comprobar soporte y pendiente'},
    'Untergrund vorbereiten': {
        "en": 'Prepare the substrate', "tr": 'Zemini hazırlama',
        "es": 'Preparar el soporte'},
    'Untergrund vorbereiten und grundieren': {
        "en": 'Prepare and prime the substrate', "tr": 'Zemini hazırlayıp astarlama',
        "es": 'Preparar e imprimar el soporte'},
    'Unterkonstruktion montieren': {
        "en": 'Fit the sub-structure', "tr": 'Alt konstrüksiyon montajı',
        "es": 'Montar la subestructura'},
    'Unterkonstruktion setzen und ausrichten': {
        "en": 'Set and align the sub-structure', "tr": 'Alt konstrüksiyonu kurup hizalama',
        "es": 'Colocar y nivelar la subestructura'},
    'Unterschränke stellen und ausrichten': {
        "en": 'Set and align the base units', "tr": 'Alt dolapları yerleştirip hizalama',
        "es": 'Colocar y nivelar los muebles bajos'},
    'Unterspannbahn': {
        "en": 'Roofing underlay', "tr": 'Çatı altı membran',
        "es": 'Lámina bajo cubierta'},
    'Verbundabdichtung': {
        "en": 'Tanking membrane', "tr": 'Kompozit su yalıtımı',
        "es": 'Impermeabilización bajo alicatado'},
    'Verdrahten und anschließen': {
        "en": 'Wire and connect', "tr": 'Kablolama ve bağlantı',
        "es": 'Cablear y conectar'},
    'Verfugen': {
        "en": 'Grouting', "tr": 'Derzleme',
        "es": 'Rejuntado'},
    'Verfugen und Silikon': {
        "en": 'Grouting and silicone', "tr": 'Derzleme ve silikon',
        "es": 'Rejuntado y silicona'},
    'Verfugen, Randfugen elastisch': {
        "en": 'Grouting, flexible perimeter joints', "tr": 'Derzleme, elastik kenar derzleri',
        "es": 'Rejuntado, juntas perimetrales elásticas'},
    'Verglasen und verklotzen': {
        "en": 'Glaze and pack', "tr": 'Camlama ve takozlama',
        "es": 'Acristalar y calzar'},
    'Verladen': {
        "en": 'Loading', "tr": 'Yükleme',
        "es": 'Carga'},
    'Verlegen im Kombiverfahren mit Nivelliersystem': {
        "en": 'Lay by buttering-floating with a levelling system', "tr": 'Tesviye sistemiyle kombine döşeme',
        "es": 'Colocar por doble encolado con sistema nivelador'},
    'Verlegeplan und Einmessen': {
        "en": 'Setting-out plan and measuring', "tr": 'Döşeme planı ve ölçüm',
        "es": 'Plano de replanteo y mediciones'},
    'Verputzen beidseitig': {
        "en": 'Render both sides', "tr": 'İki yüzü sıvama',
        "es": 'Revocar por ambas caras'},
    'Versetzen und verfugen': {
        "en": 'Set and grout', "tr": 'Yerleştirme ve derzleme',
        "es": 'Colocar y rejuntar'},
    'Verteiler neu': {
        "en": 'New consumer unit', "tr": 'Yeni pano',
        "es": 'Cuadro nuevo'},
    'Vertikutieren': {
        "en": 'Scarifying', "tr": 'Havalandırma',
        "es": 'Escarificado'},
    'Vlies und Mulchschicht': {
        "en": 'Fleece and mulch layer', "tr": 'Keçe ve malç tabakası',
        "es": 'Geotextil y capa de mantillo'},
    'Vlies- bzw. Designtapete': {
        "en": 'Fleece or designer wallpaper', "tr": 'Flizelin veya desenli duvar kağıdı',
        "es": 'Papel tejido o de diseño'},
    'WC montieren und anschließen': {
        "en": 'Fit and connect the WC', "tr": 'Klozeti monte edip bağlama',
        "es": 'Montar y conectar el inodoro'},
    'Wallbox montieren und anschließen': {
        "en": 'Fit and connect the wallbox', "tr": 'Wallbox montaj ve bağlantısı',
        "es": 'Montar y conectar el wallbox'},
    'Wand abbrechen': {
        "en": 'Demolish the wall', "tr": 'Duvarı yıkma',
        "es": 'Derribar el muro'},
    'Wand/Boden öffnen': {
        "en": 'Open up wall or floor', "tr": 'Duvar/zemin açma',
        "es": 'Abrir pared o suelo'},
    'Wandanstrich, zwei Anstriche': {
        "en": 'Wall paint, two coats', "tr": 'Duvar boyası, iki kat',
        "es": 'Pintura de pared, dos manos'},
    'Wanddurchführung herstellen': {
        "en": 'Form the wall penetration', "tr": 'Duvar geçişi yapma',
        "es": 'Ejecutar el paso de muro'},
    'Wanne inkl. Träger und Ablauf': {
        "en": 'Bath incl. support and waste', "tr": 'Taşıyıcı ve gider dahil küvet',
        "es": 'Bañera incl. bastidor y desagüe'},
    'Wanne und Fliesen entfernen': {
        "en": 'Remove bath and tiles', "tr": 'Küvet ve fayans sökümü',
        "es": 'Retirar bañera y azulejos'},
    'Wartung, Reinigung, Abgasmessung': {
        "en": 'Service, clean, flue gas test', "tr": 'Bakım, temizlik, baca gazı ölçümü',
        "es": 'Mantenimiento, limpieza y medición de gases'},
    'Waschtisch und Armatur montieren': {
        "en": 'Fit basin and tap', "tr": 'Lavabo ve armatür montajı',
        "es": 'Montar lavabo y grifo'},
    'Wände, zwei Anstriche': {
        "en": 'Walls, two coats', "tr": 'Duvarlar, iki kat',
        "es": 'Paredes, dos manos'},
    'Wärmepumpe inkl. Speicher': {
        "en": 'Heat pump incl. cylinder', "tr": 'Depo dahil ısı pompası',
        "es": 'Bomba de calor incl. acumulador'},
    'Zarge setzen und Blatt einhängen': {
        "en": 'Set the frame and hang the leaf', "tr": 'Kasayı takıp kanadı asma',
        "es": 'Colocar el marco y colgar la hoja'},
    'Zarge setzen, Tür einhängen, justieren': {
        "en": 'Set the frame, hang and adjust the door', "tr": 'Kasayı takma, kapıyı asma, ayarlama',
        "es": 'Colocar marco, colgar y ajustar la puerta'},
    'Zu- und Ablauf herstellen': {
        "en": 'Form the supply and waste', "tr": 'Giriş ve çıkış yapımı',
        "es": 'Ejecutar acometida y desagüe'},
    'Zuleitung verlegen': {
        "en": 'Run the supply cable', "tr": 'Besleme hattı çekme',
        "es": 'Tender la alimentación'},
    'Zuschnitt und Ansetzen': {
        "en": 'Cutting and setting out', "tr": 'Kesim ve yerleştirme',
        "es": 'Corte y replanteo'},
    'Zwei Anstriche': {
        "en": 'Two coats', "tr": 'İki kat',
        "es": 'Dos manos'},
    'Zweilagige Abdichtung': {
        "en": 'Two-layer waterproofing', "tr": 'Çift kat su yalıtımı',
        "es": 'Impermeabilización en dos capas'},
    'Zweimal Wetterschutzlack': {
        "en": 'Two coats of weather paint', "tr": 'İki kat hava koruyucu boya',
        "es": 'Dos manos de esmalte de intemperie'},
    'Zweimal lackieren mit Zwischenschliff': {
        "en": 'Two coats with sanding between', "tr": 'Ara zımparalı iki kat boya',
        "es": 'Dos manos con lijado intermedio'},
    'Zweimal lasieren': {
        "en": 'Two coats of stain', "tr": 'İki kat vernik',
        "es": 'Dos manos de lasur'},
    'Zylinder ausmessen und tauschen': {
        "en": 'Measure and replace the cylinder', "tr": 'Göbeği ölçüp değiştirme',
        "es": 'Medir y sustituir el bombín'},
    'Öl und Filter': {
        "en": 'Oil and filters', "tr": 'Yağ ve filtre',
        "es": 'Aceite y filtros'},
    'Ölwechsel, Filter, Sichtprüfung': {
        "en": 'Oil change, filters, visual check', "tr": 'Yağ değişimi, filtre, gözle muayene',
        "es": 'Cambio de aceite, filtros, inspección visual'},
    'Gastherme inkl. Montagezubehör': {
        "en": 'Gas boiler incl. fitting kit', "tr": 'Montaj aksesuarı dahil kombi',
        "es": 'Caldera de gas incl. accesorios'},
    'Geräte anschließen (E/Wasser)': {
        "en": 'Connect appliances (electric/water)', "tr": 'Cihaz bağlantısı (elektrik/su)',
        "es": 'Conectar aparatos (luz/agua)'},
    'Geräteanschlussventil und Siphon': {
        "en": 'Appliance valve and trap', "tr": 'Cihaz vanası ve sifon',
        "es": 'Llave de aparato y sifón'},
    'Gerüst abbauen': {
        "en": 'Dismantle the scaffold', "tr": 'İskele söküm',
        "es": 'Desmontar el andamio'},
    'Gerüst aufbauen': {
        "en": 'Erect the scaffold', "tr": 'İskele kurulum',
        "es": 'Montar el andamio'},
    'Gerüstmiete 4 Wochen': {
        "en": 'Scaffold hire, 4 weeks', "tr": 'İskele kirası, 4 hafta',
        "es": 'Alquiler de andamio, 4 semanas'},
    'Graben ausheben': {
        "en": 'Dig the trench', "tr": 'Hendek kazma',
        "es": 'Excavar la zanja'},
    'Graben schließen und verdichten': {
        "en": 'Backfill and compact the trench', "tr": 'Hendeği kapatıp sıkıştırma',
        "es": 'Rellenar y compactar la zanja'},
    'Grobschliff': {
        "en": 'Coarse sanding', "tr": 'Kaba zımpara',
        "es": 'Lijado grueso'},
    'Grundierung': {
        "en": 'Primer', "tr": 'Astar',
        "es": 'Imprimación'},
    'Grundierung und Beschichtung': {
        "en": 'Primer and coating', "tr": 'Astar ve kaplama',
        "es": 'Imprimación y revestimiento'},
    'Grundierung und Lack': {
        "en": 'Primer and paint', "tr": 'Astar ve boya',
        "es": 'Imprimación y esmalte'},
    'Grundierung und Oberputz': {
        "en": 'Primer and top coat render', "tr": 'Astar ve son kat sıva',
        "es": 'Imprimación y revoco de acabado'},
    'Grundierung, Lack und Dichtstoff': {
        "en": 'Primer, paint and sealant', "tr": 'Astar, boya ve dolgu',
        "es": 'Imprimación, esmalte y sellador'},
    'Grundreinigung aller Flächen': {
        "en": 'Deep clean of all surfaces', "tr": 'Tüm yüzeylerin genel temizliği',
        "es": 'Limpieza a fondo de todas las superficies'},
    'Grundspachtelung': {
        "en": 'Base filling', "tr": 'Temel macun',
        "es": 'Enlucido base'},
    'Gräben ziehen und schließen': {
        "en": 'Cut and close the trenches', "tr": 'Hendek açma ve kapatma',
        "es": 'Abrir y cerrar zanjas'},
    'Grünschnitt entsorgen': {
        "en": 'Dispose of green waste', "tr": 'Yeşil atık bertarafı',
        "es": 'Retirar restos vegetales'},
    'Haftgrund': {
        "en": 'Bonding primer', "tr": 'Aderans astarı',
        "es": 'Imprimación de agarre'},
    'Halterung dübeln und ausrichten': {
        "en": 'Plug and align the bracket', "tr": 'Askıyı dübelleyip hizalama',
        "es": 'Tacar y alinear el soporte'},
    'Handwerkerleistung nach Aufwand': {
        "en": 'Trade work, time and material', "tr": 'Aufwanda göre ustalık hizmeti',
        "es": 'Trabajo por administración'},
    'Heizkörper und Ventile': {
        "en": 'Radiator and valves', "tr": 'Radyatör ve vanalar',
        "es": 'Radiador y válvulas'},
    'Heizkörperlack, zwei Aufträge': {
        "en": 'Radiator enamel, two coats', "tr": 'Radyatör boyası, iki kat',
        "es": 'Esmalte de radiador, dos manos'},
    'Heizrohr verlegen': {
        "en": 'Lay the heating pipe', "tr": 'Isıtma borusu döşeme',
        "es": 'Tender el tubo de calefacción'},
    'Holzschutzlasur': {
        "en": 'Wood preservative stain', "tr": 'Ahşap koruyucu vernik',
        "es": 'Lasur protector para madera'},
    'Häckseln und verladen': {
        "en": 'Chip and load', "tr": 'Parçalama ve yükleme',
        "es": 'Astillar y cargar'},
    'Inbetriebnahme und Einregulierung': {
        "en": 'Commissioning and balancing', "tr": 'Devreye alma ve ayar',
        "es": 'Puesta en marcha y equilibrado'},
    'Inbetriebnahme, Messung, Anmeldung': {
        "en": 'Commissioning, testing, registration', "tr": 'Devreye alma, ölçüm, bildirim',
        "es": 'Puesta en marcha, medición y alta'},
    'Kabel NYM': {
        "en": 'NYM cable', "tr": 'NYM kablo',
        "es": 'Cable NYM'},
    'Kabine montieren und ausrichten': {
        "en": 'Fit and align the enclosure', "tr": 'Kabini takıp hizalama',
        "es": 'Montar y alinear la mampara'},
    'Kanten und Ränder': {
        "en": 'Edges and borders', "tr": 'Kenarlar ve sınırlar',
        "es": 'Bordes y remates'},
    'Kehrung und Abgasmessung': {
        "en": 'Sweeping and flue gas test', "tr": 'Temizlik ve baca gazı ölçümü',
        "es": 'Deshollinado y medición de gases'},
    'Kleber und Fugenmasse': {
        "en": 'Adhesive and grout', "tr": 'Yapıştırıcı ve derz',
        "es": 'Adhesivo y material de junta'},
    'Kleber, Fuge, Kantenprofil': {
        "en": 'Adhesive, grout, edge trim', "tr": 'Yapıştırıcı, derz, kenar profili',
        "es": 'Adhesivo, junta, perfil de canto'},
    'Kleber, Fuge, Silikon': {
        "en": 'Adhesive, grout, silicone', "tr": 'Yapıştırıcı, derz, silikon',
        "es": 'Adhesivo, junta, silicona'},
    'Kleberreste abschleifen': {
        "en": 'Sand off adhesive residue', "tr": 'Yapıştırıcı kalıntısını zımparalama',
        "es": 'Lijar restos de adhesivo'},
    'Kleberreste entfernen': {
        "en": 'Remove adhesive residue', "tr": 'Yapıştırıcı kalıntısını sökme',
        "es": 'Retirar restos de adhesivo'},
    'Kleinausbesserungen': {
        "en": 'Minor making good', "tr": 'Küçük onarımlar',
        "es": 'Pequeños repasos'},
    'Kleinmaterial': {
        "en": 'Sundries', "tr": 'Sarf malzeme',
        "es": 'Material menudo'},
    'Kleinmaterial, Dichtungen, Silikon': {
        "en": 'Sundries, seals, silicone', "tr": 'Sarf malzeme, conta, silikon',
        "es": 'Material menudo, juntas, silicona'},
    'Kleinteile und Schmiermittel': {
        "en": 'Small parts and lubricant', "tr": 'Küçük parçalar ve yağ',
        "es": 'Piezas pequeñas y lubricante'},
    'Kleisterreste waschen': {
        "en": 'Wash off paste residue', "tr": 'Tutkal kalıntısını yıkama',
        "es": 'Lavar restos de cola'},
    'Komplettdemontage inkl. Fliesen': {
        "en": 'Full strip-out incl. tiles', "tr": 'Fayans dahil komple söküm',
        "es": 'Desmontaje completo incl. azulejos'},
    'Konterlattung und Lattung': {
        "en": 'Counter battens and battens', "tr": 'Kontrlata ve lata',
        "es": 'Contralistones y rastreles'},
    'Korpus und Fronten': {
        "en": 'Carcass and fronts', "tr": 'Gövde ve kapaklar',
        "es": 'Cuerpo y frentes'},
    'Korpusse setzen und ausrichten': {
        "en": 'Set and align the carcasses', "tr": 'Gövdeleri yerleştirip hizalama',
        "es": 'Colocar y nivelar los cuerpos'},
    'Kronenpflege bzw. Auslichten': {
        "en": 'Crown care or thinning', "tr": 'Taç bakımı veya seyreltme',
        "es": 'Cuidado de copa o aclareo'},
    'Kurz mähen': {
        "en": 'Cut short', "tr": 'Kısa biçme',
        "es": 'Segar corto'},
    'Körbe stellen und ausrichten': {
        "en": 'Set and align the baskets', "tr": 'Sepetleri kurup hizalama',
        "es": 'Colocar y alinear las cestas'},
    'Küche demontieren': {
        "en": 'Strip out the kitchen', "tr": 'Mutfağı sökme',
        "es": 'Desmontar la cocina'},
    'Laibungen nacharbeiten': {
        "en": 'Make good the reveals', "tr": 'Söveleri düzeltme',
        "es": 'Repasar las mochetas'},
    'Laibungen verputzen': {
        "en": 'Render the reveals', "tr": 'Söveleri sıvama',
        "es": 'Revocar las mochetas'},
    'Laub zusammenblasen und aufnehmen': {
        "en": 'Blow up and collect the leaves', "tr": 'Yaprakları üfleyip toplama',
        "es": 'Soplar y recoger las hojas'},
    'Leckortung': {
        "en": 'Leak tracing', "tr": 'Kaçak tespiti',
        "es": 'Localización de fugas'},
    'Leitung verlegen': {
        "en": 'Run the cable', "tr": 'Hat çekme',
        "es": 'Tender la línea'},
    'Leitungen verlegen': {
        "en": 'Run the cables', "tr": 'Hatları çekme',
        "es": 'Tender las líneas'},
    'Lösemittel und Hochdruck': {
        "en": 'Solvent and high pressure', "tr": 'Çözücü ve yüksek basınç',
        "es": 'Disolvente y alta presión'},
    'Maschinell kehren und waschen': {
        "en": 'Machine sweep and wash', "tr": 'Makineyle süpürme ve yıkama',
        "es": 'Barrido y fregado mecánico'},
    'Matten montieren': {
        "en": 'Fit the mesh panels', "tr": 'Panelleri montaj',
        "es": 'Montar los paneles'},
    'Mauerwerk herstellen': {
        "en": 'Build the masonry', "tr": 'Duvar örme',
        "es": 'Ejecutar la fábrica'},
    'Mechanische Reinigung, Siphon': {
        "en": 'Mechanical cleaning, trap', "tr": 'Mekanik temizlik, sifon',
        "es": 'Limpieza mecánica, sifón'},
    'Messtechnische Eingrenzung': {
        "en": 'Narrow down by measurement', "tr": 'Ölçümle daraltma',
        "es": 'Acotar mediante medición'},
    'Messung und Protokoll': {
        "en": 'Measurement and certificate', "tr": 'Ölçüm ve rapor',
        "es": 'Medición e informe'},
    'Messung, Befund, Übergabe': {
        "en": 'Measurement, findings, handover', "tr": 'Ölçüm, bulgu, teslim',
        "es": 'Medición, diagnóstico y entrega'},
    'Messungen nach ÖVE/ÖNORM E 8001 bzw. DIN VDE 0100-600': {
        "en": 'Tests to ÖVE/ÖNORM E 8001 or DIN VDE 0100-600', "tr": "ÖVE/ÖNORM E 8001 veya DIN VDE 0100-600'e göre ölçümler",
        "es": 'Mediciones según ÖVE/ÖNORM E 8001 o DIN VDE 0100-600'},
    'Module und Wechselrichter': {
        "en": 'Panels and inverter', "tr": 'Modüller ve invertör',
        "es": 'Módulos e inversor'},
    'Montage': {
        "en": 'Installation', "tr": 'Montaj',
        "es": 'Montaje'},
    'Montage und Anschluss': {
        "en": 'Fitting and connection', "tr": 'Montaj ve bağlantı',
        "es": 'Montaje y conexión'},
    'Montage und Funktionstest': {
        "en": 'Fitting and function test', "tr": 'Montaj ve işlev testi',
        "es": 'Montaje y prueba de funcionamiento'},
    'Montage und Verankerung': {
        "en": 'Fitting and anchoring', "tr": 'Montaj ve ankraj',
        "es": 'Montaje y anclaje'},
    'Montage vor Ort': {
        "en": 'Fitting on site', "tr": 'Yerinde montaj',
        "es": 'Montaje in situ'},
    'Montage, Anschluss Gas/Wasser/Strom': {
        "en": 'Fitting, gas/water/electric connection', "tr": 'Montaj, gaz/su/elektrik bağlantısı',
        "es": 'Montaje y conexión de gas/agua/luz'},
    'Montage, Anschluss, Inbetriebnahme': {
        "en": 'Fitting, connection, commissioning', "tr": 'Montaj, bağlantı, devreye alma',
        "es": 'Montaje, conexión y puesta en marcha'},
    'Montieren und anschließen': {
        "en": 'Fit and connect', "tr": 'Montaj ve bağlantı',
        "es": 'Montar y conectar'},
    'Mosaik ansetzen und verlegen': {
        "en": 'Set out and lay the mosaic', "tr": 'Mozaiği yerleştirip döşeme',
        "es": 'Replantear y colocar el mosaico'},
    'Möbel montieren': {
        "en": 'Assemble the furniture', "tr": 'Mobilya montajı',
        "es": 'Montar los muebles'},
    'Nachsaat und Startdünger': {
        "en": 'Overseed and starter feed', "tr": 'Tohum takviyesi ve başlangıç gübresi',
        "es": 'Resiembra y abono de arranque'},
    'Neu eindecken': {
        "en": 'Re-cover the roof', "tr": 'Yeniden örtme',
        "es": 'Retejar'},
    'Neu verfugen': {
        "en": 'Re-grout', "tr": 'Yeniden derzleme',
        "es": 'Rejuntar'},
    'Neue Armatur montieren': {
        "en": 'Fit the new tap', "tr": 'Yeni armatürü takma',
        "es": 'Montar el grifo nuevo'},
    'Neue Fliese setzen und verfugen': {
        "en": 'Set and grout the new tile', "tr": 'Yeni fayansı takıp derzleme',
        "es": 'Colocar y rejuntar el azulejo nuevo'},
    'Neue Silikonfuge ziehen': {
        "en": 'Run the new silicone joint', "tr": 'Yeni silikon derz çekme',
        "es": 'Aplicar la nueva junta de silicona'},
    'Nägel versenken, Fugen kitten': {
        "en": 'Punch nails, fill joints', "tr": 'Çivileri gömme, derzleri macunlama',
        "es": 'Embutir clavos, masillar juntas'},
    'Oberschränke montieren': {
        "en": 'Fit the wall units', "tr": 'Üst dolapları montaj',
        "es": 'Montar los muebles altos'},
    'Ortstermin und Aufnahme': {
        "en": 'Site visit and survey', "tr": 'Yerinde inceleme ve tespit',
        "es": 'Visita y toma de datos'},
    'Parkett vollflächig verkleben': {
        "en": 'Bond the parquet fully', "tr": 'Parkeyi tam yüzey yapıştırma',
        "es": 'Encolar el parqué a toda superficie'},
    'Pflanzen setzen': {
        "en": 'Plant out', "tr": 'Bitki dikimi',
        "es": 'Plantar'},
    'Pflanzen setzen und wässern': {
        "en": 'Plant out and water in', "tr": 'Bitki dikimi ve sulama',
        "es": 'Plantar y regar'},
    'Pflanzgraben ausheben': {
        "en": 'Dig the planting trench', "tr": 'Dikim hendeği kazma',
        "es": 'Abrir la zanja de plantación'},
    'Pflanzsubstrat einbringen': {
        "en": 'Place the planting medium', "tr": 'Dikim harcı serme',
        "es": 'Aportar sustrato de plantación'},
    'Pflaster verlegen und rütteln': {
        "en": 'Lay and compact the paving', "tr": 'Parke döşeme ve sıkıştırma',
        "es": 'Colocar y vibrar el adoquinado'},
    'Pfosten setzen und betonieren': {
        "en": 'Set and concrete the posts', "tr": 'Direkleri dikip betonlama',
        "es": 'Colocar y hormigonar los postes'},
    'Pfosten und Elemente montieren': {
        "en": 'Fit posts and panels', "tr": 'Direk ve paneller montajı',
        "es": 'Montar postes y paneles'},
    'Polsterung erneuern und beziehen': {
        "en": 'Renew padding and re-cover', "tr": 'Dolgu yenileme ve kaplama',
        "es": 'Renovar relleno y tapizar'},
    'Protokoll erstellen': {
        "en": 'Produce the certificate', "tr": 'Rapor düzenleme',
        "es": 'Emitir el informe'},
    'Prüfprotokoll': {
        "en": 'Test certificate', "tr": 'Test raporu',
        "es": 'Acta de comprobación'},
    'Prüfung und Beschriftung': {
        "en": 'Testing and labelling', "tr": 'Test ve etiketleme',
        "es": 'Comprobación y etiquetado'},
    'Prüfung und Kennzeichnung': {
        "en": 'Testing and marking', "tr": 'Test ve işaretleme',
        "es": 'Comprobación y marcado'},
    'Prüfung und Protokoll': {
        "en": 'Testing and certificate', "tr": 'Test ve rapor',
        "es": 'Comprobación e informe'},
    'Punktfundamente setzen': {
        "en": 'Cast the pad foundations', "tr": 'Nokta temel dökme',
        "es": 'Ejecutar las zapatas'},
    'Putz auftragen und strukturieren': {
        "en": 'Apply and texture the render', "tr": 'Sıva uygulama ve desenleme',
        "es": 'Aplicar y texturar el revoco'},
    'Putz und Haftgrund': {
        "en": 'Render and bonding primer', "tr": 'Sıva ve aderans astarı',
        "es": 'Revoco e imprimación de agarre'},
    'Rahmen anpassen und einsetzen': {
        "en": 'Trim and fit the frame', "tr": 'Çerçeveyi uyarlayıp takma',
        "es": 'Ajustar y colocar el marco'},
    'Randgestaltung': {
        "en": 'Edge detailing', "tr": 'Kenar düzenlemesi',
        "es": 'Remate de bordes'},
    'Rasen mähen': {
        "en": 'Mow the lawn', "tr": 'Çim biçme',
        "es": 'Cortar el césped'},
    'Rasentragschicht': {
        "en": 'Lawn base layer', "tr": 'Çim taşıyıcı tabakası',
        "es": 'Capa soporte de césped'},
    'Rauchrohr und Anschluss herstellen': {
        "en": 'Fit the flue pipe and connection', "tr": 'Duman borusu ve bağlantı yapımı',
        "es": 'Ejecutar el tubo de humos y la conexión'},
    'Rauchwarnmelder': {
        "en": 'Smoke alarm', "tr": 'Duman dedektörü',
        "es": 'Detector de humo'},
    'Raufaser ansetzen und tapezieren': {
        "en": 'Set out and hang the woodchip', "tr": 'Kabartmalı kağıdı yerleştirip kaplama',
        "es": 'Replantear y colocar el papel de fibra'},
    'Raufaser, Kleister und Farbe': {
        "en": 'Woodchip, paste and paint', "tr": 'Kabartmalı kağıt, tutkal ve boya',
        "es": 'Papel de fibra, cola y pintura'},
    'Reinigen und entfetten': {
        "en": 'Clean and degrease', "tr": 'Temizleme ve yağ alma',
        "es": 'Limpiar y desengrasar'},
    'Reinigen und entstauben': {
        "en": 'Clean and dust off', "tr": 'Temizleme ve tozunu alma',
        "es": 'Limpiar y desempolvar'},
    'Reinigen, Niederdruck': {
        "en": 'Clean, low pressure', "tr": 'Temizleme, düşük basınç',
        "es": 'Limpiar, baja presión'},
    'Reinigen, schleifen, entgrauen': {
        "en": 'Clean, sand, remove greying', "tr": 'Temizleme, zımpara, grileşme giderme',
        "es": 'Limpiar, lijar, desgrisar'},
    'Revisionsöffnung, Diagnose': {
        "en": 'Access opening, diagnosis', "tr": 'Bakım açıklığı, teşhis',
        "es": 'Registro de acceso y diagnóstico'},
    'Rinneisen setzen und montieren': {
        "en": 'Fit and mount the gutter brackets', "tr": 'Oluk demirlerini takıp montaj',
        "es": 'Colocar y montar los ganchos'},
    'Abdecken': {
        "en": 'Cover up', "tr": 'Örtme',
        "es": 'Cubrir'},
    'Abdecken und Abkleben': {
        "en": 'Cover and mask', "tr": 'Örtme ve bantlama',
        "es": 'Cubrir y proteger'},
    'Abdichtung und Drainage': {
        "en": 'Waterproofing and drainage', "tr": 'Su yalıtımı ve drenaj',
        "es": 'Impermeabilización y drenaje'},
    'Abdichtung, zwei Lagen': {
        "en": 'Waterproofing, two layers', "tr": 'Su yalıtımı, çift kat',
        "es": 'Impermeabilización, dos capas'},
    'Abdichtungsmasse und Grundierung': {
        "en": 'Tanking compound and primer', "tr": 'Yalıtım malzemesi ve astar',
        "es": 'Masa impermeable e imprimación'},
    'Ablauf und Gefälle herstellen': {
        "en": 'Form the waste and the fall', "tr": 'Gider ve eğim oluşturma',
        "es": 'Ejecutar desagüe y pendiente'},
    'Abstützung stellen': {
        "en": 'Install propping', "tr": 'Destek kurma',
        "es": 'Colocar apeos'},
    'Aktor und Bedienteil': {
        "en": 'Actuator and control unit', "tr": 'Aktüatör ve kumanda',
        "es": 'Actuador y panel de control'},
    'Aktoren setzen und einlernen': {
        "en": 'Fit and pair the actuators', "tr": 'Aktüatörleri takıp eşleştirme',
        "es": 'Instalar y emparejar actuadores'},
    'Altanlage demontieren': {
        "en": 'Strip out the old installation', "tr": 'Eski tesisatı sökme',
        "es": 'Desmontar la instalación antigua'},
    'Altanstrich anschleifen, lose Teile entfernen': {
        "en": 'Sand the old coat, remove loose material', "tr": 'Eski boyayı zımparalama, gevşek kısımları alma',
        "es": 'Lijar la pintura vieja, retirar lo suelto'},
    'Altarmatur demontieren': {
        "en": 'Remove the old tap', "tr": 'Eski armatürü sökme',
        "es": 'Desmontar el grifo antiguo'},
    'Altbestand demontieren': {
        "en": 'Strip out the existing', "tr": 'Mevcudu sökme',
        "es": 'Desmontar lo existente'},
    'Altbezug abnehmen': {
        "en": 'Strip the old cover', "tr": 'Eski kılıfı sökme',
        "es": 'Retirar la tapicería antigua'},
    'Altdeckung abnehmen': {
        "en": 'Strip the old roof covering', "tr": 'Eski çatı örtüsünü sökme',
        "es": 'Retirar la cubierta antigua'},
    'Alte Bank entfernen': {
        "en": 'Remove the old sill', "tr": 'Eski denizliği sökme',
        "es": 'Retirar el alféizar antiguo'},
    'Alte Tür ausbauen': {
        "en": 'Remove the old door', "tr": 'Eski kapıyı sökme',
        "es": 'Desmontar la puerta antigua'},
    'Alte Tür und Zarge ausbauen': {
        "en": 'Remove the old door and frame', "tr": 'Eski kapı ve kasayı sökme',
        "es": 'Desmontar puerta y marco antiguos'},
    'Altfenster ausbauen': {
        "en": 'Remove the old window', "tr": 'Eski pencereyi sökme',
        "es": 'Desmontar la ventana antigua'},
    'Altfuge entfernen': {
        "en": 'Rake out the old joint', "tr": 'Eski derzi sökme',
        "es": 'Retirar la junta antigua'},
    'Altgerät demontieren': {
        "en": 'Remove the old appliance', "tr": 'Eski cihazı sökme',
        "es": 'Desmontar el aparato antiguo'},
    'Altgerät demontieren, Anlage entleeren': {
        "en": 'Remove the old unit, drain the system', "tr": 'Eski cihazı sökme, tesisatı boşaltma',
        "es": 'Desmontar el equipo y vaciar la instalación'},
    'Altgerät entleeren und ausbauen': {
        "en": 'Drain and remove the old unit', "tr": 'Eski cihazı boşaltıp sökme',
        "es": 'Vaciar y desmontar el equipo antiguo'},
    'Altglas ausbauen': {
        "en": 'Remove the old glazing', "tr": 'Eski camı sökme',
        "es": 'Retirar el vidrio antiguo'},
    'Altheizkörper demontieren': {
        "en": 'Remove the old radiator', "tr": 'Eski radyatörü sökme',
        "es": 'Desmontar el radiador antiguo'},
    'Altverteiler demontieren': {
        "en": 'Strip out the old board', "tr": 'Eski panoyu sökme',
        "es": 'Desmontar el cuadro antiguo'},
    'Altwanne ausbauen': {
        "en": 'Remove the old bath', "tr": 'Eski küveti sökme',
        "es": 'Retirar la bañera antigua'},
    'Anschließen und prüfen': {
        "en": 'Connect and test', "tr": 'Bağlama ve test',
        "es": 'Conectar y comprobar'},
    'Anschlussfugen schließen': {
        "en": 'Seal the perimeter joints', "tr": 'Bağlantı derzlerini kapatma',
        "es": 'Sellar juntas de encuentro'},
    'Anschlussschläuche, Dichtungen': {
        "en": 'Connection hoses, seals', "tr": 'Bağlantı hortumları, contalar',
        "es": 'Latiguillos y juntas'},
    'Arbeitsbereich abschotten': {
        "en": 'Seal off the work area', "tr": 'Çalışma alanını izole etme',
        "es": 'Confinar la zona de trabajo'},
    'Arbeitsplatte und Anschlüsse': {
        "en": 'Worktop and connections', "tr": 'Tezgah ve bağlantılar',
        "es": 'Encimera y conexiones'},
    'Arbeitsplatte zuschneiden und montieren': {
        "en": 'Cut and fit the worktop', "tr": 'Tezgahı kesip monte etme',
        "es": 'Cortar y montar la encimera'},
    'Armierband, Spachtel, Grundierung': {
        "en": 'Scrim tape, filler, primer', "tr": 'File bandı, macun, astar',
        "es": 'Cinta de armar, masilla, imprimación'},
    'Armieren und verspachteln': {
        "en": 'Reinforce and fill', "tr": 'Filelemek ve macunlamak',
        "es": 'Armar y enlucir'},
    'Armierungsschicht mit Gewebe': {
        "en": 'Reinforcing coat with mesh', "tr": 'Fileli sıva katı',
        "es": 'Capa de armadura con malla'},
    'Aufarbeiten, häckseln, verladen': {
        "en": 'Process, chip and load', "tr": 'İşleme, parçalama, yükleme',
        "es": 'Trocear, astillar y cargar'},
    'Aufbauen und ausrichten': {
        "en": 'Assemble and align', "tr": 'Kurma ve hizalama',
        "es": 'Montar y nivelar'},
    'Aus- und Einladen': {
        "en": 'Loading and unloading', "tr": 'Yükleme ve boşaltma',
        "es": 'Carga y descarga'},
    'Ausgleichsmasse auftragen': {
        "en": 'Apply levelling compound', "tr": 'Tesviye şapı uygulama',
        "es": 'Aplicar masa niveladora'},
    'Aushub und Abtransport': {
        "en": 'Excavate and cart away', "tr": 'Kazı ve nakliye',
        "es": 'Excavar y retirar'},
    'Aushub und Planum': {
        "en": 'Excavation and formation level', "tr": 'Kazı ve zemin kotu',
        "es": 'Excavación y explanada'},
    'Ausrichten, bohren, befestigen': {
        "en": 'Align, drill, fix', "tr": 'Hizalama, delme, sabitleme',
        "es": 'Alinear, taladrar, fijar'},
    'Auswertung und Gutachten': {
        "en": 'Assessment and report', "tr": 'Değerlendirme ve rapor',
        "es": 'Evaluación e informe'},
    'Becken inkl. Technik': {
        "en": 'Pool shell including plant', "tr": 'Teknik dahil havuz',
        "es": 'Vaso incl. equipamiento'},
    'Befahrung und Aufzeichnung': {
        "en": 'Survey run and recording', "tr": 'İnceleme ve kayıt',
        "es": 'Inspección y grabación'},
    'Befund und Ortung': {
        "en": 'Assessment and tracing', "tr": 'Tespit ve konumlandırma',
        "es": 'Diagnóstico y localización'},
    'Befund und Protokoll': {
        "en": 'Findings and certificate', "tr": 'Bulgu ve rapor',
        "es": 'Diagnóstico e informe'},
    'Behandlung': {
        "en": 'Treatment', "tr": 'Uygulama',
        "es": 'Tratamiento'},
    'Behebung im Rahmen der Erstmaßnahme': {
        "en": 'Repair within the first call-out', "tr": 'İlk müdahale kapsamında giderme',
        "es": 'Reparación dentro de la primera intervención'},
    'Belag aufnehmen': {
        "en": 'Lift the covering', "tr": 'Kaplamayı sökme',
        "es": 'Levantar el revestimiento'},
    'Belag verlegen': {
        "en": 'Lay the covering', "tr": 'Kaplamayı döşeme',
        "es": 'Colocar el revestimiento'},
    'Beschichtung auftragen': {
        "en": 'Apply the coating', "tr": 'Kaplamayı uygulama',
        "es": 'Aplicar el revestimiento'},
    'Beschläge demontieren und montieren': {
        "en": 'Remove and refit ironmongery', "tr": 'Donanımı sökme ve takma',
        "es": 'Desmontar y montar herrajes'},
    'Beschläge und Glas abkleben': {
        "en": 'Mask the ironmongery and glass', "tr": 'Donanımı ve camı bantla kapatma',
        "es": 'Enmascarar herrajes y vidrio'},
    'Bezugsstoff': {
        "en": 'Cover fabric', "tr": 'Kılıf kumaşı',
        "es": 'Tela de tapizado'},
    'Boden fräsen und planieren': {
        "en": 'Rotavate and level the ground', "tr": 'Zemini frezeleyip düzleme',
        "es": 'Fresar y nivelar el terreno'},
    'Boden lockern und Aushub': {
        "en": 'Break up the ground and excavate', "tr": 'Zemini gevşetme ve kazı',
        "es": 'Roturar el terreno y excavar'},
    'Boden vorbereiten': {
        "en": 'Prepare the ground', "tr": 'Zemini hazırlama',
        "es": 'Preparar el terreno'},
    'Bodenplatte / Funkenschutz': {
        "en": 'Hearth plate / spark guard', "tr": 'Zemin plakası / kıvılcım koruma',
        "es": 'Placa de suelo / protección de chispas'},
    'Böden, Sanitär, Papierkorb': {
        "en": 'Floors, washrooms, bins', "tr": 'Zeminler, saniter, çöp kutusu',
        "es": 'Suelos, aseos, papeleras'},
    'Datenleitung verlegen': {
        "en": 'Run the data cable', "tr": 'Veri kablosu çekme',
        "es": 'Tender el cable de datos'},
    'Decken, zwei Anstriche': {
        "en": 'Ceilings, two coats', "tr": 'Tavanlar, iki kat',
        "es": 'Techos, dos manos'},
    'Deckenanstrich, zwei Anstriche': {
        "en": 'Ceiling paint, two coats', "tr": 'Tavan boyası, iki kat',
        "es": 'Pintura de techo, dos manos'},
    'Deckenfarbe': {
        "en": 'Ceiling paint', "tr": 'Tavan boyası',
        "es": 'Pintura de techo'},
    'Desinfektion und Trocknung prüfen': {
        "en": 'Disinfect and check drying', "tr": 'Dezenfeksiyon ve kuruma kontrolü',
        "es": 'Desinfectar y comprobar el secado'},
    'Dichtbänder, Ecken und Manschetten': {
        "en": 'Sealing tapes, corners and collars', "tr": 'Yalıtım bantları, köşe ve manşetler',
        "es": 'Bandas, esquinas y manguitos'},
    'Dichtheitsprüfung': {
        "en": 'Pressure test', "tr": 'Sızdırmazlık testi',
        "es": 'Prueba de estanqueidad'},
    'Dichtheitsprüfung und Übergabe': {
        "en": 'Pressure test and handover', "tr": 'Sızdırmazlık testi ve teslim',
        "es": 'Prueba de estanqueidad y entrega'},
    'Dichtungen und Verschleißteile': {
        "en": 'Seals and wear parts', "tr": 'Contalar ve aşınma parçaları',
        "es": 'Juntas y piezas de desgaste'},
    'Dichtungen, Kleinmaterial': {
        "en": 'Seals, sundries', "tr": 'Contalar, sarf malzeme',
        "es": 'Juntas y material menudo'},
    'Dielen verlegen und verschrauben': {
        "en": 'Lay and screw down the boards', "tr": 'Döşemeleri serip vidalama',
        "es": 'Colocar y atornillar las tablas'},
    'Dispersionsfarbe': {
        "en": 'Emulsion paint', "tr": 'Dispersiyon boya',
        "es": 'Pintura plástica'},
    'Doppelt beplanken': {
        "en": 'Double boarding', "tr": 'Çift kat kaplama',
        "es": 'Doble placa'},
    'Dose setzen (Dosenfräse)': {
        "en": 'Cut in the back box (core cutter)', "tr": 'Kutu açma (kutu freze)',
        "es": 'Abrir la caja (fresa)'},
    'Dose setzen und anschließen': {
        "en": 'Fit and connect the back box', "tr": 'Kutuyu takıp bağlama',
        "es": 'Colocar y conectar la caja'},
    'Dose setzen und auflegen': {
        "en": 'Fit the outlet and terminate', "tr": 'Kutuyu takıp uçları bağlama',
        "es": 'Colocar la toma y conexionar'},
    'Dose, Einsatz, Abdeckung': {
        "en": 'Box, insert, faceplate', "tr": 'Kutu, mekanizma, kapak',
        "es": 'Caja, mecanismo, embellecedor'},
    'Dreimal versiegeln': {
        "en": 'Seal three times', "tr": 'Üç kat vernik',
        "es": 'Barnizar tres manos'},
    'Druckprobe durchführen': {
        "en": 'Carry out the pressure test', "tr": 'Basınç testi yapma',
        "es": 'Realizar la prueba de presión'},
    'Druckprobe und Protokoll': {
        "en": 'Pressure test and certificate', "tr": 'Basınç testi ve rapor',
        "es": 'Prueba de presión e informe'},
    'Durchbruch herstellen': {
        "en": 'Form the opening', "tr": 'Açıklık oluşturma',
        "es": 'Ejecutar el hueco'},
    'Duschelemente, Armatur, Tür': {
        "en": 'Shower elements, tap, door', "tr": 'Duş elemanları, armatür, kapı',
        "es": 'Elementos de ducha, grifo, puerta'},
    'Dämmplatten kleben und dübeln': {
        "en": 'Bond and fix the insulation boards', "tr": 'Yalıtım levhalarını yapıştırıp dübelleme',
        "es": 'Pegar y anclar las placas aislantes'},
    'Dämmung einlegen': {
        "en": 'Install insulation', "tr": 'Yalıtım yerleştirme',
        "es": 'Colocar el aislamiento'},
    'Dämmung nach ÖNORM': {
        "en": 'Insulation to ÖNORM', "tr": "ÖNORM'a göre yalıtım",
        "es": 'Aislamiento según ÖNORM'},
    'Dämmung, Kleber, Gewebe, Putz': {
        "en": 'Insulation, adhesive, mesh, render', "tr": 'Yalıtım, yapıştırıcı, file, sıva',
        "es": 'Aislante, adhesivo, malla, revoco'},
    'Eckventile, Siphon, Kleinmaterial': {
        "en": 'Isolating valves, trap, sundries', "tr": 'Ara musluk, sifon, sarf malzeme',
        "es": 'Llaves de escuadra, sifón, material menudo'},
    'Einbau, Anschluss, Abdichtung': {
        "en": 'Installation, connection, sealing', "tr": 'Montaj, bağlantı, yalıtım',
        "es": 'Instalación, conexión, sellado'},
    'Einbau, Befestigung, Abdichtung (RAL)': {
        "en": 'Installation, fixing, sealing (RAL)', "tr": 'Montaj, sabitleme, yalıtım (RAL)',
        "es": 'Instalación, fijación, sellado (RAL)'},
    'Einbau, Verrohrung, Technikraum': {
        "en": 'Installation, pipework, plant room', "tr": 'Montaj, borulama, teknik oda',
        "es": 'Instalación, tuberías, sala técnica'},
    'Einsatz tauschen und prüfen': {
        "en": 'Replace and test the mechanism', "tr": 'Mekanizmayı değiştirip test etme',
        "es": 'Sustituir y comprobar el mecanismo'},
    'Einsatz und Abdeckung': {
        "en": 'Mechanism and faceplate', "tr": 'Mekanizma ve kapak',
        "es": 'Mecanismo y embellecedor'},
    'Endmontage und Übergabe': {
        "en": 'Final fit and handover', "tr": 'Son montaj ve teslim',
        "es": 'Montaje final y entrega'},
    'Entrosten und anschleifen': {
        "en": 'De-rust and sand', "tr": 'Pas alma ve zımpara',
        "es": 'Desoxidar y lijar'},
    'Entsorgung': {
        "en": 'Disposal', "tr": 'Bertaraf',
        "es": 'Retirada'},
    'Epoxid-Grundierung': {
        "en": 'Epoxy primer', "tr": 'Epoksi astar',
        "es": 'Imprimación epoxi'},
    'Ersatzteile': {
        "en": 'Spare parts', "tr": 'Yedek parçalar',
        "es": 'Repuestos'},
    'Erstdiagnose vor Ort': {
        "en": 'First diagnosis on site', "tr": 'Yerinde ilk teşhis',
        "es": 'Primer diagnóstico in situ'},
    'Estrich abbrechen': {
        "en": 'Break out the screed', "tr": 'Şapı sökme',
        "es": 'Demoler la solera'},
    'Fallbereich sichern und abseilen': {
        "en": 'Secure the fall zone and rope down', "tr": 'Devrilme alanını güvenceye alıp indirme',
        "es": 'Asegurar la zona de caída y descolgar'},
    'Fassade reinigen': {
        "en": 'Clean the facade', "tr": 'Cepheyi temizleme',
        "es": 'Limpiar la fachada'},
    'Fassadenanstrich, zwei Anstriche': {
        "en": 'Facade paint, two coats', "tr": 'Cephe boyası, iki kat',
        "es": 'Pintura de fachada, dos manos'},
    'Fassadenfarbe': {
        "en": 'Facade paint', "tr": 'Cephe boyası',
        "es": 'Pintura de fachada'},
    'Fehler suchen und beheben': {
        "en": 'Find and fix the fault', "tr": 'Arıza arama ve giderme',
        "es": 'Localizar y reparar la avería'},
    'Fein- und Zwischenschliff': {
        "en": 'Fine and intermediate sanding', "tr": 'İnce ve ara zımpara',
        "es": 'Lijado fino e intermedio'},
    'Feinreinigung Flächen und Glas': {
        "en": 'Fine clean, surfaces and glass', "tr": 'Yüzey ve cam ince temizliği',
        "es": 'Limpieza fina de superficies y cristales'},
    'Feinspachtelung vollflächig': {
        "en": 'Full-surface fine filling', "tr": 'Tam yüzey ince macun',
        "es": 'Enlucido fino a toda superficie'},
    'Fenster beidseitig reinigen': {
        "en": 'Clean windows both sides', "tr": 'Pencereleri iki yüzden temizleme',
        "es": 'Limpiar ventanas por ambas caras'},
    'Fertigung': {
        "en": 'Fabrication', "tr": 'İmalat',
        "es": 'Fabricación'},
    'Fertigung in der Werkstatt': {
        "en": 'Fabrication at the workshop', "tr": 'Atölyede imalat',
        "es": 'Fabricación en taller'},
    'Filz abrechen und aufnehmen': {
        "en": 'Rake out and collect the thatch', "tr": 'Keçeyi tırmıklayıp toplama',
        "es": 'Rastrillar y recoger el fieltro'},
    'Fliese und Kleberbett entfernen': {
        "en": 'Remove tile and adhesive bed', "tr": 'Fayans ve yapıştırıcı yatağını sökme',
        "es": 'Retirar azulejo y lecho de adhesivo'},
    'Fliesen abschlagen': {
        "en": 'Break off the tiles', "tr": 'Fayansları kırma',
        "es": 'Picar los azulejos'},
    'Fliesen verlegen': {
        "en": 'Lay tiles', "tr": 'Fayans döşeme',
        "es": 'Colocar azulejos'},
    'Fliesenarbeiten': {
        "en": 'Tiling work', "tr": 'Fayans işleri',
        "es": 'Trabajos de alicatado'},
    'Fließbettkleber, Fuge, Nivellierkeile': {
        "en": 'Flow-bed adhesive, grout, levelling wedges', "tr": 'Akışkan yapıştırıcı, derz, tesviye kaması',
        "es": 'Adhesivo fluido, junta, cuñas niveladoras'},
    'Flächenspachtelung Q3': {
        "en": 'Q3 surface filling', "tr": 'Q3 yüzey macunu',
        "es": 'Enlucido de superficie Q3'},
    'Frostschutz und Tragschicht': {
        "en": 'Frost blanket and base course', "tr": 'Don koruma ve taşıyıcı tabaka',
        "es": 'Capa anticongelante y base'},
    'Frostsicher verlegen': {
        "en": 'Lay frost-proof', "tr": 'Dona dayanıklı döşeme',
        "es": 'Colocar resistente a heladas'},
    'Fugen ausfräsen': {
        "en": 'Rake out the joints', "tr": 'Derzleri açma',
        "es": 'Fresar las juntas'},
    'Fugenmasse und Silikon': {
        "en": 'Grout and silicone', "tr": 'Derz dolgusu ve silikon',
        "es": 'Material de junta y silicona'},
    'Fundament herstellen': {
        "en": 'Form the foundation', "tr": 'Temel yapma',
        "es": 'Ejecutar la cimentación'},
    'Fundament und Tragschicht': {
        "en": 'Foundation and base course', "tr": 'Temel ve taşıyıcı tabaka',
        "es": 'Cimentación y capa base'},
    'Funktionskontrolle und Spülung': {
        "en": 'Function check and flush', "tr": 'İşlev kontrolü ve yıkama',
        "es": 'Comprobación de funcionamiento y purga'},
    'Fällen bzw. Stückfällung': {
        "en": 'Felling or sectional felling', "tr": 'Kesim veya parçalı kesim',
        "es": 'Tala o tala por tramos'},
    'Füllsteine einbringen': {
        "en": 'Place the fill stones', "tr": 'Dolgu taşlarını yerleştirme',
        "es": 'Colocar la piedra de relleno'},
}


# ── Assumption notes ────────────────────────────────────────────────────
#
# What the pro forwards to a customer as the terms of the quote.

NOTES: dict[str, dict[str, str]] = {
    'Außenbeläge werden frostsicher und mit Gefälle ausgeführt. Abdichtung und Drainageschicht sind enthalten; der tragende Untergrund wird als normgerecht angenommen.': {
        "en": 'Outdoor coverings are laid frost-proof and with a fall. Waterproofing and the drainage layer are included; the load-bearing base is assumed to meet the standards.', "tr": 'Dış mekân kaplamaları dona dayanıklı ve eğimli uygulanır. Su yalıtımı ve drenaj katmanı dahildir; taşıyıcı zeminin standartlara uygun olduğu varsayılır.',
        "es": 'Los revestimientos exteriores se colocan resistentes a las heladas y con pendiente. La impermeabilización y la capa drenante están incluidas; se supone que la base portante cumple la normativa.'},
    'Bei deutlichem Farbwechsel, besonders dunkel auf hell oder bei intensiven Farbtönen, ist ein dritter Anstrich erforderlich. Er ist im Preis berücksichtigt.': {
        "en": 'A marked colour change, especially dark to light or with intense shades, needs a third coat. It is included in the price.', "tr": 'Belirgin renk değişiminde, özellikle koyudan açığa veya yoğun tonlarda, üçüncü kat boya gerekir. Bu fiyata dahildir.',
        "es": 'Un cambio de color marcado, sobre todo de oscuro a claro o con tonos intensos, requiere una tercera mano. Está incluida en el precio.'},
    'Bei länger zurückliegender Wartung ist mit zusätzlichem Reinigungs- und Teileaufwand zu rechnen. Ein üblicher Mehraufwand ist im Preis berücksichtigt; größere Reparaturen werden nach Aufwand verrechnet.': {
        "en": 'If the last service was a long time ago, expect additional cleaning and parts. The usual extra work is included in the price; larger repairs are charged by time and material.', "tr": 'Son bakım uzun zaman önce yapıldıysa ek temizlik ve parça ihtiyacı beklenmelidir. Olağan ek iş fiyata dahildir; büyük onarımlar harcanan emek ve malzemeye göre faturalandırılır.',
        "es": 'Si el último mantenimiento fue hace tiempo, hay que contar con limpieza y piezas adicionales. El trabajo adicional habitual está incluido en el precio; las reparaciones mayores se facturan según tiempo y material.'},
    'Bei vollflächiger Verklebung ist der Belag bis zur Aushärtung des Klebstoffs nach Herstellerangabe nur eingeschränkt belastbar.': {
        "en": 'With fully bonded installation, the covering can only be used with restrictions until the adhesive has cured as specified by the manufacturer.', "tr": 'Tam yüzey yapıştırmada kaplama, yapıştırıcı üreticinin belirttiği şekilde kürlenene kadar ancak sınırlı olarak kullanılabilir.',
        "es": 'Con encolado total, el revestimiento solo admite un uso limitado hasta que el adhesivo haya fraguado según las indicaciones del fabricante.'},
    'Das Angebot gilt für den Aufbau auf einem tragfähigen, trockenen Bestand. Rückbau und Entsorgung des alten Dachaufbaus sind nicht enthalten.': {
        "en": 'The quote assumes building up on a sound, dry existing structure. Removal and disposal of the old roof build-up are not included.', "tr": 'Teklif, sağlam ve kuru mevcut yapı üzerine uygulama için geçerlidir. Eski çatı katmanlarının sökümü ve bertarafı dahil değildir.',
        "es": 'La oferta parte de construir sobre una base existente firme y seca. El desmontaje y la eliminación de la antigua estructura de cubierta no están incluidos.'},
    'Das Ausbessern rissiger oder abblätternder Stellen (lose Teile entfernen, Risse schließen, spachteln) ist im Preis berücksichtigt. Großflächige Putzschäden, Schimmel und Feuchteschäden sind nicht enthalten.': {
        "en": 'Repairing cracked or flaking areas (removing loose material, closing cracks, filling) is included in the price. Extensive plaster damage, mould and damp damage are not included.', "tr": 'Çatlak veya dökülen yerlerin onarımı (gevşek parçaların alınması, çatlakların kapatılması, macunlama) fiyata dahildir. Geniş sıva hasarları, küf ve nem hasarları dahil değildir.',
        "es": 'La reparación de zonas agrietadas o desconchadas (retirar partes sueltas, cerrar grietas, emplastecer) está incluida en el precio. Los daños extensos en el enlucido, el moho y los daños por humedad no están incluidos.'},
    'Das Entfernen loser und abblätternder Altanstriche ist im Preis berücksichtigt. Schäden am Holz darunter werden nach Aufwand verrechnet.': {
        "en": 'Removing loose and flaking old paint is included in the price. Damage to the wood underneath is charged by time and material.', "tr": 'Gevşek ve dökülen eski boyanın alınması fiyata dahildir. Altındaki ahşaptaki hasarlar harcanan emek ve malzemeye göre faturalandırılır.',
        "es": 'La eliminación de pintura vieja suelta o desconchada está incluida en el precio. Los daños en la madera de debajo se facturan según tiempo y material.'},
    'Das Gerüst wird bauseits gestellt; Auf- und Abbau sowie Standzeit sind nicht im Angebot enthalten.': {
        "en": 'The scaffolding is provided by the client; erection, dismantling and hire time are not included in the quote.', "tr": 'İskele mal sahibi tarafından sağlanır; kurulumu, sökümü ve kiralama süresi teklife dahil değildir.',
        "es": 'El andamio lo aporta la propiedad; el montaje, el desmontaje y el tiempo de alquiler no están incluidos en la oferta.'},
    'Das Spachteln bzw. Nivellieren kleinerer Unebenheiten ist im Preis enthalten. Ein vollflächiger Ausgleich größerer Höhenunterschiede ist nicht enthalten und wird nach Aufwand verrechnet.': {
        "en": 'Filling or levelling minor unevenness is included in the price. Full-surface levelling of larger height differences is not included and is charged by time and material.', "tr": 'Küçük pürüzlerin macunlanması veya tesviyesi fiyata dahildir. Büyük yükseklik farklarının tüm yüzeyde tesviyesi dahil değildir ve harcanan emek ve malzemeye göre faturalandırılır.',
        "es": 'El emplastecido o nivelado de pequeñas irregularidades está incluido en el precio. La nivelación de toda la superficie con desniveles mayores no está incluida y se factura según tiempo y material.'},
    'Der Bezugsstoff wird vom Auftraggeber beigestellt; der Materialanteil entfällt. Für Menge und Eignung des beigestellten Stoffs wird nicht gehaftet.': {
        "en": 'The upholstery fabric is supplied by the customer; the material share is dropped. No liability is accepted for the quantity and suitability of the supplied fabric.', "tr": 'Döşemelik kumaş müşteri tarafından sağlanır; malzeme payı düşer. Sağlanan kumaşın miktarı ve uygunluğu için sorumluluk kabul edilmez.',
        "es": 'La tela de tapicería la aporta el cliente; se suprime la parte de material. No se asume responsabilidad por la cantidad ni la idoneidad de la tela aportada.'},
    'Der Heizkörper muss kalt sein und die Heizung während der Arbeiten und der Trocknung abgeschaltet bleiben.': {
        "en": 'The radiator must be cold and the heating must stay off during the work and while drying.', "tr": 'Radyatör soğuk olmalı ve ısıtma, çalışma ve kuruma süresince kapalı kalmalıdır.',
        "es": 'El radiador debe estar frío y la calefacción apagada durante el trabajo y el secado.'},
    'Der Heizkörper wird zum Lackieren abgenommen und wieder montiert; dieser Mehraufwand ist im Preis berücksichtigt. Absperren, Entleeren und Wiederbefüllen der Heizung durch einen Installateur sind nicht enthalten.': {
        "en": 'The radiator is taken down for painting and refitted; this extra work is included in the price. Isolating, draining and refilling the heating system by a plumber are not included.', "tr": 'Radyatör boyama için sökülür ve yeniden takılır; bu ek iş fiyata dahildir. Isıtma sisteminin bir tesisatçı tarafından kapatılması, boşaltılması ve yeniden doldurulması dahil değildir.',
        "es": 'El radiador se desmonta para lacarlo y se vuelve a montar; este trabajo adicional está incluido en el precio. El cierre, vaciado y rellenado de la calefacción por un instalador no están incluidos.'},
    'Diagonal-, Muster- oder versetzte Verlegung erhöht Verlegeaufwand und Verschnitt. Der Mehraufwand ist im Preis berücksichtigt; bei beigestelltem Material ist die Mehrmenge bei der Bestellung einzuplanen.': {
        "en": 'Diagonal, patterned or offset laying increases laying time and offcuts. The extra work is included in the price; if the material is supplied by the client, allow for the extra quantity when ordering.', "tr": 'Çapraz, desenli veya kaydırmalı döşeme işçiliği ve fireyi artırır. Ek iş fiyata dahildir; malzeme mal sahibi tarafından sağlanıyorsa fazla miktar sipariş verilirken hesaba katılmalıdır.',
        "es": 'La colocación en diagonal, con dibujo o desplazada aumenta el trabajo y los recortes. El trabajo adicional está incluido en el precio; si la propiedad aporta el material, debe prever la cantidad adicional al hacer el pedido.'},
    'Die Anmeldung der Anlage beim Netzbetreiber ist enthalten; Zählertausch und Entgelte des Netzbetreibers sind es nicht.': {
        "en": "Registering the system with the grid operator is included; meter replacement and the grid operator's charges are not.", "tr": 'Sistemin şebeke işletmecisine kaydı dahildir; sayaç değişimi ve şebeke işletmecisinin ücretleri dahil değildir.',
        "es": 'El registro de la instalación ante el operador de red está incluido; el cambio de contador y las tarifas del operador de red no.'},
    'Die Anmeldung der Ladeeinrichtung beim Netzbetreiber nach dessen technischen Anschlussbedingungen ist enthalten, eine allfällige Netzverstärkung nicht.': {
        "en": 'Registering the charging point with the grid operator under its technical connection conditions is included; any grid reinforcement is not.', "tr": 'Şarj ünitesinin şebeke işletmecisinin teknik bağlantı koşullarına göre bildirimi dahildir; olası şebeke güçlendirmesi dahil değildir.',
        "es": 'La notificación del punto de recarga al operador de red según sus condiciones técnicas de conexión está incluida; un posible refuerzo de la red no.'},
    'Die Wallbox selbst ist nicht im Preis enthalten; sie wird bauseits beigestellt oder gesondert angeboten.': {
        "en": 'The wallbox itself is not included in the price; it is supplied by the client or quoted separately.', "tr": 'Wallbox cihazının kendisi fiyata dahil değildir; mal sahibi tarafından sağlanır veya ayrıca teklif edilir.',
        "es": 'El wallbox en sí no está incluido en el precio; lo aporta la propiedad o se presupuesta aparte.'},
    'Eine Nachkontrolle ist nicht enthalten; sie und weitere Behandlungen werden nach Aufwand verrechnet.': {
        "en": 'A follow-up inspection is not included; it and any further treatments are charged by time and material.', "tr": 'Kontrol ziyareti dahil değildir; bu ve ek uygulamalar harcanan emek ve malzemeye göre faturalandırılır.',
        "es": 'No se incluye una revisión posterior; esta y los tratamientos adicionales se facturan según tiempo y material.'},
    'Eine Verbundabdichtung im Nassbereich nach ÖNORM B 3407 / DIN 18534 ist nicht enthalten und wird bei Bedarf gesondert angeboten.': {
        "en": 'Bonded waterproofing in wet areas to ÖNORM B 3407 / DIN 18534 is not included and is quoted separately if required.', "tr": "Islak alanlarda ÖNORM B 3407 / DIN 18534'e göre bileşik su yalıtımı dahil değildir; gerekirse ayrıca teklif edilir.",
        "es": 'La impermeabilización adherida en zonas húmedas según ÖNORM B 3407 / DIN 18534 no está incluida y se presupuesta aparte si es necesaria.'},
    'Fliesen- und Malerarbeiten auf der Abdichtung sind nicht Teil dieser Position und werden gesondert angeboten.': {
        "en": 'Tiling and painting on top of the waterproofing are not part of this item and are quoted separately.', "tr": 'Su yalıtımı üzerindeki fayans ve boya işleri bu kalemin parçası değildir ve ayrıca teklif edilir.',
        "es": 'El alicatado y la pintura sobre la impermeabilización no forman parte de esta partida y se presupuestan aparte.'},
    'Für Formate ab 120x240 ist der zusätzliche Aufwand für Transport, Zuschnitt und Verlegung im Preis berücksichtigt.': {
        "en": 'For formats from 120x240 upwards, the extra work for transport, cutting and laying is included in the price.', "tr": '120x240 ve üzeri formatlarda taşıma, kesim ve döşeme için ek iş fiyata dahildir.',
        "es": 'Para formatos a partir de 120x240, el trabajo adicional de transporte, corte y colocación está incluido en el precio.'},
    'Für Ladeeinrichtungen ist ein FI Typ B bzw. Typ A EV erforderlich. Da keiner vorhanden ist, ist die Ergänzung im Preis enthalten.': {
        "en": 'Charging points need an RCD type B or type A EV. As none is installed, adding one is included in the price.', "tr": 'Şarj üniteleri için Tip B veya Tip A EV kaçak akım rölesi gerekir. Mevcut olmadığından eklenmesi fiyata dahildir.',
        "es": 'Los puntos de recarga requieren un diferencial tipo B o tipo A EV. Como no hay ninguno, su instalación está incluida en el precio.'},
    'Großformate ab 60x120 werden zu zweit im Kombiverfahren mit Nivelliersystem verlegt; dieser Aufwand ist im Preis enthalten.': {
        "en": 'Large formats from 60x120 upwards are laid by two people using the buttering-floating method with a levelling system; this work is included in the price.', "tr": '60x120 ve üzeri büyük formatlar, nivelman sistemiyle iki kişi tarafından kombine yöntemle döşenir; bu iş fiyata dahildir.',
        "es": 'Los formatos grandes a partir de 60x120 se colocan entre dos personas mediante el método de doble encolado con sistema nivelador; este trabajo está incluido en el precio.'},
    'Lieferung und Installation an den Betreiber unterliegen dem Nullsteuersatz nach § 12 Abs. 3 UStG, wenn die Anlage auf oder in der Nähe eines Wohngebäudes installiert wird; bei einer Bruttoleistung laut Marktstammdatenregister bis 30 kW (peak) gelten die Voraussetzungen als erfüllt.': {
        "en": 'Supply and installation to the operator are subject to the zero rate under § 12(3) UStG if the system is installed on or near a residential building; for a gross output of up to 30 kW (peak) as registered in the Marktstammdatenregister, the conditions are deemed met.', "tr": "Sistem bir konut binasının üzerine veya yakınına kurulursa, işletmeciye teslim ve kurulum § 12 Abs. 3 UStG uyarınca sıfır oranlı KDV'ye tabidir; Marktstammdatenregister'e göre brüt gücü 30 kW (peak)'e kadar olan sistemlerde koşullar sağlanmış sayılır.",
        "es": 'El suministro y la instalación al operador tributan al tipo cero según el § 12, apdo. 3 UStG si la instalación se monta sobre un edificio residencial o cerca de él; con una potencia bruta de hasta 30 kW (pico) según el Marktstammdatenregister se consideran cumplidas las condiciones.'},
    'Nach einem Wasserschaden muss das Bauteil vor der Sanierung ausgetrocknet sein. Eine technische Trocknung ist nicht enthalten.': {
        "en": 'After water damage, the component must be dried out before remediation. Technical drying is not included.', "tr": 'Su hasarından sonra yapı elemanı sanasyondan önce kurumuş olmalıdır. Teknik kurutma dahil değildir.',
        "es": 'Tras un daño por agua, el elemento debe estar seco antes del saneamiento. El secado técnico no está incluido.'},
    'Nikotin-, Ruß- und Wasserflecken schlagen durch Dispersionsfarbe durch. Der dafür nötige Isoliergrund ist im Preis berücksichtigt.': {
        "en": 'Nicotine, soot and water stains bleed through emulsion paint. The insulating primer this needs is included in the price.', "tr": 'Nikotin, is ve su lekeleri dispersiyon boyanın içinden geçer. Bunun için gereken yalıtım astarı fiyata dahildir.',
        "es": 'Las manchas de nicotina, hollín y agua traspasan la pintura plástica. La imprimación aislante necesaria está incluida en el precio.'},
    'Ob Rauchwarnmelder vorgeschrieben sind und wer sie warten muss (Eigentümer oder Mieter), richtet sich nach dem Baurecht des jeweiligen Landes.': {
        "en": 'Whether smoke alarms are required and who must maintain them (owner or tenant) depends on the building law of the respective state.', "tr": 'Duman dedektörlerinin zorunlu olup olmadığı ve bakımını kimin yapması gerektiği (mal sahibi veya kiracı), ilgili eyaletin yapı mevzuatına bağlıdır.',
        "es": 'Si los detectores de humo son obligatorios y quién debe mantenerlos (propietario o inquilino) depende de la normativa de construcción de cada estado federado.'},
    'Ob für den barrierefreien Umbau eine Förderung in Frage kommt, ist vor Auftragserteilung bei der zuständigen Förderstelle zu klären. Antragstellung ist nicht enthalten.': {
        "en": 'Whether funding is available for the barrier-free conversion should be clarified with the responsible funding body before placing the order. Applying is not included.', "tr": 'Engelsiz dönüşüm için destek alınıp alınamayacağı, sipariş verilmeden önce yetkili destek kurumuyla netleştirilmelidir. Başvuru dahil değildir.',
        "es": 'Si existe una ayuda para la reforma sin barreras debe aclararse con el organismo competente antes de hacer el encargo. La solicitud no está incluida.'},
    'Förderung (Stand 12/2026, bitte prüfen): Der KfW-Zuschuss 455-B kann derzeit nicht beantragt werden; die KfW kündigt den Neustart für den Verlauf des Jahres 2027 an. Ein Antrag ist nur vor Abschluss des Auftrags möglich. Die Pflegekasse kann bis zu 4.180 € je Maßnahme bezuschussen (§ 40 Abs. 4 SGB XI). Antragstellung ist nicht enthalten.': {
        "en": 'Funding (as of 12/2026, please check): the KfW grant 455-B cannot be applied for at present; KfW announces a restart during 2027. An application is only possible before the order is placed. The long-term care fund (Pflegekasse) can contribute up to €4,180 per measure (§ 40(4) SGB XI). Applying is not included.', "tr": "Destek (12/2026 itibarıyla, lütfen kontrol edin): KfW 455-B hibesine şu anda başvurulamıyor; KfW yeniden başlatmayı 2027 yılı içinde duyuruyor. Başvuru yalnızca sipariş verilmeden önce mümkündür. Bakım sigortası (Pflegekasse) önlem başına 4.180 €'ya kadar destek verebilir (§ 40 Abs. 4 SGB XI). Başvuru dahil değildir.",
        "es": 'Ayudas (a 12/2026, compruébelo): la subvención 455-B de KfW no puede solicitarse actualmente; KfW anuncia su reanudación a lo largo de 2027. Solo puede solicitarse antes de cerrar el encargo. La caja de dependencia (Pflegekasse) puede subvencionar hasta 4.180 € por medida (§ 40, apdo. 4 SGB XI). La solicitud no está incluida.'},
    'Ohne funktionierendes Absperrventil muss der Steigstrang abgesperrt werden. Die Abstimmung mit der Hausverwaltung erfolgt bauseits.': {
        "en": "Without a working shut-off valve, the riser has to be shut off. Coordination with the property management is the client's responsibility.", "tr": 'Çalışan bir kapatma vanası yoksa kolon hattı kapatılmalıdır. Bina yönetimiyle koordinasyon mal sahibinin sorumluluğundadır.',
        "es": 'Sin una llave de paso que funcione hay que cerrar la columna montante. La coordinación con la administración de la finca corre a cargo de la propiedad.'},
    'Ohne vorhandene Anschlussdose ist eine neue Zuleitung vom Verteiler erforderlich; sie ist im Preis berücksichtigt.': {
        "en": 'Without an existing connection box, a new supply line from the distribution board is needed; it is included in the price.', "tr": 'Mevcut bir bağlantı kutusu yoksa dağıtım panosundan yeni bir besleme hattı gerekir; bu fiyata dahildir.',
        "es": 'Sin una caja de conexión existente se necesita una nueva línea desde el cuadro eléctrico; está incluida en el precio.'},
    'Preis je Einsatz. Im Monat ergibt sich bei wöchentlicher Reinigung rund das 4,3-Fache, bei dreimal pro Woche das 13-Fache und bei täglicher Reinigung (Montag bis Freitag) das 21,7-Fache.': {
        "en": 'Price per visit. Per month this comes to about 4.3 times with weekly cleaning, 13 times with cleaning three times a week and 21.7 times with daily cleaning (Monday to Friday).', "tr": 'Ziyaret başına fiyat. Aylık olarak haftalık temizlikte yaklaşık 4,3 katı, haftada üç kez temizlikte 13 katı ve günlük temizlikte (pazartesiden cumaya) 21,7 katı tutar.',
        "es": 'Precio por servicio. Al mes supone aproximadamente 4,3 veces con limpieza semanal, 13 veces con limpieza tres veces por semana y 21,7 veces con limpieza diaria (de lunes a viernes).'},
    'Über 30 kW (peak) gilt die Vereinfachungsregel des § 12 Abs. 3 UStG nicht; ob der Nullsteuersatz anwendbar ist, ist im Einzelfall zu prüfen. Das Angebot weist den Regelsteuersatz aus.': {
        "en": 'Above 30 kW (peak) the simplification rule of § 12(3) UStG does not apply; whether the zero rate applies must be checked case by case. The quote shows the standard VAT rate.', "tr": "30 kW (peak) üzerinde § 12 Abs. 3 UStG'nin basitleştirme kuralı uygulanmaz; sıfır oranın geçerli olup olmadığı her durumda ayrıca incelenmelidir. Teklif standart KDV oranını gösterir.",
        "es": 'Por encima de 30 kW (pico) no se aplica la regla de simplificación del § 12, apdo. 3 UStG; si procede el tipo cero debe comprobarse caso por caso. La oferta muestra el tipo general de IVA.'},
    'Das zu montierende Element wird bauseits beigestellt und ist nicht im Preis enthalten. Der Preis umfasst Montage sowie Befestigungs- und Dichtmaterial.': {
        "en": 'The item to be fitted is supplied by the client and is not included in the price. The price covers the fitting plus fixings and sealant.', "tr": 'Monte edilecek eleman müşteri tarafından temin edilir ve fiyata dahil değildir. Fiyat, montaj ile bağlantı ve sızdırmazlık malzemesini kapsar.',
        "es": 'El elemento a montar lo aporta el cliente y no está incluido en el precio. El precio cubre el montaje y el material de fijación y sellado.'},
    'Das Element ist im Preis enthalten. Die Spanne entspricht der angegebenen Ausführung; eine höherwertige Ausführung wird gesondert verrechnet.': {
        "en": 'The item is included in the price. The range corresponds to the specification stated; a higher specification is charged separately.', "tr": 'Eleman fiyata dahildir. Aralık, belirtilen donanıma karşılık gelir; daha üst donanım ayrıca faturalandırılır.',
        "es": 'El elemento está incluido en el precio. La horquilla corresponde a la calidad indicada; una calidad superior se factura aparte.'},
    'Ab dieser Arbeitshöhe ist eine Absturzsicherung erforderlich. Ob Leiter, Hubarbeitsbühne oder Gerüst hängt von Standfläche und Dauer ab; Hubarbeitsbühne und Gerüst sind nicht im Angebot enthalten.': {
        "en": 'Above this working height, fall protection is required. Whether that means a ladder, a mobile platform or a scaffold depends on the standing ground and the duration; a mobile platform and a scaffold are not included in the quote.', "tr": 'Bu çalışma yüksekliğinin üzerinde düşmeye karşı koruma gereklidir. Merdiven, hidrolik platform veya iskeleden hangisinin kullanılacağı zeminin durumuna ve süreye bağlıdır; hidrolik platform ve iskele teklife dahil değildir.',
        "es": 'A partir de esta altura de trabajo se requiere protección anticaídas. Que sea escalera, plataforma elevadora o andamio depende de la superficie de apoyo y de la duración; la plataforma elevadora y el andamio no están incluidos en la oferta.'},
    'Eine feste Wand nimmt die volle Windlast auf und kann nicht eingefahren werden. Pfosten und Fundamente sind auf die örtliche Windlast auszulegen; ab 180 cm Höhe ist ein größerer Fundamentquerschnitt erforderlich.': {
        "en": 'A fixed screen takes the full wind load and cannot be retracted. Posts and foundations must be sized for the local wind load; from 180 cm high, a larger foundation section is required.', "tr": 'Sabit bir duvar rüzgâr yükünün tamamını taşır ve içeri alınamaz. Direkler ve temeller yerel rüzgâr yüküne göre boyutlandırılmalıdır; 180 cm yükseklikten itibaren daha büyük bir temel kesiti gerekir.',
        "es": 'Una pared fija recibe toda la carga de viento y no puede recogerse. Los postes y las cimentaciones deben dimensionarse para la carga de viento local; a partir de 180 cm de altura se requiere una sección de cimentación mayor.'},
    'Eine Stützmauer nimmt Erddruck auf. Ab etwa 1 m Höhe, bei Hanglage oder bei Belastung der Geländeoberkante ist eine statische Bemessung erforderlich. Sie ist nicht im Angebot enthalten und muss vor Arbeitsbeginn vorliegen.': {
        "en": 'A retaining wall carries earth pressure. From roughly 1 m high, on a slope, or where the ground above it is loaded, a structural calculation is required. It is not part of the quote and must be available before work starts.', "tr": 'İstinat duvarı toprak basıncını taşır. Yaklaşık 1 m yükseklikten itibaren, eğimli arazide veya üst kotta yük olması hâlinde statik hesap gereklidir. Teklife dahil değildir ve işe başlamadan önce hazır olmalıdır.',
        "es": 'Un muro de contención soporta el empuje del terreno. A partir de aproximadamente 1 m de altura, en ladera o cuando la coronación soporta cargas, se requiere un cálculo estructural. No está incluido en la oferta y debe estar disponible antes del inicio de los trabajos.'},
    'Grubensohle, Magerbetonbett und Hinterfüllung erfolgen nach Herstellervorgabe. Bei drückendem Grundwasser, Hanglage oder nicht tragfähigem Boden ist eine gesonderte Bemessung erforderlich; sie ist nicht enthalten.': {
        "en": "The excavation base, lean-concrete bed and backfill follow the manufacturer's specification. Where there is groundwater under pressure, a slope, or unsound soil, a separate calculation is required; it is not included.", "tr": 'Kazı tabanı, grobeton yatağı ve geri dolgu üretici talimatına göre yapılır. Basınçlı yeraltı suyu, eğimli arazi veya taşıma gücü yetersiz zemin hâlinde ayrı bir hesap gereklidir; dahil değildir.',
        "es": 'La base de la excavación, la cama de hormigón de limpieza y el relleno se ejecutan según las indicaciones del fabricante. Con agua freática a presión, en ladera o con suelo no portante se requiere un cálculo aparte; no está incluido.'},
    'Für Schäden an Gebäuden, Leitungen und Bepflanzung im Fallbereich besteht Haftpflichtversicherung. Der Fallbereich ist vor Arbeitsbeginn zu räumen; nicht entfernte Gegenstände sind nicht gedeckt.': {
        "en": 'Damage to buildings, services and planting within the felling zone is covered by liability insurance. The felling zone must be cleared before work starts; items left in place are not covered.', "tr": 'Devrilme alanındaki binalara, hatlara ve bitkilere verilecek zararlar sorumluluk sigortası kapsamındadır. Devrilme alanı işe başlamadan önce boşaltılmalıdır; kaldırılmayan eşyalar kapsam dışıdır.',
        "es": 'Los daños a edificios, conducciones y plantaciones dentro de la zona de caída están cubiertos por el seguro de responsabilidad civil. La zona de caída debe despejarse antes de comenzar; los objetos no retirados no están cubiertos.'},
    'Beistellung der Tapete durch den Auftraggeber ist möglich; der Materialanteil entfällt dann. Für Maßhaltigkeit, Chargengleichheit und ausreichende Menge beigestellter Ware wird nicht gehaftet.': {
        "en": 'The client may supply the wallpaper, in which case the material element falls away. No liability is accepted for the dimensional accuracy, batch consistency or sufficiency of goods supplied by the client.', "tr": 'Duvar kâğıdının müşteri tarafından temin edilmesi mümkündür; bu durumda malzeme payı düşer. Müşteri tarafından temin edilen malın ölçü doğruluğu, parti aynılığı ve miktar yeterliliği için sorumluluk kabul edilmez.',
        "es": 'El cliente puede aportar el papel pintado, en cuyo caso se descuenta la parte de material. No se asume responsabilidad por la exactitud dimensional, la homogeneidad de lote ni la cantidad suficiente del material aportado.'},
    'Geölte Böden brauchen eine Nachpflege — je nach Beanspruchung nach 6 bis 12 Monaten, danach jährlich. Pflegeöl und Nachpflege sind nicht enthalten.': {
        "en": 'Oiled floors need re-oiling — after six to twelve months depending on wear, and annually thereafter. The maintenance oil and the re-oiling are not included.', "tr": 'Yağlı zeminler bakım gerektirir — kullanıma bağlı olarak 6 ila 12 ay sonra, sonrasında yılda bir. Bakım yağı ve bakım uygulaması dahil değildir.',
        "es": 'Los suelos aceitados necesitan mantenimiento: a los seis o doce meses según el uso, y después anualmente. El aceite de mantenimiento y su aplicación no están incluidos.'},
    'Die Ausgleichsmasse muss vor dem Belag durchtrocknen — je nach Schichtdicke und Produkt 1 bis 7 Tage. Der Raum ist in dieser Zeit nicht begehbar und nicht belegreif.': {
        "en": 'The levelling compound has to dry through before the covering goes down — one to seven days depending on thickness and product. The room cannot be walked on or covered during that time.', "tr": 'Tesviye şapı, kaplamadan önce tamamen kurumalıdır — katman kalınlığına ve ürüne göre 1 ila 7 gün. Bu süre boyunca oda ne kullanılabilir ne de kaplanabilir.',
        "es": 'La masilla niveladora debe secar por completo antes de colocar el pavimento: de uno a siete días según el espesor y el producto. Durante ese tiempo la estancia no es transitable ni apta para revestir.'},
    'In Gebäuden vor 1990 können Wand- und Deckenaufbauten, Rohrisolierungen, Schächte und Brandabschottungen asbesthaltig sein. Wird beim Öffnen Verdachtsmaterial angetroffen, werden die Arbeiten unterbrochen und eine Materialanalyse veranlasst. Analyse und Arbeiten nach TRGS 519 sind nicht im Angebot enthalten.': {
        "en": 'In buildings from before 1990, wall and ceiling build-ups, pipe lagging, ducts and fire-stopping may contain asbestos. If suspect material is found on opening up, work stops and a material analysis is commissioned. The analysis and any work to TRGS 519 are not included in the quote.', "tr": "1990 öncesi binalarda duvar ve tavan katmanları, boru yalıtımları, şaftlar ve yangın durdurucular asbest içerebilir. Açma sırasında şüpheli malzemeye rastlanırsa işler durdurulur ve malzeme analizi yaptırılır. Analiz ve TRGS 519'a göre yapılacak işler teklife dahil değildir.",
        "es": 'En edificios anteriores a 1990, los trasdosados de paredes y techos, los aislamientos de tuberías, los patinillos y los sellados cortafuegos pueden contener amianto. Si al abrir se encuentra material sospechoso, se interrumpen los trabajos y se encarga un análisis del material. El análisis y los trabajos según TRGS 519 no están incluidos en la oferta.'},
    'Anstriche vor etwa 1960 können Blei enthalten. Trockenes Schleifen ist dann unzulässig; staubarme Verfahren sind nicht im Angebot enthalten.': {
        "en": 'Paint from before about 1960 may contain lead. Dry sanding is then not permitted; low-dust methods are not included in the quote.', "tr": 'Yaklaşık 1960 öncesi boyalar kurşun içerebilir. Bu durumda kuru zımparalama yasaktır; az tozlu yöntemler teklife dahil değildir.',
        "es": 'Las pinturas anteriores a 1960 aproximadamente pueden contener plomo. En ese caso no se permite el lijado en seco; los métodos de bajo polvo no están incluidos en la oferta.'},
    'Ohne vorhandene Anschlussdose ist eine neue Zuleitung vom Verteiler erforderlich; nicht im Angebot enthalten.': {
        "en": 'If there is no existing junction box, a new supply line from the distribution board is required; this is not included in the quote.', "tr": 'Mevcut bir bağlantı kutusu yoksa, dağıtım panosundan yeni bir besleme hattı çekilmesi gerekir; teklife dahil değildir.',
        "es": 'Si no existe caja de conexión, se requiere una nueva línea desde el cuadro eléctrico; no está incluida en la oferta.'},
    'Prüfintervalle richten sich nach Nutzung und Landesrecht (Wohnung meist 10 Jahre, Gewerbe kürzer).': {
        "en": 'Inspection intervals depend on use and regional law (usually ten years for dwellings, shorter for commercial premises).', "tr": 'Muayene aralıkları kullanıma ve eyalet mevzuatına göre belirlenir (konutlarda genellikle 10 yıl, ticari yerlerde daha kısa).',
        "es": 'Los intervalos de revisión dependen del uso y de la normativa autonómica (en viviendas, por lo general diez años; en locales comerciales, menos).'},
    'RDKS-Sensoren werden geprüft; Ersatz bei Defekt nach Aufwand.': {
        "en": 'TPMS sensors are checked; replacement of faulty ones is charged on a time-and-materials basis.', "tr": 'Lastik basınç sensörleri (TPMS) kontrol edilir; arızalı olanların değişimi sarf esasına göre faturalandırılır.',
        "es": 'Se comprueban los sensores TPMS; su sustitución en caso de avería se factura según el tiempo y el material empleados.'},
    'Radikalschnitt ist zwischen 1. März und 30. September gesetzlich eingeschränkt.': {
        "en": 'Hard cutting back is legally restricted between 1 March and 30 September.', "tr": 'Radikal budama, 1 Mart ile 30 Eylül arasında yasal olarak kısıtlıdır.',
        "es": 'La poda radical está legalmente restringida entre el 1 de marzo y el 30 de septiembre.'},
    'Raumklima 18-24 °C und 45-65 % rel. Luftfeuchte sind bauseits sicherzustellen.': {
        "en": 'The client must ensure indoor conditions of 18-24 °C and 45-65 % relative humidity.', "tr": '18-24 °C oda sıcaklığı ve %45-65 bağıl nem koşullarının sağlanması mal sahibine aittir.',
        "es": 'La propiedad debe garantizar unas condiciones ambientales de 18-24 °C y 45-65 % de humedad relativa.'},
    'Rollrasen muss innerhalb von 24 Stunden nach Lieferung verlegt und gewässert werden. Der Termin ist witterungs- und lieferabhängig.': {
        "en": 'Turf must be laid and watered within 24 hours of delivery. The date depends on the weather and on delivery.', "tr": 'Hazır çim, teslimattan sonraki 24 saat içinde serilmeli ve sulanmalıdır. Tarih hava koşullarına ve teslimata bağlıdır.',
        "es": 'El césped en rollo debe colocarse y regarse dentro de las 24 horas siguientes a su entrega. La fecha depende de la meteorología y del suministro.'},
    'Schlüsselübergabe ist zu vereinbaren; Schlüsselverwaltung nach Absprache.': {
        "en": 'Handover of keys must be arranged; key-holding by agreement.', "tr": 'Anahtar teslimi ayrıca kararlaştırılmalıdır; anahtar saklama hizmeti mutabakata bağlıdır.',
        "es": 'La entrega de llaves debe acordarse; la custodia de llaves, según convenio.'},
    'Schäden durch Fremdkörper (Feuchttücher, Hygieneartikel) sind nicht vom Angebot gedeckt.': {
        "en": 'Damage caused by foreign objects (wet wipes, sanitary products) is not covered by this quote.', "tr": 'Yabancı cisimlerin (ıslak mendil, hijyen ürünleri) yol açtığı hasarlar bu teklif kapsamında değildir.',
        "es": 'Los daños causados por cuerpos extraños (toallitas, productos de higiene) no están cubiertos por esta oferta.'},
    'Sind mehrere Abläufe betroffen, liegt die Ursache meist im Fallstrang. Fallstrangreinigung und ggf. Kamerabefahrung werden gesondert verrechnet.': {
        "en": 'If several drains are affected, the cause usually lies in the soil stack. Cleaning the stack and, where needed, a camera survey are charged separately.', "tr": 'Birden fazla gider etkilenmişse, sorunun kaynağı genellikle ana düşey borudur. Düşey borunun temizliği ve gerekirse kamera ile inceleme ayrıca faturalandırılır.',
        "es": 'Si hay varios desagües afectados, la causa suele estar en la bajante. La limpieza de la bajante y, en su caso, la inspección con cámara se facturan aparte.'},
    'Sockelausbildung, Laibungen, Rollladenkästen, Fensterbänke und Dachanschluss sind gesondert zu bewerten. Sie bestimmen die Bauphysik des Systems und sind hier nur pauschal berücksichtigt.': {
        "en": 'The plinth detail, reveals, roller-shutter boxes, window sills and the roof junction have to be assessed separately. They govern the building physics of the system and are only allowed for as a lump sum here.', "tr": 'Sokel detayı, pervaz yüzeyleri, panjur kutuları, denizlikler ve çatı bağlantısı ayrıca değerlendirilmelidir. Bunlar sistemin yapı fiziğini belirler ve burada yalnızca götürü olarak dikkate alınmıştır.',
        "es": 'El detalle de zócalo, las mochetas, las cajas de persiana, los vierteaguas y el encuentro con la cubierta deben valorarse por separado. Determinan la física constructiva del sistema y aquí solo se consideran a tanto alzado.'},
    'Staubschutz und tägliche Grobreinigung sind enthalten. Feinreinigung nicht enthalten.': {
        "en": 'Dust protection and daily rough cleaning are included. Final detailed cleaning is not.', "tr": 'Toz koruması ve günlük kaba temizlik dahildir. İnce temizlik dahil değildir.',
        "es": 'La protección contra el polvo y la limpieza basta diaria están incluidas. La limpieza fina no.'},
    'Transportversicherung deckt den gesetzlichen Rahmen; Höherwertversicherung auf Wunsch.': {
        "en": 'Transport insurance covers the statutory limits; higher-value cover is available on request.', "tr": 'Nakliye sigortası yasal çerçeveyi kapsar; talep hâlinde yüksek değer sigortası yapılabilir.',
        "es": 'El seguro de transporte cubre los límites legales; a petición, se puede contratar cobertura de mayor valor.'},
    'Trocknung und Folgeschäden (Maler, Boden) sind nicht enthalten.': {
        "en": 'Drying out and consequential damage (painting, flooring) are not included.', "tr": 'Kurutma ve dolaylı hasarlar (boya, zemin) dahil değildir.',
        "es": 'El secado y los daños derivados (pintura, suelo) no están incluidos.'},
    'Untergrund wird als eben und tragfähig angenommen. Ausgleichsarbeiten sind nicht enthalten.': {
        "en": 'The substrate is assumed to be level and sound. Levelling work is not included.', "tr": 'Zeminin düz ve taşıyıcı olduğu varsayılmaktadır. Tesviye işleri dahil değildir.',
        "es": 'Se presupone que el soporte es plano y firme. Los trabajos de nivelación no están incluidos.'},
    'Verbundabdichtung im Nassbereich nach ÖNORM B 3407 / DIN 18534 ist enthalten.': {
        "en": 'A bonded waterproofing membrane in the wet area to ÖNORM B 3407 / DIN 18534 is included.', "tr": "Islak hacimlerde ÖNORM B 3407 / DIN 18534'e uygun sürme su yalıtımı dahildir.",
        "es": 'Se incluye la impermeabilización adherida en la zona húmeda según ÖNORM B 3407 / DIN 18534.'},
    'Verschleißteile (Kette, Bremsbeläge, Züge) sind nicht enthalten.': {
        "en": 'Wear parts (chain, brake pads, cables) are not included.', "tr": 'Aşınan parçalar (zincir, fren balatası, teller) dahil değildir.',
        "es": 'Las piezas de desgaste (cadena, pastillas de freno, cables) no están incluidas.'},
    'Viele Smart-Home-Aktoren benötigen einen Neutralleiter in der Schalterdose. Fehlt er, ist eine Leitungsergänzung nötig; Mehraufwand nach Aufwand.': {
        "en": 'Many smart-home actuators need a neutral conductor in the switch box. If there is none, additional wiring is required; the extra work is charged on a time-and-materials basis.', "tr": 'Birçok akıllı ev aktüatörü, anahtar kutusunda nötr iletken gerektirir. Yoksa hat takviyesi gerekir; ek iş yükü sarf esasına göre faturalandırılır.',
        "es": 'Muchos actuadores domóticos necesitan un conductor neutro en la caja del interruptor. Si no lo hay, se requiere cableado adicional; el sobrecoste se factura según el tiempo y el material empleados.'},
    'Vor Grabarbeiten sind Leitungspläne einzuholen. Schäden an nicht eingemessenen Leitungen sind nicht vom Angebot gedeckt.': {
        "en": 'Utility plans must be obtained before any excavation. Damage to unsurveyed services is not covered by this quote.', "tr": 'Kazı işlerinden önce altyapı planları temin edilmelidir. Ölçülmemiş hatlarda oluşan hasarlar bu teklif kapsamında değildir.',
        "es": 'Antes de excavar deben solicitarse los planos de servicios. Los daños en conducciones no replanteadas no están cubiertos por esta oferta.'},
    'Vor Verlegung ist die Belegreife des Estrichs mittels CM-Messung nachzuweisen (Zementestrich max. 2,0 CM-%, mit Fußbodenheizung 1,8). Die Messung ist nicht enthalten; bei zu hoher Restfeuchte verschiebt sich der Termin.': {
        "en": 'Before laying, the screed must be shown to be ready to cover by CM (carbide) measurement (cement screed max. 2.0 CM-%, 1.8 with underfloor heating). The measurement is not included; if residual moisture is too high the date is postponed.', "tr": 'Döşemeden önce şapın kaplamaya hazır olduğu CM ölçümüyle belgelenmelidir (çimento şapta azami %2,0 CM, yerden ısıtmalıda %1,8). Ölçüm dahil değildir; kalıntı nem yüksekse tarih ertelenir.',
        "es": 'Antes de la colocación debe acreditarse la aptitud de la solera mediante medición CM (mortero de cemento máx. 2,0 CM-%; con suelo radiante, 1,8). La medición no está incluida; si la humedad residual es excesiva, la fecha se aplaza.'},
    'Vor dem Bohren wird eine Leitungsortung durchgeführt. Für nicht ortbare Altleitungen wird keine Haftung übernommen.': {
        "en": 'Cable and pipe detection is carried out before drilling. No liability is accepted for old services that cannot be detected.', "tr": 'Delme işleminden önce hat tespiti yapılır. Tespit edilemeyen eski hatlar için sorumluluk kabul edilmez.',
        "es": 'Antes de taladrar se realiza una detección de conducciones. No se asume responsabilidad por instalaciones antiguas no detectables.'},
    'Wanddurchführung wird fachgerecht abgedichtet; Putz- und Malerarbeiten sind nicht enthalten.': {
        "en": 'The wall penetration is sealed to a professional standard; plastering and painting are not included.', "tr": 'Duvar geçişi tekniğine uygun şekilde sızdırmaz hâle getirilir; sıva ve boya işleri dahil değildir.',
        "es": 'El pasamuros se sella conforme a la técnica; los trabajos de enlucido y pintura no están incluidos.'},
    'Wasser-, Abwasser- und Elektroanschlüsse werden an geeigneter Position als vorhanden angenommen.': {
        "en": 'Water, waste water and electrical connections are assumed to exist in a suitable position.', "tr": 'Su, atık su ve elektrik bağlantılarının uygun konumda mevcut olduğu varsayılmaktadır.',
        "es": 'Se presupone que existen tomas de agua, desagüe y electricidad en una posición adecuada.'},
    'Wasseranschluss mit ausreichendem Druck und Durchfluss ist bauseits bereitzustellen. Druckerhöhung ist nicht enthalten.': {
        "en": 'A water connection with adequate pressure and flow is to be provided by the client. Pressure boosting is not included.', "tr": 'Yeterli basınç ve debiye sahip su bağlantısı mal sahibi tarafından sağlanmalıdır. Basınç yükseltme dahil değildir.',
        "es": 'La propiedad debe facilitar una toma de agua con presión y caudal suficientes. El grupo de presión no está incluido.'},
    'Wertgegenstände und persönliche Unterlagen sind vor Beginn zu entnehmen.': {
        "en": 'Valuables and personal documents must be removed before work starts.', "tr": 'Değerli eşyalar ve kişisel belgeler işe başlamadan önce alınmalıdır.',
        "es": 'Los objetos de valor y la documentación personal deben retirarse antes de comenzar.'},
    'Wurzelstock fräsen oder roden ist nicht enthalten und wird gesondert angeboten.': {
        "en": 'Stump grinding or removal is not included and is quoted separately.', "tr": 'Kütük frezeleme veya sökümü dahil değildir, ayrıca teklif edilir.',
        "es": 'El destoconado o la extracción del tocón no están incluidos y se ofertan por separado.'},
    'Wände werden als lot- und fluchtgerecht angenommen; Ausgleich nach Aufwand.': {
        "en": 'Walls are assumed to be plumb and in line; making good is charged on a time-and-materials basis.', "tr": 'Duvarların şakülünde ve hizasında olduğu varsayılmaktadır; tesviye sarf esasına göre faturalandırılır.',
        "es": 'Se presupone que los muros están a plomo y alineados; su nivelación se factura según el tiempo y el material empleados.'},
    'Zeitweise Abschaltung der Stromversorgung ist erforderlich.': {
        "en": 'The power supply has to be switched off temporarily.', "tr": 'Elektrik beslemesinin geçici olarak kesilmesi gerekir.',
        "es": 'Es necesario interrumpir temporalmente el suministro eléctrico.'},
    'Zwischen den Anstrichen sind Trocknungszeiten einzuhalten. Die Räume sind während der Arbeiten und mindestens 24 Stunden danach nur eingeschränkt nutzbar.': {
        "en": 'Drying times between coats must be observed. The rooms are only usable to a limited extent during the work and for at least 24 hours afterwards.', "tr": 'Katlar arasında kuruma sürelerine uyulmalıdır. Odalar, çalışmalar sırasında ve sonrasında en az 24 saat boyunca ancak sınırlı ölçüde kullanılabilir.',
        "es": 'Deben respetarse los tiempos de secado entre manos. Las estancias solo podrán usarse de forma limitada durante los trabajos y al menos 24 horas después.'},
    'Öffnen und Verschließen von Wand bzw. Boden ist enthalten; Oberflächenwiederherstellung nicht.': {
        "en": 'Opening up and closing the wall or floor is included; restoring the surface finish is not.', "tr": 'Duvar veya zeminin açılması ve kapatılması dahildir; yüzey kaplamasının eski hâline getirilmesi dahil değildir.',
        "es": 'La apertura y el cierre del muro o del suelo están incluidos; la reposición del acabado superficial no.'},
    'Fliesen- und Malerarbeiten erfolgen durch das Folgegewerk und sind nicht enthalten.': {
        "en": 'Tiling and painting are carried out by the follow-on trade and are not included.', "tr": 'Fayans ve boya işleri takip eden meslek grubu tarafından yapılır ve dahil değildir.',
        "es": 'El alicatado y la pintura los ejecuta el gremio posterior y no están incluidos.'},
    'Fliesen-, Maler- und Elektroarbeiten sind nicht enthalten.': {
        "en": 'Tiling, painting and electrical work are not included.', "tr": 'Fayans, boya ve elektrik işleri dahil değildir.',
        "es": 'Los trabajos de alicatado, pintura y electricidad no están incluidos.'},
    'Funktionsfähiges Absperrventil wird vorausgesetzt.': {
        "en": 'A working shut-off valve is assumed to be in place.', "tr": 'Çalışır durumda bir kesme vanası bulunduğu varsayılmaktadır.',
        "es": 'Se presupone que existe una llave de corte en funcionamiento.'},
    'Fällungen und starke Rückschnitte sind vielerorts genehmigungspflichtig (AT: Baumschutzgesetze der Länder und Gemeinden, DE: kommunale Baumschutzsatzungen). Die Genehmigung ist bauseits einzuholen und muss vor Arbeitsbeginn vorliegen.': {
        "en": 'Felling and hard pruning require a permit in many places (Austria: provincial and municipal tree protection laws; Germany: municipal tree protection by-laws). The client must obtain the permit and it must be in hand before work starts.', "tr": 'Ağaç kesimi ve sert budama birçok yerde izne tabidir (AT: eyalet ve belediye ağaç koruma yasaları; DE: belediye ağaç koruma yönetmelikleri). İznin alınması mal sahibine aittir ve işe başlamadan önce hazır olmalıdır.',
        "es": 'La tala y las podas severas requieren autorización en muchos lugares (Austria: leyes de protección del arbolado de los estados y municipios; Alemania: ordenanzas municipales de protección del arbolado). La propiedad debe obtener la autorización, que ha de estar disponible antes del inicio de los trabajos.'},
    'Förderungsabwicklung ist nicht enthalten.': {
        "en": 'Handling of grant applications is not included.', "tr": 'Teşvik başvurularının yürütülmesi dahil değildir.',
        "es": 'La tramitación de subvenciones no está incluida.'},
    'Notdienst-Stundensatz (Nacht, Sonn- und Feiertag) ist in den Positionen enthalten.': {
        "en": 'The emergency hourly rate (night, Sundays and public holidays) is included in the line items.', "tr": 'Acil servis saat ücreti (gece, pazar ve resmî tatil) kalemlere dahildir.',
        "es": 'La tarifa horaria de urgencia (noche, domingos y festivos) está incluida en las partidas.'},
    'Für Verkauf oder Vermietung wird der Befund auf den Übergabestichtag ausgestellt.': {
        "en": 'For a sale or letting, the certificate is issued as of the handover date.', "tr": 'Satış veya kiralama için rapor, devir tarihi esas alınarak düzenlenir.',
        "es": 'En caso de venta o alquiler, el certificado se emite con fecha de la entrega.'},
    'Für diese Arbeiten ist ein Gerüst erforderlich; es ist nicht im Angebot enthalten.': {
        "en": 'Scaffolding is required for this work; it is not included in the quote.', "tr": 'Bu işler için iskele gereklidir; teklife dahil değildir.',
        "es": 'Estos trabajos requieren andamio, que no está incluido en la oferta.'},
    'Für eine bodengleiche Dusche ist eine ausreichende Aufbauhöhe erforderlich. Ist sie nicht gegeben, sind Ablaufvariante oder Aufbau anzupassen; Mehraufwand nach Aufwand.': {
        "en": 'A level-access shower needs sufficient build-up height. If it is not available, either the drain type or the build-up must be adapted; the extra work is charged on a time-and-materials basis.', "tr": 'Zemine sıfır duş için yeterli yapı yüksekliği gereklidir. Yoksa gider tipi veya yapı katmanı uyarlanmalıdır; ek işler sarf esasına göre faturalandırılır.',
        "es": 'Una ducha a ras de suelo requiere una altura de montaje suficiente. Si no la hay, debe adaptarse el tipo de desagüe o la composición del suelo; el sobrecoste se factura según el tiempo y el material empleados.'},
    'Für kleine Flächen gilt eine Mindestpauschale je Einsatz — Anfahrt und Rüstzeit fallen unabhängig von der Größe an.': {
        "en": 'A minimum flat rate applies per visit for small areas — travel and set-up time arise regardless of size.', "tr": 'Küçük alanlar için her müdahalede asgari bir götürü ücret geçerlidir — yol ve hazırlık süresi alandan bağımsız olarak oluşur.',
        "es": 'En superficies pequeñas se aplica una tarifa mínima por intervención: el desplazamiento y el tiempo de preparación se producen con independencia del tamaño.'},
    'Geländer und Handlauf sind nicht enthalten und werden gesondert angeboten.': {
        "en": 'Balustrade and handrail are not included and are quoted separately.', "tr": 'Korkuluk ve tutamak dahil değildir, ayrıca teklif edilir.',
        "es": 'La barandilla y el pasamanos no están incluidos y se ofertan por separado.'},
    'Genehmigung für die Nutzung öffentlichen Grundes ist bauseits einzuholen.': {
        "en": 'Permission to use public land must be obtained by the client.', "tr": 'Kamusal alanın kullanımı için izin alınması mal sahibine aittir.',
        "es": 'La autorización para ocupar la vía pública debe obtenerla la propiedad.'},
    'Geprüfte Geräte erhalten eine Prüfplakette mit Datum der nächsten Prüfung.': {
        "en": 'Tested appliances receive a test label showing the date of the next inspection.', "tr": 'Test edilen cihazlara, bir sonraki muayene tarihini gösteren bir test etiketi yapıştırılır.',
        "es": 'Los aparatos revisados reciben una etiqueta de control con la fecha de la próxima revisión.'},
    'Grenzabstände und Zustimmung des Nachbarn sind bauseits zu klären.': {
        "en": "Boundary distances and the neighbour's consent must be settled by the client.", "tr": 'Sınır mesafeleri ve komşunun onayı mal sahibi tarafından açıklığa kavuşturulmalıdır.',
        "es": 'Las distancias a linderos y el consentimiento del vecino debe gestionarlos la propiedad.'},
    'Halteverbotszonen sind bauseits zu beantragen; Kosten nicht enthalten.': {
        "en": 'No-parking zones must be applied for by the client; the cost is not included.', "tr": 'Park yasağı bölgeleri mal sahibi tarafından talep edilmelidir; masraflar dahil değildir.',
        "es": 'Las zonas de prohibición de estacionamiento debe solicitarlas la propiedad; su coste no está incluido.'},
    'Holzschutz an bewitterten Bauteilen ist je nach Ausrichtung alle 3 bis 6 Jahre zu erneuern. Der Anstrich ist keine dauerhafte Versiegelung.': {
        "en": 'Wood protection on weather-exposed elements has to be renewed every three to six years depending on orientation. The coating is not a permanent seal.', "tr": 'Hava koşullarına maruz yapı elemanlarındaki ahşap koruması, cepheye göre 3 ila 6 yılda bir yenilenmelidir. Boya kalıcı bir yalıtım değildir.',
        "es": 'La protección de la madera en elementos expuestos a la intemperie debe renovarse cada tres a seis años según la orientación. El acabado no es un sellado permanente.'},
    'Hydraulischer Abgleich ist nicht enthalten und wird gesondert angeboten.': {
        "en": 'Hydronic balancing is not included and is quoted separately.', "tr": 'Hidrolik denge ayarı dahil değildir ve ayrıca teklif edilir.',
        "es": 'El equilibrado hidráulico no está incluido y se oferta por separado.'},
    'Im Verteiler ist kein Platz frei. Erweiterung oder Tausch wird gesondert angeboten.': {
        "en": 'There is no free space in the distribution board. Extending or replacing it is quoted separately.', "tr": 'Dağıtım panosunda boş yer yoktur. Genişletme veya değişim ayrıca teklif edilir.',
        "es": 'No hay espacio libre en el cuadro eléctrico. Su ampliación o sustitución se oferta por separado.'},
    'In Altbauten sind Leitungen häufig nicht normgerecht verlegt. Notwendige Anpassungen werden nach Aufwand verrechnet.': {
        "en": 'In older buildings wiring is often not routed to current standards. Any necessary adaptations are charged on a time-and-materials basis.', "tr": 'Eski binalarda hatlar çoğu zaman standartlara uygun döşenmemiştir. Gerekli uyarlamalar sarf esasına göre faturalandırılır.',
        "es": 'En edificios antiguos, las instalaciones a menudo no están tendidas conforme a la norma. Las adaptaciones necesarias se facturan según el tiempo y el material empleados.'},
    'Innen- und Außenlaibungen sind nachzuarbeiten; Malerarbeiten nicht enthalten.': {
        "en": 'Internal and external reveals need making good; painting is not included.', "tr": 'İç ve dış pervaz yüzeylerinin rötuşlanması gerekir; boya işleri dahil değildir.',
        "es": 'Las mochetas interiores y exteriores requieren repaso; la pintura no está incluida.'},
    'Klassische Nullung ohne getrennten Schutzleiter entspricht nicht dem Stand der Technik. Ein Weiterbetrieb nach Eingriff ist unzulässig; die betroffenen Stromkreise sind zu sanieren. Nicht im Angebot enthalten.': {
        "en": 'Classic protective neutralling without a separate earth conductor does not meet current technical standards. Continued operation after any intervention is not permissible; the affected circuits have to be rewired. Not included in the quote.', "tr": 'Ayrı koruma iletkeni olmayan klasik sıfırlama, günümüz tekniğine uygun değildir. Müdahale sonrası kullanıma devam edilmesi caiz değildir; ilgili devreler yenilenmelidir. Teklife dahil değildir.',
        "es": 'La puesta a neutro clásica sin conductor de protección independiente no se ajusta al estado de la técnica. No se admite seguir utilizándola tras una intervención; los circuitos afectados deben sanearse. No está incluido en la oferta.'},
    'Laboranalysen und Materialprüfungen werden gesondert verrechnet.': {
        "en": 'Laboratory analyses and material tests are charged separately.', "tr": 'Laboratuvar analizleri ve malzeme testleri ayrıca faturalandırılır.',
        "es": 'Los análisis de laboratorio y los ensayos de materiales se facturan aparte.'},
    'Leistung ist behördlich vorgeschrieben; Intervalle richten sich nach der Landesverordnung.': {
        "en": 'This service is required by law; the intervals follow the applicable regional regulation.', "tr": 'Bu hizmet yasal olarak zorunludur; aralıklar ilgili eyalet yönetmeliğine göre belirlenir.',
        "es": 'Esta prestación es obligatoria por ley; los intervalos se rigen por la normativa autonómica aplicable.'},
    'Markise ist für die angegebene Windklasse ausgelegt; bei Sturm einzufahren.': {
        "en": 'The awning is rated for the stated wind class; it must be retracted in storms.', "tr": 'Tente belirtilen rüzgâr sınıfına göre tasarlanmıştır; fırtınada içeri alınmalıdır.',
        "es": 'El toldo está dimensionado para la clase de viento indicada; debe recogerse en caso de temporal.'},
    'Montageanleitung und Beschläge sind bauseits beizustellen.': {
        "en": 'Assembly instructions and fittings are to be provided by the client.', "tr": 'Montaj kılavuzu ve donanımlar mal sahibi tarafından temin edilmelidir.',
        "es": 'Las instrucciones de montaje y los herrajes los aporta la propiedad.'},
    'Möbel werden bauseits ausgeräumt bzw. mittig gestellt und abgedeckt.': {
        "en": 'The client clears the furniture out, or moves it to the centre of the room and covers it.', "tr": 'Mobilyalar mal sahibi tarafından boşaltılır ya da odanın ortasına toplanıp örtülür.',
        "es": 'El mobiliario lo retira la propiedad o lo desplaza al centro de la estancia y lo cubre.'},
    'Neue Fugenmasse trocknet farblich anders auf als die gealterte Bestandsfuge. Teilerneuerungen bleiben sichtbar.': {
        "en": 'Fresh grout dries to a different shade than aged existing grout. Partial renewals stay visible.', "tr": 'Yeni derz dolgusu, yaşlanmış mevcut derzden farklı bir tonda kurur. Kısmi yenilemeler görünür kalır.',
        "es": 'La lechada nueva seca con un tono distinto al de la junta existente envejecida. Las renovaciones parciales seguirán siendo visibles.'},
    'Ohne Ersatzfliesen aus derselben Charge ist ein exakt gleicher Farbton und Kaliber nicht erreichbar. Ein sichtbarer Unterschied ist kein Mangel.': {
        "en": 'Without replacement tiles from the same batch, an exact match in shade and calibre cannot be achieved. A visible difference is not a defect.', "tr": 'Aynı partiden yedek fayans olmadan tam olarak aynı renk tonu ve kalibre elde edilemez. Görünür bir fark kusur sayılmaz.',
        "es": 'Sin azulejos de repuesto del mismo lote no es posible lograr un tono y un calibre idénticos. Una diferencia visible no constituye un defecto.'},
    'Ohne FI-Schutzschalter entspricht die Anlage nicht dem Stand der Technik. Bei Eingriffen in den Verteiler ist die Nachrüstung erforderlich (ÖVE/ÖNORM E 8001, DIN VDE 0100-410) und wird gesondert angeboten.': {
        "en": 'Without a residual-current device the installation does not meet current technical standards. When the distribution board is worked on, retrofitting one is required (ÖVE/ÖNORM E 8001, DIN VDE 0100-410) and is quoted separately.', "tr": 'Kaçak akım rölesi olmadan tesisat günümüz tekniğine uygun değildir. Dağıtım panosuna müdahale edildiğinde sonradan takılması zorunludur (ÖVE/ÖNORM E 8001, DIN VDE 0100-410) ve ayrıca teklif edilir.',
        "es": 'Sin interruptor diferencial, la instalación no se ajusta al estado de la técnica. Al intervenir en el cuadro eléctrico es obligatorio instalarlo (ÖVE/ÖNORM E 8001, DIN VDE 0100-410) y se oferta por separado.'},
    'Der Umbau von Stand-WC auf wandhängend erfordert eine Vorwandinstallation mit Spülkasten und tragendem Element. Fliesen-, Trockenbau- und Malerarbeiten sind nicht enthalten.': {
        "en": 'Converting a floor-standing WC to a wall-hung one requires a pre-wall installation with concealed cistern and load-bearing frame. Tiling, drywall and painting work are not included.', "tr": 'Ayaklı klozetten asma klozete geçiş, gömme rezervuar ve taşıyıcı çerçeveli bir ön duvar tesisatı gerektirir. Fayans, alçıpan ve boya işleri dahil değildir.',
        "es": 'El cambio de un inodoro de pie a uno suspendido requiere una instalación tras pared con cisterna empotrada y bastidor portante. Los trabajos de alicatado, pladur y pintura no están incluidos.'},
    'Der Zustand der Bestandsanlage ist nicht bekannt. Zeigt sich beim Öffnen eine nicht normgerechte Ausführung, sind Zusatzarbeiten erforderlich, die nach Aufwand verrechnet werden.': {
        "en": 'The condition of the existing installation is unknown. If opening it up reveals work that does not meet current standards, additional work is required and is charged on a time-and-materials basis.', "tr": 'Mevcut tesisatın durumu bilinmemektedir. Açıldığında standartlara uygun olmayan bir uygulama ortaya çıkarsa, ek işler gerekir ve bunlar sarf esasına göre faturalandırılır.',
        "es": 'Se desconoce el estado de la instalación existente. Si al abrirla se detecta una ejecución no conforme a la norma, serán necesarios trabajos adicionales que se facturarán según el tiempo y el material empleados.'},
    'Der tatsächliche Zeitaufwand ist modellabhängig und richtet sich nach den Herstellervorgaben (Arbeitswerte).': {
        "en": "The actual time required depends on the model and follows the manufacturer's flat-rate labour times.", "tr": 'Gerçek çalışma süresi modele bağlıdır ve üreticinin belirlediği iş değerlerine göre hesaplanır.',
        "es": 'El tiempo real necesario depende del modelo y se rige por los baremos de trabajo del fabricante.'},
    'Die Anfahrtspauschale wird bei Auftragserteilung angerechnet.': {
        "en": 'The call-out fee is credited against the invoice if the job is awarded.', "tr": 'Yol ücreti, iş verilmesi hâlinde faturadan düşülür.',
        "es": 'El importe del desplazamiento se descuenta de la factura si se adjudica el trabajo.'},
    'Die Auswahl bindet an ein Hersteller-Ökosystem; ein späterer Wechsel bedeutet Austausch der Aktoren.': {
        "en": "This choice ties you to one manufacturer's ecosystem; switching later means replacing the actuators.", "tr": 'Bu seçim sizi tek bir üreticinin ekosistemine bağlar; sonradan değiştirmek aktüatörlerin de değişmesi anlamına gelir.',
        "es": 'Esta elección le vincula al ecosistema de un fabricante; cambiar más adelante implica sustituir los actuadores.'},
    'Die Einleitung von Drainagewasser in den Kanal ist genehmigungspflichtig und vielerorts unzulässig. Die Klärung erfolgt bauseits.': {
        "en": "Discharging drainage water into the sewer requires a permit and is prohibited in many places. Clarifying this is the client's responsibility.", "tr": 'Drenaj suyunun kanalizasyona verilmesi izne tabidir ve birçok yerde yasaktır. Bunun açıklığa kavuşturulması mal sahibine aittir.',
        "es": 'El vertido de agua de drenaje a la red de alcantarillado requiere autorización y está prohibido en muchos lugares. Su aclaración corresponde a la propiedad.'},
    'Die Erneuerung der Zuleitungen ist als Zusatzposition kalkuliert.': {
        "en": 'Renewing the supply lines is costed as a separate item.', "tr": 'Besleme hatlarının yenilenmesi ayrı bir kalem olarak hesaplanmıştır.',
        "es": 'La renovación de las acometidas está presupuestada como partida aparte.'},
    'Die Erstmaßnahme umfasst Eingrenzung und Sofortbehebung. Weitergehende Instandsetzung wird nach Aufwand verrechnet.': {
        "en": 'The initial call covers containment and an immediate fix. Any further repair is charged on a time-and-materials basis.', "tr": 'İlk müdahale, sorunun sınırlandırılmasını ve acil giderilmesini kapsar. Daha kapsamlı onarım sarf esasına göre faturalandırılır.',
        "es": 'La primera intervención cubre la contención y la reparación inmediata. Cualquier reparación posterior se factura según el tiempo y el material empleados.'},
    'Die Grundmiete umfasst vier Wochen Standzeit; darüber hinaus wird wochenweise verrechnet.': {
        "en": 'The base hire covers four weeks on site; beyond that it is charged by the week.', "tr": 'Temel kira dört haftalık bekleme süresini kapsar; bunun ötesi haftalık olarak faturalandırılır.',
        "es": 'El alquiler base cubre cuatro semanas de permanencia; a partir de ahí se factura por semanas.'},
    'Die Heizungsanlage muss für die Arbeiten entleert werden; Wiederbefüllung ist enthalten.': {
        "en": 'The heating system has to be drained for this work; refilling is included.', "tr": 'Bu işler için ısıtma tesisatının boşaltılması gerekir; yeniden doldurma dahildir.',
        "es": 'La instalación de calefacción debe vaciarse para estos trabajos; el llenado posterior está incluido.'},
    'Die Koordination der Folgegewerke (Elektro, Maler) ist enthalten; deren Leistungen sind es nicht.': {
        "en": 'Coordinating the follow-on trades (electrical, painting) is included; their own work is not.', "tr": 'Takip eden meslek gruplarının (elektrik, boya) koordinasyonu dahildir; onların işleri dahil değildir.',
        "es": 'La coordinación de los gremios posteriores (electricidad, pintura) está incluida; sus trabajos no.'},
    'Die Räum- und Streupflicht bleibt beim Eigentümer und wird durch diesen Vertrag vertraglich übertragen. Umfang, Zeitfenster und Dokumentation sind im Vertrag festzuhalten.': {
        "en": 'The legal duty to clear and grit remains with the owner and is transferred by this contract. Scope, time windows and record-keeping must be set out in the contract.', "tr": 'Kar temizleme ve tuzlama yükümlülüğü mülk sahibinde kalır ve bu sözleşmeyle devredilir. Kapsam, zaman aralıkları ve belgeleme sözleşmede yazılı olmalıdır.',
        "es": 'La obligación legal de despejar y esparcir sal recae en el propietario y se transfiere mediante este contrato. El alcance, las franjas horarias y la documentación deben fijarse en el contrato.'},
    'Die Räume sind während der Behandlung und der Nachwirkzeit nicht zu betreten.': {
        "en": 'The rooms must not be entered during treatment or the subsequent exposure period.', "tr": 'Uygulama ve etki süresi boyunca odalara girilmemelidir.',
        "es": 'No debe accederse a las estancias durante el tratamiento ni durante el tiempo de actuación posterior.'},
    'Die Sanierung behandelt den Befall, nicht die Ursache. Ohne Beseitigung der Feuchtequelle tritt der Schaden wieder auf; Ursachenermittlung und bauliche Maßnahmen sind nicht enthalten.': {
        "en": 'Remediation treats the infestation, not its cause. Unless the source of moisture is removed the damage will return; investigating the cause and any structural work are not included.', "tr": 'Sanasyon, küfü giderir ancak nedenini gidermez. Nem kaynağı ortadan kaldırılmazsa hasar tekrar eder; neden tespiti ve yapısal önlemler dahil değildir.',
        "es": 'El saneamiento trata la afectación, no su causa. Si no se elimina la fuente de humedad, el daño reaparecerá; la investigación de la causa y las obras estructurales no están incluidas.'},
    'Die Tragfähigkeit der Dachkonstruktion für die Zusatzlast ist vor Montage nachzuweisen.': {
        "en": "The roof structure's capacity to carry the additional load must be verified before installation.", "tr": 'Çatı konstrüksiyonunun ek yükü taşıyabileceği montajdan önce belgelenmelidir.',
        "es": 'Antes del montaje debe acreditarse que la estructura de la cubierta soporta la carga adicional.'},
    'Die Tragfähigkeit des Altanstrichs wird vor Ort mittels Kratz- und Klebebandprobe geprüft. Ist der Untergrund kreidend oder nicht tragfähig, sind Zusatzarbeiten erforderlich.': {
        "en": 'The soundness of the old paint is checked on site with a scratch and tape test. If the substrate is chalking or unsound, additional work is required.', "tr": 'Eski boyanın taşıyıcılığı yerinde çizik ve bant testiyle kontrol edilir. Zemin tebeşirleniyorsa veya taşıyıcı değilse ek işler gerekir.',
        "es": 'La solidez de la pintura antigua se comprueba in situ mediante ensayo de rayado y de cinta adhesiva. Si el soporte pulveriza o no es firme, serán necesarios trabajos adicionales.'},
    'Die erforderliche Aufbauhöhe ist bauseits sicherzustellen; Türen sind ggf. zu kürzen.': {
        "en": 'The client must ensure the required build-up height is available; doors may need to be trimmed.', "tr": 'Gerekli yapı yüksekliğinin sağlanması mal sahibine aittir; kapıların kısaltılması gerekebilir.',
        "es": 'La propiedad debe garantizar la altura de montaje necesaria; puede ser preciso recortar las puertas.'},
    'Die vorgeschriebenen Sicherheitsabstände zu brennbaren Bauteilen sind einzuhalten; bauseits zu prüfen.': {
        "en": 'The prescribed safety clearances to combustible building elements must be observed; to be checked by the client.', "tr": 'Yanıcı yapı elemanlarına karşı öngörülen güvenlik mesafelerine uyulmalıdır; kontrolü mal sahibine aittir.',
        "es": 'Deben respetarse las distancias de seguridad prescritas respecto a elementos constructivos combustibles; su comprobación corresponde a la propiedad.'},
    'Durch die neue Aufbauhöhe können Türblätter zu kürzen sein. Tischlerarbeiten sind nicht enthalten.': {
        "en": 'The new build-up height may mean door leaves have to be trimmed. Joinery work is not included.', "tr": 'Yeni yapı yüksekliği nedeniyle kapı kanatlarının kısaltılması gerekebilir. Marangoz işleri dahil değildir.',
        "es": 'La nueva altura de montaje puede obligar a recortar las hojas de las puertas. Los trabajos de carpintería no están incluidos.'},
    'Ein Identitäts- und Wohnsitznachweis ist vor der Öffnung vorzulegen.': {
        "en": 'Proof of identity and of residence must be produced before the lock is opened.', "tr": 'Kapı açılmadan önce kimlik ve ikamet belgesi ibraz edilmelidir.',
        "es": 'Antes de la apertura debe presentarse un documento de identidad y un justificante de domicilio.'},
    'Ein Messprotokoll der Strecken ist enthalten.': {
        "en": 'A measurement report for the runs is included.', "tr": 'Hatlara ait bir ölçüm protokolü dahildir.',
        "es": 'Se incluye un acta de mediciones de los tramos.'},
    'Ein normgerechter Elektroanschluss mit ausreichender Absicherung wird vorausgesetzt; Anpassungen durch einen Elektriker sind nicht enthalten.': {
        "en": 'A compliant electrical connection with adequate fusing is assumed; any adaptation by an electrician is not included.', "tr": 'Yeterli sigortaya sahip, standartlara uygun bir elektrik bağlantısı olduğu varsayılmaktadır; elektrikçi tarafından yapılacak uyarlamalar dahil değildir.',
        "es": 'Se presupone una conexión eléctrica conforme a la norma y con protección suficiente; las adaptaciones a cargo de un electricista no están incluidas.'},
    'Eine 24-Stunden-Bereitschaft wird als Saisonpauschale unabhängig von der Anzahl der Einsätze verrechnet.': {
        "en": 'A 24-hour standby service is charged as a flat seasonal fee, regardless of how many call-outs occur.', "tr": '24 saatlik hazırbulunuşluk, müdahale sayısından bağımsız olarak sezonluk götürü ücret şeklinde faturalandırılır.',
        "es": 'El servicio de guardia 24 horas se factura como tarifa fija de temporada, con independencia del número de intervenciones.'},
    'Eine Anwachsgarantie setzt die vereinbarte Bewässerung und Pflege voraus und ist nur mit Pflegevertrag möglich.': {
        "en": 'An establishment guarantee depends on the agreed watering and care and is only available with a maintenance contract.', "tr": 'Tutma garantisi, üzerinde anlaşılan sulama ve bakımın yapılmasına bağlıdır ve yalnızca bakım sözleşmesiyle mümkündür.',
        "es": 'La garantía de arraigo exige el riego y los cuidados acordados y solo es posible con un contrato de mantenimiento.'},
    'Eine neue Steuerleitung ist erforderlich und gesondert kalkuliert.': {
        "en": 'A new control cable is required and is costed separately.', "tr": 'Yeni bir kumanda hattı gereklidir ve ayrıca hesaplanmıştır.',
        "es": 'Se requiere una nueva línea de control, presupuestada por separado.'},
    'Eingriffe in tragende Bauteile erfordern eine statische Berechnung und Freigabe. Diese ist nicht im Angebot enthalten und muss vor Arbeitsbeginn vorliegen.': {
        "en": 'Work on load-bearing elements requires a structural calculation and sign-off. This is not part of the quote and must be available before work starts.', "tr": 'Taşıyıcı yapı elemanlarına müdahale, statik hesap ve onay gerektirir. Bu, teklife dahil değildir ve işe başlamadan önce hazır olmalıdır.',
        "es": 'La intervención en elementos portantes requiere un cálculo estructural y su aprobación. No está incluido en la oferta y debe estar disponible antes del inicio de los trabajos.'},
    'Einhaltung der Schallschutzgrenzwerte am Aufstellort ist zu prüfen.': {
        "en": 'Compliance with noise limits at the installation location must be checked.', "tr": 'Kurulum yerindeki gürültü sınır değerlerine uyulup uyulmadığı kontrol edilmelidir.',
        "es": 'Debe comprobarse el cumplimiento de los límites de ruido en el lugar de instalación.'},
    'Elektrobefund bzw. Anlagenprüfung nicht enthalten. Bestehende Leitungen werden als normgerecht angenommen.': {
        "en": 'An electrical inspection certificate or system test is not included. Existing wiring is assumed to meet current standards.', "tr": 'Elektrik raporu veya tesisat muayenesi dahil değildir. Mevcut hatların standartlara uygun olduğu varsayılmaktadır.',
        "es": 'No se incluye el certificado de instalación eléctrica ni la revisión de la instalación. Se presupone que el cableado existente cumple la norma.'},
    'Entleeren und Winterfestmachen der Anlage ist eine jährlich wiederkehrende Leistung und nicht im Einbaupreis enthalten.': {
        "en": 'Draining and winterising the system is an annually recurring service and is not part of the installation price.', "tr": 'Tesisatın boşaltılması ve kışa hazırlanması yıllık tekrarlanan bir hizmettir ve montaj fiyatına dahil değildir.',
        "es": 'El vaciado y la preparación para el invierno son un servicio anual recurrente y no están incluidos en el precio de instalación.'},
    'Entsorgung des Altgeräts ist enthalten.': {
        "en": 'Disposal of the old appliance is included.', "tr": 'Eski cihazın bertarafı dahildir.',
        "es": 'La retirada del aparato antiguo está incluida.'},
    'Entwässerung und Anschluss an den Kanal sind nicht enthalten.': {
        "en": 'Drainage and connection to the sewer are not included.', "tr": 'Drenaj ve kanalizasyon bağlantısı dahil değildir.',
        "es": 'El drenaje y la conexión al alcantarillado no están incluidos.'},
    'Erdarbeiten für eine erdverlegte Zuleitung sind nicht enthalten.': {
        "en": 'Excavation work for a buried supply line is not included.', "tr": 'Yeraltına döşenecek besleme hattı için kazı işleri dahil değildir.',
        "es": 'Los trabajos de excavación para una acometida enterrada no están incluidos.'},
    'Estricharbeiten sind nicht enthalten und erfolgen durch das Folgegewerk.': {
        "en": 'Screed work is not included and is carried out by the follow-on trade.', "tr": 'Şap işleri dahil değildir ve takip eden meslek grubu tarafından yapılır.',
        "es": 'Los trabajos de solera no están incluidos y los ejecuta el gremio posterior.'},
    'Farbtöne und Strukturen wirken auf der Fläche anders als auf der Musterkarte. Ein Musteranstrich vor Ausführung wird empfohlen und ist gesondert zu beauftragen.': {
        "en": 'Colours and textures look different on a full surface than on a sample card. A trial coat before execution is recommended and must be ordered separately.', "tr": 'Renkler ve dokular geniş yüzeyde numune kartındakinden farklı görünür. Uygulamadan önce numune boyama önerilir ve ayrıca sipariş edilmelidir.',
        "es": 'Los tonos y las texturas se perciben de forma distinta en la superficie que en la carta de muestras. Se recomienda una pintura de muestra previa, que debe encargarse por separado.'},
    'Fertigung erst nach Aufmaß vor Ort. Maßabweichungen zum Plan können den Preis ändern.': {
        "en": 'Manufacture begins only after on-site measurement. Deviations from the plan dimensions can change the price.', "tr": 'Üretim ancak yerinde ölçüm sonrası başlar. Plandan sapan ölçüler fiyatı değiştirebilir.',
        "es": 'La fabricación comienza solo tras la medición in situ. Las desviaciones respecto a las medidas del plano pueden alterar el precio.'},
    'Ab 3 m Raumhöhe ist eine Arbeitsbühne oder ein Gerüst erforderlich; nicht enthalten.': {
        "en": 'From 3 m ceiling height a platform or scaffold is required; not included.', "tr": '3 m tavan yüksekliğinden itibaren çalışma platformu veya iskele gerekir; dahil değildir.',
        "es": 'A partir de 3 m de altura se requiere plataforma o andamio; no incluido.'},
    'Ab etwa 0,5 m² Befall ist nach Umweltbundesamt-Leitfaden eine fachgerechte Sanierung mit Abschottung erforderlich. Ursachenklärung, Trocknung und ggf. Raumluftmessung sind nicht enthalten.': {
        "en": 'From roughly 0.5 m² of growth the Umweltbundesamt guidance requires professional remediation under containment. Establishing the cause, drying and any air testing are not included.', "tr": "Yaklaşık 0,5 m²'den fazla küf için Umweltbundesamt kılavuzuna göre izolasyonlu profesyonel sanitasyon gerekir. Neden tespiti, kurutma ve gerekirse iç hava ölçümü dahil değildir.",
        "es": 'A partir de unos 0,5 m² afectados, la guía del Umweltbundesamt exige un saneamiento profesional con confinamiento. No se incluyen el diagnóstico de la causa, el secado ni la medición del aire.'},
    'Abholung und Rücklieferung in die Werkstatt sind enthalten.': {
        "en": 'Collection and return to the workshop are included.', "tr": 'Atölyeye alım ve geri teslim dahildir.',
        "es": 'La recogida y la devolución al taller están incluidas.'},
    'Abrechnung nach tatsächlichem Aufwand; angefangene Viertelstunden werden gerundet.': {
        "en": 'Charged on time and material; part quarter-hours are rounded.', "tr": 'Gerçek harcamaya göre faturalanır; başlanan çeyrek saatler yuvarlanır.',
        "es": 'Se factura por tiempo real; los cuartos de hora iniciados se redondean.'},
    'Abschleifen setzt eine ausreichende Nutzschicht voraus. Bei zu geringer Restdicke oder durchgeschliffenen Stellen ist eine Sanierung nicht möglich; die Prüfung erfolgt vor Ort.': {
        "en": 'Sanding requires enough wear layer. Where too little remains, or where it has been sanded through, restoration is not possible; this is checked on site.', "tr": 'Zımpara için yeterli aşınma tabakası gerekir. Kalan kalınlık azsa veya delinmişse restorasyon mümkün değildir; kontrol yerinde yapılır.',
        "es": 'El acuchillado exige capa de uso suficiente. Si queda poco espesor o hay zonas pasadas, no es posible restaurar; se comprueba in situ.'},
    'Abtransport und Deponiegebühren sind kalkuliert; Mulde bauseits stellplatzpflichtig.': {
        "en": 'Haulage and tip fees are included; the customer must provide a permit for the skip.', "tr": 'Nakliye ve döküm ücretleri hesaba dahildir; konteyner yeri müşteri tarafından izinlendirilir.',
        "es": 'Transporte y tasas de vertedero incluidos; el cliente debe gestionar el permiso del contenedor.'},
    'Abtransport und Entsorgung des Grünschnitts sind kalkuliert.': {
        "en": 'Removal and disposal of the green waste are included.', "tr": 'Yeşil atığın nakli ve bertarafı hesaba dahildir.',
        "es": 'La retirada y el vertido de los restos vegetales están incluidos.'},
    'Alte Leim- oder Kalkfarben sind nicht überstreichbar und müssen vollständig abgewaschen werden. Der Mehraufwand ist erst nach Freilegen einer Probefläche bezifferbar.': {
        "en": 'Old distemper or limewash cannot be painted over and has to be washed off completely. The extra work can only be priced once a test patch has been opened up.', "tr": 'Eski tutkal veya kireç boyanın üzeri boyanamaz, tamamen yıkanmalıdır. Ek iş ancak deneme alanı açıldıktan sonra fiyatlanabilir.',
        "es": 'La pintura al temple o a la cal no admite repintado y debe lavarse por completo. El sobrecoste solo puede cifrarse tras abrir una cata.'},
    'Altölentsorgung ist im Preis enthalten.': {
        "en": 'Disposal of the used oil is included in the price.', "tr": 'Atık yağ bertarafı fiyata dahildir.',
        "es": 'La gestión del aceite usado está incluida en el precio.'},
    'Angebot basiert auf überschlägiger Auslegung. Eine Heizlastberechnung nach ÖNORM H 7500 / DIN EN 12831 wird empfohlen.': {
        "en": 'The quote is based on an approximate sizing. A heat load calculation to ÖNORM H 7500 / DIN EN 12831 is recommended.', "tr": "Teklif kaba bir hesaba dayanır. ÖNORM H 7500 / DIN EN 12831'e göre ısı yükü hesabı önerilir.",
        "es": 'La oferta se basa en un dimensionado aproximado. Se recomienda un cálculo de carga térmica según ÖNORM H 7500 / DIN EN 12831.'},
    'Angebot geht von einer nutzbaren Bestandsleitung aus. Ist sie es nicht, wird eine neue Leitung nach Aufwand verrechnet.': {
        "en": 'The quote assumes the existing cable can be reused. If it cannot, a new cable is charged on time and material.', "tr": 'Teklif mevcut hattın kullanılabilir olduğunu varsayar. Değilse yeni hat harcamaya göre faturalanır.',
        "es": 'La oferta supone que el cableado existente es utilizable. Si no lo es, el cable nuevo se factura por administración.'},
    'Angebot gilt für nichttragende Bauteile. Die Tragfähigkeit ist bauseits bzw. durch einen Statiker zu bestätigen.': {
        "en": 'The quote covers non-load-bearing elements. Load-bearing status must be confirmed by the customer or a structural engineer.', "tr": 'Teklif taşıyıcı olmayan elemanlar içindir. Taşıyıcılık müşteri veya bir statik mühendisi tarafından teyit edilmelidir.',
        "es": 'La oferta cubre elementos no portantes. La condición portante debe confirmarla el cliente o un técnico estructural.'},
    'Angebot gilt für tragfähigen Untergrund. Bodenaustausch bei nicht tragfähigem Untergrund nach Aufwand.': {
        "en": 'The quote assumes a load-bearing base. Replacing unsuitable ground is charged on time and material.', "tr": 'Teklif taşıyıcı zemin içindir. Taşıyıcı olmayan zeminde zemin değişimi harcamaya göre faturalanır.',
        "es": 'La oferta supone un terreno con capacidad portante. La sustitución del terreno no apto se factura por administración.'},
    'Angebot gilt für tragfähigen, trockenen Untergrund. Risse, Schimmel oder nicht tragfähige Altanstriche sind nicht enthalten.': {
        "en": 'The quote assumes a sound, dry substrate. Cracks, mould or unsound old coatings are not included.', "tr": 'Teklif sağlam ve kuru zemin içindir. Çatlak, küf veya sağlam olmayan eski boyalar dahil değildir.',
        "es": 'La oferta supone un soporte firme y seco. No se incluyen fisuras, moho ni pinturas antiguas sin adherencia.'},
    'Angebot gilt für vom Boden bzw. Innenraum erreichbare Flächen.': {
        "en": 'The quote covers surfaces reachable from the ground or from inside.', "tr": 'Teklif yerden veya iç mekandan erişilebilen yüzeyler içindir.',
        "es": 'La oferta cubre las superficies accesibles desde el suelo o desde el interior.'},
    'Anstriche vor etwa 1960 können Blei enthalten. Trockenes Schleifen ist dann unzulässig; staubarme Verfahren sind nicht im Angebot enthalten.': {
        "en": 'Coatings from before about 1960 may contain lead. Dry sanding is then prohibited; low-dust methods are not included in the quote.', "tr": 'Yaklaşık 1960 öncesi boyalar kurşun içerebilir. Bu durumda kuru zımpara yasaktır; az tozlu yöntemler teklife dahil değildir.',
        "es": 'Las pinturas anteriores a 1960 pueden contener plomo. El lijado en seco queda prohibido; los métodos de bajo polvo no están incluidos.'},
    'Arbeiten am Steigstrang erfordern Abstimmung mit Hausverwaltung und Miteigentümern sowie eine Wasserabschaltung.': {
        "en": 'Work on the riser requires agreement with the managing agent and co-owners, and a water shut-off.', "tr": 'Kolon üzerindeki işler yönetim ve kat maliklerinin onayını ve su kesintisini gerektirir.',
        "es": 'Trabajar en el montante exige acuerdo con la administración y los copropietarios, y corte de agua.'},
    'Aufbau nicht einsehbar. Bei Dickbett-Verlegung entsteht Mehraufwand, der nach tatsächlichem Aufwand verrechnet wird.': {
        "en": 'The build-up cannot be seen. A thick-bed installation causes extra work, charged on time and material.', "tr": 'Katman görünmüyor. Kalın yataklı döşemede oluşan ek iş harcamaya göre faturalanır.',
        "es": 'No se ve el sistema constructivo. Una colocación en capa gruesa genera trabajo adicional, facturado por administración.'},
    'Auftausalz ist in vielen Gemeinden auf Gehwegen untersagt. Die örtliche Vorgabe ist bauseits zu prüfen.': {
        "en": 'De-icing salt is banned on footpaths in many municipalities. The local rule must be checked by the customer.', "tr": 'Buz çözücü tuz birçok belediyede kaldırımlarda yasaktır. Yerel kural müşteri tarafından kontrol edilmelidir.',
        "es": 'La sal fundente está prohibida en aceras en muchos municipios. El cliente debe comprobar la norma local.'},
    'Ausführung nach ÖNORM B 5371 / DIN 18065 (Geländerhöhe, Öffnungsweiten).': {
        "en": 'Executed to ÖNORM B 5371 / DIN 18065 (balustrade height, opening widths).', "tr": "ÖNORM B 5371 / DIN 18065'e göre uygulanır (korkuluk yüksekliği, açıklık genişlikleri).",
        "es": 'Ejecución según ÖNORM B 5371 / DIN 18065 (altura de barandilla, anchos de paso).'},
    'Ausführung witterungsabhängig; Verzögerungen begründen keinen Preisnachlass.': {
        "en": 'Work depends on the weather; delays are not grounds for a discount.', "tr": 'Uygulama hava koşullarına bağlıdır; gecikmeler indirim gerekçesi değildir.',
        "es": 'La ejecución depende del tiempo; los retrasos no dan derecho a descuento.'},
    'Ausreichendes Gefälle zur Entwässerung wird vorausgesetzt.': {
        "en": 'Adequate fall for drainage is assumed.', "tr": 'Drenaj için yeterli eğim varsayılır.',
        "es": 'Se presupone pendiente suficiente para el desagüe.'},
    'Außenbeläge werden frostsicher und mit Gefälle ausgeführt. Bestehende Abdichtung und Untergrundaufbau werden als normgerecht angenommen.': {
        "en": 'Outdoor coverings are laid frost-proof and to falls. Existing waterproofing and build-up are assumed to meet the standard.', "tr": 'Dış kaplamalar dona dayanıklı ve eğimli yapılır. Mevcut su yalıtımı ve katman standarda uygun kabul edilir.',
        "es": 'Los pavimentos exteriores se ejecutan resistentes a heladas y con pendiente. Se supone que la impermeabilización y el soporte existentes cumplen la norma.'},
    'Baubehördliche Genehmigung ist bauseits einzuholen und nicht im Angebot enthalten.': {
        "en": 'Building consent must be obtained by the customer and is not included.', "tr": 'Yapı ruhsatı müşteri tarafından alınır ve teklife dahil değildir.',
        "es": 'La licencia de obra la gestiona el cliente y no está incluida.'},
    'Bauseitiger Stromanschluss an geeigneter Stelle wird vorausgesetzt.': {
        "en": 'A power supply at a suitable point is assumed to be provided by the customer.', "tr": 'Uygun bir noktada müşteri tarafından elektrik sağlanacağı varsayılır.',
        "es": 'Se presupone toma de corriente aportada por el cliente en un punto adecuado.'},
    'Behördliche Abnahme und Rauchfangkehrer-Befund sind nicht enthalten.': {
        "en": "Official sign-off and the chimney sweep's certificate are not included.", "tr": 'Resmi kabul ve baca temizleyicisi raporu dahil değildir.',
        "es": 'La recepción oficial y el certificado del deshollinador no están incluidos.'},
    'Bei Altbauten ist der Untergrund oft nicht lot- und fluchtgerecht. Ausgleich nach Aufwand.': {
        "en": 'In period buildings the substrate is often out of plumb and line. Levelling is charged on time and material.', "tr": 'Eski yapılarda zemin çoğu kez şakulünde ve düzgün değildir. Tesviye harcamaya göre faturalanır.',
        "es": 'En edificios antiguos el soporte suele estar fuera de plomo y alineación. La nivelación se factura por administración.'},
    'Bei Bauteilen vor 1990 kann der Kleber bzw. Bodenbelag Asbest enthalten. Vor Abbruch ist eine Materialanalyse erforderlich; Arbeiten nach TRGS 519 sind nicht im Angebot enthalten.': {
        "en": 'In elements from before 1990 the adhesive or covering may contain asbestos. A material analysis is required before removal; work to TRGS 519 is not included.', "tr": '1990 öncesi yapı elemanlarında yapıştırıcı veya kaplama asbest içerebilir. Sökümden önce malzeme analizi gerekir; TRGS 519 kapsamındaki işler dahil değildir.',
        "es": 'En elementos anteriores a 1990 el adhesivo o el revestimiento pueden contener amianto. Antes del desmontaje se requiere un análisis; los trabajos según TRGS 519 no están incluidos.'},
    'Bei Fußbodenheizung ist ein Aufheiz- bzw. Funktionsheizprotokoll erforderlich und vor Verlegebeginn vorzulegen. Erstellung ist nicht enthalten.': {
        "en": 'With underfloor heating a commissioning heat-up record is required and must be produced before laying starts. Producing it is not included.', "tr": 'Yerden ısıtmada ısıtma/işletme protokolü gerekir ve döşemeden önce sunulmalıdır. Hazırlanması dahil değildir.',
        "es": 'Con suelo radiante se exige un protocolo de puesta en marcha, a presentar antes de iniciar la colocación. Su emisión no está incluida.'},
    'Bei beengtem Fallraum wird der Baum in Stücken abgetragen und abgeseilt. Der Mehraufwand gegenüber einer Fällung im Ganzen wird nach tatsächlichem Aufwand verrechnet.': {
        "en": 'Where the fall zone is confined the tree is taken down in sections and lowered. The extra over a single fell is charged on time and material.', "tr": 'Devrilme alanı darsa ağaç parçalar halinde indirilir. Tek parça kesime göre ek iş harcamaya göre faturalanır.',
        "es": 'Si la zona de caída es reducida, el árbol se desmonta por tramos y se desciende. El sobrecoste frente a la tala entera se factura por administración.'},
    'Bei mehreren Ladepunkten oder begrenztem Hausanschluss ist ein Lastmanagement erforderlich.': {
        "en": 'With several charge points, or a limited supply, load management is required.', "tr": 'Birden fazla şarj noktası veya sınırlı bağlantıda yük yönetimi gerekir.',
        "es": 'Con varios puntos de recarga o una acometida limitada se requiere gestión de carga.'},
    'Bei unbekanntem Hersteller kann die Ersatzteilbeschaffung Mehraufwand verursachen oder einen Komplettaustausch erfordern.': {
        "en": 'If the manufacturer is unknown, sourcing parts may cost extra or force a full replacement.', "tr": 'Üretici bilinmiyorsa yedek parça temini ek iş getirebilir veya komple değişim gerektirebilir.',
        "es": 'Si se desconoce el fabricante, conseguir repuestos puede encarecer el trabajo u obligar a sustituirlo todo.'},
    'Bei verdichteten Baustellenflächen kann ein Bodenaustausch erforderlich sein. Dieser ist nicht enthalten und wird nach tatsächlichem Aufwand verrechnet.': {
        "en": 'Compacted site ground may need replacing. That is not included and is charged on time and material.', "tr": 'Sıkışmış şantiye zemininde zemin değişimi gerekebilir. Bu dahil değildir ve harcamaya göre faturalanır.',
        "es": 'El terreno de obra compactado puede exigir sustitución. No está incluido y se factura por administración.'},
    'Bei wiederkehrenden Verstopfungen wird eine Kamerabefahrung empfohlen, um die Ursache zu finden.': {
        "en": 'Where blockages recur, a camera survey is recommended to find the cause.', "tr": 'Tekrarlayan tıkanıklıklarda nedeni bulmak için kamera incelemesi önerilir.',
        "es": 'Si los atascos se repiten, se recomienda una inspección con cámara para hallar la causa.'},
    'Beim Wannentausch werden angrenzende Fliesen beschädigt. Fliesenarbeiten sind nicht enthalten.': {
        "en": 'Replacing the bath damages the tiles around it. Tiling work is not included.', "tr": 'Küvet değişiminde çevredeki fayanslar zarar görür. Fayans işleri dahil değildir.',
        "es": 'Al sustituir la bañera se dañan los azulejos contiguos. Los trabajos de alicatado no están incluidos.'},
    'Beistellung des Bezugsstoffs durch den Auftraggeber ist möglich; Materialanteil entfällt dann.': {
        "en": 'The customer may supply the cover fabric; the material share is then omitted.', "tr": 'Kılıf kumaşını müşteri temin edebilir; bu durumda malzeme payı düşer.',
        "es": 'El cliente puede aportar la tela; en ese caso se descuenta la parte de material.'},
    'Beschläge, Griffe und Dichtungen werden demontiert und wieder montiert. Defekte Beschläge werden nicht ersetzt.': {
        "en": 'Ironmongery, handles and seals are removed and refitted. Faulty ironmongery is not replaced.', "tr": 'Donanım, kollar ve contalar sökülüp yeniden takılır. Arızalı donanım değiştirilmez.',
        "es": 'Herrajes, manillas y juntas se desmontan y vuelven a montar. Los herrajes defectuosos no se sustituyen.'},
    'Bestehende Gasleitung, Abgasführung und Elektroanschluss werden als normgerecht und weiterverwendbar angenommen.': {
        "en": 'The existing gas pipe, flue and electrical connection are assumed to meet the standard and be reusable.', "tr": 'Mevcut gaz hattı, baca ve elektrik bağlantısı standarda uygun ve kullanılabilir kabul edilir.',
        "es": 'Se supone que la tubería de gas, la salida de humos y la conexión eléctrica existentes cumplen la norma y son reutilizables.'},
    'Bewässerung in den ersten Wochen ist bauseits sicherzustellen; ohne sie keine Anwachsgarantie.': {
        "en": "Watering in the first weeks is the customer's responsibility; without it there is no establishment guarantee.", "tr": 'İlk haftalardaki sulama müşteriye aittir; sulama olmadan tutma garantisi verilmez.',
        "es": 'El riego de las primeras semanas corre a cargo del cliente; sin él no hay garantía de arraigo.'},
    'Bleileitungen sind gesundheitsschädlich und in Gebäuden vor 1970 möglich. Wird Blei vorgefunden, ist der gesamte Strang zu tauschen; dies ist im Angebot nicht enthalten.': {
        "en": 'Lead pipes are a health hazard and possible in buildings from before 1970. If lead is found the whole riser must be replaced; that is not included.', "tr": 'Kurşun borular sağlığa zararlıdır ve 1970 öncesi binalarda bulunabilir. Kurşun bulunursa tüm kolon değiştirilmelidir; bu teklife dahil değildir.',
        "es": 'Las tuberías de plomo son nocivas y posibles en edificios anteriores a 1970. Si aparece plomo hay que sustituir todo el montante; no está incluido.'},
    'Das Bad ist während der Arbeiten nicht nutzbar. Ohne zweites WC ist eine Ersatzlösung bauseits zu organisieren.': {
        "en": 'The bathroom cannot be used during the work. Without a second WC the customer must arrange an alternative.', "tr": 'Banyo çalışma süresince kullanılamaz. İkinci WC yoksa alternatifi müşteri sağlar.',
        "es": 'El baño no puede usarse durante los trabajos. Sin un segundo aseo, el cliente debe organizar una alternativa.'},
    'Das Gutachten wird unabhängig erstellt; ein bestimmtes Ergebnis kann nicht zugesagt werden.': {
        "en": 'The report is produced independently; no particular outcome can be promised.', "tr": 'Rapor bağımsız olarak hazırlanır; belirli bir sonuç taahhüt edilemez.',
        "es": 'El informe se emite de forma independiente; no puede prometerse un resultado concreto.'},
    'Das Protokoll ist für die Vorlage bei Versicherung oder Hausverwaltung geeignet.': {
        "en": 'The certificate is suitable for submission to an insurer or managing agent.', "tr": 'Rapor sigortaya veya yönetime sunulmaya uygundur.',
        "es": 'El informe es apto para presentarlo a la aseguradora o la administración.'},
    'Das erforderliche Gefälle zum Ablauf muss herstellbar sein; andernfalls ist eine Pumpenlösung nötig.': {
        "en": 'The necessary fall to the waste must be achievable; otherwise a pumped solution is needed.', "tr": 'Gidere gerekli eğim sağlanabilmelidir; aksi halde pompalı çözüm gerekir.',
        "es": 'Debe poderse dar la pendiente necesaria al desagüe; si no, hará falta una solución con bomba.'},
    'Dehnungsfugen werden nach Herstellervorgabe ausgeführt.': {
        "en": "Movement joints are formed to the manufacturer's specification.", "tr": 'Genleşme derzleri üretici talimatına göre yapılır.',
        "es": 'Las juntas de dilatación se ejecutan según especificación del fabricante.'},
    'Der Anschluss darf nur durch ein konzessioniertes Elektrounternehmen erfolgen.': {
        "en": 'The connection may only be made by a licensed electrical contractor.', "tr": 'Bağlantı yalnızca yetkili bir elektrik firması tarafından yapılabilir.',
        "es": 'La conexión solo puede realizarla una empresa eléctrica autorizada.'},
    'Der Aushub verbleibt am Grundstück; Abtransport und Deponiegebühren entfallen. Zwischenlagerung ist bauseits zu ermöglichen.': {
        "en": 'The spoil stays on the plot; haulage and tip fees do not apply. The customer must allow space to stockpile it.', "tr": 'Kazı malzemesi arsada kalır; nakliye ve döküm ücreti düşer. Geçici depolama imkanı müşteri tarafından sağlanır.',
        "es": 'La tierra se queda en la parcela; no hay transporte ni tasas de vertedero. El cliente debe permitir su acopio.'},
    'Der Befund dokumentiert den Ist-Zustand. Die Behebung festgestellter Mängel ist nicht enthalten.': {
        "en": 'The report documents the condition as found. Remedying any defects is not included.', "tr": 'Rapor mevcut durumu belgeler. Tespit edilen eksiklerin giderilmesi dahil değildir.',
        "es": 'El informe documenta el estado actual. La subsanación de los defectos detectados no está incluida.'},
    'Der Grünschnitt verbleibt vor Ort; der Entsorgungsanteil entfällt.': {
        "en": 'The green waste stays on site; the disposal share is omitted.', "tr": 'Yeşil atık yerinde kalır; bertaraf payı düşer.',
        "es": 'Los restos vegetales se quedan en obra; se descuenta la parte de vertido.'},
    'Der Preis umfasst Verlegung und Verlegematerial (Kleber, Fuge, Dämmung). Fliesen bzw. Bodenbelag sind nicht enthalten und werden gesondert verrechnet.': {
        "en": 'The price covers laying and laying materials (adhesive, grout, underlay). Tiles or floor covering are not included and are charged separately.', "tr": 'Fiyat döşeme ve döşeme malzemesini (yapıştırıcı, derz, şilte) kapsar. Fayans veya zemin kaplaması dahil değildir, ayrıca faturalanır.',
        "es": 'El precio cubre la colocación y el material de colocación (adhesivo, junta, aislante). Los azulejos o el pavimento no están incluidos y se facturan aparte.'},
    # ── Elektrik (catalogue Wave C) ─────────────────────────────────────
    # Every new German string of the elektrik family in one block: job title,
    # questions, options, quote lines and notes (translate() reads all tables).
    'Einbauspots setzen (Decke)': {
        "en": 'Fit recessed spotlights (ceiling)', "tr": 'Tavana gömme spot montajı',
        "es": 'Colocar focos empotrados (techo)'},
    'Altinstallation zurückbauen?': {
        "en": 'Remove the old installation?', "tr": 'Eski tesisat sökülsün mü?',
        "es": '¿Desmontar la instalación antigua?'},
    'Anzahl Spots': {
        "en": 'Number of spotlights', "tr": 'Spot sayısı',
        "es": 'Número de focos'},
    'Deckenausschnitte': {
        "en": 'Ceiling cut-outs', "tr": 'Tavan delikleri',
        "es": 'Huecos en el techo'},
    'Dimmer setzen?': {
        "en": 'Fit a dimmer?', "tr": 'Dimmer takılsın mı?',
        "es": '¿Instalar un regulador?'},
    'FI-Schutzschalter 30 mA vorhanden?': {
        "en": '30 mA RCD present?', "tr": '30 mA kaçak akım rölesi var mı?',
        "es": '¿Hay diferencial de 30 mA?'},
    'Leitungslänge je Steckdose': {
        "en": 'Cable length per socket', "tr": 'Priz başına kablo uzunluğu',
        "es": 'Longitud de cable por toma'},
    'Wallbox mitliefern?': {
        "en": 'Supply the wallbox too?', "tr": 'Wallbox da temin edilsin mi?',
        "es": '¿Suministrar también el wallbox?'},
    'Überspannungsschutz einbauen?': {
        "en": 'Fit surge protection?', "tr": 'Aşırı gerilim koruması takılsın mı?',
        "es": '¿Instalar protección contra sobretensiones?'},
    'Ein Anschluss (Herd mit Kochfeld)': {
        "en": 'One connection (cooker with hob)', "tr": 'Tek bağlantı (ocaklı fırın)',
        "es": 'Una conexión (cocina con placa)'},
    'Einfach': {
        "en": 'Basic', "tr": 'Basit',
        "es": 'Básico'},
    'Gehoben / Smart Home': {
        "en": 'High-end / smart home', "tr": 'Üst seviye / akıllı ev',
        "es": 'Alto / domótica'},
    'Neu bohren (Gipskarton oder Holz)': {
        "en": 'Drill new (plasterboard or wood)', "tr": 'Yeni delik (alçıpan veya ahşap)',
        "es": 'Perforar nuevos (pladur o madera)'},
    'Vorhanden, Spots werden getauscht': {
        "en": 'Existing, the spotlights are replaced', "tr": 'Mevcut, spotlar değiştiriliyor',
        "es": 'Existentes, se cambian los focos'},
    'Zwei Anschlüsse (Kochfeld und Backrohr getrennt)': {
        "en": 'Two connections (separate hob and oven)', "tr": 'İki bağlantı (ayrı ocak ve fırın)',
        "es": 'Dos conexiones (placa y horno por separado)'},
    'Altinstallation stilllegen und zurückbauen': {
        "en": 'Decommission and remove the old installation', "tr": 'Eski tesisatı devre dışı bırakma ve sökme',
        "es": 'Desconectar y desmontar la instalación antigua'},
    'Außenstation setzen und anschließen': {
        "en": 'Fit and connect the outdoor station', "tr": 'Dış ünite montajı ve bağlantısı',
        "es": 'Colocar y conectar la placa exterior'},
    'Deckenausschnitt bohren (Dosensäge)': {
        "en": 'Cut the ceiling opening (hole saw)', "tr": 'Tavan deliği açma (delik testeresi)',
        "es": 'Perforar el hueco en el techo (corona)'},
    'Dimmer setzen': {
        "en": 'Fit a dimmer', "tr": 'Dimmer montajı',
        "es": 'Instalar un regulador'},
    'FI-Schutzschalter 30 mA ergänzen': {
        "en": 'Add a 30 mA RCD', "tr": '30 mA kaçak akım rölesi ekleme',
        "es": 'Añadir un diferencial de 30 mA'},
    'FI-Schutzschalter nachrüsten': {
        "en": 'Retrofit an RCD', "tr": 'Kaçak akım rölesi sonradan takma',
        "es": 'Instalar un diferencial a posteriori'},
    'Inbetriebnahme und Funktionsprüfung': {
        "en": 'Commissioning and function test', "tr": 'Devreye alma ve fonksiyon testi',
        "es": 'Puesta en marcha y prueba de funcionamiento'},
    'Innenstation je Partei': {
        "en": 'Indoor station per household', "tr": 'Daire başına iç ünite',
        "es": 'Monitor interior por vivienda'},
    'Kabelkanal bzw. Leerrohr': {
        "en": 'Cable trunking or conduit', "tr": 'Kablo kanalı veya boş boru',
        "es": 'Canaleta o tubo corrugado'},
    'Leitungsschutzschalter je Stromkreis, verdrahten': {
        "en": 'Circuit breaker per circuit, wired', "tr": 'Devre başına sigorta, kablolama',
        "es": 'Magnetotérmico por circuito, cableado'},
    'Leitungsschutzschalter setzen und verdrahten': {
        "en": 'Fit and wire circuit breakers', "tr": 'Sigorta montajı ve kablolaması',
        "es": 'Colocar y cablear magnetotérmicos'},
    'Neutralleiter zur Schalterdose ergänzen': {
        "en": 'Add a neutral wire to the switch box', "tr": 'Anahtar kutusuna nötr hat ekleme',
        "es": 'Añadir neutro a la caja del interruptor'},
    'Schlitz fräsen und schließen': {
        "en": 'Cut and close the chase', "tr": 'Kanal açma ve kapatma',
        "es": 'Abrir y cerrar la roza'},
    'Spot einsetzen, verdrahten und anschließen': {
        "en": 'Insert, wire and connect the spotlight', "tr": 'Spotu takma, kablolama ve bağlama',
        "es": 'Colocar, cablear y conectar el foco'},
    'Verteiler erweitern (Unterverteiler)': {
        "en": 'Extend the distribution board (sub-board)', "tr": 'Dağıtım panosunu genişletme (ara pano)',
        "es": 'Ampliar el cuadro (subcuadro)'},
    'Verteiler setzen, FI-Schutzschalter und Klemmen': {
        "en": 'Fit the distribution board, RCDs and terminals', "tr": 'Dağıtım panosu, kaçak akım rölesi ve klemens montajı',
        "es": 'Colocar el cuadro, diferenciales y bornes'},
    'Wallbox (Gerät) 11 kW liefern': {
        "en": 'Supply the wallbox (unit) 11 kW', "tr": 'Wallbox (cihaz) 11 kW temini',
        "es": 'Suministro del wallbox (equipo) 11 kW'},
    'Zentrale bzw. Gateway einrichten': {
        "en": 'Set up the hub or gateway', "tr": 'Merkez ünite veya ağ geçidi kurulumu',
        "es": 'Configurar la central o pasarela'},
    'Zuleitung 5×2,5 mm² mit LS 3-polig vom Verteiler': {
        "en": 'Supply cable 5×2.5 mm² with 3-pole breaker from the board', "tr": 'Panodan 3 kutuplu sigortalı 5×2,5 mm² besleme hattı',
        "es": 'Línea de 5×2,5 mm² con magnetotérmico tripolar desde el cuadro'},
    'Zuleitung 5×6 mm² verlegen': {
        "en": 'Lay the 5×6 mm² supply cable', "tr": '5×6 mm² besleme hattı çekme',
        "es": 'Tender la línea de 5×6 mm²'},
    'Überspannungsschutz Typ 1+2': {
        "en": 'Surge protection type 1+2', "tr": 'Tip 1+2 aşırı gerilim koruması',
        "es": 'Protección contra sobretensiones tipo 1+2'},
    'Ein FI-Schutzschalter ist nicht vorhanden oder nicht bekannt. Die Nachrüstung ist im Preis enthalten und entfällt, wenn ein geeigneter FI vorhanden ist.': {
        "en": 'There is no RCD, or it is not known whether there is one. Fitting one is included in the price and drops out if a suitable RCD is present.', "tr": 'Kaçak akım rölesi yok veya bilinmiyor. Takılması fiyata dahildir; uygun bir röle varsa düşülür.',
        "es": 'No hay diferencial o no se sabe si lo hay. Su instalación está incluida en el precio y se descuenta si ya existe uno adecuado.'},
    'Leuchten, Spots und Leuchtmittel sind nicht enthalten und werden bauseits beigestellt.': {
        "en": 'Light fittings, spotlights and bulbs are not included and are supplied by the customer.', "tr": 'Armatürler, spotlar ve ampuller dahil değildir; müşteri tarafından temin edilir.',
        "es": 'Las luminarias, los focos y las bombillas no están incluidos y los aporta el cliente.'},
}


# ── What the estimator writes, not the catalogue ────────────────────────
#
# Six of these never existed in estimation_catalogue.json: the estimator
# composes them at calculation time — the setup position every quote opens
# with, the disposal position, the skip size chosen by weight, the trade
# names in the picker. The audit reads the catalogue, so it was blind to
# them by construction, and they stayed German through five commits that
# each reported full coverage. test_catalogue_i18n now walks a real
# estimate as well as the catalogue, which is what makes that impossible
# to repeat.

ESTIMATE_STRINGS: dict[str, dict[str, str]] = {
    # Wave B: lines and notes the estimator and the multi-position merge write.
    'Mindesteinsatz': {
        "en": 'Minimum call-out charge', "tr": 'Asgari servis ücreti',
        "es": 'Cargo mínimo por servicio'},
    'Notdienst-Anfahrt': {
        "en": 'Emergency call-out travel', "tr": 'Acil servis yol ücreti',
        "es": 'Desplazamiento de urgencia'},
    'Container (Stellung, Miete und Abholung)': {
        "en": 'Skip (delivery, hire and collection)', "tr": 'Konteyner (getirme, kira ve alma)',
        "es": 'Contenedor (entrega, alquiler y recogida)'},
    'Entsorgung nach Gewicht': {
        "en": 'Disposal by weight', "tr": 'Ağırlığa göre bertaraf',
        "es": 'Retirada de residuos por peso'},
    ' (weitere Position, 25 %)': {
        "en": ' (further item, 25 %)', "tr": ' (ek kalem, %25)',
        "es": ' (partida adicional, 25 %)'},
    # Wave E P03 (calc_tool-10): the Ausführungszeit surcharge line
    # (estimate_merge, rule 4).
    'Zuschlag Samstagsarbeit': {
        "en": 'Saturday work surcharge', "tr": 'Cumartesi çalışma zammı',
        "es": 'Recargo por trabajo en sábado'},
    'Zuschlag Abendarbeit': {
        "en": 'Evening work surcharge', "tr": 'Akşam çalışma zammı',
        "es": 'Recargo por trabajo por la tarde'},
    'Zuschlag Sonn- und Feiertagsarbeit': {
        "en": 'Sunday and public holiday work surcharge',
        "tr": 'Pazar ve resmî tatil çalışma zammı',
        "es": 'Recargo por trabajo en domingo y festivo'},
    'Eilzuschlag': {
        "en": 'Rush surcharge', "tr": 'Acil iş zammı', "es": 'Recargo por urgencia'},
    'auf die Arbeitsleistung': {
        "en": 'on the labour', "tr": 'işçilik üzerinden', "es": 'sobre la mano de obra'},
    'Abend- und Samstagszuschlag ist in den Positionen enthalten.': {
        "en": 'The evening and Saturday surcharge is included in the items.',
        "tr": 'Akşam ve cumartesi zammı kalemlere dahildir.',
        "es": 'El recargo de tarde y sábado está incluido en las partidas.'},
    'Anfahrt, Einrichten und Schutzmaßnahmen': {
        "en": 'Travel, set-up and protective measures', "tr": 'Yol, hazırlık ve koruma önlemleri',
        "es": 'Desplazamiento, preparación y medidas de protección'},
    'Entsorgung inkl. Container': {
        "en": 'Disposal including container', "tr": 'Bertaraf (konteyner dahil)',
        "es": 'Retirada de residuos, contenedor incluido'},
    'Big Bag (bis 1 t)': {
        "en": 'Big bag (up to 1 t)', "tr": 'Big bag (1 tona kadar)',
        "es": 'Big bag (hasta 1 t)'},
    '3 m³ Mulde': {
        "en": '3 m³ skip', "tr": '3 m³ konteyner',
        "es": 'Contenedor de 3 m³'},
    '7 m³ Mulde': {
        "en": '7 m³ skip', "tr": '7 m³ konteyner',
        "es": 'Contenedor de 7 m³'},
    'Mehrere Mulden oder Abrollcontainer': {
        "en": 'Several skips or a roll-off container', "tr": 'Birden fazla konteyner veya kancalı konteyner',
        "es": 'Varios contenedores o un contenedor de gancho'},
    # The trade names are picker labels first: seven cards, four of them
    # 77.5 px wide. German is one word each; English was a phrase each
    # ("Painting and decorating"), which wrapped to three lines and forced the
    # whole row down to 10.5 px. Shortened to the noun the card is asking for.
    'Maler': {
        "en": 'Painting', "tr": 'Boyacılık',
        "es": 'Pintura'},
    'Fliesen': {
        "en": 'Tiling', "tr": 'Fayans',
        "es": 'Alicatado'},
    'Elektrik': {
        "en": 'Electrical', "tr": 'Elektrik',
        "es": 'Electricidad'},
    'Sanitär': {
        "en": 'Plumbing', "tr": 'Tesisat',
        "es": 'Fontanería'},
    'Garten': {
        "en": 'Garden', "tr": 'Bahçe',
        "es": 'Jardinería'},
    'Reinigung': {
        "en": 'Cleaning', "tr": 'Temizlik',
        "es": 'Limpieza'},
    'Fenster': {
        "en": 'Windows', "tr": 'Pencere',
        "es": 'Ventanas'},
    'Dach': {
        "en": 'Roofing', "tr": 'Çatı',
        "es": 'Tejado'},
    'Heizung': {
        "en": 'Heating', "tr": 'Isıtma',
        "es": 'Calefacción'},
    'Material': {
        "en": 'Material', "tr": 'Malzeme',
        "es": 'Material'},
}

# ── Wave C: Dach, Heizung, Solar & more ─────────────────────────────────
#
# The rows for the forms, positions and notes of the Dach, Heizung, Solar,
# Metallbau, Gerüst, Kfz, Fahrrad, Gutachter and Rauchfangkehrer templates
# (catalogue Wave C). One block, merged into the tables above, so a family's
# translations can be reviewed in one place.
_GEBAEUDE_WAVE_C: dict[str, dict[str, dict[str, str]]] = {
    "JOB_TITLES": {
        'Flachdach sanieren (Bitumen 2-lagig)': {
            "en": 'Flat roof renewal (bitumen, two layers)', "tr": 'Düz çatı yenileme (bitüm, iki kat)',
            "es": 'Renovación de cubierta plana (betún, dos capas)'},
        'Räder- oder Reifenwechsel (4 Räder)': {
            "en": 'Wheel or tyre change (4 wheels)', "tr": 'Jant veya lastik değişimi (4 tekerlek)',
            "es": 'Cambio de ruedas o neumáticos (4 ruedas)'},
        'Fahrrad-Inspektion': {
            "en": 'Bicycle inspection', "tr": 'Bisiklet bakımı',
            "es": 'Revisión de bicicleta'},
    },
    "QUESTIONS": {
        'Neue Deckung': {"en": 'New roof covering', "tr": 'Yeni çatı kaplaması', "es": 'Nueva cubrición'},
        'Dachform': {"en": 'Roof shape', "tr": 'Çatı biçimi', "es": 'Forma de la cubierta'},
        'Alte Deckung': {"en": 'Old roof covering', "tr": 'Eski çatı kaplaması', "es": 'Cubrición antigua'},
        'Fallrohre': {"en": 'Downpipes', "tr": 'Yağmur iniş boruları', "es": 'Bajantes'},
        'Standrohr und Anschluss an die Grundleitung erneuern': {
            "en": 'Renew the downpipe shoe and connection to the drain',
            "tr": 'Dip borusunu ve kanal bağlantısını yenile',
            "es": 'Renovar el tubo de pie y la conexión al colector'},
        'Randabschluss (Attika)': {"en": 'Roof edge (parapet)', "tr": 'Çatı kenarı (parapet)',
                                   "es": 'Remate de borde (peto)'},
        'Dachgully und Notüberlauf erneuern': {
            "en": 'Renew roof outlet and emergency overflow',
            "tr": 'Çatı süzgecini ve taşma ağzını yenile',
            "es": 'Renovar sumidero y rebosadero de emergencia'},
        'Neuer Heizkörper': {"en": 'New radiator', "tr": 'Yeni radyatör', "es": 'Radiador nuevo'},
        'Anschluss': {"en": 'Connection', "tr": 'Bağlantı', "es": 'Conexión'},
        'Thermostatventil': {"en": 'Thermostatic valve', "tr": 'Termostatik vana',
                             "es": 'Válvula termostática'},
        'Alter Heizkörper': {"en": 'Old radiator', "tr": 'Eski radyatör', "es": 'Radiador antiguo'},
        'Verlegeabstand': {"en": 'Pipe spacing', "tr": 'Boru aralığı', "es": 'Separación de tubos'},
        'Wärmeabgabe im Haus': {"en": 'Heat emitters in the house', "tr": 'Evdeki ısı yayıcılar',
                                "es": 'Emisores de calor en la vivienda'},
        'Heizleistung': {"en": 'Heating output', "tr": 'Isıtma gücü', "es": 'Potencia calorífica'},
        'Altanlage': {"en": 'Existing system', "tr": 'Mevcut sistem', "es": 'Instalación existente'},
        'Zählerschrank muss ertüchtigt werden': {
            "en": 'Meter cabinet needs upgrading', "tr": 'Sayaç panosu güçlendirilmeli',
            "es": 'Hay que adecuar el cuadro de contadores'},
        'Boden vor dem Ofen': {"en": 'Floor in front of the stove', "tr": 'Sobanın önündeki zemin',
                               "es": 'Suelo delante de la estufa'},
        'Ofen zum Aufstellort': {"en": 'Getting the stove into place', "tr": 'Sobanın yerine taşınması',
                                 "es": 'Llevar la estufa a su sitio'},
        'Anschluss am Kamin': {"en": 'Connection to the chimney', "tr": 'Bacaya bağlantı',
                               "es": 'Conexión a la chimenea'},
        'Rauchrohr': {"en": 'Flue pipe', "tr": 'Duman borusu', "es": 'Tubo de humos'},
        'Dacheindeckung': {"en": 'Roof covering', "tr": 'Çatı kaplaması', "es": 'Cubrición del tejado'},
        'Zählerschrank muss erneuert werden': {
            "en": 'Meter cabinet needs replacing', "tr": 'Sayaç panosu yenilenmeli',
            "es": 'Hay que renovar el cuadro de contadores'},
        'Befestigung': {"en": 'Fixing', "tr": 'Sabitleme', "es": 'Fijación'},
        'Netz oder Plane': {"en": 'Net or sheeting', "tr": 'File veya branda', "es": 'Red o lona'},
        'Standzeit': {"en": 'Hire period', "tr": 'Kiralama süresi', "es": 'Tiempo de montaje'},
        'Fahrzeugklasse': {"en": 'Vehicle class', "tr": 'Araç sınıfı', "es": 'Categoría del vehículo'},
        'Leistung': {"en": 'Service', "tr": 'Hizmet', "es": 'Servicio'},
        'RDKS-Sensoren anlernen': {"en": 'Program TPMS sensors', "tr": 'TPMS sensörlerini tanıt',
                                   "es": 'Programar sensores TPMS'},
        'E-Bike (Software, Motor und Akku prüfen)': {
            "en": 'E-bike (check software, motor and battery)',
            "tr": 'E-bisiklet (yazılım, motor ve akü kontrolü)',
            "es": 'Bicicleta eléctrica (revisar software, motor y batería)'},
    },
    "OPTIONS": {
        'Tondachziegel (Falzziegel)': {"en": 'Clay tiles (interlocking)', "tr": 'Kil kiremit (geçmeli)',
                                       "es": 'Teja cerámica (de encaje)'},
        'Betondachstein': {"en": 'Concrete tiles', "tr": 'Beton kiremit', "es": 'Teja de hormigón'},
        'Biberschwanz': {"en": 'Plain tiles (beaver tail)', "tr": 'Kunduz kuyruğu kiremit',
                         "es": 'Teja plana (cola de castor)'},
        'Schiefer': {"en": 'Slate', "tr": 'Arduvaz', "es": 'Pizarra'},
        'Satteldach oder Pultdach': {"en": 'Gable or mono-pitch roof', "tr": 'Beşik veya tek eğimli çatı',
                                     "es": 'Cubierta a dos aguas o a un agua'},
        'Walmdach, Gauben oder Kehlen': {"en": 'Hip roof, dormers or valleys',
                                         "tr": 'Kırma çatı, çatı penceresi veya dere',
                                         "es": 'Cubierta a cuatro aguas, buhardillas o limahoyas'},
        'Ziegel oder Betonstein': {"en": 'Clay or concrete tiles', "tr": 'Kil veya beton kiremit',
                                   "es": 'Teja cerámica o de hormigón'},
        'Faserzementplatten (vor 1990)': {"en": 'Fibre-cement sheets (before 1990)',
                                          "tr": 'Lifli çimento levhalar (1990 öncesi)',
                                          "es": 'Placas de fibrocemento (anteriores a 1990)'},
        'Fallrohre werden mit erneuert': {"en": 'Downpipes are renewed too',
                                          "tr": 'İniş boruları da yenilenir',
                                          "es": 'También se renuevan las bajantes'},
        'Nur die Rinne, Fallrohre bleiben': {"en": 'Gutter only, downpipes stay',
                                             "tr": 'Sadece oluk, iniş boruları kalır',
                                             "es": 'Solo el canalón, las bajantes se quedan'},
        'Titanzink': {"en": 'Titanium zinc', "tr": 'Titanyum çinko', "es": 'Zinc titanio'},
        'Altaufbau entfernen, neu dämmen und abdichten': {
            "en": 'Remove old build-up, insulate and waterproof anew',
            "tr": 'Eski katmanları sök, yeniden yalıt ve su yalıtımı yap',
            "es": 'Retirar el paquete antiguo, aislar e impermeabilizar de nuevo'},
        'Neue Dämmung und Abdichtung auf den Bestand': {
            "en": 'New insulation and waterproofing on the existing roof',
            "tr": 'Mevcut çatı üzerine yeni yalıtım ve su yalıtımı',
            "es": 'Nuevo aislamiento e impermeabilización sobre lo existente'},
        'Nur neue Abdichtung auf den Bestand': {
            "en": 'New waterproofing only, on the existing roof',
            "tr": 'Sadece mevcut çatı üzerine yeni su yalıtımı',
            "es": 'Solo nueva impermeabilización sobre lo existente'},
        'Bestehender Randabschluss bleibt': {"en": 'Existing roof edge stays',
                                             "tr": 'Mevcut çatı kenarı kalır',
                                             "es": 'Se mantiene el remate existente'},
        'Attika-Abdeckung aus Blech erneuern': {"en": 'Renew metal parapet capping',
                                                "tr": 'Metal parapet kapağını yenile',
                                                "es": 'Renovar la albardilla metálica del peto'},
        'Flachheizkörper Typ 22 (Standard)': {"en": 'Panel radiator type 22 (standard)',
                                              "tr": 'Panel radyatör tip 22 (standart)',
                                              "es": 'Radiador de panel tipo 22 (estándar)'},
        'Flachheizkörper Typ 11 (einlagig)': {"en": 'Panel radiator type 11 (single)',
                                              "tr": 'Panel radyatör tip 11 (tek panel)',
                                              "es": 'Radiador de panel tipo 11 (simple)'},
        'Flachheizkörper Typ 33 (dreilagig)': {"en": 'Panel radiator type 33 (triple)',
                                               "tr": 'Panel radyatör tip 33 (üç panel)',
                                               "es": 'Radiador de panel tipo 33 (triple)'},
        'Badheizkörper': {"en": 'Bathroom radiator', "tr": 'Banyo radyatörü', "es": 'Radiador de baño'},
        'Designheizkörper': {"en": 'Designer radiator', "tr": 'Dekoratif radyatör',
                             "es": 'Radiador de diseño'},
        'Anschlussmaß passt': {"en": 'Connection spacing fits', "tr": 'Bağlantı ölçüsü uyuyor',
                               "es": 'La distancia de conexión coincide'},
        'Anschluss muss angepasst werden': {"en": 'Connection needs adapting',
                                            "tr": 'Bağlantının uyarlanması gerekiyor',
                                            "es": 'Hay que adaptar la conexión'},
        'Neues voreinstellbares Ventil': {"en": 'New pre-settable valve', "tr": 'Yeni ön ayarlı vana',
                                          "es": 'Válvula nueva preajustable'},
        'Vorhandenes Ventil bleibt': {"en": 'Existing valve stays', "tr": 'Mevcut vana kalır',
                                      "es": 'Se mantiene la válvula existente'},
        'Stahl-Flachheizkörper': {"en": 'Steel panel radiator', "tr": 'Çelik panel radyatör',
                                  "es": 'Radiador de panel de acero'},
        'Gussradiator (schwer)': {"en": 'Cast-iron radiator (heavy)', "tr": 'Döküm radyatör (ağır)',
                                  "es": 'Radiador de fundición (pesado)'},
        'Rohboden, alter Estrich ist schon entfernt': {
            "en": 'Bare slab, old screed already removed',
            "tr": 'Kaba zemin, eski şap zaten sökülmüş',
            "es": 'Forjado desnudo, solera antigua ya retirada'},
        'Belag und alter Estrich müssen erst entfernt werden': {
            "en": 'Floor covering and old screed must be removed first',
            "tr": 'Önce kaplama ve eski şap sökülmeli',
            "es": 'Primero hay que retirar el pavimento y la solera antigua'},
        'Standard (etwa 15 cm)': {"en": 'Standard (about 15 cm)', "tr": 'Standart (yaklaşık 15 cm)',
                                  "es": 'Estándar (unos 15 cm)'},
        'Eng (etwa 10 cm, Bad oder Altbau)': {"en": 'Close (about 10 cm, bathroom or old building)',
                                              "tr": 'Sık (yaklaşık 10 cm, banyo veya eski bina)',
                                              "es": 'Junta (unos 10 cm, baño o edificio antiguo)'},
        'Noppenplatte': {"en": 'Studded panel', "tr": 'Kabaralı plaka', "es": 'Placa de tetones'},
        'Tackersystem': {"en": 'Tacker system', "tr": 'Zımbalı sistem', "es": 'Sistema de grapado'},
        'Trockensystem mit Wärmeleitblechen': {"en": 'Dry system with heat-conducting plates',
                                               "tr": 'Isı iletim saclı kuru sistem',
                                               "es": 'Sistema seco con chapas difusoras'},
        'Heizkörper (höhere Vorlauftemperatur)': {"en": 'Radiators (higher flow temperature)',
                                                  "tr": 'Radyatörler (yüksek gidiş sıcaklığı)',
                                                  "es": 'Radiadores (mayor temperatura de impulsión)'},
        'Fußbodenheizung (Niedertemperatur)': {"en": 'Underfloor heating (low temperature)',
                                               "tr": 'Yerden ısıtma (düşük sıcaklık)',
                                               "es": 'Suelo radiante (baja temperatura)'},
        '9 bis 12 kW (Einfamilienhaus)': {"en": '9 to 12 kW (detached house)',
                                          "tr": '9 ila 12 kW (müstakil ev)',
                                          "es": '9 a 12 kW (vivienda unifamiliar)'},
        'Bis 8 kW': {"en": 'Up to 8 kW', "tr": '8 kW’a kadar', "es": 'Hasta 8 kW'},
        '13 bis 16 kW': {"en": '13 to 16 kW', "tr": '13 ila 16 kW', "es": '13 a 16 kW'},
        'Gas- oder Ölkessel ohne Tank': {"en": 'Gas or oil boiler without tank',
                                         "tr": 'Tanksız gaz veya yağ kazanı',
                                         "es": 'Caldera de gas o gasóleo sin depósito'},
        'Ölkessel mit Tank': {"en": 'Oil boiler with tank', "tr": 'Tanklı yağ kazanı',
                              "es": 'Caldera de gasóleo con depósito'},
        'Keine Altanlage (Neubau)': {"en": 'No existing system (new build)',
                                     "tr": 'Mevcut sistem yok (yeni bina)',
                                     "es": 'Sin instalación existente (obra nueva)'},
        'Brennbar (Holz, Laminat, Teppich)': {"en": 'Combustible (wood, laminate, carpet)',
                                              "tr": 'Yanıcı (ahşap, laminat, halı)',
                                              "es": 'Combustible (madera, laminado, moqueta)'},
        'Nicht brennbar (Fliesen, Stein)': {"en": 'Non-combustible (tiles, stone)',
                                            "tr": 'Yanmaz (fayans, taş)',
                                            "es": 'No combustible (baldosa, piedra)'},
        'Wird von uns hingetragen und aufgestellt': {"en": 'We carry it in and set it up',
                                                     "tr": 'Biz taşır ve kurarız',
                                                     "es": 'La llevamos e instalamos nosotros'},
        'Steht bereits am Aufstellort': {"en": 'Already in place', "tr": 'Zaten yerinde duruyor',
                                         "es": 'Ya está en su sitio'},
        'Anschlussöffnung mit Wandfutter vorhanden': {"en": 'Opening with wall sleeve already there',
                                                      "tr": 'Duvar kovanlı bağlantı açıklığı mevcut',
                                                      "es": 'Ya hay abertura con manguito de pared'},
        'Kamin muss angebohrt werden, neues Wandfutter': {
            "en": 'Chimney must be drilled, new wall sleeve',
            "tr": 'Baca delinmeli, yeni duvar kovanı',
            "es": 'Hay que perforar la chimenea, manguito nuevo'},
        'Kurz und gerade': {"en": 'Short and straight', "tr": 'Kısa ve düz', "es": 'Corto y recto'},
        'Länger oder mit Bögen': {"en": 'Longer or with bends', "tr": 'Daha uzun veya dirsekli',
                                  "es": 'Más largo o con codos'},
        'Blech- oder Trapezdach': {"en": 'Metal or trapezoidal sheet roof', "tr": 'Sac veya trapez çatı',
                                   "es": 'Cubierta de chapa o chapa grecada'},
        'Biber, Schiefer oder Faserzement': {"en": 'Plain tiles, slate or fibre cement',
                                             "tr": 'Kunduz kuyruğu, arduvaz veya lifli çimento',
                                             "es": 'Teja plana, pizarra o fibrocemento'},
        'Stahl feuerverzinkt': {"en": 'Hot-dip galvanised steel', "tr": 'Sıcak daldırma galvanizli çelik',
                                "es": 'Acero galvanizado en caliente'},
        'Edelstahl': {"en": 'Stainless steel', "tr": 'Paslanmaz çelik', "es": 'Acero inoxidable'},
        'Edelstahl mit Glasfüllung': {"en": 'Stainless steel with glass infill',
                                      "tr": 'Cam dolgulu paslanmaz çelik',
                                      "es": 'Acero inoxidable con relleno de vidrio'},
        'Von oben aufgesetzt': {"en": 'Top-mounted', "tr": 'Üstten monte', "es": 'Anclado por arriba'},
        'Seitlich an der Deckenstirn': {"en": 'Side-mounted on the slab edge',
                                        "tr": 'Döşeme alnına yandan', "es": 'Lateral en el canto del forjado'},
        'Durch eine Wärmedämmung (Spezialanker)': {"en": 'Through insulation (special anchors)',
                                                   "tr": 'Isı yalıtımı içinden (özel ankraj)',
                                                   "es": 'A través del aislamiento (anclajes especiales)'},
        '4 Wochen (im Preis)': {"en": '4 weeks (included)', "tr": '4 hafta (fiyata dahil)',
                                "es": '4 semanas (incluidas)'},
        '6 Wochen': {"en": '6 weeks', "tr": '6 hafta', "es": '6 semanas'},
        '8 Wochen': {"en": '8 weeks', "tr": '8 hafta', "es": '8 semanas'},
        '12 Wochen': {"en": '12 weeks', "tr": '12 hafta', "es": '12 semanas'},
        'Ein Schadensbild': {"en": 'One type of damage', "tr": 'Tek hasar türü', "es": 'Un tipo de daño'},
        'Mehrere Schadensbilder oder ganzes Gebäude': {
            "en": 'Several types of damage or the whole building',
            "tr": 'Birden fazla hasar türü veya tüm bina',
            "es": 'Varios tipos de daño o todo el edificio'},
        'Kompakt- und Mittelklasse': {"en": 'Compact and mid-size', "tr": 'Kompakt ve orta sınıf',
                                      "es": 'Compacto y gama media'},
        'Kleinwagen': {"en": 'Small car', "tr": 'Küçük otomobil', "es": 'Utilitario'},
        'SUV, Transporter oder Sonderöl': {"en": 'SUV, van or special oil',
                                           "tr": 'SUV, kamyonet veya özel yağ',
                                           "es": 'SUV, furgoneta o aceite especial'},
        'Räderwechsel (Kompletträder umstecken)': {"en": 'Wheel change (swap complete wheels)',
                                                   "tr": 'Jant değişimi (komple tekerlekleri değiştir)',
                                                   "es": 'Cambio de ruedas (ruedas completas)'},
        'Reifenwechsel (Reifen auf die Felgen montieren und wuchten)': {
            "en": 'Tyre change (mount tyres on rims and balance)',
            "tr": 'Lastik değişimi (lastikleri jantlara tak ve balans yap)',
            "es": 'Cambio de neumáticos (montar en llanta y equilibrar)'},
        'Standard-Inspektion': {"en": 'Standard inspection', "tr": 'Standart bakım',
                                "es": 'Revisión estándar'},
        'Große Inspektion (Lager und Naben zerlegen und fetten)': {
            "en": 'Major inspection (strip and grease bearings and hubs)',
            "tr": 'Büyük bakım (rulman ve göbekleri sök ve yağla)',
            "es": 'Revisión completa (desmontar y engrasar rodamientos y bujes)'},
    },
    "QUOTE_LINES": {
        'First, Grat und Ortgang (anteilig je m²)': {
            "en": 'Ridge, hip and verge (pro rata per m²)', "tr": 'Mahya, kırma ve saçak kenarı (m² başına oransal)',
            "es": 'Cumbrera, limatesa y borde lateral (proporcional por m²)'},
        'Altrinne und Fallrohre demontieren': {"en": 'Remove old gutter and downpipes',
                                               "tr": 'Eski oluğu ve iniş borularını sök',
                                               "es": 'Desmontar canalón y bajantes antiguos'},
        'Rinne mit Haken, Stutzen und Endböden': {"en": 'Gutter with hangers, outlets and end caps',
                                                  "tr": 'Askı, ağız ve kapaklarıyla oluk',
                                                  "es": 'Canalón con ganchos, embocaduras y tapas'},
        'Fallrohr montieren (etwa 1 m je m Rinne)': {"en": 'Fit downpipe (about 1 m per m of gutter)',
                                                     "tr": 'İniş borusu montajı (oluk metresi başına yaklaşık 1 m)',
                                                     "es": 'Montar bajante (aprox. 1 m por m de canalón)'},
        'Altabdichtung abtragen und entsorgen': {"en": 'Strip and dispose of old waterproofing',
                                                 "tr": 'Eski su yalıtımını sök ve bertaraf et',
                                                 "es": 'Retirar y eliminar la impermeabilización antigua'},
        'Untergrund vorbereiten, Voranstrich': {"en": 'Prepare substrate, primer',
                                                "tr": 'Zemini hazırla, astar', "es": 'Preparar el soporte, imprimación'},
        'Dampfsperre': {"en": 'Vapour barrier', "tr": 'Buhar kesici', "es": 'Barrera de vapor'},
        'Gefälledämmung verlegen': {"en": 'Lay tapered insulation', "tr": 'Eğimli yalıtım döşe',
                                    "es": 'Colocar aislamiento con pendiente'},
        'Anfahrt': {"en": 'Travel', "tr": 'Yol', "es": 'Desplazamiento'},
        'Anfahrt, Anlage entleeren, wieder befüllen und entlüften': {
            "en": 'Travel, drain, refill and bleed the system',
            "tr": 'Yol, tesisatı boşalt, yeniden doldur ve havasını al',
            "es": 'Desplazamiento, vaciar, rellenar y purgar la instalación'},
        'Systemplatte und Randdämmstreifen verlegen': {"en": 'Lay system panel and edge insulation strip',
                                                       "tr": 'Sistem plakası ve kenar yalıtım şeridini döşe',
                                                       "es": 'Colocar placa de sistema y banda perimetral'},
        'Heizkreisverteiler, Stellantriebe und Druckprobe (anteilig je m²)': {
            "en": 'Manifold, actuators and pressure test (pro rata per m²)',
            "tr": 'Kollektör, aktüatörler ve basınç testi (m² başına oransal)',
            "es": 'Colector, actuadores y prueba de presión (proporcional por m²)'},
        'Fundament, Kondensatablauf und Wanddurchführung': {
            "en": 'Base, condensate drain and wall penetration',
            "tr": 'Temel, yoğuşma suyu tahliyesi ve duvar geçişi',
            "es": 'Bancada, desagüe de condensados y paso de muro'},
        'Aufstellung, Hydraulik und Elektroanschluss': {
            "en": 'Installation, hydraulics and electrical connection',
            "tr": 'Kurulum, hidrolik ve elektrik bağlantısı',
            "es": 'Instalación, hidráulica y conexión eléctrica'},
        'Hydraulischer Abgleich': {"en": 'Hydraulic balancing', "tr": 'Hidrolik dengeleme',
                                   "es": 'Equilibrado hidráulico'},
        'Ofen anliefern, tragen und aufstellen': {"en": 'Deliver, carry in and set up the stove',
                                                  "tr": 'Sobayı getir, taşı ve kur',
                                                  "es": 'Entregar, subir e instalar la estufa'},
        'DC-Verkabelung': {"en": 'DC wiring', "tr": 'DC kablolama', "es": 'Cableado de CC'},
        'Fixkosten je Anlage: AC-Anschluss, Inbetriebnahme, Anmeldung (ohne Netzbetreiber-Entgelte)': {
            "en": 'Fixed cost per system: AC connection, commissioning, registration (grid operator fees excluded)',
            "tr": 'Sistem başına sabit maliyet: AC bağlantısı, devreye alma, kayıt (şebeke işletmecisi ücretleri hariç)',
            "es": 'Coste fijo por instalación: conexión de CA, puesta en marcha, alta (sin tasas de la distribuidora)'},
        'Anfahrt und Unterlagen sichten': {"en": 'Travel and reviewing documents',
                                           "tr": 'Yol ve belgelerin incelenmesi',
                                           "es": 'Desplazamiento y revisión de documentos'},
        'Anfahrt, Aufmaß vor Ort und Einrichten': {"en": 'Travel, on-site measuring and setting up',
                                                   "tr": 'Yol, yerinde ölçü ve hazırlık',
                                                   "es": 'Desplazamiento, medición in situ y preparación'},
        'Transport und Anfahrt': {"en": 'Transport and travel', "tr": 'Nakliye ve yol',
                                  "es": 'Transporte y desplazamiento'},
        'Fahrzeugannahme und Dokumentation': {"en": 'Vehicle check-in and documentation',
                                              "tr": 'Araç kabulü ve kayıt',
                                              "es": 'Recepción del vehículo y documentación'},
        'Räder umstecken und Luftdruck prüfen': {"en": 'Swap wheels and check tyre pressure',
                                                 "tr": 'Tekerlekleri değiştir ve lastik basıncını kontrol et',
                                                 "es": 'Cambiar ruedas y comprobar la presión'},
        'Fahrradannahme und Probefahrt': {"en": 'Bike check-in and test ride',
                                          "tr": 'Bisiklet kabulü ve test sürüşü',
                                          "es": 'Recepción de la bici y prueba'},
        'Inspektion: Schaltung, Bremsen und Lager einstellen': {
            "en": 'Inspection: adjust gears, brakes and bearings',
            "tr": 'Bakım: vites, fren ve rulman ayarı',
            "es": 'Revisión: ajustar cambio, frenos y rodamientos'},
    },
    "NOTES": {
        'Abnahme und Bescheinigung durch den Schornsteinfeger sind nicht enthalten.': {
            "en": 'Acceptance and certification by the chimney sweep are not included.',
            "tr": 'Baca temizleyicisinin kabulü ve belgesi dahil değildir.',
            "es": 'La inspección y el certificado del deshollinador no están incluidos.'},
        'Faserzementplatten aus der Zeit vor 1990 können Asbest enthalten. Abnehmen und Entsorgen der Altdeckung sind nicht enthalten; sie erfolgen durch einen dafür zugelassenen Fachbetrieb.': {
            "en": 'Fibre-cement sheets from before 1990 may contain asbestos. Removing and disposing of the old covering is not included; it is done by a specialist firm licensed for it.',
            "tr": '1990 öncesine ait lifli çimento levhalar asbest içerebilir. Eski kaplamanın sökülmesi ve bertarafı dahil değildir; bu iş için yetkili bir uzman firma tarafından yapılır.',
            "es": 'Las placas de fibrocemento anteriores a 1990 pueden contener amianto. La retirada y eliminación de la cubrición antigua no están incluidas; las realiza una empresa especializada autorizada.'},
        'Entleeren, Reinigen und Entsorgen des Öltanks sind nicht enthalten und werden gesondert angeboten.': {
            "en": 'Emptying, cleaning and disposing of the oil tank are not included and are quoted separately.',
            "tr": 'Yağ tankının boşaltılması, temizlenmesi ve bertarafı dahil değildir; ayrıca teklif edilir.',
            "es": 'El vaciado, la limpieza y la eliminación del depósito de gasóleo no están incluidos y se presupuestan aparte.'},
        'Das Entfernen von Bodenbelag und altem Estrich ist im Preis berücksichtigt.': {
            "en": 'Removing the floor covering and old screed is included in the price.',
            "tr": 'Zemin kaplaması ve eski şapın sökülmesi fiyata dahildir.',
            "es": 'La retirada del pavimento y de la solera antigua está incluida en el precio.'},
    },
}
for _name, _rows in _GEBAEUDE_WAVE_C.items():
    _table = globals()[_name]
    assert not set(_rows) & set(_table), "Wave C row duplicates an existing row"
    _table.update(_rows)

# ── Wave D words (agent "words"): per-country labels and notes, and what a
# lead form asks a customer (buyer questions, photo requests). One block,
# merged into the tables below like the Wave C blocks. ─────────────────────
_WORDS_WAVE_D: dict[str, dict[str, dict[str, str]]] = {
    "JOB_TITLES": {
        'Fensterbrett Naturstein tauschen': {
            "en": 'Replace a natural stone sill', "tr": 'Doğal taş denizlik değişimi',
            "es": 'Sustituir alféizar de piedra natural'},
        'Vorbau-Rollbalken nachrüsten, elektrisch': {
            "en": 'Retrofit an external roller shutter (electric)', "tr": 'Dış panjur ekleme (elektrikli)',
            "es": 'Añadir persiana exterior (eléctrica)'},
        'Vorbaurollladen nachrüsten, elektrisch': {
            "en": 'Retrofit an external roller shutter (electric)', "tr": 'Dış panjur ekleme (elektrikli)',
            "es": 'Añadir persiana exterior (eléctrica)'},
        'Rollbalken reparieren oder Gurt tauschen': {
            "en": 'Repair a roller shutter or replace the strap', "tr": 'Panjur onarımı veya kayış değişimi',
            "es": 'Reparar persiana o cambiar la cinta'},
        'Rollladen reparieren oder Gurt tauschen': {
            "en": 'Repair a roller shutter or replace the strap', "tr": 'Panjur onarımı veya kayış değişimi',
            "es": 'Reparar persiana o cambiar la cinta'},
        'Stiegenhausreinigung (pro Besuch)': {
            "en": 'Stairwell cleaning (per visit)', "tr": 'Merdiven boşluğu temizliği (ziyaret başına)',
            "es": 'Limpieza de escaleras (por visita)'},
        'Treppenhausreinigung (pro Besuch)': {
            "en": 'Stairwell cleaning (per visit)', "tr": 'Merdiven boşluğu temizliği (ziyaret başına)',
            "es": 'Limpieza de escaleras (por visita)'},
        'Kleine Inspektion (Öl und Filter)': {
            "en": 'Minor service (oil and filters)', "tr": 'Küçük bakım (yağ ve filtre)',
            "es": 'Revisión menor (aceite y filtros)'},
        'Boiler tauschen (Warmwasserspeicher)': {
            "en": 'Replace a hot water cylinder', "tr": 'Termosifon değişimi',
            "es": 'Sustituir acumulador de agua caliente'},
        'Wartung Gastherme (jährlich)': {
            "en": 'Gas boiler service (annual)', "tr": 'Gaz kombi bakımı (yıllık)',
            "es": 'Mantenimiento de caldera de gas (anual)'},
        'E-Check / Wiederholungsprüfung': {
            "en": 'Electrical safety check (periodic inspection)', "tr": 'Elektrik kontrolü (periyodik muayene)',
            "es": 'Revisión eléctrica (inspección periódica)'},
        'Schornstein kehren und messen': {
            "en": 'Chimney sweep and flue test', "tr": 'Baca temizliği ve ölçümü',
            "es": 'Deshollinado y medición'},
    },
    "QUOTE_LINES": {
        'Sesselleisten demontieren': {
            "en": 'Remove the skirting', "tr": 'Süpürgelikleri sökme', "es": 'Retirar los rodapiés'},
        'Sesselleisten montieren': {
            "en": 'Fit the skirting', "tr": 'Süpürgelik montajı', "es": 'Colocar los rodapiés'},
        'Sesselleisten ab- und wieder anbauen': {
            "en": 'Remove and refit the skirting boards', "tr": 'Süpürgelikleri söküp yeniden takma',
            "es": 'Desmontar y volver a montar los rodapiés'},
        'Pölzung stellen': {
            "en": 'Install propping', "tr": 'Destek kurma', "es": 'Colocar apeos'},
        'Altes Fensterbrett entfernen': {
            "en": 'Remove the old sill', "tr": 'Eski denizliği sökme', "es": 'Retirar el alféizar antiguo'},
        'Fensterbrett innen und Fensterbank außen': {
            "en": 'Window sills inside and outside', "tr": 'İç ve dış denizlik',
            "es": 'Alféizares interior y exterior'},
        'Vorbau-Rollbalken (Kasten, Panzer, Antrieb)': {
            "en": 'External roller shutter (box, curtain, drive)', "tr": 'Dış panjur (kutu, lamel, tahrik)',
            "es": 'Persiana exterior (cajón, lamas, accionamiento)'},
        'Stiegenhaus reinigen': {
            "en": 'Clean the stairwell', "tr": 'Merdiven boşluğunu temizleme', "es": 'Limpiar la escalera'},
        'Boiler (Warmwasserspeicher)': {
            "en": 'Hot-water cylinder', "tr": 'Sıcak su deposu', "es": 'Acumulador de agua caliente'},
        'Rohrdämmung': {
            "en": 'Pipe insulation', "tr": 'Boru yalıtımı', "es": 'Aislamiento de tuberías'},
        'Messungen nach OVE E 8101': {
            "en": 'Tests to OVE E 8101', "tr": "OVE E 8101'e göre ölçümler", "es": 'Mediciones según OVE E 8101'},
        'Messungen nach DIN VDE 0105-100': {
            "en": 'Tests to DIN VDE 0105-100', "tr": "DIN VDE 0105-100'e göre ölçümler",
            "es": 'Mediciones según DIN VDE 0105-100'},
        'Messung, Prüfprotokoll, Übergabe': {
            "en": 'Measurement, test report, handover', "tr": 'Ölçüm, muayene raporu, teslim',
            "es": 'Medición, informe de inspección y entrega'},
        'Befallsermittlung und Ortung': {
            "en": 'Infestation assessment and tracing', "tr": 'İstila tespiti ve konumlandırma',
            "es": 'Evaluación de la plaga y localización'},
    },
    "QUESTIONS": {
        # Per-country question labels.
        'Neues Fensterbrett innen und Fensterbank außen': {
            "en": 'New sills inside and outside', "tr": 'İç ve dış yeni denizlik',
            "es": 'Alféizares nuevos interior y exterior'},
        'Rollbalkenkasten': {
            "en": 'Shutter box', "tr": 'Panjur kutusu', "es": 'Cajón de persiana'},
        'Barrierefrei nach DIN 18040-2?': {
            "en": 'Step-free to DIN 18040-2?', "tr": "DIN 18040-2'ye göre erişilebilir mi?",
            "es": '¿Accesible según DIN 18040-2?'},
        # Buyer questions: asked of a customer, not of the pro.
        'Wie viele Quadratmeter Wand sind es ungefähr? (Raumumfang mal Raumhöhe)': {
            "en": 'Roughly how many square metres of wall are there? (room perimeter times room height)',
            "tr": 'Yaklaşık kaç metrekare duvar var? (oda çevresi çarpı oda yüksekliği)',
            "es": '¿Cuántos metros cuadrados de pared hay, aproximadamente? (perímetro de la habitación por su altura)'},
        'Wie groß ist die Wohnung (m² Wohnfläche)?': {
            "en": 'How big is the flat (m² of living space)?', "tr": 'Daire ne kadar büyük (m² yaşam alanı)?',
            "es": '¿Qué tamaño tiene la vivienda (m² de superficie útil)?'},
        'Wie viele Quadratmeter Boden sind es ungefähr?': {
            "en": 'Roughly how many square metres of floor are there?', "tr": 'Yaklaşık kaç metrekare zemin var?',
            "es": '¿Cuántos metros cuadrados de suelo hay, aproximadamente?'},
        'Wohnt während der Arbeiten jemand in der Wohnung?': {
            "en": 'Will anyone be living in the flat during the work?', "tr": 'Çalışmalar sırasında dairede oturan biri olacak mı?',
            "es": '¿Vivirá alguien en la vivienda durante las obras?'},
        'In welchem Stock ist es, und gibt es einen Lift?': {
            "en": 'Which floor is it on, and is there a lift?', "tr": 'Kaçıncı katta ve asansör var mı?',
            "es": '¿En qué planta está y hay ascensor?'},
        'Stehen noch Möbel im Raum?': {
            "en": 'Is there still furniture in the room?', "tr": 'Odada hâlâ mobilya var mı?',
            "es": '¿Sigue habiendo muebles en la habitación?'},
        'Besorgen Sie das Material (Fliesen oder Bodenbelag) selbst?': {
            "en": 'Will you buy the material (tiles or floor covering) yourself?',
            "tr": 'Malzemeyi (fayans veya zemin kaplaması) kendiniz mi alacaksınız?',
            "es": '¿Comprará usted mismo el material (baldosas o pavimento)?'},
        'Besorgen Sie das neue Produkt selbst?': {
            "en": 'Will you buy the new product yourself?', "tr": 'Yeni ürünü kendiniz mi alacaksınız?',
            "es": '¿Comprará usted mismo el producto nuevo?'},
        'Was liegt jetzt am Boden?': {
            "en": 'What is on the floor now?', "tr": 'Zeminde şu an ne var?', "es": '¿Qué hay ahora en el suelo?'},
        'In welchem Raum?': {
            "en": 'In which room?', "tr": 'Hangi odada?', "es": '¿En qué habitación?'},
        'In welchem Jahr wurde das Haus ungefähr gebaut?': {
            "en": 'Roughly what year was the building built?', "tr": 'Bina yaklaşık hangi yılda inşa edildi?',
            "es": '¿En qué año, aproximadamente, se construyó el edificio?'},
        'Wann soll jemand kommen?': {
            "en": 'When should someone come?', "tr": 'Biri ne zaman gelmeli?', "es": '¿Cuándo debe venir alguien?'},
        'Wie viele Sicherungen hat der Sicherungskasten ungefähr?': {
            "en": 'Roughly how many fuses or breakers does the fuse box have?',
            "tr": 'Sigorta kutusunda yaklaşık kaç sigorta var?',
            "es": '¿Cuántos fusibles o automáticos tiene el cuadro, aproximadamente?'},
        'Wie sehen die Wände jetzt aus?': {
            "en": 'What do the walls look like now?', "tr": 'Duvarlar şu an nasıl görünüyor?',
            "es": '¿Cómo están ahora las paredes?'},
        'Wie hoch sind die Räume?': {
            "en": 'How high are the rooms?', "tr": 'Odaların yüksekliği ne kadar?', "es": '¿Qué altura tienen las habitaciones?'},
        'Soll eine deutlich andere Farbe als bisher an die Wände?': {
            "en": 'Should the walls get a clearly different colour from now?',
            "tr": 'Duvarlara şimdikinden belirgin şekilde farklı bir renk mi sürülecek?',
            "es": '¿Se pintarán las paredes de un color claramente distinto del actual?'},
        'Wie viele Quadratmeter Fassade sind es ungefähr?': {
            "en": 'Roughly how many square metres of façade are there?', "tr": 'Yaklaşık kaç metrekare cephe var?',
            "es": '¿Cuántos metros cuadrados de fachada hay, aproximadamente?'},
        'Wie viele Geschosse hat das Haus?': {
            "en": 'How many storeys does the building have?', "tr": 'Bina kaç katlı?', "es": '¿Cuántas plantas tiene el edificio?'},
        'Färbt die Fassade ab, wenn Sie mit der Hand darüberstreichen?': {
            "en": 'Does the façade leave a powder on your hand when you rub it?',
            "tr": 'Cepheye elinizi sürdüğünüzde elinize boya geçiyor mu?',
            "es": '¿Mancha la fachada la mano al pasarla por encima?'},
        'Wie groß ist die befallene Fläche ungefähr (m²)?': {
            "en": 'Roughly how large is the affected area (m²)?', "tr": 'Etkilenen alan yaklaşık ne kadar büyük (m²)?',
            "es": '¿Qué tamaño tiene, aproximadamente, la superficie afectada (m²)?'},
        'Gab es einen Wasserschaden?': {
            "en": 'Has there been water damage?', "tr": 'Su hasarı oldu mu?', "es": '¿Ha habido daños por agua?'},
        'Was soll gereinigt werden?': {
            "en": 'What should be cleaned?', "tr": 'Neler temizlenmeli?', "es": '¿Qué hay que limpiar?'},
        'Wie stark ist die Wohnung verschmutzt?': {
            "en": 'How dirty is the flat?', "tr": 'Daire ne kadar kirli?', "es": '¿Qué grado de suciedad tiene la vivienda?'},
        'Wie viele Quadratmeter Wand sollen gefliest werden?': {
            "en": 'How many square metres of wall are to be tiled?', "tr": 'Kaç metrekare duvar fayansla kaplanacak?',
            "es": '¿Cuántos metros cuadrados de pared hay que alicatar?'},
        'Wie viele Meter Silikonfuge sind es ungefähr?': {
            "en": 'Roughly how many metres of silicone joint are there?', "tr": 'Yaklaşık kaç metre silikon derz var?',
            "es": '¿Cuántos metros de junta de silicona hay, aproximadamente?'},
        'Ist die Fuge schwarz oder schimmelig?': {
            "en": 'Is the joint black or mouldy?', "tr": 'Derz kararmış veya küflü mü?', "es": '¿Está la junta negra o con moho?'},
        'Gibt es eine Fußbodenheizung?': {
            "en": 'Is there underfloor heating?', "tr": 'Yerden ısıtma var mı?', "es": '¿Hay calefacción por suelo radiante?'},
        'Wie stark ist der Boden abgenutzt?': {
            "en": 'How worn is the floor?', "tr": 'Zemin ne kadar aşınmış?', "es": '¿Qué desgaste tiene el suelo?'},
        'Wie viele Steckdosen sollen dazukommen?': {
            "en": 'How many sockets should be added?', "tr": 'Kaç priz eklenmeli?', "es": '¿Cuántos enchufes hay que añadir?'},
        'Woraus ist die Wand?': {
            "en": 'What is the wall made of?', "tr": 'Duvar neden yapılmış?', "es": '¿De qué es la pared?'},
        'Was ist passiert?': {
            "en": 'What happened?', "tr": 'Ne oldu?', "es": '¿Qué ha pasado?'},
        'Um welches Objekt geht es?': {
            "en": 'What kind of property is it?', "tr": 'Söz konusu mülk ne?', "es": '¿De qué tipo de inmueble se trata?'},
        'Wofür brauchen Sie die Prüfung?': {
            "en": 'What do you need the inspection for?', "tr": 'Muayeneye ne için ihtiyacınız var?',
            "es": '¿Para qué necesita la inspección?'},
        'Wie viele Meter sind es vom Sicherungskasten bis zum Stellplatz?': {
            "en": 'How many metres is it from the fuse box to the parking space?',
            "tr": 'Sigorta kutusundan park yerine kaç metre var?',
            "es": '¿Cuántos metros hay desde el cuadro eléctrico hasta la plaza de aparcamiento?'},
        'Wo soll das Kabel laufen?': {
            "en": 'Where should the cable run?', "tr": 'Kablo nereden geçmeli?', "es": '¿Por dónde debe ir el cable?'},
        'Sollen wir die Wallbox mitbringen?': {
            "en": 'Should we bring the wallbox?', "tr": 'Wallbox cihazını biz mi getirelim?', "es": '¿Llevamos nosotros el wallbox?'},
        'Wie alt ist die Elektrik?': {
            "en": 'How old is the wiring?', "tr": 'Elektrik tesisatı ne kadar eski?', "es": '¿Qué antigüedad tiene la instalación eléctrica?'},
        'Wie viele Armaturen sollen getauscht werden?': {
            "en": 'How many taps should be replaced?', "tr": 'Kaç batarya değiştirilmeli?', "es": '¿Cuántos grifos hay que cambiar?'},
        'Welche Armatur?': {
            "en": 'Which tap?', "tr": 'Hangi batarya?', "es": '¿Qué grifo?'},
        'Laufen auch andere Abflüsse schlecht ab?': {
            "en": 'Are other drains slow too?', "tr": 'Başka giderler de yavaş mı akıyor?', "es": '¿Desaguan mal también otros desagües?'},
        'Was für ein WC haben Sie jetzt?': {
            "en": 'What kind of toilet do you have now?', "tr": 'Şu an nasıl bir klozetiniz var?', "es": '¿Qué tipo de inodoro tiene ahora?'},
        'Wo ist der Spülkasten?': {
            "en": 'Where is the cistern?', "tr": 'Rezervuar nerede?', "es": '¿Dónde está la cisterna?'},
        'Wie viele Liter fasst der Speicher? (steht am Typenschild)': {
            "en": 'How many litres does the cylinder hold? (shown on the rating plate)',
            "tr": 'Depo kaç litre? (etiket plakasında yazar)', "es": '¿Cuántos litros tiene el acumulador? (figura en la placa de características)'},
        'Wie wird das Wasser erwärmt?': {
            "en": 'How is the water heated?', "tr": 'Su nasıl ısıtılıyor?', "es": '¿Cómo se calienta el agua?'},
        'Hängt der Speicher an der Wand oder steht er am Boden?': {
            "en": 'Is the cylinder wall-hung or floor-standing?', "tr": 'Depo duvara mı asılı, yoksa yerde mi duruyor?',
            "es": '¿El acumulador está colgado en la pared o apoyado en el suelo?'},
        'Was für ein Gerät haben Sie?': {
            "en": 'What kind of appliance do you have?', "tr": 'Nasıl bir cihazınız var?', "es": '¿Qué tipo de aparato tiene?'},
        'Wann war die letzte Wartung?': {
            "en": 'When was it last serviced?', "tr": 'Son bakım ne zaman yapıldı?', "es": '¿Cuándo fue el último mantenimiento?'},
        'Soll die Dusche barrierefrei sein?': {
            "en": 'Should the shower be step-free?', "tr": 'Duş engelsiz mi olmalı?', "es": '¿Debe la ducha ser accesible?'},
        'Wie groß ist das Bad (m²)?': {
            "en": 'How big is the bathroom (m²)?', "tr": 'Banyo ne kadar büyük (m²)?', "es": '¿Qué tamaño tiene el baño (m²)?'},
        'Gibt es ein zweites Bad oder WC?': {
            "en": 'Is there a second bathroom or toilet?', "tr": 'İkinci bir banyo veya tuvalet var mı?',
            "es": '¿Hay un segundo baño o aseo?'},
        'Wie groß ist die Rasenfläche ungefähr (m²)?': {
            "en": 'Roughly how large is the lawn (m²)?', "tr": 'Çim alan yaklaşık ne kadar büyük (m²)?',
            "es": '¿Qué tamaño tiene el césped, aproximadamente (m²)?'},
        'Wie oft soll gemäht werden?': {
            "en": 'How often should it be mown?', "tr": 'Ne sıklıkla biçilmeli?', "es": '¿Con qué frecuencia hay que cortarlo?'},
        'Wie hoch ist das Gras jetzt?': {
            "en": 'How long is the grass now?', "tr": 'Çimler şu an ne kadar uzun?', "es": '¿Qué altura tiene ahora la hierba?'},
        'Wie lang ist die Hecke (Meter)?': {
            "en": 'How long is the hedge (metres)?', "tr": 'Çit ne kadar uzun (metre)?', "es": '¿Qué longitud tiene el seto (metros)?'},
        'Wie hoch ist die Hecke?': {
            "en": 'How tall is the hedge?', "tr": 'Çit ne kadar yüksek?', "es": '¿Qué altura tiene el seto?'},
        'Sollen wir den Schnitt mitnehmen?': {
            "en": 'Should we take the cuttings away?', "tr": 'Kesilen dalları biz mi götürelim?', "es": '¿Nos llevamos los restos de poda?'},
        'Wie viele Quadratmeter sollen gepflastert werden?': {
            "en": 'How many square metres are to be paved?', "tr": 'Kaç metrekare döşenecek?', "es": '¿Cuántos metros cuadrados hay que pavimentar?'},
        'Wofür wird die Fläche genutzt?': {
            "en": 'What is the area used for?', "tr": 'Alan ne için kullanılıyor?', "es": '¿Para qué se usa la superficie?'},
        'Was ist jetzt dort?': {
            "en": 'What is there now?', "tr": 'Şu an orada ne var?', "es": '¿Qué hay ahora ahí?'},
        'Wie viele Meter Dachrinne sind es ungefähr?': {
            "en": 'Roughly how many metres of gutter are there?', "tr": 'Yaklaşık kaç metre oluk var?',
            "es": '¿Cuántos metros de canalón hay, aproximadamente?'},
        'Aus welchem Material soll die neue Rinne sein?': {
            "en": 'What material should the new gutter be?', "tr": 'Yeni oluk hangi malzemeden olmalı?',
            "es": '¿De qué material debe ser el canalón nuevo?'},
        'Sollen auch die Fallrohre erneuert werden?': {
            "en": 'Should the downpipes be replaced too?', "tr": 'Yağmur iniş boruları da yenilenmeli mi?',
            "es": '¿Hay que cambiar también las bajantes?'},
        'Wie viele Fenster sollen getauscht werden?': {
            "en": 'How many windows should be replaced?', "tr": 'Kaç pencere değiştirilmeli?', "es": '¿Cuántas ventanas hay que cambiar?'},
        'Wie groß sind die Fenster?': {
            "en": 'How big are the windows?', "tr": 'Pencereler ne kadar büyük?', "es": '¿Qué tamaño tienen las ventanas?'},
        'Welches Material soll der neue Rahmen haben?': {
            "en": 'What material should the new frame be?', "tr": 'Yeni kasa hangi malzemeden olmalı?',
            "es": '¿De qué material debe ser el marco nuevo?'},
        'Heizen Sie jetzt mit Heizkörpern oder mit Fußbodenheizung?': {
            "en": 'Do you heat with radiators or underfloor heating now?',
            "tr": 'Şu an radyatörle mi yoksa yerden ısıtmayla mı ısınıyorsunuz?',
            "es": '¿Calienta ahora con radiadores o con suelo radiante?'},
        'Was für eine Heizung haben Sie jetzt?': {
            "en": 'What heating do you have now?', "tr": 'Şu an nasıl bir ısıtma sisteminiz var?',
            "es": '¿Qué calefacción tiene ahora?'},
        # Photo requests.
        'Den ganzen Raum, von der Tür aus fotografiert': {
            "en": 'The whole room, taken from the door', "tr": 'Kapıdan çekilmiş, odanın tamamı',
            "es": 'La habitación entera, fotografiada desde la puerta'},
        'Jeden Raum einmal, von der Tür aus fotografiert': {
            "en": 'Each room once, taken from the door', "tr": 'Her oda bir kez, kapıdan çekilmiş',
            "es": 'Cada habitación una vez, fotografiada desde la puerta'},
        'Schäden aus der Nähe (Risse, Flecken, abblätternde Farbe)': {
            "en": 'Close-ups of any damage (cracks, stains, flaking paint)',
            "tr": 'Hasarların yakından görüntüsü (çatlak, leke, kabaran boya)',
            "es": 'Los daños de cerca (grietas, manchas, pintura desconchada)'},
        'Den Boden, ganzer Raum': {
            "en": 'The floor, whole room', "tr": 'Zemin, odanın tamamı', "es": 'El suelo, la habitación entera'},
        'Türschwellen und Übergänge zu anderen Räumen': {
            "en": 'Door thresholds and transitions to other rooms', "tr": 'Kapı eşikleri ve diğer odalara geçişler',
            "es": 'Umbrales de puertas y transiciones a otras habitaciones'},
        'Den geöffneten Sicherungskasten': {
            "en": 'The fuse box, opened', "tr": 'Açık sigorta kutusu', "es": 'El cuadro eléctrico, abierto'},
        'Das Typenschild des Geräts': {
            "en": "The appliance's rating plate", "tr": 'Cihazın etiket plakası', "es": 'La placa de características del aparato'},
        'Das ganze Gerät mit den Anschlüssen': {
            "en": 'The whole appliance with its connections', "tr": 'Bağlantılarıyla birlikte cihazın tamamı',
            "es": 'El aparato entero con sus conexiones'},
        'Das ganze Bad, von der Tür aus fotografiert': {
            "en": 'The whole bathroom, taken from the door', "tr": 'Kapıdan çekilmiş, banyonun tamamı',
            "es": 'El baño entero, fotografiado desde la puerta'},
        'Den Weg von der Straße oder vom Tor zum Garten': {
            "en": 'The way from the street or gate to the garden', "tr": 'Sokaktan veya kapıdan bahçeye giden yol',
            "es": 'El camino desde la calle o la puerta hasta el jardín'},
        'Jede Hausseite ganz, aus etwas Abstand': {
            "en": 'Each side of the building in full, from a little distance',
            "tr": 'Binanın her cephesi tamamen, biraz uzaktan', "es": 'Cada lado del edificio entero, desde cierta distancia'},
        'Die Oberfläche aus der Nähe, mit Schäden': {
            "en": 'The surface close up, with any damage', "tr": 'Yüzeyin yakından görüntüsü, hasarlarla birlikte',
            "es": 'La superficie de cerca, con los daños'},
        'Den Schimmel aus der Nähe': {
            "en": 'The mould close up', "tr": 'Küfün yakından görüntüsü', "es": 'El moho de cerca'},
        'Die ganze Wand mit dem Befall, mit Fenster oder Ecke': {
            "en": 'The whole affected wall, with the window or corner', "tr": 'Küflü duvarın tamamı, pencere veya köşeyle birlikte',
            "es": 'La pared afectada entera, con la ventana o la esquina'},
        'Küche und Bad, je ein Foto': {
            "en": 'Kitchen and bathroom, one photo each', "tr": 'Mutfak ve banyo, birer fotoğraf',
            "es": 'Cocina y baño, una foto de cada uno'},
        'Die Wände, die gefliest werden sollen': {
            "en": 'The walls to be tiled', "tr": 'Fayans döşenecek duvarlar', "es": 'Las paredes que hay que alicatar'},
        'Armaturen und Anschlüsse an diesen Wänden': {
            "en": 'Taps and connections on those walls', "tr": 'Bu duvarlardaki bataryalar ve bağlantılar',
            "es": 'Los grifos y las conexiones de esas paredes'},
        'Die Fugen aus der Nähe': {
            "en": 'The joints close up', "tr": 'Derzlerin yakından görüntüsü', "es": 'Las juntas de cerca'},
        'Den ganzen Bereich (Dusche, Wanne oder Küche)': {
            "en": 'The whole area (shower, bath or kitchen)', "tr": 'Alanın tamamı (duş, küvet veya mutfak)',
            "es": 'La zona entera (ducha, bañera o cocina)'},
        'Abgenutzte Stellen aus der Nähe': {
            "en": 'Worn spots close up', "tr": 'Aşınmış yerlerin yakından görüntüsü', "es": 'Las zonas desgastadas de cerca'},
        'Die Stelle, an die die Steckdose kommen soll': {
            "en": 'The spot where the socket should go', "tr": 'Prizin takılacağı yer', "es": 'El lugar donde debe ir el enchufe'},
        'Den Stellplatz und die Wand, an die die Wallbox soll': {
            "en": 'The parking space and the wall for the wallbox', "tr": "Park yeri ve wallbox'ın takılacağı duvar",
            "es": 'La plaza de aparcamiento y la pared donde irá el wallbox'},
        'Die Wand rund um den Sicherungskasten': {
            "en": 'The wall around the fuse box', "tr": 'Sigorta kutusunun çevresindeki duvar',
            "es": 'La pared alrededor del cuadro eléctrico'},
        'Die Armatur und die Anschlüsse darunter': {
            "en": 'The tap and the connections underneath', "tr": 'Batarya ve altındaki bağlantılar',
            "es": 'El grifo y las conexiones de debajo'},
        'Den Abfluss und den Siphon darunter': {
            "en": 'The drain and the trap underneath', "tr": 'Gider ve altındaki sifon', "es": 'El desagüe y el sifón de debajo'},
        'Das WC und den Raum': {
            "en": 'The toilet and the room', "tr": 'Klozet ve oda', "es": 'El inodoro y la estancia'},
        'Den Spülkasten oder die Drückerplatte': {
            "en": 'The cistern or the flush plate', "tr": 'Rezervuar veya basma paneli', "es": 'La cisterna o el pulsador'},
        'Die Wanne mit der Wand dahinter': {
            "en": 'The bath with the wall behind it', "tr": 'Küvet ve arkasındaki duvar', "es": 'La bañera con la pared de detrás'},
        'Jede Wand des Bads einzeln': {
            "en": 'Each bathroom wall separately', "tr": 'Banyonun her duvarı ayrı ayrı', "es": 'Cada pared del baño por separado'},
        'Den Rasen im Ganzen': {
            "en": 'The whole lawn', "tr": 'Çimin tamamı', "es": 'El césped entero'},
        'Die ganze Hecke von beiden Seiten': {
            "en": 'The whole hedge from both sides', "tr": 'Çitin tamamı, iki taraftan', "es": 'El seto entero por ambos lados'},
        'Die ganze Fläche': {
            "en": 'The whole area', "tr": 'Alanın tamamı', "es": 'La superficie entera'},
        'Die Rinne und die Fallrohre von unten': {
            "en": 'The gutter and downpipes from below', "tr": 'Oluk ve iniş boruları, aşağıdan', "es": 'El canalón y las bajantes desde abajo'},
        'Die Hausseite mit der Rinne, ganz im Bild': {
            "en": 'The side of the building with the gutter, fully in frame',
            "tr": 'Oluğun bulunduğu bina cephesi, tamamı kadrajda', "es": 'El lado del edificio con el canalón, entero en la foto'},
        'Jedes Fenster von innen, ganz im Bild': {
            "en": 'Each window from inside, fully in frame', "tr": 'Her pencere içeriden, tamamı kadrajda',
            "es": 'Cada ventana desde dentro, entera en la foto'},
        'Ein Fenster von außen': {
            "en": 'One window from outside', "tr": 'Bir pencere dışarıdan', "es": 'Una ventana desde fuera'},
        'Den Heizraum mit der alten Heizung': {
            "en": 'The boiler room with the old heating', "tr": 'Eski ısıtma sistemiyle birlikte kazan dairesi',
            "es": 'La sala de calderas con la calefacción antigua'},
        'Die Außenwand, an der das Außengerät stehen könnte': {
            "en": 'The outside wall where the outdoor unit could stand', "tr": 'Dış ünitenin konabileceği dış duvar',
            "es": 'La pared exterior donde podría ir la unidad exterior'},
    },
    "OPTIONS": {
        'Neubau, noch nicht bezogen': {
            "en": 'New build, not yet moved in', "tr": 'Yeni bina, henüz taşınılmadı', "es": 'Obra nueva, aún sin ocupar'},
        'Nein, die Wohnung ist leer': {
            "en": 'No, the flat is empty', "tr": 'Hayır, daire boş', "es": 'No, la vivienda está vacía'},
        'Ja, sie ist bewohnt': {
            "en": 'Yes, it is lived in', "tr": 'Evet, oturuluyor', "es": 'Sí, está habitada'},
        'Ja, ein bewohnter Altbau': {
            "en": 'Yes, an occupied old building', "tr": 'Evet, oturulan eski bir bina', "es": 'Sí, un edificio antiguo habitado'},
        'Ohne Lift, über eine enge Treppe': {
            "en": 'No lift, up a narrow staircase', "tr": 'Asansörsüz, dar bir merdivenle', "es": 'Sin ascensor, por una escalera estrecha'},
        'Nein, der Raum ist leer': {
            "en": 'No, the room is empty', "tr": 'Hayır, oda boş', "es": 'No, la habitación está vacía'},
        'Teilweise': {
            "en": 'Partly', "tr": 'Kısmen', "es": 'En parte'},
        'Ja, voll eingerichtet': {
            "en": 'Yes, fully furnished', "tr": 'Evet, tamamen eşyalı', "es": 'Sí, totalmente amueblada'},
        'Estrich oder Beton, eben': {
            "en": 'Screed or concrete, level', "tr": 'Şap veya beton, düz', "es": 'Solera o hormigón, nivelado'},
        'Alte Fliesen': {
            "en": 'Old tiles', "tr": 'Eski fayanslar', "es": 'Baldosas antiguas'},
        'Weiß ich nicht': {
            "en": "I don't know", "tr": 'Bilmiyorum', "es": 'No lo sé'},
        'Gestrichen und intakt': {
            "en": 'Painted and sound', "tr": 'Boyalı ve sağlam', "es": 'Pintadas y en buen estado'},
        'Raufasertapete': {
            "en": 'Woodchip wallpaper', "tr": 'Raufaser duvar kâğıdı', "es": 'Papel pintado de fibra gruesa'},
        'Risse oder abblätternde Farbe': {
            "en": 'Cracks or flaking paint', "tr": 'Çatlak veya kabaran boya', "es": 'Grietas o pintura desconchada'},
        'Alte Farbe, die beim Darüberwischen abfärbt': {
            "en": 'Old paint that rubs off when you wipe it', "tr": 'Üzerine sürünce el boyayan eski boya',
            "es": 'Pintura antigua que mancha al pasar la mano'},
        'Neue Gipskartonwand': {
            "en": 'New plasterboard wall', "tr": 'Yeni alçıpan duvar', "es": 'Pared nueva de placa de yeso'},
        'Ja, ich besorge es selbst': {
            "en": "Yes, I'll buy it myself", "tr": 'Evet, kendim alacağım', "es": 'Sí, lo compro yo'},
        'Nein, bitte mitbringen': {
            "en": 'No, please bring it', "tr": 'Hayır, lütfen getirin', "es": 'No, tráiganlo ustedes'},
        'Ja, sie färbt ab': {
            "en": 'Yes, it rubs off', "tr": 'Evet, ele boya geçiyor', "es": 'Sí, mancha'},
        'Ja, einen Wasserschaden': {
            "en": 'Yes, water damage', "tr": 'Evet, su hasarı', "es": 'Sí, daños por agua'},
        'Nein oder weiß ich nicht': {
            "en": "No, or I don't know", "tr": 'Hayır veya bilmiyorum', "es": 'No, o no lo sé'},
        'Gipskarton, klingt hohl': {
            "en": 'Plasterboard, sounds hollow', "tr": 'Alçıpan, boş ses veriyor', "es": 'Placa de yeso, suena hueca'},
        'Der FI-Schalter springt heraus': {
            "en": 'The RCD keeps tripping', "tr": 'Kaçak akım rölesi atıyor', "es": 'Salta el diferencial'},
        'Ein Raum hat keinen Strom': {
            "en": 'One room has no power', "tr": 'Bir odada elektrik yok', "es": 'Una habitación no tiene corriente'},
        'Mehrere Steckdosen oder Lampen gehen nicht': {
            "en": 'Several sockets or lights do not work', "tr": 'Birkaç priz veya lamba çalışmıyor',
            "es": 'Varios enchufes o lámparas no funcionan'},
        'Das Licht flackert': {
            "en": 'The light flickers', "tr": 'Işık titriyor', "es": 'La luz parpadea'},
        'An einem Werktag': {
            "en": 'On a working day', "tr": 'Bir iş gününde', "es": 'Un día laborable'},
        'Sofort, auch nachts oder am Sonntag': {
            "en": 'Right away, even at night or on a Sunday', "tr": 'Hemen, gece veya pazar günü de olsa',
            "es": 'Ya mismo, aunque sea de noche o en domingo'},
        'Sichtbar an der Wand': {
            "en": 'Visible on the wall', "tr": 'Duvarın üzerinde, görünür', "es": 'Visible sobre la pared'},
        'Unter der Erde, zu einer getrennten Garage': {
            "en": 'Underground, to a separate garage', "tr": 'Yer altından, ayrı bir garaja', "es": 'Bajo tierra, hasta un garaje separado'},
        'Neuer, mit FI-Schalter': {
            "en": 'Newer, with an RCD', "tr": 'Daha yeni, kaçak akım rölesi var', "es": 'Más nueva, con diferencial'},
        'Älter, Steckdosen mit Schutzkontakt': {
            "en": 'Older, sockets with an earth contact', "tr": 'Daha eski, prizler topraklı', "es": 'Más antigua, enchufes con toma de tierra'},
        'Sehr alt, Steckdosen ohne Schutzkontakt': {
            "en": 'Very old, sockets without an earth contact', "tr": 'Çok eski, prizler topraksız', "es": 'Muy antigua, enchufes sin toma de tierra'},
        'Am Waschbecken': {
            "en": 'At the washbasin', "tr": 'Lavaboda', "es": 'En el lavabo'},
        'In der Küche': {
            "en": 'In the kitchen', "tr": 'Mutfakta', "es": 'En la cocina'},
        'Dusche oder Wanne, sichtbar an der Wand': {
            "en": 'Shower or bath, mounted on the wall', "tr": 'Duş veya küvet, duvar üstü', "es": 'Ducha o bañera, vista sobre la pared'},
        'Dusche oder Wanne, in die Wand eingebaut': {
            "en": 'Shower or bath, built into the wall', "tr": 'Duş veya küvet, ankastre', "es": 'Ducha o bañera, empotrada en la pared'},
        'Nein, nur das WC': {
            "en": 'No, only the toilet', "tr": 'Hayır, sadece klozet', "es": 'No, solo el inodoro'},
        'Ja, auch andere Abflüsse': {
            "en": 'Yes, other drains too', "tr": 'Evet, başka giderler de', "es": 'Sí, también otros desagües'},
        'Es hängt an der Wand': {
            "en": 'It is wall-hung', "tr": 'Duvara asılı', "es": 'Está colgado en la pared'},
        'Es steht am Boden': {
            "en": 'It stands on the floor', "tr": 'Yerde duruyor', "es": 'Está apoyado en el suelo'},
        'Es steht am Boden und soll an die Wand': {
            "en": 'It stands on the floor and should be wall-hung', "tr": 'Yerde duruyor, duvara asılmalı',
            "es": 'Está en el suelo y debe ir colgado'},
        'Sichtbar über dem WC': {
            "en": 'Visible above the toilet', "tr": 'Klozetin üstünde, görünür', "es": 'Visible encima del inodoro'},
        'An der Wand': {
            "en": 'On the wall', "tr": 'Duvarda', "es": 'En la pared'},
        'Am Boden': {
            "en": 'On the floor', "tr": 'Yerde', "es": 'En el suelo'},
        'Ja, bitte mitnehmen': {
            "en": 'Yes, please take them away', "tr": 'Evet, lütfen götürün', "es": 'Sí, llévenselos'},
        'Nein, er bleibt bei mir': {
            "en": 'No, I will keep them', "tr": 'Hayır, bende kalsın', "es": 'No, me los quedo'},
        'Nein, nur die Rinne': {
            "en": 'No, only the gutter', "tr": 'Hayır, sadece oluk', "es": 'No, solo el canalón'},
    },
    "NOTES": {
        'Eine Prüfung der Elektroanlage (E-Check) ist nicht enthalten. Bestehende Leitungen werden als normgerecht angenommen.': {
            "en": 'An inspection of the electrical installation (E-Check) is not included. Existing wiring is assumed to meet current standards.',
            "tr": 'Elektrik tesisatı muayenesi (E-Check) dahil değildir. Mevcut hatların standartlara uygun olduğu varsayılmaktadır.',
            "es": 'No se incluye la revisión de la instalación eléctrica (E-Check). Se presupone que el cableado existente cumple la norma.'},
        'Angebot basiert auf überschlägiger Auslegung. Eine Heizlastberechnung nach ÖNORM H 7500 wird empfohlen.': {
            "en": 'The quote is based on an approximate sizing. A heat load calculation to ÖNORM H 7500 is recommended.',
            "tr": "Teklif kaba bir hesaba dayanır. ÖNORM H 7500'e göre ısı yükü hesabı önerilir.",
            "es": 'La oferta se basa en un dimensionado aproximado. Se recomienda un cálculo de carga térmica según ÖNORM H 7500.'},
        'Angebot basiert auf überschlägiger Auslegung. Eine Heizlastberechnung nach DIN EN 12831 wird empfohlen.': {
            "en": 'The quote is based on an approximate sizing. A heat load calculation to DIN EN 12831 is recommended.',
            "tr": "Teklif kaba bir hesaba dayanır. DIN EN 12831'e göre ısı yükü hesabı önerilir.",
            "es": 'La oferta se basa en un dimensionado aproximado. Se recomienda un cálculo de carga térmica según DIN EN 12831.'},
        'Ausführung nach ÖNORM B 5371 (Geländerhöhe, Öffnungsweiten).': {
            "en": 'Executed to ÖNORM B 5371 (balustrade height, opening widths).',
            "tr": "ÖNORM B 5371'e göre uygulanır (korkuluk yüksekliği, açıklık genişlikleri).",
            "es": 'Ejecución según ÖNORM B 5371 (altura de barandilla, anchos de paso).'},
        'Ausführung nach DIN 18065 (Geländerhöhe, Öffnungsweiten).': {
            "en": 'Executed to DIN 18065 (balustrade height, opening widths).',
            "tr": "DIN 18065'e göre uygulanır (korkuluk yüksekliği, açıklık genişlikleri).",
            "es": 'Ejecución según DIN 18065 (altura de barandilla, anchos de paso).'},
        'Leistung ist gesetzlich vorgeschrieben; die Intervalle richten sich nach der Kehr- und Überprüfungsordnung (KÜO) und dem Feuerstättenbescheid.': {
            "en": 'This service is required by law; the intervals follow the Kehr- und Überprüfungsordnung (KÜO) and the Feuerstättenbescheid.',
            "tr": 'Bu hizmet yasal olarak zorunludur; aralıklar Kehr- und Überprüfungsordnung (KÜO) ve Feuerstättenbescheid uyarınca belirlenir.',
            "es": 'Esta prestación es obligatoria por ley; los intervalos se rigen por la Kehr- und Überprüfungsordnung (KÜO) y el Feuerstättenbescheid.'},
        'Silikonfugen sind Wartungsfugen und unterliegen nicht der Gewährleistung üblicher Verfugungsarbeiten.': {
            "en": 'Silicone joints are maintenance joints and are not covered by the warranty for ordinary grouting work.',
            "tr": 'Silikon derzler bakım derzidir ve olağan derz işlerinin garantisi kapsamında değildir.',
            "es": 'Las juntas de silicona son juntas de mantenimiento y no están cubiertas por la garantía de los trabajos de rejuntado habituales.'},
        'Ladeeinrichtungen sind dem Netzbetreiber vor Inbetriebnahme mitzuteilen (§ 19 Abs. 2 NAV); eine vorherige Zustimmung ist erst bei einer Summen-Bemessungsleistung über 12 kVA je Anlage nötig. Die Meldung ist enthalten, eine etwaige Netzverstärkung nicht.': {
            "en": 'Charging points must be notified to the grid operator before commissioning (§ 19(2) NAV); prior approval is only needed above a total rated power of 12 kVA per installation. The notification is included; any grid reinforcement is not.',
            "tr": "Şarj üniteleri devreye alınmadan önce şebeke işletmecisine bildirilmelidir (§ 19 Abs. 2 NAV); önceden onay ancak tesis başına toplam anma gücü 12 kVA'yı aşarsa gerekir. Bildirim dahildir; olası şebeke güçlendirmesi dahil değildir.",
            "es": 'Los puntos de recarga deben notificarse al operador de red antes de su puesta en servicio (§ 19, apdo. 2 NAV); la autorización previa solo es necesaria si la potencia nominal total supera 12 kVA por instalación. La notificación está incluida; un posible refuerzo de la red no.'},
        'Das Prüfprotokoll dokumentiert den Ist-Zustand. Die Behebung festgestellter Mängel ist nicht enthalten.': {
            "en": 'The test report documents the condition as found. Remedying any defects is not included.',
            "tr": 'Muayene raporu mevcut durumu belgeler. Tespit edilen eksiklerin giderilmesi dahil değildir.',
            "es": 'El informe de inspección documenta el estado actual. La subsanación de los defectos detectados no está incluida.'},
        # Wave E P04 (bundles_upsell-12): reworded DE text, DGUV V3 intervals.
        'Prüfintervalle richten sich nach der Nutzung: in Betrieben nach DGUV Vorschrift 3 für ortsfeste Anlagen alle 4 Jahre, für ortsveränderliche Geräte alle 6 Monate (Baustelle alle 3 Monate).': {
            "en": 'Inspection intervals depend on use: in businesses under DGUV Regulation 3, every 4 years for fixed installations and every 6 months for portable equipment (every 3 months on construction sites).',
            "tr": 'Muayene aralıkları kullanıma göre belirlenir: işletmelerde DGUV Yönetmeliği 3 uyarınca sabit tesisatlar için 4 yılda bir, taşınabilir cihazlar için 6 ayda bir (şantiyede 3 ayda bir).',
            "es": 'Los intervalos de revisión dependen del uso: en empresas, según la norma DGUV 3, cada 4 años para instalaciones fijas y cada 6 meses para equipos portátiles (cada 3 meses en obras).'},
        'Für Verkauf oder Vermietung wird das Prüfprotokoll auf den Übergabestichtag ausgestellt.': {
            "en": 'For a sale or letting, the test report is issued as of the handover date.',
            "tr": 'Satış veya kiralama için muayene raporu, devir tarihi esas alınarak düzenlenir.',
            "es": 'En caso de venta o alquiler, el informe de inspección se emite con fecha de la entrega.'},
        'Sockelausbildung, Laibungen, Rollbalkenkästen, Fensterbänke und Dachanschluss sind gesondert zu bewerten. Sie bestimmen die Bauphysik des Systems und sind hier nur pauschal berücksichtigt.': {
            "en": 'The plinth detail, reveals, roller-shutter boxes, window sills and the roof junction have to be assessed separately. They govern the building physics of the system and are only allowed for as a lump sum here.',
            "tr": 'Sokel detayı, pervaz yüzeyleri, panjur kutuları, denizlikler ve çatı bağlantısı ayrıca değerlendirilmelidir. Bunlar sistemin yapı fiziğini belirler ve burada yalnızca götürü olarak dikkate alınmıştır.',
            "es": 'El detalle de zócalo, las mochetas, las cajas de persiana, los vierteaguas y el encuentro con la cubierta deben valorarse por separado. Determinan la física constructiva del sistema y aquí solo se consideran a tanto alzado.'},
        'In Gebäuden vor 1990 können Wand- und Deckenaufbauten, Rohrisolierungen, Schächte und Brandabschottungen asbesthaltig sein. Wird beim Öffnen Verdachtsmaterial angetroffen, werden die Arbeiten unterbrochen und eine Materialanalyse veranlasst. Analyse und Asbestsanierung sind nicht im Angebot enthalten.': {
            "en": 'In buildings from before 1990, wall and ceiling build-ups, pipe lagging, ducts and fire-stopping may contain asbestos. If suspect material is found on opening up, work stops and a material analysis is commissioned. The analysis and any asbestos removal are not included in the quote.',
            "tr": '1990 öncesi binalarda duvar ve tavan katmanları, boru yalıtımları, şaftlar ve yangın durdurucular asbest içerebilir. Açma sırasında şüpheli malzemeye rastlanırsa işler durdurulur ve malzeme analizi yaptırılır. Analiz ve asbest sökümü teklife dahil değildir.',
            "es": 'En edificios anteriores a 1990, los trasdosados de paredes y techos, los aislamientos de tuberías, los patinillos y los sellados cortafuegos pueden contener amianto. Si al abrir se encuentra material sospechoso, se interrumpen los trabajos y se encarga un análisis del material. El análisis y la retirada del amianto no están incluidos en la oferta.'},
        'Eine Verbundabdichtung im Nassbereich nach ÖNORM B 3407 ist nicht enthalten und wird bei Bedarf gesondert angeboten.': {
            "en": 'Bonded waterproofing in wet areas to ÖNORM B 3407 is not included and is quoted separately if required.',
            "tr": "Islak alanlarda ÖNORM B 3407'ye göre bileşik su yalıtımı dahil değildir; gerekirse ayrıca teklif edilir.",
            "es": 'La impermeabilización adherida en zonas húmedas según ÖNORM B 3407 no está incluida y se presupuesta aparte si es necesaria.'},
        'Eine Verbundabdichtung im Nassbereich nach DIN 18534 ist nicht enthalten und wird bei Bedarf gesondert angeboten.': {
            "en": 'Bonded waterproofing in wet areas to DIN 18534 is not included and is quoted separately if required.',
            "tr": "Islak alanlarda DIN 18534'e göre bileşik su yalıtımı dahil değildir; gerekirse ayrıca teklif edilir.",
            "es": 'La impermeabilización adherida en zonas húmedas según DIN 18534 no está incluida y se presupuesta aparte si es necesaria.'},
        'Eine Bewässerungsanlage am Trinkwassernetz ist nach ÖNORM EN 1717 gegen Rückfließen abzusichern (Flüssigkeitskategorie 5). Die Sicherungseinrichtung ist nicht im Angebot enthalten.': {
            "en": 'An irrigation system on the drinking-water supply must be protected against backflow under ÖNORM EN 1717 (fluid category 5). The protection device is not included in the quote.',
            "tr": 'İçme suyu şebekesine bağlı sulama sistemi ÖNORM EN 1717 uyarınca geri akışa karşı korunmalıdır (sıvı kategorisi 5). Koruma düzeneği teklife dahil değildir.',
            "es": 'Un sistema de riego conectado a la red de agua potable debe protegerse contra el retorno según ÖNORM EN 1717 (categoría de fluido 5). El dispositivo de protección no está incluido en la oferta.'},
        'Eine Bewässerungsanlage am Trinkwassernetz ist nach DIN EN 1717 gegen Rückfließen abzusichern (Flüssigkeitskategorie 5). Die Sicherungseinrichtung ist nicht im Angebot enthalten.': {
            "en": 'An irrigation system on the drinking-water supply must be protected against backflow under DIN EN 1717 (fluid category 5). The protection device is not included in the quote.',
            "tr": 'İçme suyu şebekesine bağlı sulama sistemi DIN EN 1717 uyarınca geri akışa karşı korunmalıdır (sıvı kategorisi 5). Koruma düzeneği teklife dahil değildir.',
            "es": 'Un sistema de riego conectado a la red de agua potable debe protegerse contra el retorno según DIN EN 1717 (categoría de fluido 5). El dispositivo de protección no está incluido en la oferta.'},
    },
}
for _name, _rows in _WORDS_WAVE_D.items():
    _table = globals()[_name]
    assert not set(_rows) & set(_table), "Wave D words row duplicates an existing row"
    _table.update(_rows)
# ── end Wave D words ──


# ── Wave D Heizung/Klima ────────────────────────────────────────────────
#
# The rows for the seven new templates of catalogue Wave D (Split-Klimaanlage,
# Klimawartung, Heizungsausfall, Entlüften, Thermostatventile, hydraulischer
# Abgleich, Boiler entkalken; tools/catalogue/heizung_klima.py). A German
# string that is a question label and a quote line at once is listed once.
_HEIZUNG_KLIMA_WAVE_D: dict[str, dict[str, dict[str, str]]] = {
    "JOB_TITLES": {
        'Split-Klimaanlage montieren': {
            "en": 'Install a split air conditioner', "tr": 'Split klima montajı',
            "es": 'Instalar un aire acondicionado split'},
        'Klimaanlage warten': {
            "en": 'Air conditioner service', "tr": 'Klima bakımı',
            "es": 'Mantenimiento del aire acondicionado'},
        'Heizungsausfall: Notdienst und Störungssuche': {
            "en": 'Heating breakdown: emergency call-out and fault finding',
            "tr": 'Kalorifer arızası: acil servis ve arıza tespiti',
            "es": 'Avería de calefacción: urgencia y localización de la avería'},
        'Heizung entlüften und Anlagencheck': {
            "en": 'Bleed the heating and check the system',
            "tr": 'Kaloriferin havasını alma ve tesisat kontrolü',
            "es": 'Purgar la calefacción y revisar la instalación'},
        'Thermostatventile tauschen': {
            "en": 'Replace thermostatic valves', "tr": 'Termostatik vanaları değiştirme',
            "es": 'Cambiar válvulas termostáticas'},
        'Boiler entkalken': {
            "en": 'Descale the hot-water cylinder', "tr": 'Termosifonun kirecini temizleme',
            "es": 'Descalcificar el termo'},
    },
    "QUESTIONS": {
        'Gerät mitliefern?': {
            "en": 'Supply the unit?', "tr": 'Cihaz da temin edilsin mi?',
            "es": '¿Suministrar el equipo?'},
        'Leitungslänge über 5 m hinaus': {
            "en": 'Pipe length beyond 5 m', "tr": '5 m üzerindeki hat uzunluğu',
            "es": 'Longitud de línea por encima de 5 m'},
        'Außengerät': {
            "en": 'Outdoor unit', "tr": 'Dış ünite', "es": 'Unidad exterior'},
        'Zweiter Wanddurchbruch nötig': {
            "en": 'Second wall opening needed', "tr": 'İkinci duvar delme gerekli',
            "es": 'Se necesita una segunda perforación del muro'},
        'Kondensatpumpe nötig (kein natürliches Gefälle)': {
            "en": 'Condensate pump needed (no natural fall)',
            "tr": 'Yoğuşma suyu pompası gerekli (doğal eğim yok)',
            "es": 'Se necesita bomba de condensados (sin pendiente natural)'},
        'Tiefenreinigung des Innengeräts (Lüfterwalze ausgebaut)': {
            "en": 'Deep clean of the indoor unit (fan drum removed)',
            "tr": 'İç ünitenin derin temizliği (fan silindiri sökülür)',
            "es": 'Limpieza a fondo de la unidad interior (turbina desmontada)'},
        'Dichtheitsprüfung des Kältekreises mit Protokoll': {
            "en": 'Leak test of the refrigerant circuit with report',
            "tr": 'Soğutucu devresinin raporlu sızdırmazlık testi',
            "es": 'Prueba de estanqueidad del circuito frigorífico con acta'},
        'Reparatur vor Ort': {
            "en": 'Repair on site', "tr": 'Yerinde onarım', "es": 'Reparación in situ'},
        'Heizungswasser nachfüllen und Druck einstellen': {
            "en": 'Top up the heating water and set the pressure',
            "tr": 'Kalorifer suyunu tamamlama ve basıncı ayarlama',
            "es": 'Rellenar el agua de calefacción y ajustar la presión'},
        'Vordruck des Ausdehnungsgefäßes einstellen': {
            "en": 'Set the expansion vessel pre-pressure',
            "tr": 'Genleşme tankının ön basıncını ayarlama',
            "es": 'Ajustar la presión previa del vaso de expansión'},
        'Thermostatkopf': {
            "en": 'Thermostat head', "tr": 'Termostat başlığı', "es": 'Cabezal termostático'},
        'Rücklaufverschraubung mittauschen': {
            "en": 'Also replace the return-pipe union',
            "tr": 'Dönüş rakorunu da değiştirme',
            "es": 'Cambiar también el racor de retorno'},
        'Berechnungsverfahren': {
            "en": 'Calculation method', "tr": 'Hesaplama yöntemi', "es": 'Método de cálculo'},
        'Thermostatventile': {
            "en": 'Thermostatic valves', "tr": 'Termostatik vanalar',
            "es": 'Válvulas termostáticas'},
        'Heizungspumpe': {
            "en": 'Heating pump', "tr": 'Kalorifer pompası', "es": 'Bomba de calefacción'},
        'Schutzanode tauschen': {
            "en": 'Replace the sacrificial anode', "tr": 'Koruyucu anodu değiştirme',
            "es": 'Cambiar el ánodo de sacrificio'},
        'Sicherheitsgruppe erneuern': {
            "en": 'Renew the safety valve group', "tr": 'Emniyet grubunu yenileme',
            "es": 'Renovar el grupo de seguridad'},
    },
    "OPTIONS": {
        'Am Boden auf Gummipuffern': {
            "en": 'On the ground on rubber feet', "tr": 'Zeminde kauçuk takozlar üzerinde',
            "es": 'En el suelo sobre tacos de goma'},
        'An einer Wandkonsole': {
            "en": 'On a wall bracket', "tr": 'Duvar konsolunda', "es": 'En una ménsula mural'},
        'Störung finden, zurücksetzen, entlüften': {
            "en": 'Find the fault, reset, bleed', "tr": 'Arızayı bul, sıfırla, havasını al',
            "es": 'Localizar la avería, reiniciar, purgar'},
        'Zünd- oder Ionisationselektrode tauschen': {
            "en": 'Replace the ignition or ionisation electrode',
            "tr": 'Ateşleme veya iyonizasyon elektrodunu değiştirme',
            "es": 'Cambiar el electrodo de encendido o de ionización'},
        'Umwälzpumpe tauschen': {
            "en": 'Replace the circulation pump', "tr": 'Sirkülasyon pompasını değiştirme',
            "es": 'Cambiar la bomba de circulación'},
        'Ausdehnungsgefäß tauschen': {
            "en": 'Replace the expansion vessel', "tr": 'Genleşme tankını değiştirme',
            "es": 'Cambiar el vaso de expansión'},
        'Ventilunterteil und Thermostatkopf': {
            "en": 'Valve body and thermostat head', "tr": 'Vana gövdesi ve termostat başlığı',
            "es": 'Cuerpo de válvula y cabezal termostático'},
        'Nur Thermostatkopf': {
            "en": 'Thermostat head only', "tr": 'Yalnızca termostat başlığı',
            "es": 'Solo el cabezal termostático'},
        'Programmierbar': {
            "en": 'Programmable', "tr": 'Programlanabilir', "es": 'Programable'},
        'Smart (App-gesteuert)': {
            "en": 'Smart (app-controlled)', "tr": 'Akıllı (uygulama ile kontrol)',
            "es": 'Inteligente (controlado por app)'},
        'Verfahren A (vereinfacht)': {
            "en": 'Method A (simplified)', "tr": 'A yöntemi (basitleştirilmiş)',
            "es": 'Método A (simplificado)'},
        'Verfahren B (raumweise Heizlast, für die Förderung)': {
            "en": 'Method B (room-by-room heat load, for the subsidy)',
            "tr": 'B yöntemi (oda bazında ısı yükü, teşvik için)',
            "es": 'Método B (carga térmica por estancia, para la subvención)'},
        'Voreinstellbare Ventile vorhanden': {
            "en": 'Pre-settable valves already fitted', "tr": 'Ön ayarlı vanalar mevcut',
            "es": 'Ya hay válvulas preajustables'},
        'Ventile müssen getauscht werden': {
            "en": 'Valves must be replaced', "tr": 'Vanaların değiştirilmesi gerekiyor',
            "es": 'Hay que cambiar las válvulas'},
        'Vorhandene Pumpe bleibt': {
            "en": 'Existing pump stays', "tr": 'Mevcut pompa kalır',
            "es": 'Se mantiene la bomba existente'},
        'Neue Hocheffizienzpumpe': {
            "en": 'New high-efficiency pump', "tr": 'Yeni yüksek verimli pompa',
            "es": 'Nueva bomba de alta eficiencia'},
        'Bis 100 Liter': {
            "en": 'Up to 100 litres', "tr": '100 litreye kadar', "es": 'Hasta 100 litros'},
        'Über 100 Liter': {
            "en": 'Over 100 litres', "tr": '100 litre üzeri', "es": 'Más de 100 litros'},
    },
    "QUOTE_LINES": {
        'Innengerät montieren': {
            "en": 'Mount the indoor unit', "tr": 'İç üniteyi monte etme',
            "es": 'Montar la unidad interior'},
        'Außengerät aufstellen': {
            "en": 'Set up the outdoor unit', "tr": 'Dış üniteyi yerleştirme',
            "es": 'Colocar la unidad exterior'},
        'Kältemittel-, Kondensat- und Steuerleitung bis 5 m mit Kabelkanal': {
            "en": 'Refrigerant, condensate and control lines up to 5 m with trunking',
            "tr": '5 m’ye kadar soğutucu, yoğuşma ve kumanda hattı, kablo kanalıyla',
            "es": 'Líneas frigorífica, de condensados y de control hasta 5 m con canaleta'},
        'Wanddurchbruch Ø 50 mm bis 40 cm': {
            "en": 'Wall opening Ø 50 mm up to 40 cm', "tr": 'Duvar delme Ø 50 mm, 40 cm’ye kadar',
            "es": 'Perforación del muro Ø 50 mm hasta 40 cm'},
        'Vakuum, Dichtheitsprüfung und Inbetriebnahme': {
            "en": 'Vacuum, leak test and commissioning',
            "tr": 'Vakum, sızdırmazlık testi ve devreye alma',
            "es": 'Vacío, prueba de estanqueidad y puesta en marcha'},
        'Split-Klimagerät (Innen- und Außengerät)': {
            "en": 'Split air-conditioning unit (indoor and outdoor unit)',
            "tr": 'Split klima cihazı (iç ve dış ünite)',
            "es": 'Equipo de aire acondicionado split (unidad interior y exterior)'},
        'Leitungen über 5 m hinaus': {
            "en": 'Lines beyond 5 m', "tr": '5 m üzerindeki hatlar',
            "es": 'Líneas por encima de 5 m'},
        'Wandkonsole für das Außengerät': {
            "en": 'Wall bracket for the outdoor unit', "tr": 'Dış ünite için duvar konsolu',
            "es": 'Ménsula mural para la unidad exterior'},
        'Zweiter Wanddurchbruch': {
            "en": 'Second wall opening', "tr": 'İkinci duvar delme',
            "es": 'Segunda perforación del muro'},
        'Kondensatpumpe einbauen': {
            "en": 'Fit a condensate pump', "tr": 'Yoğuşma suyu pompası takma',
            "es": 'Instalar una bomba de condensados'},
        'Filter, Verdampfer und Kondensatablauf reinigen, Funktionsprüfung': {
            "en": 'Clean filters, evaporator and condensate drain, function test',
            "tr": 'Filtre, evaporatör ve yoğuşma tahliyesini temizleme, fonksiyon testi',
            "es": 'Limpiar filtros, evaporador y desagüe de condensados, prueba de funcionamiento'},
        'Störungssuche an Heizung oder Therme': {
            "en": 'Fault finding on the heating or boiler',
            "tr": 'Kalorifer veya kombide arıza tespiti',
            "es": 'Localización de averías en la calefacción o caldera'},
        'Anlagendruck, Ausdehnungsgefäß und Regelung prüfen': {
            "en": 'Check system pressure, expansion vessel and controls',
            "tr": 'Tesisat basıncını, genleşme tankını ve kontrolü denetleme',
            "es": 'Comprobar la presión, el vaso de expansión y la regulación'},
        'Heizkörper entlüften': {
            "en": 'Bleed the radiators', "tr": 'Radyatörlerin havasını alma',
            "es": 'Purgar los radiadores'},
        'Anlage entleeren, wieder befüllen und entlüften': {
            "en": 'Drain, refill and bleed the system',
            "tr": 'Tesisatı boşaltma, yeniden doldurma ve havasını alma',
            "es": 'Vaciar, rellenar y purgar la instalación'},
        'Thermostatventil (Unterteil) tauschen': {
            "en": 'Replace the thermostatic valve (body)',
            "tr": 'Termostatik vanayı (gövde) değiştirme',
            "es": 'Cambiar la válvula termostática (cuerpo)'},
        'Thermostatkopf montieren und einstellen': {
            "en": 'Fit and set the thermostat head', "tr": 'Termostat başlığını takma ve ayarlama',
            "es": 'Montar y ajustar el cabezal termostático'},
        'Rücklaufverschraubung tauschen': {
            "en": 'Replace the return-pipe union', "tr": 'Dönüş rakorunu değiştirme',
            "es": 'Cambiar el racor de retorno'},
        'Bestandsaufnahme, Heizlast und Berechnung (Verfahren A)': {
            "en": 'Survey, heat load and calculation (method A)',
            "tr": 'Mevcut durum tespiti, ısı yükü ve hesaplama (A yöntemi)',
            "es": 'Inventario, carga térmica y cálculo (método A)'},
        'Ventile voreinstellen, Pumpe und Heizkurve einregulieren': {
            "en": 'Pre-set valves, adjust pump and heating curve',
            "tr": 'Vanaları ön ayarlama, pompa ve ısıtma eğrisini ayarlama',
            "es": 'Preajustar válvulas, regular bomba y curva de calefacción'},
        'Raumweise Heizlastberechnung (Verfahren B)': {
            "en": 'Room-by-room heat load calculation (method B)',
            "tr": 'Oda bazında ısı yükü hesabı (B yöntemi)',
            "es": 'Cálculo de carga térmica por estancia (método B)'},
        'Voreinstellbares Thermostatventil tauschen': {
            "en": 'Replace with a pre-settable thermostatic valve',
            "tr": 'Ön ayarlı termostatik vana ile değiştirme',
            "es": 'Cambiar por una válvula termostática preajustable'},
        'Hocheffizienzpumpe einbauen': {
            "en": 'Fit a high-efficiency pump', "tr": 'Yüksek verimli pompa takma',
            "es": 'Instalar una bomba de alta eficiencia'},
        'Speicher entleeren, Flansch öffnen, entkalken und befüllen': {
            "en": 'Drain the cylinder, open the flange, descale and refill',
            "tr": 'Depoyu boşaltma, flanşı açma, kireç temizleme ve doldurma',
            "es": 'Vaciar el depósito, abrir la brida, descalcificar y rellenar'},
        'Flanschdichtung und Entkalkungsmittel': {
            "en": 'Flange gasket and descaler', "tr": 'Flanş contası ve kireç çözücü',
            "es": 'Junta de brida y descalcificador'},
    },
    "NOTES": {
        'Kältemittel-, Kondensat- und Steuerleitung bis 5 m und ein Wanddurchbruch bis 40 cm Wandstärke sind enthalten; Mehrlängen werden je Meter verrechnet.': {
            "en": 'Refrigerant, condensate and control lines up to 5 m and one wall opening up to 40 cm wall thickness are included; extra length is charged per metre.',
            "tr": '5 m’ye kadar soğutucu, yoğuşma ve kumanda hattı ile 40 cm duvar kalınlığına kadar bir duvar delme dahildir; ek uzunluk metre başına ücretlendirilir.',
            "es": 'Se incluyen las líneas frigorífica, de condensados y de control hasta 5 m y una perforación de muro de hasta 40 cm de espesor; la longitud adicional se cobra por metro.'},
        'Die elektrische Zuleitung mit eigener Absicherung bis zum Außengerät ist bauseits herzustellen und nicht enthalten.': {
            "en": 'The power supply cable with its own circuit protection up to the outdoor unit is to be provided by the client and is not included.',
            "tr": 'Dış üniteye kadar ayrı sigortalı elektrik besleme hattı müşteri tarafından sağlanmalıdır ve dahil değildir.',
            "es": 'La línea de alimentación eléctrica con protección propia hasta la unidad exterior corre a cargo del cliente y no está incluida.'},
        'Das Klimagerät stellt der Auftraggeber bei; es ist nicht im Preis enthalten.': {
            "en": 'The client supplies the air-conditioning unit; it is not included in the price.',
            "tr": 'Klima cihazını müşteri temin eder; fiyata dahil değildir.',
            "es": 'El cliente aporta el equipo de aire acondicionado; no está incluido en el precio.'},
        'Größere Ersatzteile wie Steuerplatine oder Wärmetauscher sind nicht enthalten und werden nach Befund angeboten.': {
            "en": 'Major spare parts such as a control board or heat exchanger are not included and are quoted after diagnosis.',
            "tr": 'Kontrol kartı veya ısı eşanjörü gibi büyük yedek parçalar dahil değildir; tespitten sonra teklif edilir.',
            "es": 'Las piezas de recambio mayores, como la placa de control o el intercambiador de calor, no están incluidas y se presupuestan tras el diagnóstico.'},
        'Ob eine Förderung möglich ist, ist vor Auftragserteilung bei der zuständigen Förderstelle zu klären; die Antragstellung ist nicht enthalten.': {
            "en": 'Whether a subsidy is available must be clarified with the responsible funding body before the order is placed; the application is not included.',
            "tr": 'Teşvik alınıp alınamayacağı sipariş öncesinde yetkili teşvik kurumuyla netleştirilmelidir; başvuru dahil değildir.',
            "es": 'Si procede una subvención debe aclararse con el organismo competente antes del encargo; la solicitud no está incluida.'},
        'Förderung nach BEG EM (Richtlinie vom 17.07.2026, gültig ab 21.07.2026): Der hydraulische Abgleich nach Verfahren B wird als Heizungsoptimierung mit 15 % gefördert, mit individuellem Sanierungsfahrplan mit 20 %, in Gebäuden mit höchstens fünf Wohneinheiten und ab 300 € förderfähigen Kosten (brutto). Die Heizung muss älter als zwei Jahre sein, eine Öl- oder Gasheizung höchstens zwanzig Jahre alt. Der Antrag ist vor Vorhabenbeginn zu stellen; die Antragstellung ist nicht enthalten.': {
            "en": 'Subsidy under BEG EM (guideline of 17.07.2026, valid from 21.07.2026): hydraulic balancing by method B is funded as heating optimisation at 15 %, or 20 % with an individual renovation roadmap (iSFP), in buildings with at most five dwellings and from 300 € of eligible costs (gross). The heating must be more than two years old, and an oil or gas heating at most twenty years old. The application must be made before the project starts; the application itself is not included.',
            "tr": 'BEG EM kapsamında teşvik (17.07.2026 tarihli yönerge, 21.07.2026’dan itibaren geçerli): B yöntemiyle hidrolik dengeleme, ısıtma optimizasyonu olarak %15, bireysel yenileme yol haritasıyla (iSFP) %20 oranında desteklenir; en fazla beş konutlu binalarda ve en az 300 € (brüt) uygun maliyetle. Isıtma sistemi iki yıldan eski, petrol veya gazlı sistem en fazla yirmi yaşında olmalıdır. Başvuru proje başlamadan önce yapılmalıdır; başvuru işlemi dahil değildir.',
            "es": 'Subvención según BEG EM (directiva del 17.07.2026, vigente desde el 21.07.2026): el equilibrado hidráulico por el método B se subvenciona como optimización de la calefacción con un 15 %, o un 20 % con hoja de ruta de renovación individual (iSFP), en edificios de como máximo cinco viviendas y a partir de 300 € de costes subvencionables (brutos). La calefacción debe tener más de dos años y, si es de gasóleo o gas, como máximo veinte. La solicitud debe presentarse antes de iniciar el proyecto; la tramitación no está incluida.'},
    },
}
for _name, _rows in _HEIZUNG_KLIMA_WAVE_D.items():
    _table = globals()[_name]
    assert not set(_rows) & set(_table), "Wave D Heizung/Klima row duplicates an existing row"
    _table.update(_rows)
# ── end Wave D Heizung/Klima ──


# ── Wave D new jobs ─────────────────────────────────────────────────────
#
# The rows for the catalogue Wave D "new jobs" agent: Dachfenster, Haustür,
# Garagentor, Trockenbau ceiling and lining, Zählerschrank, the forms that put
# Trockenbau, Maurer, Abriss, Tischler and Umzug on the picker, and their
# trade names. One block, merged into the tables above like Wave C's.
_NEWBUILD_WAVE_D: dict[str, dict[str, dict[str, str]]] = {
    "JOB_TITLES": {
        'Dachfenster tauschen oder einbauen': {
            "en": 'Replace or fit a roof window', "tr": 'Çatı penceresi değişimi veya montajı',
            "es": 'Cambiar o instalar una ventana de tejado'},
        'Decke abhängen (Gipskarton)': {
            "en": 'Suspended ceiling (plasterboard)', "tr": 'Asma tavan (alçıpan)',
            "es": 'Falso techo (placa de yeso)'},
        'Garagentor tauschen (Sektionaltor, inkl. Tor)': {
            "en": 'Replace a garage door (sectional, door included)',
            "tr": 'Garaj kapısı değişimi (seksiyonel, kapı dahil)',
            "es": 'Cambiar la puerta de garaje (seccional, puerta incluida)'},
        'Haustür tauschen (Kunststoff, inkl. Tür)': {
            "en": 'Replace a front door (uPVC, door included)',
            "tr": 'Dış kapı değişimi (PVC, kapı dahil)',
            "es": 'Cambiar la puerta de entrada (PVC, puerta incluida)'},
        'Vorsatzschale (Gipskarton, gedämmt)': {
            "en": 'Wall lining (plasterboard, insulated)', "tr": 'Duvar giydirme (alçıpan, yalıtımlı)',
            "es": 'Trasdosado (placa de yeso, aislado)'},
        'Zählerschrank erneuern (Einfamilienhaus)': {
            "en": 'Renew the meter cabinet (detached house)',
            "tr": 'Sayaç panosu yenileme (müstakil ev)',
            "es": 'Renovar el armario de contadores (vivienda unifamiliar)'},
    },
    "QUESTIONS": {
        'Abhängehöhe': {"en": 'Suspension depth', "tr": 'Asma yüksekliği', "es": 'Altura de cuelgue'},
        'Alte Fensterbank ausbauen': {"en": 'Remove the old sill', "tr": 'Eski denizlik sökülsün',
                                      "es": 'Retirar el alféizar antiguo'},
        'Altes Tor ausbauen und entsorgen': {"en": 'Remove and dispose of the old door',
                                             "tr": 'Eski kapı sökülüp bertaraf edilsin',
                                             "es": 'Desmontar y eliminar la puerta antigua'},
        'Besenreine Übergabe': {"en": 'Handed over swept clean', "tr": 'Süpürülmüş teslim',
                                "es": 'Entrega barrida'},
        'Breite der Öffnung': {"en": 'Width of the opening', "tr": 'Açıklık genişliği',
                               "es": 'Anchura de la abertura'},
        'Dachschräge': {"en": 'Sloping ceiling', "tr": 'Çatı eğimi', "es": 'Techo abuhardillado'},
        'Dämmung': {"en": 'Insulation', "tr": 'Yalıtım', "es": 'Aislamiento'},
        'Elektrischer Antrieb': {"en": 'Electric drive', "tr": 'Elektrikli motor',
                                 "es": 'Accionamiento eléctrico'},
        'Estrichdicke': {"en": 'Screed thickness', "tr": 'Şap kalınlığı', "es": 'Espesor de la solera'},
        'Feuchtraum (imprägnierte Platten)': {"en": 'Wet room (moisture-resistant boards)',
                                              "tr": 'Islak hacim (neme dayanıklı levha)',
                                              "es": 'Zona húmeda (placas hidrófugas)'},
        'Fußbodenheizung im Estrich': {"en": 'Underfloor heating in the screed',
                                       "tr": 'Şapta yerden ısıtma',
                                       "es": 'Suelo radiante en la solera'},
        'Innenverkleidung': {"en": 'Inner lining', "tr": 'İç kaplama', "es": 'Revestimiento interior'},
        'Schloss': {"en": 'Lock', "tr": 'Kilit', "es": 'Cerradura'},
        'Seitenteil oder Oberlicht': {"en": 'Side panel or fanlight', "tr": 'Yan panel veya üst pencere',
                                      "es": 'Panel lateral o montante'},
        'Tiefe': {"en": 'Depth', "tr": 'Derinlik', "es": 'Profundidad'},
        'Torart': {"en": 'Door type', "tr": 'Kapı tipi', "es": 'Tipo de puerta'},
        'Verputzen': {"en": 'Plastering', "tr": 'Sıva', "es": 'Enlucido'},
        'Verwertbare Möbel und Geräte': {"en": 'Furniture and appliances worth reselling',
                                         "tr": 'Değerlendirilebilir mobilya ve cihazlar',
                                         "es": 'Muebles y aparatos aprovechables'},
        'Wanddicke': {"en": 'Wall thickness', "tr": 'Duvar kalınlığı', "es": 'Espesor del muro'},
        'Weitere Zählerplätze': {"en": 'Additional meter places', "tr": 'Ek sayaç yerleri',
                                 "es": 'Plazas de contador adicionales'},
    },
    "OPTIONS": {
        '11,5 cm': {"en": '11.5 cm', "tr": '11,5 cm', "es": '11,5 cm'},
        '12 bis 25 cm': {"en": '12 to 25 cm', "tr": '12 ile 25 cm arası', "es": 'De 12 a 25 cm'},
        '17,5 cm': {"en": '17.5 cm', "tr": '17,5 cm', "es": '17,5 cm'},
        '2-Sitzer': {"en": 'Two-seater', "tr": 'İkili koltuk', "es": 'Sofá de dos plazas'},
        '24 cm': {"en": '24 cm', "tr": '24 cm', "es": '24 cm'},
        '3-Sitzer': {"en": 'Three-seater', "tr": 'Üçlü koltuk', "es": 'Sofá de tres plazas'},
        '5 bis 8 cm': {"en": '5 to 8 cm', "tr": '5 ile 8 cm arası', "es": 'De 5 a 8 cm'},
        'Basic, Dekorplatte': {"en": 'Basic, decor board', "tr": 'Temel, dekor levha',
                               "es": 'Básico, tablero decorativo'},
        'Beidseitig verputzen': {"en": 'Plaster both sides', "tr": 'İki yüz sıva',
                                 "es": 'Enlucir por ambas caras'},
        'Bis 100 cm, Noniusabhänger': {"en": 'Up to 100 cm, adjustable hangers',
                                       "tr": '100 cm’ye kadar, ayarlı askı',
                                       "es": 'Hasta 100 cm, cuelgues regulables'},
        'Bis 12 cm': {"en": 'Up to 12 cm', "tr": '12 cm’ye kadar', "es": 'Hasta 12 cm'},
        'Bis 12,5 cm, Direktabhänger': {"en": 'Up to 12.5 cm, direct hangers',
                                        "tr": '12,5 cm’ye kadar, doğrudan askı',
                                        "es": 'Hasta 12,5 cm, cuelgues directos'},
        'Bis 25 cm': {"en": 'Up to 25 cm', "tr": '25 cm’ye kadar', "es": 'Hasta 25 cm'},
        'Bis 5 cm': {"en": 'Up to 5 cm', "tr": '5 cm’ye kadar', "es": 'Hasta 5 cm'},
        'Bleibt, wird angeschlossen': {"en": 'Stays, is connected', "tr": 'Kalır, bağlantısı yapılır',
                                       "es": 'Se mantiene y se conecta'},
        'Breit, bis 2,5 m': {"en": 'Wide, up to 2.5 m', "tr": 'Geniş, 2,5 m’ye kadar',
                             "es": 'Ancha, hasta 2,5 m'},
        'CPL oder Dekor': {"en": 'CPL or decor foil', "tr": 'CPL veya dekor', "es": 'CPL o decorativo'},
        'Echtholz furniert': {"en": 'Real wood veneer', "tr": 'Doğal ahşap kaplama',
                              "es": 'Chapa de madera natural'},
        'Ecksofa oder Wohnlandschaft': {"en": 'Corner sofa or sectional', "tr": 'Köşe koltuk veya modüler takım',
                                        "es": 'Sofá rinconera o modular'},
        'Einige, werden angerechnet': {"en": 'Some, credited against the price',
                                       "tr": 'Bazıları, fiyattan düşülür',
                                       "es": 'Algunos, se descuentan del precio'},
        'Einlagig': {"en": 'Single layer', "tr": 'Tek kat', "es": 'Una capa'},
        'Elektronisches Schloss oder Türöffner': {"en": 'Electronic lock or door opener',
                                                  "tr": 'Elektronik kilit veya kapı otomatiği',
                                                  "es": 'Cerradura electrónica o abrepuertas'},
        'Fingerprint oder Motorschloss': {"en": 'Fingerprint or motor lock',
                                          "tr": 'Parmak izi veya motorlu kilit',
                                          "es": 'Huella dactilar o cerradura motorizada'},
        'Groß, etwa 114 x 140 cm': {"en": 'Large, about 114 x 140 cm', "tr": 'Büyük, yaklaşık 114 x 140 cm',
                                    "es": 'Grande, aprox. 114 x 140 cm'},
        'Keine nennenswerten': {"en": 'None worth mentioning', "tr": 'Kayda değer yok',
                                "es": 'Ninguno destacable'},
        'Klein, etwa 55 x 78 cm': {"en": 'Small, about 55 x 78 cm', "tr": 'Küçük, yaklaşık 55 x 78 cm',
                                   "es": 'Pequeña, aprox. 55 x 78 cm'},
        'Mehrfachverriegelung mit Zylinder': {"en": 'Multi-point lock with cylinder',
                                              "tr": 'Silindirli çok noktalı kilit',
                                              "es": 'Cierre multipunto con bombín'},
        'Neueinbau, neue Öffnung im Dach': {"en": 'New fit, new opening in the roof',
                                            "tr": 'Yeni montaj, çatıda yeni açıklık',
                                            "es": 'Nueva instalación, nueva abertura en el tejado'},
        'Ohne Putz, Folgegewerk': {"en": 'No plaster, next trade does it',
                                   "tr": 'Sıvasız, sonraki ekip yapar',
                                   "es": 'Sin enlucido, lo hace otro gremio'},
        'Premium, Furnier oder Lack': {"en": 'Premium, veneer or lacquer', "tr": 'Premium, kaplama veya lake',
                                       "es": 'Premium, chapa o lacado'},
        'Q2, für Raufaser oder Strukturputz': {"en": 'Q2, for woodchip or textured plaster',
                                               "tr": 'Q2, kaba duvar kağıdı veya dekoratif sıva için',
                                               "es": 'Q2, para papel de fibra o revoco texturizado'},
        'Rolltor': {"en": 'Roller door', "tr": 'Sarmal kapı', "es": 'Puerta enrollable'},
        'Schwingtor': {"en": 'Up-and-over door', "tr": 'Devirmeli kapı', "es": 'Puerta basculante'},
        'Sektionaltor': {"en": 'Sectional door', "tr": 'Seksiyonel kapı', "es": 'Puerta seccional'},
        'Sondermaß oder Altbauöffnung': {"en": 'Custom size or period-building opening',
                                         "tr": 'Özel ölçü veya eski bina açıklığı',
                                         "es": 'Medida especial o hueco de edificio antiguo'},
        'Standard, etwa 78 x 118 cm': {"en": 'Standard, about 78 x 118 cm',
                                       "tr": 'Standart, yaklaşık 78 x 118 cm',
                                       "es": 'Estándar, aprox. 78 x 118 cm'},
        'Standardmaß': {"en": 'Standard size', "tr": 'Standart ölçü', "es": 'Medida estándar'},
        'Tausch im bestehenden Ausschnitt': {"en": 'Swap in the existing opening',
                                             "tr": 'Mevcut açıklıkta değişim',
                                             "es": 'Cambio en el hueco existente'},
        'Türbreite, bis 1 m': {"en": 'Door width, up to 1 m', "tr": 'Kapı genişliği, 1 m’ye kadar',
                               "es": 'Ancho de puerta, hasta 1 m'},
        'Weißlack': {"en": 'White lacquer', "tr": 'Beyaz lake', "es": 'Lacado blanco'},
        'Wird erneuert (Dämmung, Dampfbremse, Verkleidung)': {
            "en": 'Renewed (insulation, vapour barrier, lining)',
            "tr": 'Yenilenir (yalıtım, buhar kesici, kaplama)',
            "es": 'Se renueva (aislamiento, barrera de vapor, revestimiento)'},
        'Zweilagig': {"en": 'Two layers', "tr": 'İki kat', "es": 'Dos capas'},
        'Über 25 cm': {"en": 'Over 25 cm', "tr": '25 cm üzeri', "es": 'Más de 25 cm'},
        'Über 8 cm': {"en": 'Over 8 cm', "tr": '8 cm üzeri', "es": 'Más de 8 cm'},
    },
    "QUOTE_LINES": {
        'Alte Haustür samt Zarge ausbauen': {
            "en": 'Remove the old front door with its frame', "tr": 'Eski dış kapının kasasıyla sökülmesi',
            "es": 'Desmontar la puerta de entrada antigua con su marco'},
        'Alten Zählerschrank demontieren': {
            "en": 'Remove the old meter cabinet', "tr": 'Eski sayaç panosunun sökülmesi',
            "es": 'Desmontar el armario de contadores antiguo'},
        'Altes Dachfenster ausbauen': {
            "en": 'Remove the old roof window', "tr": 'Eski çatı penceresinin sökülmesi',
            "es": 'Desmontar la ventana de tejado antigua'},
        'Altes Tor demontieren': {
            "en": 'Remove the old door', "tr": 'Eski kapının sökülmesi',
            "es": 'Desmontar la puerta antigua'},
        'Antrieb montieren und einstellen': {
            "en": 'Fit and adjust the drive', "tr": 'Motorun montajı ve ayarı',
            "es": 'Montar y ajustar el motor'},
        'Besenreine Übergabe': {
            "en": 'Swept-clean handover', "tr": 'Süpürülmüş teslim',
            "es": 'Entrega barrida'},
        'Dachfenster mit Eindeckrahmen': {
            "en": 'Roof window with flashing kit', "tr": 'Çatı penceresi ve izolasyon çerçevesi',
            "es": 'Ventana de tejado con cerco de estanqueidad'},
        'Dachöffnung herstellen, Sparren auswechseln': {
            "en": 'Cut the roof opening, trim the rafters', "tr": 'Çatı açıklığı açma, mertek değiştirme',
            "es": 'Abrir el hueco en el tejado y cambiar cabios'},
        'Dämmung, Dampfbremse und Innenfutter': {
            "en": 'Insulation, vapour barrier and inner lining',
            "tr": 'Yalıtım, buhar kesici ve iç kaplama',
            "es": 'Aislamiento, barrera de vapor y revestimiento interior'},
        'Einsetzen, Eindeckrahmen, Anschluss Dampfbremse': {
            "en": 'Set in, flashing kit, vapour barrier connection',
            "tr": 'Yerleştirme, izolasyon çerçevesi, buhar kesici bağlantısı',
            "es": 'Colocación, cerco de estanqueidad, unión de barrera de vapor'},
        'Elektrischer Antrieb': {
            "en": 'Electric drive', "tr": 'Elektrikli motor', "es": 'Accionamiento eléctrico'},
        'Elektronisches Schloss': {
            "en": 'Electronic lock', "tr": 'Elektronik kilit', "es": 'Cerradura electrónica'},
        'Entsorgung Alttor': {
            "en": 'Disposal of the old door', "tr": 'Eski kapının bertarafı',
            "es": 'Eliminación de la puerta antigua'},
        'Fingerprint- oder Motorschloss': {
            "en": 'Fingerprint or motor lock', "tr": 'Parmak izi veya motorlu kilit',
            "es": 'Cerradura de huella o motorizada'},
        'Gipskarton beplanken': {
            "en": 'Board with plasterboard', "tr": 'Alçıpan kaplama',
            "es": 'Revestir con placa de yeso'},
        'Gipskarton beplanken (Decke)': {
            "en": 'Board with plasterboard (ceiling)', "tr": 'Alçıpan kaplama (tavan)',
            "es": 'Revestir con placa de yeso (techo)'},
        'Haustür Kunststoff mit Zarge und Beschlag': {
            "en": 'uPVC front door with frame and hardware', "tr": 'Kasalı ve donanımlı PVC dış kapı',
            "es": 'Puerta de entrada de PVC con marco y herrajes'},
        'Prüfung, Protokoll und Anmeldung beim Netzbetreiber': {
            "en": 'Testing, report and registration with the grid operator',
            "tr": 'Test, protokol ve şebeke işletmecisine bildirim',
            "es": 'Pruebas, acta y alta ante la distribuidora'},
        'Seitenteil oder Oberlicht': {
            "en": 'Side panel or fanlight', "tr": 'Yan panel veya üst pencere',
            "es": 'Panel lateral o montante'},
        'Sektionaltor mit Zarge und Beschlag': {
            "en": 'Sectional door with frame and hardware', "tr": 'Kasalı ve donanımlı seksiyonel kapı',
            "es": 'Puerta seccional con marco y herrajes'},
        'Setzen, Hauptleitungen und Stromkreise umklemmen': {
            "en": 'Set in, reconnect mains and circuits',
            "tr": 'Yerleştirme, ana hat ve devrelerin yeniden bağlanması',
            "es": 'Colocar y reconectar acometida y circuitos'},
        'Setzen, verankern, abdichten': {
            "en": 'Set, anchor, seal', "tr": 'Yerleştirme, sabitleme, sızdırmazlık',
            "es": 'Colocar, anclar, sellar'},
        'Tor montieren und einstellen (zwei Monteure)': {
            "en": 'Fit and adjust the door (two fitters)', "tr": 'Kapı montajı ve ayarı (iki montajcı)',
            "es": 'Montar y ajustar la puerta (dos montadores)'},
        'Unterkonstruktion (CW/UW-Profile)': {
            "en": 'Substructure (CW/UW studs)', "tr": 'Alt konstrüksiyon (CW/UW profil)',
            "es": 'Subestructura (perfiles CW/UW)'},
        'Unterkonstruktion mit Abhängern': {
            "en": 'Substructure with hangers', "tr": 'Askılı alt konstrüksiyon',
            "es": 'Subestructura con cuelgues'},
        'Weiterer Zählerplatz': {
            "en": 'Additional meter place', "tr": 'Ek sayaç yeri',
            "es": 'Plaza de contador adicional'},
        'Zweite Lage beplanken': {
            "en": 'Board the second layer', "tr": 'İkinci kat kaplama',
            "es": 'Colocar la segunda capa'},
        'Zählerschrank mit Zählerplatz und Verteilerfeld': {
            "en": 'Meter cabinet with meter place and distribution section',
            "tr": 'Sayaç yeri ve dağıtım bölümlü sayaç panosu',
            "es": 'Armario de contadores con plaza de contador y zona de distribución'},
    },
    "ESTIMATE_STRINGS": {
        'Abriss': {"en": 'Demolition', "tr": 'Yıkım', "es": 'Demolición'},
        'Maurer': {"en": 'Masonry', "tr": 'Duvarcılık', "es": 'Albañilería'},
        'Tischler': {"en": 'Joinery', "tr": 'Marangoz', "es": 'Carpintería'},
        'Trockenbau': {"en": 'Drywall', "tr": 'Alçıpan', "es": 'Pladur'},
        'Umzug': {"en": 'Removals', "tr": 'Nakliyat', "es": 'Mudanzas'},
    },
}
for _name, _rows in _NEWBUILD_WAVE_D.items():
    _table = globals()[_name]
    assert not set(_rows) & set(_table), "Wave D new-jobs row duplicates an existing row"
    _table.update(_rows)


# ── Wave D, agent "upsell & recurring" (E24, E25): optional positions and
# the reworded Wartungsvertrag note (tools/catalogue/recur.py). ──────────
_RECUR_WAVE_D: dict[str, dict[str, dict[str, str]]] = {
    "QUOTE_LINES": {
        'Wurzelstock fräsen bzw. entfernen': {
            "en": 'Grind out or remove the tree stump', "tr": 'Kütüğü frezeleme veya sökme',
            "es": 'Triturar o retirar el tocón'},
        'Hydraulischer Abgleich (Verfahren B, raumweise)': {
            "en": 'Hydraulic balancing (method B, room by room)',
            "tr": 'Hidrolik dengeleme (B yöntemi, oda oda)',
            "es": 'Equilibrado hidráulico (procedimiento B, por estancias)'},
    },
    "NOTES": {
        'Diese Leistung kann als Wartungsvertrag mit festen Terminen vereinbart werden.': {
            "en": 'This service can be agreed as a maintenance contract with fixed dates.',
            "tr": 'Bu hizmet, sabit randevulu bir bakım sözleşmesi olarak kararlaştırılabilir.',
            "es": 'Este servicio puede acordarse como contrato de mantenimiento con citas fijas.'},
    },
}
for _name, _rows in _RECUR_WAVE_D.items():
    _table = globals()[_name]
    assert not set(_rows) & set(_table), "Wave D (recur) row duplicates an existing row"
    _table.update(_rows)
# ── end Wave D, upsell & recurring ──


# ── Wave E P04: links, packages, subsidies and buyer wording ──
_LINKS_WAVE_E_P04: dict[str, dict[str, dict[str, str]]] = {
    "QUESTIONS": {
        'Für wen ist der Auftrag?': {
            "en": 'Who is the job for?',
            "tr": 'İş kimin için?',
            "es": '¿Para quién es el encargo?'},
        'Wann wurde das Gebäude ungefähr gebaut?': {
            "en": 'Roughly when was the building built?',
            "tr": 'Bina yaklaşık ne zaman yapıldı?',
            "es": '¿Aproximadamente cuándo se construyó el edificio?'},
        'Badfläche': {
            "en": 'Bathroom area',
            "tr": 'Banyo alanı',
            "es": 'Superficie del baño'},
        'Innentüren': {
            "en": 'Interior doors',
            "tr": 'İç kapılar',
            "es": 'Puertas interiores'},
    },
    "OPTIONS": {
        'Ich bin Eigentümer und wohne selbst dort': {
            "en": 'I own it and live there myself',
            "tr": 'Mülk sahibiyim ve orada kendim oturuyorum',
            "es": 'Soy propietario y vivo allí'},
        'Ich wohne dort zur Miete': {
            "en": 'I rent it and live there',
            "tr": 'Orada kiracıyım',
            "es": 'Vivo allí de alquiler'},
        'Ich vermiete die Wohnung oder das Haus': {
            "en": 'I let the flat or house',
            "tr": 'Daireyi veya evi kiraya veriyorum',
            "es": 'Alquilo el piso o la casa'},
        'Hausverwaltung oder Eigentümergemeinschaft': {
            "en": 'Property management or owners’ association',
            "tr": 'Bina yönetimi veya kat malikleri topluluğu',
            "es": 'Administración de fincas o comunidad de propietarios'},
        'Firma, Büro oder Geschäft': {
            "en": 'Company, office or shop',
            "tr": 'Şirket, ofis veya dükkân',
            "es": 'Empresa, oficina o tienda'},
        'Gastronomie oder Hotel': {
            "en": 'Restaurant or hotel',
            "tr": 'Restoran veya otel',
            "es": 'Hostelería u hotel'},
        'Gut': {
            "en": 'Good',
            "tr": 'İyi',
            "es": 'Bueno'},
        'Besser': {
            "en": 'Better',
            "tr": 'Daha iyi',
            "es": 'Mejor'},
        'Best': {
            "en": 'Best',
            "tr": 'En iyi',
            "es": 'Óptimo'},
        'Kunststoffrahmen': {
            "en": 'uPVC frame',
            "tr": 'PVC çerçeve',
            "es": 'Marco de PVC'},
        'Holzrahmen': {
            "en": 'Timber frame',
            "tr": 'Ahşap çerçeve',
            "es": 'Marco de madera'},
        'Holz-Alu-Rahmen': {
            "en": 'Timber-aluminium frame',
            "tr": 'Ahşap-alüminyum çerçeve',
            "es": 'Marco de madera y aluminio'},
        'Kunststoffrinne': {
            "en": 'Plastic gutter',
            "tr": 'Plastik oluk',
            "es": 'Canalón de plástico'},
        'Titanzinkrinne': {
            "en": 'Titanium-zinc gutter',
            "tr": 'Titanyum-çinko oluk',
            "es": 'Canalón de titanio-zinc'},
        'Kupferrinne': {
            "en": 'Copper gutter',
            "tr": 'Bakır oluk',
            "es": 'Canalón de cobre'},
        'EPS-Dämmung': {
            "en": 'EPS insulation',
            "tr": 'EPS yalıtım',
            "es": 'Aislamiento de EPS'},
        'Mineralwolle-Dämmung': {
            "en": 'Mineral wool insulation',
            "tr": 'Mineral yün yalıtım',
            "es": 'Aislamiento de lana mineral'},
        'Holzfaser-Dämmung': {
            "en": 'Wood fibre insulation',
            "tr": 'Ahşap lif yalıtım',
            "es": 'Aislamiento de fibra de madera'},
    },
    "JOB_TITLES": {
        'Mieterwechsel: Wohnung übergabefertig machen': {
            "en": 'Change of tenant: get the flat ready for handover',
            "tr": 'Kiracı değişimi: daireyi teslime hazırlama',
            "es": 'Cambio de inquilino: dejar el piso listo para la entrega'},
        'Bad-Teilsanierung (ohne Fliesen abschlagen)': {
            "en": 'Partial bathroom renovation (tiles stay)',
            "tr": 'Kısmi banyo yenileme (fayanslar kırılmadan)',
            "es": 'Reforma parcial del baño (sin picar azulejos)'},
        'Wohnung sanieren (Innenausbau)': {
            "en": 'Renovate a flat (interior)',
            "tr": 'Daire yenileme (iç mekân)',
            "es": 'Reformar un piso (interior)'},
        'KfW-Heizungsförderung (Zuschuss 458)': {
            "en": 'KfW heating grant (programme 458)',
            "tr": 'KfW ısıtma desteği (hibe 458)',
            "es": 'Ayuda KfW para calefacción (subvención 458)'},
        'BAFA-Förderung Gebäudehülle (BEG EM)': {
            "en": 'BAFA grant for the building envelope (BEG EM)',
            "tr": 'BAFA bina kabuğu desteği (BEG EM)',
            "es": 'Ayuda BAFA para la envolvente del edificio (BEG EM)'},
        'Steuerermäßigung für energetische Sanierung (§ 35c EStG)': {
            "en": 'Tax reduction for energy-efficient renovation (§ 35c EStG)',
            "tr": 'Enerji verimli yenileme için vergi indirimi (§ 35c EStG)',
            "es": 'Deducción fiscal por rehabilitación energética (§ 35c EStG)'},
        'Kesseltausch (Bundesförderung, Ein-/Zweifamilienhaus und Reihenhaus)': {
            "en": 'Boiler replacement (federal grant, one- or two-family and terraced houses)',
            "tr": 'Kazan değişimi (federal destek, tek/iki aileli ev ve sıra ev)',
            "es": 'Cambio de caldera (ayuda federal, vivienda unifamiliar, bifamiliar y adosada)'},
    },
    "NOTES": {
        'Beim Fenstertausch lässt sich ein Rollladen gleich mit einbauen.': {
            "en": 'A roller shutter can be fitted at the same time as the new windows.',
            "tr": 'Pencere değişimiyle birlikte panjur da takılabilir.',
            "es": 'Al cambiar las ventanas se puede instalar también una persiana.'},
        'Insektenschutz passend zu den neuen Fenstern.': {
            "en": 'Insect screens to fit the new windows.',
            "tr": 'Yeni pencerelere uygun sineklik.',
            "es": 'Mosquiteras a medida de las ventanas nuevas.'},
        'Was nicht mit umzieht, vorher entrümpeln.': {
            "en": 'Clear out what is not moving first.',
            "tr": 'Taşınmayacak eşyaları önceden boşaltın.',
            "es": 'Vaciar antes lo que no se lleva.'},
        'Endreinigung der alten Wohnung zur Übergabe.': {
            "en": 'Final clean of the old flat for handover.',
            "tr": 'Eski dairenin teslim için son temizliği.',
            "es": 'Limpieza final del piso antiguo para la entrega.'},
        'Küche in der neuen Wohnung montieren.': {
            "en": 'Fit the kitchen in the new flat.',
            "tr": 'Yeni dairede mutfağın montajı.',
            "es": 'Montar la cocina en el piso nuevo.'},
        'Grundreinigung nach dem Ausmalen.': {
            "en": 'A thorough clean after painting.',
            "tr": 'Boyadan sonra genel temizlik.',
            "es": 'Limpieza a fondo después de pintar.'},
        'Alte Thermostatventile gleich mit erneuern.': {
            "en": 'Replace the old thermostatic valves at the same time.',
            "tr": 'Eski termostatik vanaları da birlikte yenileyin.',
            "es": 'Cambiar a la vez las válvulas termostáticas antiguas.'},
        'Jährliche Wartung der neuen Therme.': {
            "en": 'Yearly service of the new boiler.',
            "tr": 'Yeni kombinin yıllık bakımı.',
            "es": 'Mantenimiento anual de la caldera nueva.'},
        'Jährliche Wartung der neuen Klimaanlage.': {
            "en": 'Yearly service of the new air conditioner.',
            "tr": 'Yeni klimanın yıllık bakımı.',
            "es": 'Mantenimiento anual del aire acondicionado nuevo.'},
        'Hydraulischer Abgleich für einen effizienten Betrieb.': {
            "en": 'Hydraulic balancing for efficient operation.',
            "tr": 'Verimli çalışma için hidrolik dengeleme.',
            "es": 'Equilibrado hidráulico para un funcionamiento eficiente.'},
        'Zu kleine Heizkörper gegen größere tauschen.': {
            "en": 'Replace radiators that are too small with larger ones.',
            "tr": 'Küçük kalan radyatörleri daha büyükleriyle değiştirin.',
            "es": 'Cambiar radiadores demasiado pequeños por otros más grandes.'},
        'Wenn der Zählerschrank für die Wallbox nicht ausreicht.': {
            "en": 'If the meter cabinet is not enough for the wallbox.',
            "tr": 'Sayaç panosu wallbox için yetmiyorsa.',
            "es": 'Si el armario de contadores no basta para el wallbox.'},
        'Den neuen Rasen regelmäßig mähen lassen.': {
            "en": 'Have the new lawn mown regularly.',
            "tr": 'Yeni çimi düzenli olarak biçtirin.',
            "es": 'Cortar el césped nuevo con regularidad.'},
        'Die neue Hecke regelmäßig schneiden lassen.': {
            "en": 'Have the new hedge trimmed regularly.',
            "tr": 'Yeni çiti düzenli olarak budatın.',
            "es": 'Recortar el seto nuevo con regularidad.'},
        'Nach dem Entfernen neue Fliesen verlegen.': {
            "en": 'Lay new tiles after the removal.',
            "tr": 'Söküm sonrası yeni fayans döşeyin.',
            "es": 'Colocar azulejos nuevos después de retirarlos.'},
        'Nach dem Entfernen einen neuen Belag verlegen.': {
            "en": 'Lay a new floor covering after the removal.',
            "tr": 'Söküm sonrası yeni zemin kaplaması döşeyin.',
            "es": 'Colocar un revestimiento nuevo después de retirarlo.'},
        'Abtransport und Deponiegebühren sind im Preis. Für eine Mulde brauchen Sie einen Stellplatz vor dem Haus.': {
            "en": 'Removal and landfill fees are in the price. A skip needs a parking space in front of the house.',
            "tr": 'Taşıma ve döküm ücretleri fiyata dahildir. Konteyner için evin önünde bir park yeri gerekir.',
            "es": 'El transporte y las tasas de vertedero están incluidos. Para un contenedor necesita una plaza delante de la casa.'},
        'Der neue Boden wird höher. Türen müssen eventuell gekürzt werden; das ist nicht im Preis.': {
            "en": 'The new floor will be higher. Doors may need shortening; that is not in the price.',
            "tr": 'Yeni zemin daha yüksek olur. Kapıların kısaltılması gerekebilir; bu fiyata dahil değildir.',
            "es": 'El suelo nuevo quedará más alto. Puede que haya que recortar las puertas; eso no está incluido.'},
        'Während der Arbeiten ist das Bad nicht benutzbar. Ohne zweites WC brauchen Sie eine Ersatzlösung.': {
            "en": 'The bathroom cannot be used during the work. Without a second WC you need a temporary solution.',
            "tr": 'Çalışma sırasında banyo kullanılamaz. İkinci bir tuvalet yoksa geçici bir çözüm gerekir.',
            "es": 'Durante la obra el baño no se puede usar. Sin un segundo WC necesitará una solución provisional.'},
        'Ein Gerüst ist nicht im Preis; es wird extra beauftragt.': {
            "en": 'Scaffolding is not in the price; it is ordered separately.',
            "tr": 'İskele fiyata dahil değildir; ayrıca sipariş edilir.',
            "es": 'El andamio no está incluido; se encarga aparte.'},
        'Für diese Arbeit ist ein Gerüst nötig; es ist nicht im Preis.': {
            "en": 'This work needs scaffolding; it is not in the price.',
            "tr": 'Bu iş için iskele gerekir; fiyata dahil değildir.',
            "es": 'Este trabajo necesita andamio; no está incluido.'},
        'Ohne funktionierendes Absperrventil muss das Wasser im ganzen Strang abgedreht werden. Bitte stimmen Sie das mit der Hausverwaltung ab.': {
            "en": 'Without a working stop valve the water must be shut off for the whole riser. Please agree this with the property management.',
            "tr": 'Çalışan bir kesme vanası yoksa suyun tüm kolonda kapatılması gerekir. Lütfen bunu bina yönetimiyle görüşün.',
            "es": 'Sin una llave de paso que funcione hay que cortar el agua de toda la columna. Acuérdelo con la administración de la finca.'},
        'Bitte räumen Sie die Möbel vorher aus oder stellen Sie sie in die Raummitte.': {
            "en": 'Please clear the furniture out beforehand or move it to the middle of the room.',
            "tr": 'Lütfen mobilyaları önceden boşaltın veya odanın ortasına toplayın.',
            "es": 'Por favor, saque los muebles antes o colóquelos en el centro de la habitación.'},
        'Die Räume müssen 18–24 °C warm sein, bei 45–65 % Luftfeuchte.': {
            "en": 'The rooms must be at 18–24 °C with 45–65 % humidity.',
            "tr": 'Odalar 18–24 °C sıcaklıkta ve %45–65 nemde olmalıdır.',
            "es": 'Las estancias deben estar a 18–24 °C con un 45–65 % de humedad.'},
        'Die Wallbox selbst ist nicht im Preis. Sie kaufen sie selbst oder lassen sie extra anbieten.': {
            "en": 'The wallbox itself is not in the price. You buy it yourself or have it quoted separately.',
            "tr": 'Wallbox’un kendisi fiyata dahil değildir. Kendiniz alırsınız ya da ayrıca teklif istersiniz.',
            "es": 'El wallbox no está incluido. Lo compra usted o pide un presupuesto aparte.'},
        'Ein Stromanschluss in der Nähe muss vorhanden sein.': {
            "en": 'There must be a power connection nearby.',
            "tr": 'Yakında bir elektrik bağlantısı olmalıdır.',
            "es": 'Debe haber una toma de corriente cerca.'},
        'Sie kaufen das Produkt selbst; der Preis umfasst Montage und Anschlussmaterial. Für selbst gekaufte Ware haftet der Betrieb nicht.': {
            "en": 'You buy the product yourself; the price covers fitting and connection material. The business is not liable for goods you supplied.',
            "tr": 'Ürünü kendiniz alırsınız; fiyat montaj ve bağlantı malzemesini kapsar. Kendi aldığınız ürünlerden firma sorumlu değildir.',
            "es": 'Usted compra el producto; el precio incluye el montaje y el material de conexión. La empresa no responde de la mercancía aportada por usted.'},
        'Fliesen bzw. Bodenbelag sind nicht im Preis, nur das Verlegen und das Verlegematerial.': {
            "en": 'Tiles or floor covering are not in the price, only the laying and the laying materials.',
            "tr": 'Fayans veya zemin kaplaması fiyata dahil değildir; yalnızca döşeme ve döşeme malzemesi dahildir.',
            "es": 'Los azulejos o el revestimiento no están incluidos, solo la colocación y su material.'},
        'Fliesen- und Malerarbeiten danach sind nicht im Preis.': {
            "en": 'Tiling and painting afterwards are not in the price.',
            "tr": 'Sonrasındaki fayans ve boya işleri fiyata dahil değildir.',
            "es": 'Los trabajos posteriores de alicatado y pintura no están incluidos.'},
        'Trocknung und Folgeschäden an Wand oder Boden sind nicht im Preis.': {
            "en": 'Drying and consequential damage to walls or floors are not in the price.',
            "tr": 'Kurutma ve duvar ya da zemindeki sonraki hasarlar fiyata dahil değildir.',
            "es": 'El secado y los daños derivados en paredes o suelos no están incluidos.'},
        'Eine Prüfung der ganzen Elektroanlage ist nicht im Preis.': {
            "en": 'An inspection of the whole electrical installation is not in the price.',
            "tr": 'Tüm elektrik tesisatının muayenesi fiyata dahil değildir.',
            "es": 'La revisión de toda la instalación eléctrica no está incluida.'},
        'Die Abwicklung einer Förderung ist nicht im Preis.': {
            "en": 'Handling a subsidy application is not in the price.',
            "tr": 'Teşvik başvurusunun yürütülmesi fiyata dahil değildir.',
            "es": 'La tramitación de una subvención no está incluida.'},
        'Das Entleeren und Entsorgen des alten Öltanks ist nicht im Preis.': {
            "en": 'Emptying and disposing of the old oil tank is not in the price.',
            "tr": 'Eski yakıt tankının boşaltılması ve bertarafı fiyata dahil değildir.',
            "es": 'Vaciar y retirar el depósito de gasóleo antiguo no está incluido.'},
        'Malerarbeiten an den Fensterlaibungen sind nicht im Preis.': {
            "en": 'Painting the window reveals is not in the price.',
            "tr": 'Pencere söveleri boyası fiyata dahil değildir.',
            "es": 'La pintura de los derrames de las ventanas no está incluida.'},
        'Ausbau und Entsorgung der alten Teile sind im Preis.': {
            "en": 'Removing and disposing of the old parts is in the price.',
            "tr": 'Eski parçaların sökülmesi ve bertarafı fiyata dahildir.',
            "es": 'El desmontaje y la retirada de las piezas antiguas están incluidos.'},
        'Die Entsorgung des alten Geräts ist im Preis.': {
            "en": 'Disposal of the old appliance is in the price.',
            "tr": 'Eski cihazın bertarafı fiyata dahildir.',
            "es": 'La retirada del aparato antiguo está incluida.'},
        'In Böden und Klebern vor 1990 kann Asbest sein. Dann ist vorher eine Probe nötig; eine Sanierung ist nicht im Preis.': {
            "en": 'Floors and adhesives from before 1990 can contain asbestos. A sample is then needed first; removal is not in the price.',
            "tr": '1990 öncesi zemin ve yapıştırıcılarda asbest olabilir. Bu durumda önce numune gerekir; arındırma fiyata dahil değildir.',
            "es": 'Los suelos y adhesivos anteriores a 1990 pueden contener amianto. Entonces hace falta antes una muestra; la retirada no está incluida.'},
        'Was unter dem alten Belag liegt, sieht man erst beim Abbruch. Mehraufwand wird nach Aufwand verrechnet.': {
            "en": 'What lies under the old covering only shows during removal. Extra work is charged as incurred.',
            "tr": 'Eski kaplamanın altında ne olduğu ancak söküm sırasında görülür. Ek iş harcanan emeğe göre faturalanır.',
            "es": 'Lo que hay bajo el revestimiento antiguo solo se ve al retirarlo. El trabajo adicional se factura según el esfuerzo.'},
        'In Altbauten liegen Leitungen oft nicht nach Norm. Nötige Anpassungen werden nach Aufwand verrechnet.': {
            "en": 'In older buildings the wiring is often not to standard. Necessary adjustments are charged as incurred.',
            "tr": 'Eski binalarda hatlar çoğu zaman standarda uygun değildir. Gerekli uyarlamalar harcanan emeğe göre faturalanır.',
            "es": 'En edificios antiguos las líneas a menudo no cumplen la norma. Los ajustes necesarios se facturan según el esfuerzo.'},
    },
}
for _name, _rows in _LINKS_WAVE_E_P04.items():
    _table = globals()[_name]
    assert not set(_rows) & set(_table), "Wave E P04 row duplicates an existing row"
    _table.update(_rows)
# ── end Wave E P04 ──


# ── Wave E P06-data-maler-geruest: Maler & Gerüst (maler_gold.py, words.py) ──
_MALER_WAVE_E_P06: dict[str, dict[str, dict[str, str]]] = {
    "JOB_TITLES": {
        'Dachuntersicht streichen': {
            "en": 'Paint the roof soffit',
            "tr": 'Çatı saçak altını boyama',
            "es": 'Pintar el alero del tejado'},
        'Metall lackieren (Geländer, Zaun, Tor)': {
            "en": 'Lacquer metal (railing, fence, gate)',
            "tr": 'Metal boyama (korkuluk, çit, kapı)',
            "es": 'Lacar metal (barandilla, valla, puerta)'},
        'Mikrozement (fugenlose Wand- oder Bodenbeschichtung)': {
            "en": 'Microcement (seamless wall or floor coating)',
            "tr": 'Mikro çimento (derzsiz duvar veya zemin kaplaması)',
            "es": 'Microcemento (revestimiento continuo de pared o suelo)'},
        'Stiegenhaus streichen': {
            "en": 'Paint the stairwell',
            "tr": 'Merdiven boşluğunu boyama',
            "es": 'Pintar la escalera'},
        'Treppenhaus streichen': {
            "en": 'Paint the stairwell',
            "tr": 'Merdiven boşluğunu boyama',
            "es": 'Pintar la escalera'},
    },
    "QUESTIONS": {
        'Anstrichsystem': {
            "en": 'Coating system',
            "tr": 'Boya sistemi',
            "es": 'Sistema de pintura'},
        'Bereich': {
            "en": 'Area',
            "tr": 'Alan',
            "es": 'Zona'},
        'Beschichtung': {
            "en": 'Coating',
            "tr": 'Kaplama',
            "es": 'Revestimiento'},
        'Farbsystem': {
            "en": 'Paint type',
            "tr": 'Boya türü',
            "es": 'Tipo de pintura'},
        'Farbton': {
            "en": 'Colour',
            "tr": 'Renk tonu',
            "es": 'Tono de color'},
        'Fläche der Abplatzungen': {
            "en": 'Area of spalled render',
            "tr": 'Dökülen sıva alanı',
            "es": 'Superficie de revoque desprendido'},
        'Fläche der Untersicht': {
            "en": 'Soffit area',
            "tr": 'Saçak altı alanı',
            "es": 'Superficie del alero'},
        'Gerüst mit Netz oder Plane': {
            "en": 'Scaffold with netting or sheeting',
            "tr": 'Fileli veya brandalı iskele',
            "es": 'Andamio con red o lona'},
        'Gerüstfläche': {
            "en": 'Scaffold area',
            "tr": 'İskele alanı',
            "es": 'Superficie de andamio'},
        'Handlauf aufarbeiten': {
            "en": 'Refinish the handrail',
            "tr": 'Tırabzanı yenileme',
            "es": 'Restaurar el pasamanos'},
        'Hohe Wände über dem Treppenauge': {
            "en": 'High walls above the stairwell opening',
            "tr": 'Merdiven boşluğu üzerindeki yüksek duvarlar',
            "es": 'Paredes altas sobre el hueco de la escalera'},
        'Schäden an der Fassade': {
            "en": 'Damage to the facade',
            "tr": 'Cephedeki hasarlar',
            "es": 'Daños en la fachada'},
        'Sockelstreifen in Latex': {
            "en": 'Latex dado strip',
            "tr": 'Lateks süpürgelik şeridi',
            "es": 'Zócalo en pintura de látex'},
        'Standzeit des Gerüsts': {
            "en": 'Scaffold hire period',
            "tr": 'İskele kiralama süresi',
            "es": 'Tiempo de alquiler del andamio'},
        'Stuck an Decke oder Wand': {
            "en": 'Stucco on ceiling or wall',
            "tr": 'Tavanda veya duvarda alçı süsleme',
            "es": 'Estuco en techo o pared'},
        'Tapete': {
            "en": 'Wallpaper',
            "tr": 'Duvar kağıdı',
            "es": 'Papel pintado'},
        'Untersicht': {
            "en": 'Soffit',
            "tr": 'Saçak altı',
            "es": 'Alero'},
        'Wand- und Deckenfläche': {
            "en": 'Wall and ceiling area',
            "tr": 'Duvar ve tavan alanı',
            "es": 'Superficie de paredes y techos'},
        'Wohnungstüren stiegenhausseitig lackieren': {
            "en": 'Lacquer flat doors on the stairwell side',
            "tr": 'Daire kapılarını merdiven tarafından boyama',
            "es": 'Lacar las puertas de los pisos por el lado de la escalera'},
        'Wohnungstüren treppenhausseitig lackieren': {
            "en": 'Lacquer flat doors on the stairwell side',
            "tr": 'Daire kapılarını merdiven tarafından boyama',
            "es": 'Lacar las puertas de los pisos por el lado de la escalera'},
        'Braucht es ein Gerüst?': {
            "en": 'Is scaffolding needed?',
            "tr": 'İskele gerekiyor mu?',
            "es": '¿Hace falta un andamio?'},
        'Das Holz aus der Nähe, mit verwitterten Stellen': {
            "en": 'The wood close up, with the weathered spots',
            "tr": 'Ahşabı yakından, yıpranmış yerleriyle',
            "es": 'La madera de cerca, con las zonas desgastadas'},
        'Das Treppenhaus von unten und von oben': {
            "en": 'The stairwell from below and from above',
            "tr": 'Merdiven boşluğunu aşağıdan ve yukarıdan',
            "es": 'La escalera desde abajo y desde arriba'},
        'Das ganze Bauteil': {
            "en": 'The whole element',
            "tr": 'Parçanın tamamını',
            "es": 'El elemento entero'},
        'Die Decke im Ganzen, mit Schäden aus der Nähe': {
            "en": 'The whole ceiling, with any damage close up',
            "tr": 'Tavanın tamamını, hasarları yakından',
            "es": 'El techo entero, con los daños de cerca'},
        'Die Oberfläche aus der Nähe': {
            "en": 'The surface close up',
            "tr": 'Yüzeyi yakından',
            "es": 'La superficie de cerca'},
        'Die Risse aus der Nähe, mit einem Maßstab daneben': {
            "en": 'The cracks close up, with a ruler next to them',
            "tr": 'Çatlakları yakından, yanında bir cetvelle',
            "es": 'Las grietas de cerca, con una regla al lado'},
        'Die Tapete aus der Nähe, an einer Ecke angehoben': {
            "en": 'The wallpaper close up, lifted at one corner',
            "tr": 'Duvar kağıdını yakından, bir köşesi kaldırılmış olarak',
            "es": 'El papel pintado de cerca, levantado por una esquina'},
        'Die Untersicht von unten, ganz im Bild': {
            "en": 'The soffit from below, all in the picture',
            "tr": 'Saçak altını aşağıdan, tamamı kadrajda',
            "es": 'El alero desde abajo, entero en la foto'},
        'Die Wand, die tapeziert werden soll': {
            "en": 'The wall to be papered',
            "tr": 'Kağıt kaplanacak duvarı',
            "es": 'La pared que se va a empapelar'},
        'Die ganze Wand mit den Rissen': {
            "en": 'The whole wall with the cracks',
            "tr": 'Çatlaklı duvarın tamamını',
            "es": 'La pared entera con las grietas'},
        'Gibt es Stuck an der Decke?': {
            "en": 'Is there stucco on the ceiling?',
            "tr": 'Tavanda alçı süsleme var mı?',
            "es": '¿Hay estuco en el techo?'},
        'Haben Sie die Tapete schon gekauft?': {
            "en": 'Have you already bought the wallpaper?',
            "tr": 'Duvar kağıdını zaten aldınız mı?',
            "es": '¿Ya ha comprado el papel pintado?'},
        'Handlauf und Wände aus der Nähe': {
            "en": 'Handrail and walls close up',
            "tr": 'Tırabzanı ve duvarları yakından',
            "es": 'El pasamanos y las paredes de cerca'},
        'Jede Tür ganz, von beiden Seiten': {
            "en": 'Each door in full, from both sides',
            "tr": 'Her kapıyı tamamen, iki taraftan',
            "es": 'Cada puerta entera, por ambos lados'},
        'Jeden Heizkörper ganz': {
            "en": 'Each radiator in full',
            "tr": 'Her radyatörü tamamen',
            "es": 'Cada radiador entero'},
        'Rostige Stellen aus der Nähe': {
            "en": 'Rusty spots close up',
            "tr": 'Paslı yerleri yakından',
            "es": 'Las zonas oxidadas de cerca'},
        'Sockel, Fenster und Dachrand aus der Nähe': {
            "en": 'Plinth, windows and roof edge close up',
            "tr": 'Kaideyi, pencereleri ve çatı kenarını yakından',
            "es": 'El zócalo, las ventanas y el borde del tejado de cerca'},
        'Sollen die Fenster innen, außen oder beidseitig gestrichen werden?': {
            "en": 'Should the windows be painted inside, outside or on both sides?',
            "tr": 'Pencereler içten mi, dıştan mı, yoksa iki taraftan mı boyansın?',
            "es": '¿Se deben pintar las ventanas por dentro, por fuera o por ambos lados?'},
        'Was für Heizkörper sind es?': {
            "en": 'What kind of radiators are they?',
            "tr": 'Ne tür radyatörler?',
            "es": '¿Qué tipo de radiadores son?'},
        'Was ist auf der Fassade?': {
            "en": 'What is on the facade?',
            "tr": 'Cephede ne var?',
            "es": '¿Qué hay en la fachada?'},
        'Was ist jetzt am Boden?': {
            "en": 'What is on the floor now?',
            "tr": 'Şu anda zeminde ne var?',
            "es": '¿Qué hay ahora en el suelo?'},
        'Was soll behandelt werden?': {
            "en": 'What should be treated?',
            "tr": 'Neye uygulama yapılsın?',
            "es": '¿Qué hay que tratar?'},
        'Was soll lackiert werden?': {
            "en": 'What should be lacquered?',
            "tr": 'Ne boyansın?',
            "es": '¿Qué hay que lacar?'},
        'Welche Beschichtung soll es sein?': {
            "en": 'Which coating would you like?',
            "tr": 'Hangi kaplama olsun?',
            "es": '¿Qué revestimiento desea?'},
        'Welche Oberfläche wünschen Sie?': {
            "en": 'Which finish would you like?',
            "tr": 'Hangi yüzeyi istersiniz?',
            "es": '¿Qué acabado desea?'},
        'Welche Tapete ist an der Wand?': {
            "en": 'Which wallpaper is on the wall?',
            "tr": 'Duvarda hangi duvar kağıdı var?',
            "es": '¿Qué papel pintado hay en la pared?'},
        'Welche Tapete soll an die Wand?': {
            "en": 'Which wallpaper should go on the wall?',
            "tr": 'Duvara hangi duvar kağıdı gelsin?',
            "es": '¿Qué papel pintado quiere en la pared?'},
        'Welcher Dämmstoff soll es sein?': {
            "en": 'Which insulation material would you like?',
            "tr": 'Hangi yalıtım malzemesi olsun?',
            "es": '¿Qué material aislante desea?'},
        'Wie breit sind die Risse?': {
            "en": 'How wide are the cracks?',
            "tr": 'Çatlaklar ne kadar geniş?',
            "es": '¿Qué anchura tienen las grietas?'},
        'Wie sieht das Holz jetzt aus?': {
            "en": 'What does the wood look like now?',
            "tr": 'Ahşap şu anda nasıl görünüyor?',
            "es": '¿Qué aspecto tiene ahora la madera?'},
        'Wie sieht das Metall jetzt aus?': {
            "en": 'What does the metal look like now?',
            "tr": 'Metal şu anda nasıl görünüyor?',
            "es": '¿Qué aspecto tiene ahora el metal?'},
        'Wie sieht das Türblatt aus?': {
            "en": 'What does the door leaf look like?',
            "tr": 'Kapı kanadı nasıl görünüyor?',
            "es": '¿Qué aspecto tiene la hoja de la puerta?'},
        'Wie sieht der Lack jetzt aus?': {
            "en": 'What does the paintwork look like now?',
            "tr": 'Boya şu anda nasıl görünüyor?',
            "es": '¿Qué aspecto tiene ahora la laca?'},
        'Wie sieht die Decke jetzt aus?': {
            "en": 'What does the ceiling look like now?',
            "tr": 'Tavan şu anda nasıl görünüyor?',
            "es": '¿Qué aspecto tiene ahora el techo?'},
        'Wie viele Fenster sind es?': {
            "en": 'How many windows are there?',
            "tr": 'Kaç pencere var?',
            "es": '¿Cuántas ventanas son?'},
        'Wie viele Heizkörper sind es?': {
            "en": 'How many radiators are there?',
            "tr": 'Kaç radyatör var?',
            "es": '¿Cuántos radiadores son?'},
        'Wie viele Meter Handlauf sollen lackiert werden?': {
            "en": 'How many metres of handrail should be lacquered?',
            "tr": 'Kaç metre tırabzan boyansın?',
            "es": '¿Cuántos metros de pasamanos hay que lacar?'},
        'Wie viele Meter Risse sind es zusammen ungefähr?': {
            "en": 'Roughly how many metres of cracks are there in total?',
            "tr": 'Çatlaklar toplam yaklaşık kaç metre?',
            "es": '¿Cuántos metros de grietas hay aproximadamente en total?'},
        'Wie viele Quadratmeter Decke sind es ungefähr?': {
            "en": 'Roughly how many square metres of ceiling are there?',
            "tr": 'Tavan yaklaşık kaç metrekare?',
            "es": '¿Cuántos metros cuadrados de techo hay aproximadamente?'},
        'Wie viele Quadratmeter Fassade sollen gedämmt werden?': {
            "en": 'How many square metres of facade should be insulated?',
            "tr": 'Cephenin kaç metrekaresi yalıtılsın?',
            "es": '¿Cuántos metros cuadrados de fachada hay que aislar?'},
        'Wie viele Quadratmeter Untersicht sind es ungefähr?': {
            "en": 'Roughly how many square metres of soffit are there?',
            "tr": 'Saçak altı yaklaşık kaç metrekare?',
            "es": '¿Cuántos metros cuadrados de alero hay aproximadamente?'},
        'Wie viele Quadratmeter Wand und Decke sind es ungefähr?': {
            "en": 'Roughly how many square metres of wall and ceiling are there?',
            "tr": 'Duvar ve tavan yaklaşık kaç metrekare?',
            "es": '¿Cuántos metros cuadrados de pared y techo hay aproximadamente?'},
        'Wie viele Quadratmeter sind es ungefähr?': {
            "en": 'Roughly how many square metres is it?',
            "tr": 'Yaklaşık kaç metrekare?',
            "es": '¿Cuántos metros cuadrados son aproximadamente?'},
        'Wie viele Türen sind es?': {
            "en": 'How many doors are there?',
            "tr": 'Kaç kapı var?',
            "es": '¿Cuántas puertas son?'},
        'Wo soll der Mikrozement hin?': {
            "en": 'Where should the microcement go?',
            "tr": 'Mikro çimento nereye uygulansın?',
            "es": '¿Dónde va el microcemento?'},
        'Woraus ist die Untersicht?': {
            "en": 'What is the soffit made of?',
            "tr": 'Saçak altı neden yapılmış?',
            "es": '¿De qué es el alero?'},
    },
    "OPTIONS": {
        '2K-Epoxid-Beschichtung': {
            "en": 'Two-component epoxy coating',
            "tr": 'İki bileşenli epoksi kaplama',
            "es": 'Revestimiento epoxi bicomponente'},
        'Alte Fliesen, fest': {
            "en": 'Old tiles, firmly fixed',
            "tr": 'Eski fayanslar, sağlam',
            "es": 'Azulejos antiguos, firmes'},
        'Alter Dickschicht- oder Lackanstrich muss herunter': {
            "en": 'Old thick-film or gloss coat has to come off',
            "tr": 'Eski kalın tabaka veya vernik boya sökülmeli',
            "es": 'Hay que quitar la capa gruesa o la laca antigua'},
        'Bad oder Dusche (Nassbereich)': {
            "en": 'Bathroom or shower (wet area)',
            "tr": 'Banyo veya duş (ıslak alan)',
            "es": 'Baño o ducha (zona húmeda)'},
        'Betonfarbe, zwei Anstriche': {
            "en": 'Concrete paint, two coats',
            "tr": 'Beton boyası, iki kat',
            "es": 'Pintura para hormigón, dos manos'},
        'Design- oder Fototapete': {
            "en": 'Designer or photo wallpaper',
            "tr": 'Tasarım veya fotoğraflı duvar kağıdı',
            "es": 'Papel pintado de diseño o fotográfico'},
        'Dickschichtlasur oder deckend': {
            "en": 'Thick-film stain or opaque',
            "tr": 'Kalın tabaka vernik veya örtücü boya',
            "es": 'Lasur de capa gruesa u opaca'},
        'Dispersions- oder Acrylfarbe': {
            "en": 'Emulsion or acrylic paint',
            "tr": 'Dispersiyon veya akrilik boya',
            "es": 'Pintura plástica o acrílica'},
        'Dispersionsfarbe (Standard)': {
            "en": 'Emulsion paint (standard)',
            "tr": 'Dispersiyon boya (standart)',
            "es": 'Pintura plástica (estándar)'},
        'Einzelne Putzabplatzungen': {
            "en": 'Individual patches of spalled render',
            "tr": 'Tek tük sıva dökülmeleri',
            "es": 'Desprendimientos aislados de revoque'},
        'Estrich, Beton oder Putz': {
            "en": 'Screed, concrete or plaster',
            "tr": 'Şap, beton veya sıva',
            "es": 'Solera, hormigón o revoque'},
        'Geländer, Gitter oder Tor': {
            "en": 'Railing, grille or gate',
            "tr": 'Korkuluk, parmaklık veya kapı',
            "es": 'Barandilla, reja o puerta'},
        'Gipskarton roh, Fugen noch offen': {
            "en": 'Bare plasterboard, joints still open',
            "tr": 'Ham alçıpan, derzler hâlâ açık',
            "es": 'Placa de yeso sin tratar, juntas aún abiertas'},
        'Glasfasertapete': {
            "en": 'Glass-fibre wallcovering',
            "tr": 'Cam elyaf duvar kağıdı',
            "es": 'Papel de fibra de vidrio'},
        'Großflächige Putzschäden': {
            "en": 'Extensive render damage',
            "tr": 'Geniş alanlı sıva hasarları',
            "es": 'Daños extensos en el revoque'},
        'Haarrisse': {
            "en": 'Hairline cracks',
            "tr": 'Kılcal çatlaklar',
            "es": 'Grietas capilares'},
        'Holzschalung, lasiert': {
            "en": 'Timber boarding, stained',
            "tr": 'Ahşap kaplama, vernikli',
            "es": 'Entablado de madera, con lasur'},
        'Kräftige, intensive Farbe': {
            "en": 'Strong, intense colour',
            "tr": 'Canlı, yoğun renk',
            "es": 'Color fuerte e intenso'},
        'Lasur (Dünnschicht)': {
            "en": 'Stain (thin film)',
            "tr": 'Vernik (ince tabaka)',
            "es": 'Lasur (capa fina)'},
        'Latexfarbe, abwaschbar': {
            "en": 'Latex paint, washable',
            "tr": 'Lateks boya, yıkanabilir',
            "es": 'Pintura de látex, lavable'},
        'Leichter Flugrost, Altlack fest': {
            "en": 'Light surface rust, old paint sound',
            "tr": 'Hafif yüzey pası, eski boya sağlam',
            "es": 'Óxido superficial leve, laca antigua firme'},
        'Metallzaun (Stab- oder Gitterzaun)': {
            "en": 'Metal fence (bar or mesh fence)',
            "tr": 'Metal çit (çubuk veya tel çit)',
            "es": 'Valla metálica (de barrotes o de malla)'},
        'Pastellfarbe': {
            "en": 'Pastel colour',
            "tr": 'Pastel renk',
            "es": 'Color pastel'},
        'Premium- oder Designfarbe': {
            "en": 'Premium or designer paint',
            "tr": 'Premium veya tasarım boya',
            "es": 'Pintura premium o de diseño'},
        'Raufaser': {
            "en": 'Woodchip',
            "tr": 'Talaşlı duvar kağıdı',
            "es": 'Papel gotelé'},
        'Raufaser-Vlies': {
            "en": 'Woodchip non-woven',
            "tr": 'Talaşlı dokumasız duvar kağıdı',
            "es": 'Gotelé de tejido no tejido'},
        'Silikatfarbe': {
            "en": 'Silicate paint',
            "tr": 'Silikat boya',
            "es": 'Pintura de silicato'},
        'Silikatfarbe, mineralisch': {
            "en": 'Silicate paint, mineral',
            "tr": 'Silikat boya, mineral',
            "es": 'Pintura de silicato, mineral'},
        'Silikonharzfarbe': {
            "en": 'Silicone resin paint',
            "tr": 'Silikon reçineli boya',
            "es": 'Pintura de resina de silicona'},
        'Stark verrostet oder Lack blättert': {
            "en": 'Heavily rusted or paint flaking',
            "tr": 'Çok paslı veya boya dökülüyor',
            "es": 'Muy oxidado o la laca se descascarilla'},
        'Terrassendielen aus Holz (nicht WPC)': {
            "en": 'Timber decking boards (not WPC)',
            "tr": 'Ahşap teras döşemesi (WPC değil)',
            "es": 'Tarima de madera para terraza (no WPC)'},
        'Verputzt oder Beton, Fassadenfarbe': {
            "en": 'Rendered or concrete, facade paint',
            "tr": 'Sıvalı veya beton, cephe boyası',
            "es": 'Revocado u hormigón, pintura de fachada'},
        'Vlies- oder Mustertapete': {
            "en": 'Non-woven or patterned wallpaper',
            "tr": 'Dokumasız veya desenli duvar kağıdı',
            "es": 'Papel no tejido o con dibujo'},
        'Vliestapete uni': {
            "en": 'Plain non-woven wallpaper',
            "tr": 'Düz dokumasız duvar kağıdı',
            "es": 'Papel no tejido liso'},
        'Weiß': {
            "en": 'White',
            "tr": 'Beyaz',
            "es": 'Blanco'},
        'Ist schon vorhanden': {
            "en": 'It is already there',
            "tr": 'Zaten mevcut',
            "es": 'Ya está montado'},
        'Ja, bitte mitbringen': {
            "en": 'Yes, please bring one',
            "tr": 'Evet, lütfen getirin',
            "es": 'Sí, por favor tráiganlo'},
        'Nein, eine Leiter reicht': {
            "en": 'No, a ladder is enough',
            "tr": 'Hayır, merdiven yeterli',
            "es": 'No, basta con una escalera'},
    },
    "QUOTE_LINES": {
        'Alten Anstrich abschleifen bzw. abbeizen': {
            "en": 'Sand or strip the old coating',
            "tr": 'Eski boyayı zımparalama veya sökme',
            "es": 'Lijar o decapar la pintura antigua'},
        'Armierungsgewebe einbetten': {
            "en": 'Embed reinforcing mesh',
            "tr": 'Donatı filesini gömme',
            "es": 'Embeber la malla de refuerzo'},
        'Boden reinigen und entfetten': {
            "en": 'Clean and degrease the floor',
            "tr": 'Zemini temizleme ve yağdan arındırma',
            "es": 'Limpiar y desengrasar el suelo'},
        'Fassade und Boden abdecken': {
            "en": 'Cover the facade and ground',
            "tr": 'Cepheyi ve zemini örtme',
            "es": 'Cubrir la fachada y el suelo'},
        'Fassadengerüst abbauen': {
            "en": 'Dismantle the facade scaffold',
            "tr": 'Cephe iskelesini sökme',
            "es": 'Desmontar el andamio de fachada'},
        'Fassadengerüst aufbauen': {
            "en": 'Erect the facade scaffold',
            "tr": 'Cephe iskelesini kurma',
            "es": 'Montar el andamio de fachada'},
        'Fensterrahmen innen streichen': {
            "en": 'Paint window frames inside',
            "tr": 'Pencere çerçevelerini içten boyama',
            "es": 'Pintar los marcos de las ventanas por dentro'},
        'Gerüst An- und Abtransport': {
            "en": 'Scaffold delivery and collection',
            "tr": 'İskele getirme ve götürme',
            "es": 'Transporte de ida y vuelta del andamio'},
        'Grundierung und Haftbrücke': {
            "en": 'Primer and bonding coat',
            "tr": 'Astar ve yapışma köprüsü',
            "es": 'Imprimación y puente de adherencia'},
        'Grundierung, Mikrozement und Versiegelung': {
            "en": 'Primer, microcement and sealer',
            "tr": 'Astar, mikro çimento ve son kat koruyucu',
            "es": 'Imprimación, microcemento y sellador'},
        'Haarrisse füllen und überarbeiten': {
            "en": 'Fill and make good hairline cracks',
            "tr": 'Kılcal çatlakları doldurma ve düzeltme',
            "es": 'Rellenar y repasar las grietas capilares'},
        'Handlauf schleifen und lackieren': {
            "en": 'Sand and lacquer the handrail',
            "tr": 'Tırabzanı zımparalama ve boyama',
            "es": 'Lijar y lacar el pasamanos'},
        'Holzlasur bzw. Fassadenfarbe': {
            "en": 'Wood stain or facade paint',
            "tr": 'Ahşap verniği veya cephe boyası',
            "es": 'Lasur para madera o pintura de fachada'},
        'Innentüren mit Zarge lackieren': {
            "en": 'Lacquer interior doors with frames',
            "tr": 'İç kapıları kasalarıyla boyama',
            "es": 'Lacar puertas interiores con marco'},
        'Metallschutzlack': {
            "en": 'Metal protective paint',
            "tr": 'Metal koruma boyası',
            "es": 'Laca protectora para metal'},
        'Mikrozement in 2-3 Lagen mit Zwischenschliff': {
            "en": 'Microcement in 2-3 layers with sanding between coats',
            "tr": 'Ara zımparalı 2-3 kat mikro çimento',
            "es": 'Microcemento en 2-3 capas con lijado intermedio'},
        'Plattenstöße bandagieren und spachteln (Q2)': {
            "en": 'Tape and fill board joints (Q2)',
            "tr": 'Levha derzlerini bantlama ve macunlama (Q2)',
            "es": 'Encintar y emplastecer las juntas de las placas (Q2)'},
        'Putzabplatzungen ausbessern': {
            "en": 'Repair spalled render',
            "tr": 'Dökülen sıvayı onarma',
            "es": 'Reparar el revoque desprendido'},
        'Reinigen und anschleifen': {
            "en": 'Clean and key the surface',
            "tr": 'Temizleme ve hafif zımparalama',
            "es": 'Limpiar y lijar ligeramente'},
        'Rostschutzgrundierung': {
            "en": 'Anti-rust primer',
            "tr": 'Pas önleyici astar',
            "es": 'Imprimación antioxidante'},
        'Sockelstreifen Latexfarbe': {
            "en": 'Latex paint dado strip',
            "tr": 'Lateks boya süpürgelik şeridi',
            "es": 'Zócalo en pintura de látex'},
        'Stufen, Podeste und Geländer abdecken': {
            "en": 'Cover steps, landings and railings',
            "tr": 'Basamakları, sahanlıkları ve korkulukları örtme',
            "es": 'Cubrir peldaños, rellanos y barandillas'},
        'Terrassen- bzw. Hartöl': {
            "en": 'Decking or hard-wax oil',
            "tr": 'Teras yağı veya sert yağ',
            "es": 'Aceite para terrazas o aceite duro'},
        'Terrassendielen maschinell schleifen': {
            "en": 'Machine-sand the decking boards',
            "tr": 'Teras döşemesini makineyle zımparalama',
            "es": 'Lijar la tarima a máquina'},
        'Umgebung abdecken und abkleben': {
            "en": 'Cover and mask the surroundings',
            "tr": 'Çevreyi örtme ve bantlama',
            "es": 'Cubrir y enmascarar el entorno'},
        'Versiegelung, zwei Gänge': {
            "en": 'Sealer, two coats',
            "tr": 'Son kat koruyucu, iki kat',
            "es": 'Sellador, dos manos'},
        'Wohnungstür außen lackieren': {
            "en": 'Lacquer the flat door outside',
            "tr": 'Daire kapısını dıştan boyama',
            "es": 'Lacar la puerta del piso por fuera'},
        'Wände und Untersichten, zwei Anstriche': {
            "en": 'Walls and soffits, two coats',
            "tr": 'Duvarlar ve alt yüzeyler, iki kat',
            "es": 'Paredes y techos inferiores, dos manos'},
        'Zwei Anstriche über Kopf': {
            "en": 'Two coats overhead',
            "tr": 'Baş üstü iki kat boya',
            "es": 'Dos manos por encima de la cabeza'},
        'Zweimal Hartöl auftragen': {
            "en": 'Apply hard-wax oil twice',
            "tr": 'İki kat sert yağ uygulama',
            "es": 'Aplicar aceite duro dos veces'},
        'Zweimal lackieren': {
            "en": 'Lacquer twice',
            "tr": 'İki kat boyama',
            "es": 'Lacar dos veces'},
    },
    "NOTES": {
        'Die Holzterrasse regelmäßig schleifen und ölen lassen.': {
            "en": 'Have the wooden terrace sanded and oiled regularly.',
            "tr": 'Ahşap terası düzenli olarak zımparalatıp yağlatın.',
            "es": 'Lijar y aceitar la terraza de madera con regularidad.'},
        'Alte Fliesen müssen fest sitzen. Das Befestigen oder Entfernen loser Fliesen ist nicht enthalten.': {
            "en": 'Old tiles must be firmly fixed. Fixing or removing loose tiles is not included.',
            "tr": 'Eski fayanslar sağlam oturmalıdır. Gevşek fayansların sabitlenmesi veya sökülmesi dahil değildir.',
            "es": 'Los azulejos antiguos deben estar firmes. Fijar o retirar azulejos sueltos no está incluido.'},
        'Das Ausbessern einzelner Putzabplatzungen ist für die angegebene Fläche enthalten. Weitere Schadstellen werden nach Aufmaß abgerechnet.': {
            "en": 'Repairing individual patches of spalled render is included for the area stated. Further damaged areas are charged as measured.',
            "tr": 'Tek tük sıva dökülmelerinin onarımı belirtilen alan için dahildir. Diğer hasarlı yerler ölçüme göre faturalanır.',
            "es": 'La reparación de desprendimientos aislados de revoque está incluida para la superficie indicada. Otras zonas dañadas se facturan según medición.'},
        'Das Füllen von Haarrissen ist enthalten. Putzabplatzungen und breitere Risse sind nicht enthalten und werden nach Aufmaß gesondert angeboten.': {
            "en": 'Filling hairline cracks is included. Spalled render and wider cracks are not included and are quoted separately after measuring.',
            "tr": 'Kılcal çatlakların doldurulması dahildir. Sıva dökülmeleri ve daha geniş çatlaklar dahil değildir ve ölçüm sonrası ayrıca teklif edilir.',
            "es": 'El relleno de grietas capilares está incluido. Los desprendimientos de revoque y las grietas más anchas no están incluidos y se presupuestan aparte tras medir.'},
        'Das Treppenhaus bleibt während der Arbeiten begehbar; Stufen und Podeste werden abgedeckt. Die Bewohner sind vorab von der Hausverwaltung zu informieren.': {
            "en": 'The stairwell stays usable during the work; steps and landings are covered. The property management is to inform the residents in advance.',
            "tr": 'Merdiven boşluğu çalışmalar sırasında kullanılabilir kalır; basamaklar ve sahanlıklar örtülür. Sakinler önceden bina yönetimi tarafından bilgilendirilmelidir.',
            "es": 'La escalera sigue siendo transitable durante los trabajos; los peldaños y rellanos se cubren. La administración de la finca debe informar antes a los vecinos.'},
        'Großflächige Putzschäden müssen vor dem Anstrich saniert werden. Die Putzsanierung ist nicht enthalten und wird nach Besichtigung gesondert angeboten.': {
            "en": 'Extensive render damage must be repaired before painting. The render repair is not included and is quoted separately after a site visit.',
            "tr": 'Geniş alanlı sıva hasarları boyamadan önce onarılmalıdır. Sıva onarımı dahil değildir ve yerinde inceleme sonrası ayrıca teklif edilir.',
            "es": 'Los daños extensos en el revoque deben repararse antes de pintar. La reparación del revoque no está incluida y se presupuesta aparte tras una visita.'},
        'Silikatfarbe haftet nur auf mineralischem Untergrund wie Kalk-, Zement- oder Silikatputz. Auf Dispersionsanstrichen ist vorher eine Probefläche anzulegen.': {
            "en": 'Silicate paint only adheres to mineral substrates such as lime, cement or silicate render. On emulsion coatings a test area must be made first.',
            "tr": 'Silikat boya yalnızca kireç, çimento veya silikat sıva gibi mineral zeminlere tutunur. Dispersiyon boyalı yüzeylerde önce bir deneme alanı yapılmalıdır.',
            "es": 'La pintura de silicato solo se adhiere a soportes minerales como revoque de cal, cemento o silicato. Sobre pintura plástica hay que hacer antes una prueba.'},
        'Stuckprofile und Rosetten sind nicht im Flächenpreis enthalten. Sie werden nach Besichtigung gesondert angeboten.': {
            "en": 'Stucco mouldings and ceiling roses are not included in the price per square metre. They are quoted separately after a site visit.',
            "tr": 'Alçı profiller ve rozetler metrekare fiyatına dahil değildir. Yerinde inceleme sonrası ayrıca teklif edilir.',
            "es": 'Las molduras de estuco y los rosetones no están incluidos en el precio por metro cuadrado. Se presupuestan aparte tras una visita.'},
    },
}
for _name, _rows in _MALER_WAVE_E_P06.items():
    _table = globals()[_name]
    assert not set(_rows) & set(_table), "Wave E P06 row duplicates an existing row"
    _table.update(_rows)
# ── end Wave E P06 ──


# ── Wave E P07-data-boden-fliesen: new floor jobs, the covering, doors, patterns ──
_WAVE_E_P07: dict[str, dict[str, dict[str, str]]] = {
    "JOB_TITLES": {
        'Balkon sanieren (Abdichtung und Belag)': {
            "en": 'Balcony renovation (waterproofing and surface)',
            "tr": 'Balkon yenileme (yalıtım ve kaplama)',
            "es": 'Renovar balcón (impermeabilización y pavimento)'},
        'Estrich verlegen (Zementestrich)': {
            "en": 'Lay screed (cement screed)',
            "tr": 'Şap dökme (çimento şap)',
            "es": 'Colocar solera (solera de cemento)'},
        'Holztreppe renovieren': {
            "en": 'Renovate a wooden staircase',
            "tr": 'Ahşap merdiven yenileme',
            "es": 'Renovar escalera de madera'},
        'Linoleum verlegen': {
            "en": 'Lay linoleum',
            "tr": 'Linolyum döşeme',
            "es": 'Colocar linóleo'},
        'Natursteinboden verlegen': {
            "en": 'Lay a natural stone floor',
            "tr": 'Doğal taş zemin döşeme',
            "es": 'Colocar suelo de piedra natural'},
        'Parkett auffrischen (ohne Schleifen)': {
            "en": 'Refresh parquet (without sanding)',
            "tr": 'Parke tazeleme (zımparasız)',
            "es": 'Renovar parqué (sin lijar)'},
        'Sesselleisten montieren (Holz oder MDF)': {
            "en": 'Fit skirting boards (wood or MDF)',
            "tr": 'Süpürgelik montajı (ahşap veya MDF)',
            "es": 'Montar rodapiés (madera o MDF)'},
        'Sockelleisten montieren (Holz oder MDF)': {
            "en": 'Fit skirting boards (wood or MDF)',
            "tr": 'Süpürgelik montajı (ahşap veya MDF)',
            "es": 'Montar rodapiés (madera o MDF)'},
    },
    "QUESTIONS": {
        'Abdichtung': {
            "en": 'Waterproofing',
            "tr": 'Su yalıtımı',
            "es": 'Impermeabilización'},
        'Alte Leisten entfernen': {
            "en": 'Remove old skirting',
            "tr": 'Eski süpürgelikleri sökme',
            "es": 'Retirar rodapiés antiguos'},
        'Alten Belag (Teppich, PVC) entfernen': {
            "en": 'Remove old covering (carpet, PVC)',
            "tr": 'Eski kaplamayı (halı, PVC) sökme',
            "es": 'Retirar revestimiento antiguo (moqueta, PVC)'},
        'Alten Belag entfernen': {
            "en": 'Remove old surface',
            "tr": 'Eski kaplamayı sökme',
            "es": 'Retirar pavimento antiguo'},
        'Anzahl Türblätter zum Kürzen': {
            "en": 'Number of door leaves to shorten',
            "tr": 'Kısaltılacak kapı kanadı sayısı',
            "es": 'Número de hojas de puerta a recortar'},
        'Auf Fußbodenheizung (Fließmittel)': {
            "en": 'On underfloor heating (plasticiser)',
            "tr": 'Yerden ısıtma üzerine (akışkanlaştırıcı)',
            "es": 'Sobre suelo radiante (plastificante)'},
        'Ausschnitte für Heizungsrohre': {
            "en": 'Cut-outs for heating pipes',
            "tr": 'Kalorifer boruları için kesimler',
            "es": 'Recortes para tubos de calefacción'},
        'Belagqualität, wenn der Betrieb liefert': {
            "en": 'Covering quality, if the business supplies it',
            "tr": 'Kaplama kalitesi (firma tedarik ederse)',
            "es": 'Calidad del revestimiento, si lo suministra la empresa'},
        'Betonuntergrund ausbessern': {
            "en": 'Repair the concrete base',
            "tr": 'Beton zemini onarma',
            "es": 'Reparar la base de hormigón'},
        'Bewehrung einlegen': {
            "en": 'Lay reinforcement',
            "tr": 'Donatı yerleştirme',
            "es": 'Colocar armadura'},
        'Dämmung darunter': {
            "en": 'Insulation underneath',
            "tr": 'Altına yalıtım',
            "es": 'Aislamiento debajo'},
        'Estrichart': {
            "en": 'Type of screed',
            "tr": 'Şap türü',
            "es": 'Tipo de solera'},
        'Im Bad oder in der Dusche (Abdichtung)': {
            "en": 'In the bathroom or shower (waterproofing)',
            "tr": 'Banyoda veya duşta (su yalıtımı)',
            "es": 'En el baño o la ducha (impermeabilización)'},
        'Kantenprofile setzen': {
            "en": 'Fit nosing profiles',
            "tr": 'Kenar profilleri takma',
            "es": 'Colocar perfiles de canto'},
        'Leisten werden beigestellt': {
            "en": 'Skirting is supplied by the customer',
            "tr": 'Süpürgelikler müşteri tarafından sağlanır',
            "es": 'El cliente aporta los rodapiés'},
        'Neuer Belag': {
            "en": 'New surface',
            "tr": 'Yeni kaplama',
            "es": 'Nuevo pavimento'},
        'Oberfläche': {
            "en": 'Surface',
            "tr": 'Yüzey',
            "es": 'Superficie'},
        'Schnellestrich': {
            "en": 'Fast-drying screed',
            "tr": 'Hızlı kuruyan şap',
            "es": 'Solera de secado rápido'},
        'Was wird gemacht?': {
            "en": 'What is to be done?',
            "tr": 'Ne yapılacak?',
            "es": '¿Qué se va a hacer?'},
        'Übergangsprofile': {
            "en": 'Transition profiles',
            "tr": 'Geçiş profilleri',
            "es": 'Perfiles de transición'},
        'Bahnenware oder Klick-Linoleum?': {
            "en": 'Sheet linoleum or click linoleum?',
            "tr": 'Rulo linolyum mu, klik linolyum mu?',
            "es": '¿Linóleo en rollo o linóleo clic?'},
        'Besorgen Sie die Leisten selbst?': {
            "en": 'Will you get the skirting yourself?',
            "tr": 'Süpürgelikleri kendiniz mi alıyorsunuz?',
            "es": '¿Compra usted mismo los rodapiés?'},
        'Den Rohboden mit Leitungen oder Fußbodenheizung': {
            "en": 'The bare floor with pipes or underfloor heating',
            "tr": 'Borular veya yerden ısıtma ile ham zemin',
            "es": 'El suelo en bruto con tuberías o suelo radiante'},
        'Den ganzen Balkon': {
            "en": 'The whole balcony',
            "tr": 'Balkonun tamamı',
            "es": 'Todo el balcón'},
        'Die ganze Treppe von unten': {
            "en": 'The whole staircase from below',
            "tr": 'Merdivenin tamamı, aşağıdan',
            "es": 'Toda la escalera desde abajo'},
        'Eine Ecke mit den alten Leisten': {
            "en": 'A corner with the old skirting',
            "tr": 'Eski süpürgeliklerin olduğu bir köşe',
            "es": 'Una esquina con los rodapiés antiguos'},
        'Eine Stufe aus der Nähe': {
            "en": 'One step close up',
            "tr": 'Bir basamak yakından',
            "es": 'Un peldaño de cerca'},
        'Ist das Parkett geölt oder lackiert?': {
            "en": 'Is the parquet oiled or lacquered?',
            "tr": 'Parke yağlı mı, vernikli mi?',
            "es": '¿El parqué está aceitado o barnizado?'},
        'Ist der Beton unter dem Belag beschädigt?': {
            "en": 'Is the concrete under the surface damaged?',
            "tr": 'Kaplamanın altındaki beton hasarlı mı?',
            "es": '¿Está dañado el hormigón bajo el pavimento?'},
        'Ist die Treppe gerade oder gewendelt?': {
            "en": 'Is the staircase straight or winding?',
            "tr": 'Merdiven düz mü, döner mi?',
            "es": '¿La escalera es recta o de caracol?'},
        'Ist es im Bad oder in der Dusche?': {
            "en": 'Is it in the bathroom or the shower?',
            "tr": 'Banyoda mı, duşta mı?',
            "es": '¿Es en el baño o en la ducha?'},
        'Kommt der Estrich auf eine Fußbodenheizung?': {
            "en": 'Does the screed go over underfloor heating?',
            "tr": 'Şap yerden ısıtmanın üzerine mi dökülecek?',
            "es": '¿La solera va sobre suelo radiante?'},
        'Müssen alte Leisten entfernt werden?': {
            "en": 'Does old skirting have to be removed?',
            "tr": 'Eski süpürgelikler sökülmeli mi?',
            "es": '¿Hay que retirar rodapiés antiguos?'},
        'Schäden am Belag oder an der Unterseite': {
            "en": 'Damage to the surface or the underside',
            "tr": 'Kaplamada veya alt yüzde hasarlar',
            "es": 'Daños en el pavimento o en la parte inferior'},
        'Soll darunter gedämmt werden?': {
            "en": 'Should insulation go underneath?',
            "tr": 'Altına yalıtım yapılsın mı?',
            "es": '¿Se debe aislar por debajo?'},
        'Was soll mit der Treppe passieren?': {
            "en": 'What should be done with the staircase?',
            "tr": 'Merdivene ne yapılsın?',
            "es": '¿Qué se debe hacer con la escalera?'},
        'Welcher Belag soll auf den Balkon?': {
            "en": 'Which surface should go on the balcony?',
            "tr": 'Balkona hangi kaplama yapılsın?',
            "es": '¿Qué pavimento debe ir en el balcón?'},
        'Wie groß ist der Balkon (m²)?': {
            "en": 'How large is the balcony (m²)?',
            "tr": 'Balkon ne kadar büyük (m²)?',
            "es": '¿Qué tamaño tiene el balcón (m²)?'},
        'Wie viele Meter Sockelleiste sind es ungefähr?': {
            "en": 'Roughly how many metres of skirting?',
            "tr": 'Yaklaşık kaç metre süpürgelik?',
            "es": '¿Cuántos metros de rodapié hay aproximadamente?'},
        'Wie viele Quadratmeter Estrich sind es ungefähr?': {
            "en": 'Roughly how many square metres of screed?',
            "tr": 'Yaklaşık kaç metrekare şap?',
            "es": '¿Cuántos metros cuadrados de solera hay aproximadamente?'},
        'Wie viele Stufen hat die Treppe?': {
            "en": 'How many steps does the staircase have?',
            "tr": 'Merdivenin kaç basamağı var?',
            "es": '¿Cuántos peldaños tiene la escalera?'},
    },
    "OPTIONS": {
        '6 bis 7 cm': {
            "en": '6 to 7 cm',
            "tr": '6 ila 7 cm',
            "es": 'De 6 a 7 cm'},
        '8 bis 10 cm': {
            "en": '8 to 10 cm',
            "tr": '8 ila 10 cm',
            "es": 'De 8 a 10 cm'},
        'Abschleifen und neu lackieren oder ölen': {
            "en": 'Sand and re-lacquer or oil',
            "tr": 'Zımparalayıp yeniden verniklemek veya yağlamak',
            "es": 'Lijar y volver a barnizar o aceitar'},
        'Bahnenware, verklebt': {
            "en": 'Sheet material, bonded',
            "tr": 'Rulo malzeme, yapıştırmalı',
            "es": 'En rollo, encolado'},
        'Bitumenbahn': {
            "en": 'Bitumen membrane',
            "tr": 'Bitümlü membran',
            "es": 'Lámina bituminosa'},
        'Bordüre oder anderes Muster': {
            "en": 'Border or other pattern',
            "tr": 'Bordür veya başka desen',
            "es": 'Cenefa u otro diseño'},
        'Dichtschlämme': {
            "en": 'Sealing slurry',
            "tr": 'Yalıtım harcı',
            "es": 'Mortero impermeabilizante'},
        'Eiche': {
            "en": 'Oak',
            "tr": 'Meşe',
            "es": 'Roble'},
        'Feinsteinzeug': {
            "en": 'Porcelain stoneware',
            "tr": 'Porselen karo',
            "es": 'Gres porcelánico'},
        'Feinsteinzeug bis 60x60': {
            "en": 'Porcelain stoneware up to 60x60',
            "tr": "60x60'a kadar porselen karo",
            "es": 'Gres porcelánico hasta 60x60'},
        'Fichte oder Kiefer': {
            "en": 'Spruce or pine',
            "tr": 'Ladin veya çam',
            "es": 'Abeto o pino'},
        'Fischgrät': {
            "en": 'Herringbone',
            "tr": 'Balık sırtı',
            "es": 'Espiga'},
        'Fließestrich (CAF)': {
            "en": 'Flowing screed (CAF)',
            "tr": 'Akışkan şap (CAF)',
            "es": 'Solera autonivelante (CAF)'},
        'Flüssigbeschichtung': {
            "en": 'Liquid coating',
            "tr": 'Sıvı kaplama',
            "es": 'Revestimiento líquido'},
        'Flüssigkunststoff (PU/PMMA)': {
            "en": 'Liquid plastic (PU/PMMA)',
            "tr": 'Sıvı plastik (PU/PMMA)',
            "es": 'Plástico líquido (PU/PMMA)'},
        'Genagelt oder geschraubt': {
            "en": 'Nailed or screwed',
            "tr": 'Çivili veya vidalı',
            "es": 'Clavado o atornillado'},
        'Gewendelt': {
            "en": 'Winding',
            "tr": 'Döner',
            "es": 'De caracol'},
        'Geölt oder gewachst': {
            "en": 'Oiled or waxed',
            "tr": 'Yağlı veya cilalı',
            "es": 'Aceitado o encerado'},
        'Granit, Travertin oder Kalkstein': {
            "en": 'Granite, travertine or limestone',
            "tr": 'Granit, traverten veya kireçtaşı',
            "es": 'Granito, travertino o piedra caliza'},
        'Halbverband oder Läuferverband': {
            "en": 'Half bond or running bond',
            "tr": 'Yarım şaşırtma veya koşu şaşırtması',
            "es": 'Trabado a medias o a soga'},
        'Keramik, Standardformat': {
            "en": 'Ceramic, standard size',
            "tr": 'Seramik, standart ebat',
            "es": 'Cerámica, formato estándar'},
        'Klick-Linoleum': {
            "en": 'Click linoleum',
            "tr": 'Klik linolyum',
            "es": 'Linóleo clic'},
        'LVT, Designvinyl': {
            "en": 'LVT, design vinyl',
            "tr": 'LVT, dekoratif vinil',
            "es": 'LVT, vinilo de diseño'},
        'Lackiert': {
            "en": 'Lacquered',
            "tr": 'Vernikli',
            "es": 'Barnizado'},
        'Marmor': {
            "en": 'Marble',
            "tr": 'Mermer',
            "es": 'Mármol'},
        'Massivholz-Aufsatzstufen': {
            "en": 'Solid wood overlay steps',
            "tr": 'Masif ahşap kaplama basamaklar',
            "es": 'Peldaños superpuestos de madera maciza'},
        'Massivholzdielen, werden geschliffen': {
            "en": 'Solid wood planks, sanded',
            "tr": 'Masif ahşap tahtalar, zımparalanır',
            "es": 'Tablas de madera maciza, se lijan'},
        'NK 21/22, Wohnen leicht': {
            "en": 'Class 21/22, light domestic',
            "tr": 'Sınıf 21/22, hafif konut',
            "es": 'Clase 21/22, uso doméstico ligero'},
        'NK 23, Wohnen stark': {
            "en": 'Class 23, heavy domestic',
            "tr": 'Sınıf 23, yoğun konut',
            "es": 'Clase 23, uso doméstico intenso'},
        'NK 31, Gewerbe leicht': {
            "en": 'Class 31, light commercial',
            "tr": 'Sınıf 31, hafif ticari',
            "es": 'Clase 31, uso comercial ligero'},
        'NK 32, Gewerbe normal': {
            "en": 'Class 32, general commercial',
            "tr": 'Sınıf 32, normal ticari',
            "es": 'Clase 32, uso comercial normal'},
        'NK 33, Gewerbe stark': {
            "en": 'Class 33, heavy commercial',
            "tr": 'Sınıf 33, yoğun ticari',
            "es": 'Clase 33, uso comercial intenso'},
        'Renovierungsstufen (Laminat oder Vinyl) aufsetzen': {
            "en": 'Fit renovation steps (laminate or vinyl)',
            "tr": 'Yenileme basamakları takma (laminat veya vinil)',
            "es": 'Colocar peldaños de renovación (laminado o vinilo)'},
        'Rollenware': {
            "en": 'Sheet vinyl',
            "tr": 'Rulo vinil',
            "es": 'Vinilo en rollo'},
        'Römischer Verband': {
            "en": 'Roman (multi-format) pattern',
            "tr": 'Roma deseni (çok ebatlı)',
            "es": 'Aparejo romano (varios formatos)'},
        'SPC, Rigid-Klick': {
            "en": 'SPC, rigid click',
            "tr": 'SPC, sert klik',
            "es": 'SPC, clic rígido'},
        'Teilweise möbliert': {
            "en": 'Partly furnished',
            "tr": 'Kısmen eşyalı',
            "es": 'Parcialmente amueblado'},
        'Trittschalldämmung': {
            "en": 'Impact sound insulation',
            "tr": 'Darbe sesi yalıtımı',
            "es": 'Aislamiento acústico contra impactos'},
        'WPC-Dielen': {
            "en": 'WPC decking',
            "tr": 'WPC deck tahtası',
            "es": 'Tarima de WPC'},
        'Wärmedämmung': {
            "en": 'Thermal insulation',
            "tr": 'Isı yalıtımı',
            "es": 'Aislamiento térmico'},
        'Zementestrich (CT)': {
            "en": 'Cement screed (CT)',
            "tr": 'Çimento şap (CT)',
            "es": 'Solera de cemento (CT)'},
    },
    "QUOTE_LINES": {
        'Abdichtung mit Anschlüssen': {
            "en": 'Waterproofing with junctions',
            "tr": 'Bağlantılarla birlikte su yalıtımı',
            "es": 'Impermeabilización con encuentros'},
        'Alte Sesselleisten demontieren': {
            "en": 'Remove old skirting boards',
            "tr": 'Eski süpürgelikleri sökme',
            "es": 'Desmontar rodapiés antiguos'},
        'Alte Sockelleisten demontieren': {
            "en": 'Remove old skirting boards',
            "tr": 'Eski süpürgelikleri sökme',
            "es": 'Desmontar rodapiés antiguos'},
        'Alten Belag entfernen und entsorgen': {
            "en": 'Remove and dispose of old surface',
            "tr": 'Eski kaplamayı söküp bertaraf etme',
            "es": 'Retirar y desechar el pavimento antiguo'},
        'Alten Belag von den Stufen entfernen': {
            "en": 'Remove old covering from the steps',
            "tr": 'Basamaklardan eski kaplamayı sökme',
            "es": 'Retirar el revestimiento antiguo de los peldaños'},
        'Ausschnitt für Heizungsrohr': {
            "en": 'Cut-out for heating pipe',
            "tr": 'Kalorifer borusu için kesim',
            "es": 'Recorte para tubo de calefacción'},
        'Bewehrungsmatten einlegen': {
            "en": 'Lay reinforcement mesh',
            "tr": 'Donatı hasırı yerleştirme',
            "es": 'Colocar mallazo de armadura'},
        'Entwässerung, Rinne oder Tropfkante': {
            "en": 'Drainage, gutter or drip edge',
            "tr": 'Drenaj, oluk veya damlalık',
            "es": 'Desagüe, canalón o goterón'},
        'Estrich einbringen, verdichten und abziehen': {
            "en": 'Place, compact and screed off',
            "tr": 'Şabı dökme, sıkıştırma ve mastarlama',
            "es": 'Verter, compactar y reglear la solera'},
        'Estrichzusatz für Fußbodenheizung': {
            "en": 'Screed additive for underfloor heating',
            "tr": 'Yerden ısıtma için şap katkısı',
            "es": 'Aditivo de solera para suelo radiante'},
        'Feinsteinzeug frostsicher verlegen inkl. Material': {
            "en": 'Lay frost-proof porcelain stoneware incl. material',
            "tr": 'Dona dayanıklı porselen karo döşeme, malzeme dahil',
            "es": 'Colocar gres porcelánico resistente a heladas, material incluido'},
        'Fliesen liefern': {
            "en": 'Supply tiles',
            "tr": 'Fayans tedariki',
            "es": 'Suministro de baldosas'},
        'Flüssigbeschichtung als Nutzschicht': {
            "en": 'Liquid coating as wearing layer',
            "tr": 'Kullanım katmanı olarak sıvı kaplama',
            "es": 'Revestimiento líquido como capa de uso'},
        'Großformatfliesen liefern': {
            "en": 'Supply large-format tiles',
            "tr": 'Büyük ebat fayans tedariki',
            "es": 'Suministro de baldosas de gran formato'},
        'Grundieren': {
            "en": 'Prime',
            "tr": 'Astar',
            "es": 'Imprimar'},
        'Grundreinigung': {
            "en": 'Deep cleaning',
            "tr": 'Temel temizlik',
            "es": 'Limpieza a fondo'},
        'Laminat liefern': {
            "en": 'Supply laminate',
            "tr": 'Laminat tedariki',
            "es": 'Suministro de laminado'},
        'Linoleum liefern': {
            "en": 'Supply linoleum',
            "tr": 'Linolyum tedariki',
            "es": 'Suministro de linóleo'},
        'Linoleum zuschneiden und verlegen': {
            "en": 'Cut and lay linoleum',
            "tr": 'Linolyum kesme ve döşeme',
            "es": 'Cortar y colocar linóleo'},
        'Linoleumkleber': {
            "en": 'Linoleum adhesive',
            "tr": 'Linolyum yapıştırıcısı',
            "es": 'Adhesivo para linóleo'},
        'Massivholz-Aufsatzstufe zuschneiden und aufsetzen': {
            "en": 'Cut and fit solid wood overlay step',
            "tr": 'Masif ahşap kaplama basamağı kesme ve takma',
            "es": 'Cortar y colocar peldaño superpuesto de madera maciza'},
        'Mehraufwand Epoxidharzfuge': {
            "en": 'Extra for epoxy grout',
            "tr": 'Epoksi derz için ek iş',
            "es": 'Suplemento por junta epoxi'},
        'Mosaik liefern': {
            "en": 'Supply mosaic',
            "tr": 'Mozaik tedariki',
            "es": 'Suministro de mosaico'},
        'Naturstein liefern': {
            "en": 'Supply natural stone',
            "tr": 'Doğal taş tedariki',
            "es": 'Suministro de piedra natural'},
        'Naturstein verlegen (Kombiverfahren)': {
            "en": 'Lay natural stone (buttering-floating)',
            "tr": 'Doğal taş döşeme (kombine yöntem)',
            "es": 'Colocar piedra natural (doble encolado)'},
        'Natursteinkleber und Fugenmasse': {
            "en": 'Natural stone adhesive and grout',
            "tr": 'Doğal taş yapıştırıcısı ve derz dolgusu',
            "es": 'Adhesivo para piedra natural y lechada'},
        'Nähte fräsen und verschweißen': {
            "en": 'Groove and weld seams',
            "tr": 'Ek yerlerini frezeleme ve kaynatma',
            "es": 'Fresar y soldar juntas'},
        'PE-Folie auslegen': {
            "en": 'Lay PE sheet',
            "tr": 'PE folyo serme',
            "es": 'Extender lámina de PE'},
        'Pad-Zwischenschliff': {
            "en": 'Intermediate pad sanding',
            "tr": 'Ped ile ara zımpara',
            "es": 'Lijado intermedio con disco'},
        'Parkett liefern': {
            "en": 'Supply parquet',
            "tr": 'Parke tedariki',
            "es": 'Suministro de parqué'},
        'Parkett schwimmend verlegen (Klick) mit Trittschall': {
            "en": 'Lay floating click parquet with underlay',
            "tr": 'Yüzer klik parke döşeme, ses yalıtımıyla',
            "es": 'Colocar parqué flotante (clic) con base acústica'},
        'Pflegemittel für Lack auftragen': {
            "en": 'Apply care product for lacquer',
            "tr": 'Vernik bakım ürünü sürme',
            "es": 'Aplicar producto de mantenimiento para barniz'},
        'Pflegeöl auftragen und einpolieren': {
            "en": 'Apply and buff care oil',
            "tr": 'Bakım yağı sürme ve parlatma',
            "es": 'Aplicar y pulir aceite de mantenimiento'},
        'Randdämmstreifen setzen': {
            "en": 'Fit edge insulation strips',
            "tr": 'Kenar yalıtım şeridi yerleştirme',
            "es": 'Colocar bandas perimetrales'},
        'Renovierungsstufe zuschneiden und aufsetzen': {
            "en": 'Cut and fit renovation step',
            "tr": 'Yenileme basamağı kesme ve takma',
            "es": 'Cortar y colocar peldaño de renovación'},
        'Schnellzement-Zuschlag': {
            "en": 'Fast-setting cement surcharge',
            "tr": 'Hızlı çimento farkı',
            "es": 'Suplemento por cemento rápido'},
        'Sesselleiste mit Ecken und Befestigung': {
            "en": 'Skirting board with corners and fixings',
            "tr": 'Köşe ve bağlantı elemanlarıyla süpürgelik',
            "es": 'Rodapié con esquinas y fijaciones'},
        'Sesselleisten zuschneiden und montieren': {
            "en": 'Cut and fit skirting boards',
            "tr": 'Süpürgelikleri kesme ve monte etme',
            "es": 'Cortar y montar rodapiés'},
        'Sockelleiste mit Ecken und Befestigung': {
            "en": 'Skirting board with corners and fixings',
            "tr": 'Köşe ve bağlantı elemanlarıyla süpürgelik',
            "es": 'Rodapié con esquinas y fijaciones'},
        'Sockelleisten zuschneiden und montieren': {
            "en": 'Cut and fit skirting boards',
            "tr": 'Süpürgelikleri kesme ve monte etme',
            "es": 'Cortar y montar rodapiés'},
        'Stufe abschleifen (3 Durchgänge)': {
            "en": 'Sand step (3 passes)',
            "tr": 'Basamak zımparalama (3 geçiş)',
            "es": 'Lijar peldaño (3 pasadas)'},
        'Türblatt kürzen': {
            "en": 'Shorten door leaf',
            "tr": 'Kapı kanadını kısaltma',
            "es": 'Recortar hoja de puerta'},
        'Vinyl liefern': {
            "en": 'Supply vinyl',
            "tr": 'Vinil tedariki',
            "es": 'Suministro de vinilo'},
        'WPC-Dielen auf Unterkonstruktion': {
            "en": 'WPC decking on substructure',
            "tr": 'Alt konstrüksiyon üzerine WPC deck',
            "es": 'Tarima de WPC sobre rastreles'},
        'Wandanschluss abdichten': {
            "en": 'Seal the wall junction',
            "tr": 'Duvar birleşimini yalıtma',
            "es": 'Impermeabilizar el encuentro con el muro'},
        'Wärmedämmung verlegen': {
            "en": 'Lay thermal insulation',
            "tr": 'Isı yalıtımı serme',
            "es": 'Colocar aislamiento térmico'},
        'Zweimal lackieren oder ölen': {
            "en": 'Lacquer or oil twice',
            "tr": 'İki kat vernik veya yağ',
            "es": 'Barnizar o aceitar dos veces'},
        'Übergangsprofil setzen': {
            "en": 'Fit transition profile',
            "tr": 'Geçiş profili takma',
            "es": 'Colocar perfil de transición'},
    },
    "NOTES": {
        'Das Kürzen der angegebenen Türblätter ist im Preis enthalten. Weitere Tischlerarbeiten (Zargen, Beschläge) sind nicht enthalten.': {
            "en": 'Shortening the stated door leaves is included in the price. Other joinery (frames, fittings) is not included.',
            "tr": 'Belirtilen kapı kanatlarının kısaltılması fiyata dahildir. Diğer marangozluk işleri (kasa, donanım) dahil değildir.',
            "es": 'El recorte de las hojas de puerta indicadas está incluido en el precio. Otros trabajos de carpintería (marcos, herrajes) no están incluidos.'},
        'Der Raum ist vor Arbeitsbeginn bauseits zu räumen. Möbelrücken ist nicht enthalten und wird bei Bedarf nach Aufwand verrechnet.': {
            "en": 'The customer is to clear the room before work starts. Moving furniture is not included and is charged as incurred if needed.',
            "tr": 'Oda, işe başlamadan önce müşteri tarafından boşaltılmalıdır. Mobilya taşıma dahil değildir; gerekirse harcanan emeğe göre faturalanır.',
            "es": 'El cliente debe vaciar la habitación antes de empezar. Mover muebles no está incluido y, si es necesario, se factura según el esfuerzo.'},
        'Eine Imprägnierung des Natursteins ist nicht enthalten und wird bei Bedarf gesondert angeboten.': {
            "en": 'Impregnating the natural stone is not included and is quoted separately if needed.',
            "tr": 'Doğal taşın emprenye edilmesi dahil değildir; gerekirse ayrıca teklif edilir.',
            "es": 'La impregnación de la piedra natural no está incluida y, si es necesaria, se presupuesta aparte.'},
        'Fliesen bzw. Bodenbelag sind in der gewählten Qualität samt Verschnitt im Preis enthalten, ebenso Verlegung und Verlegematerial (Kleber, Fuge, Dämmung).': {
            "en": 'Tiles or floor covering in the chosen quality, including offcuts, are included in the price, as are laying and laying materials (adhesive, grout, insulation).',
            "tr": 'Seçilen kalitede fayans veya zemin kaplaması fire dahil fiyata dahildir; döşeme ve döşeme malzemesi (yapıştırıcı, derz, yalıtım) de dahildir.',
            "es": 'Las baldosas o el revestimiento en la calidad elegida, con recortes, están incluidos en el precio, al igual que la colocación y el material de colocación (adhesivo, junta, aislamiento).'},
        'Genagelte oder geschraubte Verlegung setzt einen tragfähigen Holzuntergrund (Blindboden oder Lagerhölzer) voraus.': {
            "en": 'Nailed or screwed laying requires a load-bearing timber base (subfloor or battens).',
            "tr": 'Çivili veya vidalı döşeme, taşıyıcı bir ahşap zemin (kör döşeme veya kadronlar) gerektirir.',
            "es": 'La colocación clavada o atornillada requiere una base de madera resistente (contrapiso o rastreles).'},
        'Bitte räumen Sie den Raum vorher leer; Möbelrücken ist nicht im Preis.': {
            "en": 'Please clear the room beforehand; moving furniture is not in the price.',
            "tr": 'Lütfen odayı önceden boşaltın; mobilya taşıma fiyata dahil değildir.',
            "es": 'Por favor, vacíe la habitación antes; mover muebles no está en el precio.'},
        'Der Bodenbelag ist im Preis, samt Verlegen und Verlegematerial.': {
            "en": 'The floor covering is in the price, with laying and laying materials.',
            "tr": 'Zemin kaplaması, döşeme ve döşeme malzemesiyle birlikte fiyata dahildir.',
            "es": 'El revestimiento está en el precio, con la colocación y el material de colocación.'},
        'Den geschliffenen Boden später ohne Schleifen auffrischen.': {
            "en": 'Refresh the sanded floor later without sanding.',
            "tr": 'Zımparalanan zemini daha sonra zımparasız tazeleyin.',
            "es": 'Renovar más adelante el suelo lijado sin lijar.'},
        'Nach dem Abbruch neuen Estrich einbringen.': {
            "en": 'Lay new screed after the removal.',
            "tr": 'Söküm sonrası yeni şap dökün.',
            "es": 'Colocar solera nueva tras la demolición.'},
    },
}
for _name, _rows in _WAVE_E_P07.items():
    _table = globals()[_name]
    assert not set(_rows) & set(_table), "Wave E P07 row duplicates an existing row"
    _table.update(_rows)
# ── end Wave E P07 ──


# ── Wave E P08-data-sanitaer: the new Sanitär jobs (sanitaer_gold_a/_b.py) ──
_SANITAER_WAVE_E_P08: dict[str, dict[str, dict[str, str]]] = {
    "JOB_TITLES": {
        'Durchlauferhitzer tauschen': {
            "en": 'Replace instantaneous water heater',
            "tr": 'Ani su ısıtıcısını değiştirme',
            "es": 'Cambiar calentador instantáneo'},
        'Enthärtungsanlage einbauen': {
            "en": 'Install water softener',
            "tr": 'Su yumuşatma cihazı montajı',
            "es": 'Instalar descalcificador'},
        'Enthärtungsanlage warten': {
            "en": 'Service water softener',
            "tr": 'Su yumuşatma cihazı bakımı',
            "es": 'Mantenimiento del descalcificador'},
        'Hebeanlage einbauen oder tauschen': {
            "en": 'Install or replace sewage lifting unit',
            "tr": 'Atık su pompa istasyonu montajı veya değişimi',
            "es": 'Instalar o cambiar estación elevadora de aguas residuales'},
        'Hebeanlage warten': {
            "en": 'Service sewage lifting unit',
            "tr": 'Atık su pompa istasyonu bakımı',
            "es": 'Mantenimiento de la estación elevadora'},
        'Leckortung (Wärmebild, Tracergas, Akustik)': {
            "en": 'Leak detection (thermal imaging, tracer gas, acoustic)',
            "tr": 'Sızıntı tespiti (termal kamera, iz gazı, akustik)',
            "es": 'Localización de fugas (termografía, gas trazador, acústica)'},
        'Legionellenprüfung (Trinkwasseruntersuchung)': {
            "en": 'Legionella test (drinking water analysis)',
            "tr": 'Lejyonella testi (içme suyu analizi)',
            "es": 'Control de legionela (análisis de agua potable)'},
        'Rückstauklappe einbauen (Rückstausicherung)': {
            "en": 'Install backflow valve (backflow protection)',
            "tr": 'Geri tepme klapesi montajı (geri akış koruması)',
            "es": 'Instalar válvula antirretorno (protección contra reflujo)'},
        'Rückstausicherung warten': {
            "en": 'Service backflow protection',
            "tr": 'Geri akış korumasının bakımı',
            "es": 'Mantenimiento de la protección contra reflujo'},
        'Bidet montieren oder tauschen': {
            "en": 'Fit or replace bidet',
            "tr": 'Bide montajı veya değişimi',
            "es": 'Montar o cambiar bidé'},
        'Duschwanne tauschen': {
            "en": 'Replace shower tray',
            "tr": 'Duş teknesini değiştirme',
            "es": 'Cambiar plato de ducha'},
        'Eckventil tauschen': {
            "en": 'Replace angle valve',
            "tr": 'Ara musluğu değiştirme',
            "es": 'Cambiar llave de escuadra'},
        'Gäste-WC sanieren': {
            "en": 'Renovate guest toilet',
            "tr": 'Misafir tuvaletini yenileme',
            "es": 'Reformar aseo de invitados'},
        'Küchenspüle und Armatur anschließen': {
            "en": 'Fit kitchen sink and tap',
            "tr": 'Mutfak evyesi ve bataryası bağlantısı',
            "es": 'Instalar fregadero y grifo de cocina'},
        'Siphon tauschen': {
            "en": 'Replace trap',
            "tr": 'Sifonu değiştirme',
            "es": 'Cambiar sifón'},
        'Undichte Armatur reparieren': {
            "en": 'Repair leaking tap',
            "tr": 'Sızdıran bataryayı onarma',
            "es": 'Reparar grifo que gotea'},
    },
    "QUESTIONS": {
        'Alte Anlage ausbauen': {
            "en": 'Remove the old unit',
            "tr": 'Eski üniteyi sökme',
            "es": 'Desmontar la instalación antigua'},
        'Anzahl Probenahmestellen': {
            "en": 'Number of sampling points',
            "tr": 'Numune alma noktası sayısı',
            "es": 'Número de puntos de muestreo'},
        'Art der Anlage': {
            "en": 'Type of unit',
            "tr": 'Ünite türü',
            "es": 'Tipo de instalación'},
        'Art der Sicherung': {
            "en": 'Type of protection',
            "tr": 'Koruma türü',
            "es": 'Tipo de protección'},
        'Einbau in die Grundleitung, Boden muss geöffnet werden': {
            "en": 'Fitted into the main drain, floor must be opened',
            "tr": 'Ana kanal hattına montaj, zemin açılmalı',
            "es": 'Montaje en la tubería principal, hay que abrir el suelo'},
        'Gebäude': {
            "en": 'Building',
            "tr": 'Bina',
            "es": 'Edificio'},
        'Gerät': {
            "en": 'Appliance',
            "tr": 'Cihaz',
            "es": 'Aparato'},
        'Maßnahmenwert überschritten, Gefährdungsanalyse nötig': {
            "en": 'Action value exceeded, risk assessment needed',
            "tr": 'Önlem değeri aşıldı, risk analizi gerekli',
            "es": 'Valor de acción superado, hace falta un análisis de riesgos'},
        'Neuer Starkstromanschluss nötig (bisher kein Durchlauferhitzer)': {
            "en": 'New three-phase supply needed (no water heater there so far)',
            "tr": 'Yeni trifaze bağlantı gerekli (şimdiye kadar ani ısıtıcı yok)',
            "es": 'Hace falta una nueva toma trifásica (hasta ahora sin calentador)'},
        'Nutzung des Gebäudes': {
            "en": 'Use of the building',
            "tr": 'Binanın kullanımı',
            "es": 'Uso del edificio'},
        'Pumpenschacht außen neu setzen': {
            "en": 'Set a new pump chamber outside',
            "tr": 'Dışarıya yeni pompa bacası yerleştirme',
            "es": 'Colocar un pozo de bombeo nuevo en el exterior'},
        'Schriftlicher Bericht für die Versicherung': {
            "en": 'Written report for the insurer',
            "tr": 'Sigorta için yazılı rapor',
            "es": 'Informe escrito para el seguro'},
        'Wer liefert das Gerät?': {
            "en": 'Who supplies the appliance?',
            "tr": 'Cihazı kim temin ediyor?',
            "es": '¿Quién suministra el aparato?'},
        'Wer liefert die Anlage?': {
            "en": 'Who supplies the unit?',
            "tr": 'Üniteyi kim temin ediyor?',
            "es": '¿Quién suministra la instalación?'},
        'Brauchen Sie einen schriftlichen Bericht für die Versicherung?': {
            "en": 'Do you need a written report for your insurer?',
            "tr": 'Sigortanız için yazılı bir rapora ihtiyacınız var mı?',
            "es": '¿Necesita un informe escrito para su seguro?'},
        'Fehlt ein Kellerablauf, sodass der Boden geöffnet werden muss?': {
            "en": 'Is there no basement floor drain, so the floor has to be opened?',
            "tr": 'Bodrumda zemin süzgeci yok mu, yani zeminin açılması mı gerekiyor?',
            "es": '¿Falta un sumidero en el sótano, de modo que hay que abrir el suelo?'},
        'Haben Sie die Anlage schon gekauft?': {
            "en": 'Have you already bought the unit?',
            "tr": 'Üniteyi zaten satın aldınız mı?',
            "es": '¿Ya ha comprado la instalación?'},
        'Hängt dort heute noch kein Durchlauferhitzer?': {
            "en": 'Is there no instantaneous water heater there yet?',
            "tr": 'Orada henüz bir ani su ısıtıcısı yok mu?',
            "es": '¿Todavía no hay ningún calentador instantáneo allí?'},
        'In welchem Gebäude steht die Anlage?': {
            "en": 'What kind of building is the unit in?',
            "tr": 'Ünite hangi tür binada bulunuyor?',
            "es": '¿En qué tipo de edificio está la instalación?'},
        'Ist schon eine alte Hebeanlage da, die raus muss?': {
            "en": 'Is there an old lifting unit that has to come out?',
            "tr": 'Sökülmesi gereken eski bir pompa istasyonu var mı?',
            "es": '¿Hay una estación elevadora antigua que haya que retirar?'},
        'Kommt im Keller auch das Abwasser eines WCs an?': {
            "en": 'Does waste water from a toilet also reach the basement?',
            "tr": 'Bodruma bir tuvaletin atık suyu da geliyor mu?',
            "es": '¿Llegan al sótano también las aguas de un inodoro?'},
        'Soll die Anlage außen in einen Schacht?': {
            "en": 'Should the unit go into a chamber outside?',
            "tr": 'Ünite dışarıda bir bacaya mı yerleştirilmeli?',
            "es": '¿Debe ir la instalación en un pozo exterior?'},
        'Wann wurde die Anlage zuletzt gewartet?': {
            "en": 'When was the unit last serviced?',
            "tr": 'Ünitenin son bakımı ne zaman yapıldı?',
            "es": '¿Cuándo se hizo el último mantenimiento de la instalación?'},
        'Wann wurde die Rückstausicherung zuletzt gewartet?': {
            "en": 'When was the backflow protection last serviced?',
            "tr": 'Geri akış korumasının son bakımı ne zaman yapıldı?',
            "es": '¿Cuándo se hizo el último mantenimiento de la protección contra reflujo?'},
        'Was soll die Anlage abpumpen?': {
            "en": 'What should the unit pump away?',
            "tr": 'Ünite neyi pompalamalı?',
            "es": '¿Qué debe bombear la instalación?'},
        'Wie viele Abläufe sollen gesichert werden?': {
            "en": 'How many drains should be protected?',
            "tr": 'Kaç gider korunmalı?',
            "es": '¿Cuántos desagües hay que proteger?'},
        'Wie viele Anlagen sollen gewartet werden?': {
            "en": 'How many units should be serviced?',
            "tr": 'Kaç ünitenin bakımı yapılmalı?',
            "es": '¿Cuántas instalaciones hay que mantener?'},
        'Wie viele Hebeanlagen sollen gewartet werden?': {
            "en": 'How many lifting units should be serviced?',
            "tr": 'Kaç pompa istasyonunun bakımı yapılmalı?',
            "es": '¿Cuántas estaciones elevadoras hay que mantener?'},
        'Wie viele Proben sind vorgesehen (Anzahl Probenahmestellen)?': {
            "en": 'How many samples are planned (number of sampling points)?',
            "tr": 'Kaç numune planlanıyor (numune alma noktası sayısı)?',
            "es": '¿Cuántas muestras están previstas (número de puntos de muestreo)?'},
        'Wie viele Rückstausicherungen sollen gewartet werden?': {
            "en": 'How many backflow protections should be serviced?',
            "tr": 'Kaç geri akış korumasının bakımı yapılmalı?',
            "es": '¿Cuántas protecciones contra reflujo hay que mantener?'},
        'Wie wird das Gebäude genutzt?': {
            "en": 'How is the building used?',
            "tr": 'Bina nasıl kullanılıyor?',
            "es": '¿Cómo se usa el edificio?'},
        'Wissen Sie schon, welches Verfahren eingesetzt werden soll?': {
            "en": 'Do you already know which method should be used?',
            "tr": 'Hangi yöntemin kullanılacağını zaten biliyor musunuz?',
            "es": '¿Sabe ya qué método se debe usar?'},
        'Wo soll die Anlage hin, und wie kommt man hin?': {
            "en": 'Where should the unit go, and how do you get there?',
            "tr": 'Ünite nereye konacak ve oraya nasıl ulaşılıyor?',
            "es": '¿Dónde debe ir la instalación y cómo se llega?'},
        'Wofür ist das Gerät?': {
            "en": 'What is the appliance for?',
            "tr": 'Cihaz ne için kullanılacak?',
            "es": '¿Para qué es el aparato?'},
        'Wurde bei der letzten Prüfung der Maßnahmenwert überschritten?': {
            "en": 'Was the action value exceeded at the last test?',
            "tr": 'Son testte önlem değeri aşıldı mı?',
            "es": '¿Se superó el valor de acción en el último control?'},
        'Den Aufstellort im Keller mit Zulauf und Abfluss': {
            "en": 'The spot in the basement with inlet and outlet',
            "tr": 'Bodrumdaki kurulum yeri, giriş ve çıkışıyla',
            "es": 'El lugar en el sótano con entrada y salida'},
        'Den Kellerablauf bzw. den Bodenablauf von oben': {
            "en": 'The basement or floor drain from above',
            "tr": 'Bodrum veya zemin süzgecini yukarıdan',
            "es": 'El sumidero del sótano o del suelo, desde arriba'},
        'Den Raum, in dem der Ablauf liegt': {
            "en": 'The room where the drain is',
            "tr": 'Giderin bulunduğu oda',
            "es": 'La habitación donde está el desagüe'},
        'Den Warmwasserspeicher mit Typenschild (Literangabe)': {
            "en": 'The hot water tank with its rating plate (litres)',
            "tr": 'Sıcak su deposunu tip etiketiyle (litre bilgisi)',
            "es": 'El depósito de agua caliente con su placa (litros)'},
        'Den Wasserzähler, wenn er sich bei geschlossenen Hähnen dreht': {
            "en": 'The water meter, if it turns with all taps closed',
            "tr": 'Tüm musluklar kapalıyken dönüyorsa su sayacını',
            "es": 'El contador de agua, si gira con los grifos cerrados'},
        'Die Rückstausicherung mit geöffnetem Deckel': {
            "en": 'The backflow protection with the cover open',
            "tr": 'Kapağı açık geri akış korumasını',
            "es": 'La protección contra reflujo con la tapa abierta'},
        'Die Wasserleitung beim Wasserzähler bzw. Hauswasseranschluss': {
            "en": 'The water pipe at the meter or the main water connection',
            "tr": 'Su sayacındaki veya bina su bağlantısındaki su borusunu',
            "es": 'La tubería en el contador o en la acometida de agua'},
        'Die feuchte Stelle bzw. den Wasserfleck': {
            "en": 'The damp spot or water stain',
            "tr": 'Nemli yeri veya su lekesini',
            "es": 'La zona húmeda o la mancha de agua'},
        'Funktionierendes Absperrventil vor dem Eckventil?': {
            "en": 'Working shut-off valve before the angle valve?',
            "tr": 'Ara musluğundan önce çalışan bir kesme vanası var mı?',
            "es": '¿Hay una llave de paso que funcione antes de la llave de escuadra?'},
        'Wer liefert Spüle und Armatur?': {
            "en": 'Who supplies the sink and tap?',
            "tr": 'Evyeyi ve bataryayı kim temin ediyor?',
            "es": '¿Quién suministra el fregadero y el grifo?'},
        'Wer liefert das Bidet?': {
            "en": 'Who supplies the bidet?',
            "tr": 'Bideyi kim temin ediyor?',
            "es": '¿Quién suministra el bidé?'},
        'Wer liefert die Duschwanne?': {
            "en": 'Who supplies the shower tray?',
            "tr": 'Duş teknesini kim temin ediyor?',
            "es": '¿Quién suministra el plato de ducha?'},
        'Besorgen Sie Spüle und Armatur selbst?': {
            "en": 'Will you get the sink and tap yourself?',
            "tr": 'Evyeyi ve bataryayı kendiniz mi temin ediyorsunuz?',
            "es": '¿Consigue usted mismo el fregadero y el grifo?'},
        'Lässt sich das Wasser in der Wohnung absperren?': {
            "en": 'Can the water be shut off in the flat?',
            "tr": 'Dairede su kesilebiliyor mu?',
            "es": '¿Se puede cortar el agua en la vivienda?'},
        'Was soll erneuert werden?': {
            "en": 'What should be renewed?',
            "tr": 'Neler yenilenmeli?',
            "es": '¿Qué hay que renovar?'},
        'Wie viele Armaturen tropfen oder sind undicht?': {
            "en": 'How many taps drip or leak?',
            "tr": 'Kaç batarya damlatıyor veya sızdırıyor?',
            "es": '¿Cuántos grifos gotean o pierden agua?'},
        'Wie viele Eckventile sollen getauscht werden?': {
            "en": 'How many angle valves should be replaced?',
            "tr": 'Kaç ara musluğu değiştirilmeli?',
            "es": '¿Cuántas llaves de escuadra hay que cambiar?'},
        'Wie viele Siphons sollen getauscht werden?': {
            "en": 'How many traps should be replaced?',
            "tr": 'Kaç sifon değiştirilmeli?',
            "es": '¿Cuántos sifones hay que cambiar?'},
        'Das Eckventil unter dem Waschbecken bzw. hinter dem WC': {
            "en": 'The angle valve under the washbasin or behind the toilet',
            "tr": 'Lavabonun altındaki veya tuvaletin arkasındaki ara musluğunu',
            "es": 'La llave de escuadra bajo el lavabo o detrás del inodoro'},
        'Den Platz für das Bidet mit den Anschlüssen': {
            "en": 'The spot for the bidet with its connections',
            "tr": 'Bide yerini bağlantılarıyla birlikte',
            "es": 'El sitio del bidé con sus conexiones'},
        'Den Siphon unter dem Becken': {
            "en": 'The trap under the basin',
            "tr": 'Lavabo altındaki sifonu',
            "es": 'El sifón bajo el lavabo'},
        'Den Unterschrank der Spüle mit den Anschlüssen geöffnet': {
            "en": 'The sink base cabinet opened, with its connections',
            "tr": 'Evye alt dolabını açık ve bağlantılarıyla birlikte',
            "es": 'El mueble bajo fregadero abierto, con sus conexiones'},
        'Die Armatur von vorne, mit dem Markennamen falls sichtbar': {
            "en": 'The tap from the front, with the brand name if visible',
            "tr": 'Bataryayı önden, görünüyorsa marka adıyla',
            "es": 'El grifo de frente, con la marca si se ve'},
        'Die Dusche mit der Wanne und den Fliesen ringsum': {
            "en": 'The shower with the tray and the tiles around it',
            "tr": 'Duşu, tekneyi ve çevresindeki fayansları',
            "es": 'La ducha con el plato y los azulejos de alrededor'},
    },
    "OPTIONS": {
        'Akustische Ortung (Geräusch)': {
            "en": 'Acoustic detection (sound)',
            "tr": 'Akustik tespit (ses)',
            "es": 'Localización acústica (sonido)'},
        'Elektrische Rückstausicherung (auch für WC-Abwasser)': {
            "en": 'Electric backflow protection (also for toilet waste water)',
            "tr": 'Elektrikli geri akış koruması (tuvalet atık suyu için de)',
            "es": 'Protección contra reflujo eléctrica (también para aguas de inodoro)'},
        'Fäkalienhebeanlage (mit WC-Anschluss)': {
            "en": 'Sewage lifting unit (with toilet connection)',
            "tr": 'Lağım pompa istasyonu (tuvalet bağlantılı)',
            "es": 'Estación elevadora de aguas fecales (con conexión de inodoro)'},
        'Gewerbe': {
            "en": 'Commercial',
            "tr": 'Ticari',
            "es": 'Comercial'},
        'Gewerblich oder öffentlich genutzt': {
            "en": 'Commercial or public use',
            "tr": 'Ticari veya kamusal kullanım',
            "es": 'Uso comercial o público'},
        'Klein-Durchlauferhitzer (Waschbecken)': {
            "en": 'Small instantaneous heater (washbasin)',
            "tr": 'Küçük ani ısıtıcı (lavabo)',
            "es": 'Calentador instantáneo pequeño (lavabo)'},
        'Komfort, 21 bis 27 kW (Dusche, Bad)': {
            "en": 'Comfort, 21 to 27 kW (shower, bathroom)',
            "tr": 'Konfor, 21–27 kW (duş, banyo)',
            "es": 'Confort, de 21 a 27 kW (ducha, baño)'},
        'Kompakt, etwa 11 kW': {
            "en": 'Compact, about 11 kW',
            "tr": 'Kompakt, yaklaşık 11 kW',
            "es": 'Compacto, unos 11 kW'},
        'Mechanische Rückstauklappe im Kellerablauf': {
            "en": 'Mechanical backflow valve in the basement drain',
            "tr": 'Bodrum süzgecinde mekanik geri tepme klapesi',
            "es": 'Válvula antirretorno mecánica en el sumidero del sótano'},
        'Mehrfamilienhaus': {
            "en": 'Apartment building',
            "tr": 'Çok daireli bina',
            "es": 'Edificio de viviendas'},
        'Schmutzwasser ohne Fäkalien (Waschmaschine, Dusche)': {
            "en": 'Grey water without sewage (washing machine, shower)',
            "tr": 'Dışkısız atık su (çamaşır makinesi, duş)',
            "es": 'Aguas grises sin fecales (lavadora, ducha)'},
        'Tracergas': {
            "en": 'Tracer gas',
            "tr": 'İz gazı',
            "es": 'Gas trazador'},
        'Vermietetes Wohngebäude': {
            "en": 'Rented residential building',
            "tr": 'Kiralık konut binası',
            "es": 'Edificio residencial en alquiler'},
        'Wärmebildkamera': {
            "en": 'Thermal imaging camera',
            "tr": 'Termal kamera',
            "es": 'Cámara termográfica'},
        'Auch das Abwasser eines WCs': {
            "en": 'Also the waste water of a toilet',
            "tr": 'Bir tuvaletin atık suyu da',
            "es": 'También las aguas de un inodoro'},
        'Für Dusche oder Bad, 21 bis 27 kW': {
            "en": 'For a shower or bathroom, 21 to 27 kW',
            "tr": 'Duş veya banyo için, 21–27 kW',
            "es": 'Para ducha o baño, de 21 a 27 kW'},
        'Ja, auch von einem WC': {
            "en": 'Yes, from a toilet too',
            "tr": 'Evet, bir tuvaletten de',
            "es": 'Sí, también de un inodoro'},
        'Ja, sie ist schon da': {
            "en": 'Yes, it is already here',
            "tr": 'Evet, zaten burada',
            "es": 'Sí, ya está aquí'},
        'Kleines Gerät, etwa 11 kW': {
            "en": 'Small appliance, about 11 kW',
            "tr": 'Küçük cihaz, yaklaşık 11 kW',
            "es": 'Aparato pequeño, unos 11 kW'},
        'Nein, nur Bodenablauf, Dusche oder Waschmaschine': {
            "en": 'No, only a floor drain, shower or washing machine',
            "tr": 'Hayır, yalnızca zemin süzgeci, duş veya çamaşır makinesi',
            "es": 'No, solo un sumidero, una ducha o una lavadora'},
        'Nur Waschmaschine, Dusche oder Waschbecken': {
            "en": 'Only washing machine, shower or washbasin',
            "tr": 'Yalnızca çamaşır makinesi, duş veya lavabo',
            "es": 'Solo lavadora, ducha o lavabo'},
        'Nur für ein Waschbecken': {
            "en": 'Only for one washbasin',
            "tr": 'Yalnızca bir lavabo için',
            "es": 'Solo para un lavabo'},
        'Komplettsanierung mit Vorwand, Fliesen an Wand und Boden': {
            "en": 'Full renovation with frame wall, wall and floor tiles',
            "tr": 'Ön duvar, duvar ve zemin fayanslarıyla komple yenileme',
            "es": 'Reforma completa con trasdosado, azulejos en pared y suelo'},
        'Teilsanierung: WC, Waschbecken, Armatur, Fliesen im Spritzbereich': {
            "en": 'Partial renovation: toilet, washbasin, tap, tiles in the splash area',
            "tr": 'Kısmi yenileme: tuvalet, lavabo, batarya, sıçrama alanındaki fayanslar',
            "es": 'Reforma parcial: inodoro, lavabo, grifo, azulejos en la zona de salpicaduras'},
        'Alles, auch alle Fliesen und ein Wand-WC': {
            "en": 'Everything, including all tiles and a wall-hung toilet',
            "tr": 'Her şey, tüm fayanslar ve asma klozet dahil',
            "es": 'Todo, también todos los azulejos y un inodoro suspendido'},
        'WC, Waschbecken und die Fliesen am Waschbecken': {
            "en": 'Toilet, washbasin and the tiles at the washbasin',
            "tr": 'Tuvalet, lavabo ve lavabonun yanındaki fayanslar',
            "es": 'Inodoro, lavabo y los azulejos junto al lavabo'},
    },
    "QUOTE_LINES": {
        'Alte Anlage entleeren, abklemmen und ausbauen': {
            "en": 'Empty, disconnect and remove the old unit',
            "tr": 'Eski üniteyi boşaltma, bağlantısını kesme ve sökme',
            "es": 'Vaciar, desconectar y desmontar la instalación antigua'},
        'Altgerät abklemmen und abbauen': {
            "en": 'Disconnect and remove the old appliance',
            "tr": 'Eski cihazın bağlantısını kesme ve sökme',
            "es": 'Desconectar y desmontar el aparato antiguo'},
        'Bericht mit Fotos und Messwerten für die Versicherung': {
            "en": 'Report with photos and readings for the insurer',
            "tr": 'Sigorta için fotoğraflı ve ölçüm değerli rapor',
            "es": 'Informe con fotos y mediciones para el seguro'},
        'Boden öffnen, Grundleitung freilegen und wieder schließen': {
            "en": 'Open the floor, expose the main drain and close it again',
            "tr": 'Zemini açma, ana kanal hattını açığa çıkarma ve tekrar kapatma',
            "es": 'Abrir el suelo, descubrir la tubería principal y volver a cerrar'},
        'Drehstrom-Zuleitung und Absicherung (Elektriker)': {
            "en": 'Three-phase supply cable and fusing (electrician)',
            "tr": 'Trifaze besleme hattı ve sigorta (elektrikçi)',
            "es": 'Línea trifásica y protección (electricista)'},
        'Einbau mit Bypass, Spülwasseranschluss, Inbetriebnahme': {
            "en": 'Installation with bypass, flushing water connection, commissioning',
            "tr": 'Bypass ve yıkama suyu bağlantısıyla montaj, devreye alma',
            "es": 'Instalación con bypass, conexión de agua de lavado, puesta en marcha'},
        'Einbau, Anpassung der Leitung, Dichtheits- und Funktionsprobe': {
            "en": 'Installation, pipe adjustment, leak and function test',
            "tr": 'Montaj, hat uyarlaması, sızdırmazlık ve çalışma testi',
            "es": 'Instalación, adaptación de la tubería, prueba de estanqueidad y de funcionamiento'},
        'Einbau, Druckleitung mit Rückstauschleife, Entlüftung, Probelauf': {
            "en": 'Installation, pressure pipe with backflow loop, venting, test run',
            "tr": 'Montaj, geri akış halkalı basınç hattı, havalandırma, deneme çalıştırması',
            "es": 'Instalación, tubería de impulsión con bucle antirretorno, ventilación, prueba de funcionamiento'},
        'Elektrische Rückstausicherung mit Steuerung': {
            "en": 'Electric backflow protection with control unit',
            "tr": 'Kontrol üniteli elektrikli geri akış koruması',
            "es": 'Protección contra reflujo eléctrica con centralita'},
        'Elektronischer Durchlauferhitzer': {
            "en": 'Electronic instantaneous water heater',
            "tr": 'Elektronik ani su ısıtıcısı',
            "es": 'Calentador instantáneo electrónico'},
        'Enthärtungsanlage (Einfamilienhaus)': {
            "en": 'Water softener (single-family house)',
            "tr": 'Su yumuşatma cihazı (müstakil ev)',
            "es": 'Descalcificador (vivienda unifamiliar)'},
        'Entsorgung Altanlage': {
            "en": 'Disposal of old unit',
            "tr": 'Eski ünitenin bertarafı',
            "es": 'Retirada de la instalación antigua'},
        'Entsorgung Altgerät': {
            "en": 'Disposal of old appliance',
            "tr": 'Eski cihazın bertarafı',
            "es": 'Retirada del aparato antiguo'},
        'Gefährdungsanalyse nach § 51 TrinkwV': {
            "en": 'Risk assessment under § 51 TrinkwV',
            "tr": '§ 51 TrinkwV uyarınca risk analizi',
            "es": 'Análisis de riesgos según el § 51 TrinkwV'},
        'Hebeanlage': {
            "en": 'Lifting unit',
            "tr": 'Pompa istasyonu',
            "es": 'Estación elevadora'},
        'Leckortung mit Messgerät, Eingrenzen und Markieren der Stelle': {
            "en": 'Leak detection with instruments, narrowing down and marking the spot',
            "tr": 'Ölçüm cihazıyla sızıntı tespiti, yerin daraltılması ve işaretlenmesi',
            "es": 'Localización de la fuga con equipo de medición, delimitar y marcar el punto'},
        'Messtechnik (Gerätepauschale)': {
            "en": 'Measuring equipment (flat equipment charge)',
            "tr": 'Ölçüm tekniği (cihaz götürü bedeli)',
            "es": 'Equipo de medición (tarifa plana de equipo)'},
        'Montage, Wasser- und Elektroanschluss, Inbetriebnahme': {
            "en": 'Mounting, water and electrical connection, commissioning',
            "tr": 'Montaj, su ve elektrik bağlantısı, devreye alma',
            "es": 'Montaje, conexión de agua y electricidad, puesta en marcha'},
        'Objekt- und Anfahrtspauschale': {
            "en": 'Site and call-out flat fee',
            "tr": 'Mülk ve yol götürü bedeli',
            "es": 'Tarifa plana por inmueble y desplazamiento'},
        'Probenahme nach DIN EN ISO 19458 mit Laboranalyse': {
            "en": 'Sampling to DIN EN ISO 19458 with laboratory analysis',
            "tr": "DIN EN ISO 19458'e göre numune alma ve laboratuvar analizi",
            "es": 'Toma de muestras según DIN EN ISO 19458 con análisis de laboratorio'},
        'Pumpenschacht liefern und setzen': {
            "en": 'Supply and set the pump chamber',
            "tr": 'Pompa bacasının teslimi ve yerleştirilmesi',
            "es": 'Suministrar y colocar el pozo de bombeo'},
        'Reinigung, Prüfung der Verschlüsse und des Notverschlusses, Protokoll': {
            "en": 'Cleaning, check of the closures and the emergency closure, report',
            "tr": 'Temizlik, kapakların ve acil kapama düzeneğinin kontrolü, tutanak',
            "es": 'Limpieza, revisión de los cierres y del cierre de emergencia, protocolo'},
        'Rückstauverschluss (mechanisch)': {
            "en": 'Backflow stop (mechanical)',
            "tr": 'Geri tepme kapağı (mekanik)',
            "es": 'Cierre antirretorno (mecánico)'},
        'Sichtprüfung, Reinigung, Funktions- und Alarmprüfung, Protokoll': {
            "en": 'Visual check, cleaning, function and alarm test, report',
            "tr": 'Gözle kontrol, temizlik, çalışma ve alarm testi, tutanak',
            "es": 'Inspección visual, limpieza, prueba de funcionamiento y de alarma, protocolo'},
        'Wartung: Reinigung, Prüfung der Resthärte, Desinfektion, Protokoll': {
            "en": 'Service: cleaning, residual hardness check, disinfection, report',
            "tr": 'Bakım: temizlik, kalan sertlik kontrolü, dezenfeksiyon, tutanak',
            "es": 'Mantenimiento: limpieza, control de la dureza residual, desinfección, protocolo'},
        'Abwasser- und Wasseranschluss vom Boden in die Wand umlegen': {
            "en": 'Move waste and water connections from the floor into the wall',
            "tr": 'Atık su ve su bağlantısını zeminden duvara taşıma',
            "es": 'Trasladar las conexiones de desagüe y agua del suelo a la pared'},
        'Alte Duschwanne ausbauen': {
            "en": 'Remove the old shower tray',
            "tr": 'Eski duş teknesini sökme',
            "es": 'Desmontar el plato de ducha antiguo'},
        'Alte Spüle und Armatur abbauen': {
            "en": 'Remove the old sink and tap',
            "tr": 'Eski evye ve bataryayı sökme',
            "es": 'Desmontar el fregadero y el grifo antiguos'},
        'Alte Wand- und Bodenfliesen entfernen': {
            "en": 'Remove the old wall and floor tiles',
            "tr": 'Eski duvar ve zemin fayanslarını sökme',
            "es": 'Retirar los azulejos antiguos de pared y suelo'},
        'Alten Siphon abbauen, neuen montieren, Dichtheit prüfen': {
            "en": 'Remove the old trap, fit the new one, check for leaks',
            "tr": 'Eski sifonu sökme, yenisini takma, sızdırmazlığı kontrol etme',
            "es": 'Desmontar el sifón antiguo, montar el nuevo, comprobar la estanqueidad'},
        'Altes Bidet demontieren': {
            "en": 'Remove the old bidet',
            "tr": 'Eski bideyi sökme',
            "es": 'Desmontar el bidé antiguo'},
        'Armatur zerlegen, Kartusche bzw. Oberteil und Dichtungen tauschen': {
            "en": 'Dismantle the tap, replace the cartridge or headwork and seals',
            "tr": 'Bataryayı sökme, kartuşu veya üst parçayı ve contaları değiştirme',
            "es": 'Desmontar el grifo, cambiar el cartucho o la montura y las juntas'},
        'Betätigungsplatte': {
            "en": 'Flush plate',
            "tr": 'Kumanda paneli',
            "es": 'Placa de accionamiento'},
        'Bidet montieren, Armatur und Ablauf anschließen': {
            "en": 'Fit the bidet, connect tap and drain',
            "tr": 'Bideyi monte etme, batarya ve gideri bağlama',
            "es": 'Montar el bidé, conectar grifo y desagüe'},
        'Bidet-Keramik': {
            "en": 'Bidet ceramic',
            "tr": 'Bide seramiği',
            "es": 'Cerámica del bidé'},
        'Decke und Wandflächen streichen': {
            "en": 'Paint the ceiling and wall areas',
            "tr": 'Tavanı ve duvar yüzeylerini boyama',
            "es": 'Pintar el techo y las superficies de pared'},
        'Duschwanne (Stahl-Email oder Acryl, Standardmaß)': {
            "en": 'Shower tray (enamelled steel or acrylic, standard size)',
            "tr": 'Duş teknesi (emaye çelik veya akrilik, standart ölçü)',
            "es": 'Plato de ducha (acero esmaltado o acrílico, medida estándar)'},
        'Duschwanne setzen, Ablauf anschließen, Randabdichtung, Silikonfuge': {
            "en": 'Set the shower tray, connect the drain, edge sealing, silicone joint',
            "tr": 'Duş teknesini yerleştirme, gideri bağlama, kenar yalıtımı, silikon derz',
            "es": 'Colocar el plato, conectar el desagüe, sellado perimetral, junta de silicona'},
        'Eckventil mit Anschlussschlauch': {
            "en": 'Angle valve with connection hose',
            "tr": 'Bağlantı hortumlu ara musluğu',
            "es": 'Llave de escuadra con latiguillo'},
        'Einbauspüle': {
            "en": 'Inset sink',
            "tr": 'Ankastre evye',
            "es": 'Fregadero encastrado'},
        'Handwaschbecken mit Unterschrank (Mittelklasse)': {
            "en": 'Hand basin with vanity unit (mid-range)',
            "tr": 'Alt dolaplı el lavabosu (orta sınıf)',
            "es": 'Lavamanos con mueble bajo (gama media)'},
        'Kartusche, Oberteil oder Dichtungen': {
            "en": 'Cartridge, headwork or seals',
            "tr": 'Kartuş, üst parça veya contalar',
            "es": 'Cartucho, montura o juntas'},
        'Licht und Steckdose erneuern (Elektriker)': {
            "en": 'Renew light and socket (electrician)',
            "tr": 'Lamba ve prizi yenileme (elektrikçi)',
            "es": 'Renovar luz y enchufe (electricista)'},
        'Siphon mit Dichtungen': {
            "en": 'Trap with seals',
            "tr": 'Contalı sifon',
            "es": 'Sifón con juntas'},
        'Spüle einsetzen, Armatur, Eckventile und Siphon anschließen': {
            "en": 'Set the sink, connect tap, angle valves and trap',
            "tr": 'Evyeyi yerleştirme, batarya, ara muslukları ve sifonu bağlama',
            "es": 'Colocar el fregadero, conectar grifo, llaves de escuadra y sifón'},
        'Vorwandelement mit Unterputz-Spülkasten': {
            "en": 'Frame element with concealed cistern',
            "tr": 'Gömme rezervuarlı ön duvar elemanı',
            "es": 'Bastidor con cisterna empotrada'},
        'Vorwandelement mit Unterputz-Spülkasten setzen': {
            "en": 'Set a frame element with concealed cistern',
            "tr": 'Gömme rezervuarlı ön duvar elemanını yerleştirme',
            "es": 'Colocar un bastidor con cisterna empotrada'},
        'Vorwandelement setzen, befestigen und anschließen': {
            "en": 'Set, fix and connect the frame element',
            "tr": 'Ön duvar elemanını yerleştirme, sabitleme ve bağlama',
            "es": 'Colocar, fijar y conectar el bastidor'},
        'WC, Waschbecken und Armatur demontieren': {
            "en": 'Remove toilet, washbasin and tap',
            "tr": 'Tuvaleti, lavaboyu ve bataryayı sökme',
            "es": 'Desmontar inodoro, lavabo y grifo'},
        'WC-Keramik mit Sitz (Mittelklasse)': {
            "en": 'Toilet ceramic with seat (mid-range)',
            "tr": 'Klozet seramiği ve kapağı (orta sınıf)',
            "es": 'Inodoro con asiento (gama media)'},
        'Wand- und Bodenfliesen neu verlegen, Abdichtung im Spritzbereich': {
            "en": 'Lay new wall and floor tiles, waterproofing in the splash area',
            "tr": 'Yeni duvar ve zemin fayansı döşeme, sıçrama alanında yalıtım',
            "es": 'Colocar azulejos nuevos en pared y suelo, impermeabilización en la zona de salpicaduras'},
        'Wandfliesen im Spritzbereich erneuern (bis 2,5 m²)': {
            "en": 'Renew wall tiles in the splash area (up to 2.5 m²)',
            "tr": "Sıçrama alanındaki duvar fayanslarını yenileme (2,5 m²'ye kadar)",
            "es": 'Renovar azulejos de pared en la zona de salpicaduras (hasta 2,5 m²)'},
        'Waschbecken und Armatur montieren und anschließen': {
            "en": 'Fit and connect washbasin and tap',
            "tr": 'Lavabo ve bataryayı monte etme ve bağlama',
            "es": 'Montar y conectar lavabo y grifo'},
        'Waschtischarmatur (Mittelklasse)': {
            "en": 'Basin tap (mid-range)',
            "tr": 'Lavabo bataryası (orta sınıf)',
            "es": 'Grifo de lavabo (gama media)'},
        'Wasser absperren, Eckventil tauschen, Dichtheit prüfen': {
            "en": 'Shut off the water, replace the angle valve, check for leaks',
            "tr": 'Suyu kesme, ara musluğunu değiştirme, sızdırmazlığı kontrol etme',
            "es": 'Cortar el agua, cambiar la llave de escuadra, comprobar la estanqueidad'},
    },
    "NOTES": {
        'Bei gewerblicher oder öffentlicher Nutzung ist die Untersuchung mindestens jährlich vorgesehen (Stand 12/2026, bitte prüfen).': {
            "en": 'For commercial or public use the test is due at least once a year (as of 12/2026, please check).',
            "tr": 'Ticari veya kamusal kullanımda test en az yılda bir öngörülür (12/2026 itibarıyla, lütfen kontrol edin).',
            "es": 'En uso comercial o público el control está previsto al menos una vez al año (a 12/2026, compruébelo).'},
        'Das Öffnen von Wand oder Boden und die Reparatur der Leitung sind nicht enthalten.': {
            "en": 'Opening the wall or floor and repairing the pipe are not included.',
            "tr": 'Duvarın veya zeminin açılması ve borunun onarımı dahil değildir.',
            "es": 'Abrir la pared o el suelo y reparar la tubería no están incluidos.'},
        'Der Bodenbelag über der Öffnung wird nicht wiederhergestellt; Fliesen- und Belagsarbeiten sind nicht enthalten.': {
            "en": 'The floor covering over the opening is not restored; tiling and flooring work is not included.',
            "tr": 'Açıklığın üzerindeki zemin kaplaması eski haline getirilmez; fayans ve kaplama işleri dahil değildir.',
            "es": 'El revestimiento del suelo sobre la abertura no se repone; los trabajos de alicatado y revestimiento no están incluidos.'},
        'Erdarbeiten für den Pumpenschacht (Aushub und Verfüllen) sind nicht enthalten.': {
            "en": 'Earthworks for the pump chamber (digging and backfilling) are not included.',
            "tr": 'Pompa bacası için hafriyat işleri (kazı ve dolgu) dahil değildir.',
            "es": 'Los movimientos de tierra para el pozo de bombeo (excavación y relleno) no están incluidos.'},
        'Hebeanlagen sind regelmäßig zu warten (DIN EN 12056-4: Einfamilienhaus jährlich, Mehrfamilienhaus halbjährlich, Gewerbe vierteljährlich; Stand 09/2024, bitte prüfen). Die Wartung ist nicht enthalten.': {
            "en": 'Lifting units must be serviced regularly (DIN EN 12056-4: single-family house yearly, apartment building every six months, commercial quarterly; as of 09/2024, please check). Servicing is not included.',
            "tr": 'Pompa istasyonlarının düzenli bakımı yapılmalıdır (DIN EN 12056-4: müstakil evde yılda bir, çok daireli binada altı ayda bir, ticari kullanımda üç ayda bir; 09/2024 itibarıyla, lütfen kontrol edin). Bakım dahil değildir.',
            "es": 'Las estaciones elevadoras deben mantenerse con regularidad (DIN EN 12056-4: vivienda unifamiliar una vez al año, edificio de viviendas cada seis meses, uso comercial cada tres meses; a 09/2024, compruébelo). El mantenimiento no está incluido.'},
        'Im Mehrfamilienhaus ist die Wartung alle sechs Monate, im Gewerbe alle drei Monate vorgesehen (DIN EN 12056-4; Stand 09/2024, bitte prüfen). Der Preis gilt je Termin.': {
            "en": 'In an apartment building servicing is due every six months, in commercial use every three months (DIN EN 12056-4; as of 09/2024, please check). The price is per visit.',
            "tr": 'Çok daireli binada bakım altı ayda bir, ticari kullanımda üç ayda bir öngörülür (DIN EN 12056-4; 09/2024 itibarıyla, lütfen kontrol edin). Fiyat ziyaret başınadır.',
            "es": 'En un edificio de viviendas el mantenimiento está previsto cada seis meses, en uso comercial cada tres meses (DIN EN 12056-4; a 09/2024, compruébelo). El precio es por visita.'},
        'Nach DIN EN 13564 ist die Rückstausicherung zweimal im Jahr zu warten (Erftverband, Rückstauhandbuch, Stand 11/2020). Der Preis gilt je Termin.': {
            "en": 'Under DIN EN 13564 the backflow protection must be serviced twice a year (Erftverband, backflow handbook, as of 11/2020). The price is per visit.',
            "tr": "DIN EN 13564'e göre geri akış korumasının bakımı yılda iki kez yapılmalıdır (Erftverband, geri akış el kitabı, 11/2020 itibarıyla). Fiyat ziyaret başınadır.",
            "es": 'Según la DIN EN 13564 la protección contra reflujo debe mantenerse dos veces al año (Erftverband, manual de reflujo, a 11/2020). El precio es por visita.'},
        'Regeneriersalz für den Betrieb (etwa 30–80 € im Jahr) ist nicht enthalten.': {
            "en": 'Regeneration salt for operation (about €30–80 a year) is not included.',
            "tr": 'İşletme için rejenerasyon tuzu (yılda yaklaşık 30–80 €) dahil değildir.',
            "es": 'La sal regeneradora para el funcionamiento (unos 30–80 € al año) no está incluida.'},
        'Rückstausicherungen sind nach DIN EN 13564 zweimal im Jahr zu warten (Erftverband, Rückstauhandbuch, Stand 11/2020). Die Wartung ist nicht enthalten.': {
            "en": 'Under DIN EN 13564 backflow protection must be serviced twice a year (Erftverband, backflow handbook, as of 11/2020). Servicing is not included.',
            "tr": "DIN EN 13564'e göre geri akış korumalarının bakımı yılda iki kez yapılmalıdır (Erftverband, geri akış el kitabı, 11/2020 itibarıyla). Bakım dahil değildir.",
            "es": 'Según la DIN EN 13564 las protecciones contra reflujo deben mantenerse dos veces al año (Erftverband, manual de reflujo, a 11/2020). El mantenimiento no está incluido.'},
        'Untersuchungspflicht nach Trinkwasserverordnung für Großanlagen zur Trinkwassererwärmung (ab 400 Liter Speicher oder mehr als 3 Liter Leitungsinhalt): in vermieteten Wohngebäuden mindestens alle drei Jahre (Stand 12/2026, bitte prüfen).': {
            "en": 'Testing duty under the German Drinking Water Ordinance for large water heating systems (tank of 400 litres or more, or more than 3 litres in the pipes): in rented residential buildings at least every three years (as of 12/2026, please check).',
            "tr": "Büyük sıcak su sistemleri için Alman İçme Suyu Yönetmeliği'ne göre test yükümlülüğü (400 litre ve üzeri depo veya borularda 3 litreden fazla su): kiralık konut binalarında en az üç yılda bir (12/2026 itibarıyla, lütfen kontrol edin).",
            "es": 'Obligación de control según el reglamento alemán de agua potable para grandes instalaciones de agua caliente (depósito desde 400 litros o más de 3 litros en las tuberías): en edificios residenciales en alquiler al menos cada tres años (a 12/2026, compruébelo).'},
        'Beim Wechsel der Duschwanne können angrenzende Fliesen beschädigt werden. Fliesenarbeiten sind nicht enthalten.': {
            "en": 'Adjacent tiles can be damaged when the shower tray is changed. Tiling work is not included.',
            "tr": 'Duş teknesi değiştirilirken bitişik fayanslar zarar görebilir. Fayans işleri dahil değildir.',
            "es": 'Al cambiar el plato de ducha pueden dañarse los azulejos contiguos. Los trabajos de alicatado no están incluidos.'},
        'Bleileitungen sind gesundheitsschädlich. Seit dem 12. Januar 2026 sind Bleirohre und bleihaltige Bauteile in der Trinkwasser-Installation verboten (Verbraucherzentrale, Stand 02.02.2026, bitte prüfen). Wird Blei vorgefunden, ist der gesamte Strang zu tauschen; dies ist im Angebot nicht enthalten.': {
            "en": 'Lead pipes are a health hazard. Since 12 January 2026 lead pipes and lead-containing parts are banned in drinking water installations (Verbraucherzentrale, as of 02.02.2026, please check). If lead is found, the whole riser must be replaced; this is not included in the quote.',
            "tr": "Kurşun borular sağlığa zararlıdır. 12 Ocak 2026'dan beri içme suyu tesisatında kurşun borular ve kurşun içeren parçalar yasaktır (Verbraucherzentrale, 02.02.2026 itibarıyla, lütfen kontrol edin). Kurşun bulunursa tüm hat değiştirilmelidir; bu teklife dahil değildir.",
            "es": 'Las tuberías de plomo son perjudiciales para la salud. Desde el 12 de enero de 2026 las tuberías y piezas con plomo están prohibidas en las instalaciones de agua potable (Verbraucherzentrale, a 02.02.2026, compruébelo). Si se encuentra plomo, hay que cambiar toda la columna; esto no está incluido en el presupuesto.'},
        'Ein neuer oder vergrößerter Ausschnitt in der Arbeitsplatte ist nicht enthalten.': {
            "en": 'A new or enlarged cut-out in the worktop is not included.',
            "tr": 'Tezgahta yeni veya büyütülmüş bir kesim dahil değildir.',
            "es": 'Un recorte nuevo o ampliado en la encimera no está incluido.'},
        'Sanitärobjekte und Armatur sind in der Mittelklasse angesetzt; höherwertige Produkte werden nach Auswahl verrechnet.': {
            "en": 'Sanitary fittings and tap are priced at mid-range; higher-end products are charged as chosen.',
            "tr": 'Vitrifiye ürünler ve batarya orta sınıftan hesaplanmıştır; daha üst sınıf ürünler seçime göre faturalanır.',
            "es": 'Los sanitarios y el grifo se calculan en gama media; los productos de gama superior se facturan según la elección.'},
        'Sind für die Armatur keine Ersatzteile mehr erhältlich, wird ein Tausch gesondert angeboten.': {
            "en": 'If spare parts for the tap are no longer available, a replacement is quoted separately.',
            "tr": 'Batarya için yedek parça artık bulunamıyorsa değişim ayrıca teklif edilir.',
            "es": 'Si ya no hay recambios para el grifo, el cambio se presupuesta aparte.'},
    },
    "ESTIMATE_STRINGS": {
        'Nach der Ortung: Leitung öffnen und reparieren.': {
            "en": 'After the detection: open and repair the pipe.',
            "tr": 'Tespitten sonra: boruyu açma ve onarma.',
            "es": 'Tras la localización: abrir y reparar la tubería.'},
        'Regelmäßige Wartung der neuen Anlage.': {
            "en": 'Regular servicing of the new unit.',
            "tr": 'Yeni ünitenin düzenli bakımı.',
            "es": 'Mantenimiento regular de la nueva instalación.'},
        'Regelmäßige Wartung der neuen Hebeanlage.': {
            "en": 'Regular servicing of the new lifting unit.',
            "tr": 'Yeni pompa istasyonunun düzenli bakımı.',
            "es": 'Mantenimiento regular de la nueva estación elevadora.'},
        'Wartung der Rückstausicherung zweimal im Jahr.': {
            "en": 'Servicing of the backflow protection twice a year.',
            "tr": 'Geri akış korumasının yılda iki kez bakımı.',
            "es": 'Mantenimiento de la protección contra reflujo dos veces al año.'},
    },
}
for _name, _rows in _SANITAER_WAVE_E_P08.items():
    _table = globals()[_name]
    assert not set(_rows) & set(_table), "Wave E P08 row duplicates an existing row"
    _table.update(_rows)
# ── end Wave E P08-data-sanitaer ──


# ── Wave E P09a: heat jobs (heizung_gold.py) and the heat pump's new lines ──
_HEIZUNG_WAVE_E_P09A: dict[str, dict[str, dict[str, str]]] = {
    "JOB_TITLES": {
        'Fußbodenheizung einfräsen': {
            "en": 'Mill underfloor heating into the screed',
            "tr": 'Şapaya frezeyle yerden ısıtma',
            "es": 'Calefacción por suelo fresada en la solera'},
        'Heizungsprüfung und Heizungsoptimierung': {
            "en": 'Heating system check and optimisation',
            "tr": 'Isıtma sistemi kontrolü ve optimizasyonu',
            "es": 'Revisión y optimización de la calefacción'},
        'Heizungswartung: Wärmepumpe, Öl- oder Pelletkessel': {
            "en": 'Heating service: heat pump, oil or pellet boiler',
            "tr": 'Isıtma bakımı: ısı pompası, yağ veya pelet kazanı',
            "es": 'Mantenimiento de calefacción: bomba de calor, caldera de gasóleo o de pellets'},
        'Kamin sanieren: Abgasrohr einziehen': {
            "en": 'Reline a chimney: pull in a flue liner',
            "tr": 'Baca yenileme: baca borusu çekme',
            "es": 'Rehabilitar chimenea: entubar conducto de humos'},
        'Pelletsheizung einbauen': {
            "en": 'Install a pellet heating system',
            "tr": 'Pelet ısıtma sistemi kurulumu',
            "es": 'Instalar calefacción de pellets'},
        'Öltank entsorgen': {
            "en": 'Dispose of an oil tank',
            "tr": 'Yakıt tankı bertarafı',
            "es": 'Retirar y eliminar el depósito de gasóleo'},
    },
    "QUESTIONS": {
        'Abgasrohr': {
            "en": 'Flue liner',
            "tr": 'Baca borusu',
            "es": 'Conducto de humos'},
        'Abgasweg': {
            "en": 'Flue route',
            "tr": 'Baca yolu',
            "es": 'Salida de humos'},
        'Alter Bodenbelag muss vorher entfernt werden': {
            "en": 'Old floor covering must be removed first',
            "tr": 'Eski zemin kaplaması önce sökülmeli',
            "es": 'Hay que retirar antes el revestimiento antiguo'},
        'Art des Tanks': {
            "en": 'Type of tank',
            "tr": 'Tank türü',
            "es": 'Tipo de depósito'},
        'Beheizte Fläche': {
            "en": 'Heated area',
            "tr": 'Isıtılan alan',
            "es": 'Superficie calefactada'},
        'Bohrmeter gesamt (bei Tiefenbohrung)': {
            "en": 'Total drilling depth in metres (borehole)',
            "tr": 'Toplam sondaj metresi (derin sondajda)',
            "es": 'Metros de perforación en total (sondeo profundo)'},
        'Einstellungen gleich beim Termin optimieren': {
            "en": 'Optimise the settings during the same visit',
            "tr": 'Ayarları aynı ziyarette optimize etme',
            "es": 'Optimizar los ajustes en la misma visita'},
        'Elektroanschluss der Wärmepumpe': {
            "en": 'Electrical connection of the heat pump',
            "tr": 'Isı pompasının elektrik bağlantısı',
            "es": 'Conexión eléctrica de la bomba de calor'},
        'Größe der Anlage': {
            "en": 'Size of the system',
            "tr": 'Sistemin büyüklüğü',
            "es": 'Tamaño de la instalación'},
        'Heizkörper, die gegen größere getauscht werden': {
            "en": 'Radiators to be replaced with larger ones',
            "tr": 'Daha büyükleriyle değiştirilecek radyatörler',
            "es": 'Radiadores que se cambian por otros más grandes'},
        'Kollektorfläche (bei Flächenkollektor)': {
            "en": 'Collector area (horizontal ground collector)',
            "tr": 'Kolektör alanı (yatay toprak kolektörü)',
            "es": 'Superficie del colector (colector horizontal)'},
        'Länge des Kamins (vom Anschluss bis über Dach)': {
            "en": 'Chimney length (from connection to above the roof)',
            "tr": 'Baca uzunluğu (bağlantıdan çatının üstüne kadar)',
            "es": 'Longitud de la chimenea (desde la conexión hasta sobre el tejado)'},
        'Pufferspeicher einbauen': {
            "en": 'Install a buffer tank',
            "tr": 'Tampon tank kurulumu',
            "es": 'Instalar depósito de inercia'},
        'Raumweise Heizlastberechnung mitbeauftragen': {
            "en": 'Also order a room-by-room heat load calculation',
            "tr": 'Oda bazında ısı yükü hesabını da sipariş etme',
            "es": 'Encargar también el cálculo de carga térmica por estancias'},
        'Restöl im Tank, in angefangenen 1.000 Litern': {
            "en": 'Oil left in the tank, per started 1,000 litres',
            "tr": 'Tankta kalan yakıt, başlanan her 1.000 litre',
            "es": 'Gasóleo restante en el depósito, por cada 1.000 litros empezados'},
        'Wärmeerzeuger': {
            "en": 'Heat generator',
            "tr": 'Isı üreteci',
            "es": 'Generador de calor'},
        'Wärmequelle': {
            "en": 'Heat source',
            "tr": 'Isı kaynağı',
            "es": 'Fuente de calor'},
        'Den Boden vor dem Ofenplatz': {
            "en": 'The floor in front of the stove position',
            "tr": 'Soba yerinin önündeki zemin',
            "es": 'El suelo delante del lugar de la estufa'},
        'Den Heizkreisverteiler oder die Heizung': {
            "en": 'The heating manifold or the boiler',
            "tr": 'Isıtma dağıtıcısı veya ısıtma cihazı',
            "es": 'El colector de calefacción o la caldera'},
        'Den Heizraum mit Kessel und Pumpe': {
            "en": 'The boiler room with boiler and pump',
            "tr": 'Kazan ve pompa ile kazan dairesi',
            "es": 'La sala de calderas con caldera y bomba'},
        'Den Kamin über dem Dach': {
            "en": 'The chimney above the roof',
            "tr": 'Çatının üstündeki baca',
            "es": 'La chimenea por encima del tejado'},
        'Den Kaminanschluss im Heizraum': {
            "en": 'The chimney connection in the boiler room',
            "tr": 'Kazan dairesindeki baca bağlantısı',
            "es": 'La conexión a la chimenea en la sala de calderas'},
        'Den Platz für den Ofen mit dem Kamin': {
            "en": 'The stove position with the chimney',
            "tr": 'Soba yeri ve baca',
            "es": 'El lugar de la estufa con la chimenea'},
        'Den Raum, in dem die Pellets lagern sollen': {
            "en": 'The room where the pellets will be stored',
            "tr": 'Peletlerin depolanacağı oda',
            "es": 'El cuarto donde se almacenarán los pellets'},
        'Den Tank und den Raum, in dem er steht': {
            "en": 'The tank and the room it stands in',
            "tr": 'Tank ve bulunduğu oda',
            "es": 'El depósito y el cuarto donde está'},
        'Den Weg vom Tank nach draußen': {
            "en": 'The way from the tank to the outside',
            "tr": 'Tanktan dışarıya giden yol',
            "es": 'El recorrido desde el depósito hasta el exterior'},
        'Gas- oder Öl-Brennwertgerät': {
            "en": 'Gas or oil condensing boiler',
            "tr": 'Gaz veya yağ yoğuşmalı cihaz',
            "es": 'Caldera de condensación de gas o gasóleo'},
        'Gibt es am Kamin schon eine Anschlussöffnung?': {
            "en": 'Does the chimney already have a connection opening?',
            "tr": 'Bacada zaten bir bağlantı açıklığı var mı?',
            "es": '¿La chimenea ya tiene una abertura de conexión?'},
        'Großes Haus oder Zweifamilienhaus': {
            "en": 'Large house or two-family house',
            "tr": 'Büyük ev veya iki aileli ev',
            "es": 'Casa grande o vivienda bifamiliar'},
        'Holz-, Pellet- oder Ölheizung': {
            "en": 'Wood, pellet or oil heating',
            "tr": 'Odun, pelet veya yağ ısıtması',
            "es": 'Calefacción de leña, pellets o gasóleo'},
        'Muss der Zählerschrank erweitert werden (kein Platz für einen weiteren Zähler)?': {
            "en": 'Does the meter cabinet need extending (no room for another meter)?',
            "tr": 'Sayaç panosunun genişletilmesi gerekiyor mu (başka bir sayaç için yer yok)?',
            "es": '¿Hay que ampliar el cuadro de contadores (no hay sitio para otro contador)?'},
        'Muss der jetzige Bodenbelag vorher entfernt werden?': {
            "en": 'Does the current floor covering need removing first?',
            "tr": 'Mevcut zemin kaplamasının önce sökülmesi gerekiyor mu?',
            "es": '¿Hay que retirar antes el revestimiento actual?'},
        'Nein, der Kamin muss angebohrt werden': {
            "en": 'No, the chimney has to be drilled',
            "tr": 'Hayır, bacanın delinmesi gerekiyor',
            "es": 'No, hay que perforar la chimenea'},
        'Nein, er muss hingetragen werden': {
            "en": 'No, it has to be carried there',
            "tr": 'Hayır, oraya taşınması gerekiyor',
            "es": 'No, hay que llevarla hasta allí'},
        'Sollen die Einstellungen gleich beim Termin optimiert werden?': {
            "en": 'Should the settings be optimised during the same visit?',
            "tr": 'Ayarlar aynı ziyarette optimize edilsin mi?',
            "es": '¿Se deben optimizar los ajustes en la misma visita?'},
        'Steht der Ofen schon an seinem Platz?': {
            "en": 'Is the stove already in its place?',
            "tr": 'Soba zaten yerinde mi?',
            "es": '¿La estufa ya está en su sitio?'},
        'Was für ein Boden ist vor dem Ofen?': {
            "en": 'What kind of floor is in front of the stove?',
            "tr": 'Sobanın önünde nasıl bir zemin var?',
            "es": '¿Qué tipo de suelo hay delante de la estufa?'},
        'Was für ein Tank ist es?': {
            "en": 'What kind of tank is it?',
            "tr": 'Nasıl bir tank?',
            "es": '¿Qué tipo de depósito es?'},
        'Was für eine Heizung haben Sie?': {
            "en": 'What kind of heating do you have?',
            "tr": 'Nasıl bir ısıtmanız var?',
            "es": '¿Qué tipo de calefacción tiene?'},
        'Was soll an den Kamin angeschlossen werden?': {
            "en": 'What will be connected to the chimney?',
            "tr": 'Bacaya ne bağlanacak?',
            "es": '¿Qué se va a conectar a la chimenea?'},
        'Welche Wärmequelle ist geplant?': {
            "en": 'Which heat source is planned?',
            "tr": 'Hangi ısı kaynağı planlanıyor?',
            "es": '¿Qué fuente de calor se prevé?'},
        'Wie groß ist das Haus?': {
            "en": 'How big is the house?',
            "tr": 'Ev ne kadar büyük?',
            "es": '¿Qué tamaño tiene la casa?'},
        'Wie groß ist die Heizungsanlage?': {
            "en": 'How big is the heating system?',
            "tr": 'Isıtma sistemi ne kadar büyük?',
            "es": '¿Qué tamaño tiene la instalación de calefacción?'},
        'Wie hoch ist der Kamin ungefähr (Meter vom Heizraum bis über das Dach)?': {
            "en": 'Roughly how tall is the chimney (metres from the boiler room to above the roof)?',
            "tr": 'Baca yaklaşık ne kadar yüksek (kazan dairesinden çatının üstüne kadar metre)?',
            "es": '¿Qué altura tiene aproximadamente la chimenea (metros desde la sala de calderas hasta sobre el tejado)?'},
        'Wie viel Heizöl ist noch im Tank (in 1.000 Litern, aufgerundet)?': {
            "en": 'How much heating oil is still in the tank (in 1,000 litres, rounded up)?',
            "tr": 'Tankta hâlâ ne kadar yakıt var (1.000 litre olarak, yukarı yuvarlanmış)?',
            "es": '¿Cuánto gasóleo queda en el depósito (en miles de litros, redondeando hacia arriba)?'},
        'Wie viele Quadratmeter sollen beheizt werden?': {
            "en": 'How many square metres are to be heated?',
            "tr": 'Kaç metrekare ısıtılacak?',
            "es": '¿Cuántos metros cuadrados se van a calefactar?'},
    },
    "OPTIONS": {
        '16 bis 25 kW (großes Haus)': {
            "en": '16 to 25 kW (large house)',
            "tr": '16 ile 25 kW arası (büyük ev)',
            "es": 'De 16 a 25 kW (casa grande)'},
        'Bis 15 kW (Einfamilienhaus)': {
            "en": 'Up to 15 kW (detached house)',
            "tr": "15 kW'a kadar (müstakil ev)",
            "es": 'Hasta 15 kW (vivienda unifamiliar)'},
        'Bis etwa 50 kW (bis mittleres Mehrfamilienhaus)': {
            "en": 'Up to about 50 kW (up to a mid-sized apartment block)',
            "tr": "Yaklaşık 50 kW'a kadar (orta büyüklükte apartmana kadar)",
            "es": 'Hasta unos 50 kW (hasta un edificio de viviendas mediano)'},
        'Durch den eigenen Elektriker des Auftraggebers': {
            "en": "By the client's own electrician",
            "tr": 'İşverenin kendi elektrikçisi tarafından',
            "es": 'Por el electricista propio del cliente'},
        'Durch uns, inklusive Elektriker': {
            "en": 'By us, electrician included',
            "tr": 'Bizim tarafımızdan, elektrikçi dahil',
            "es": 'Por nosotros, electricista incluido'},
        'Edelstahl (Holz, Pellets, Öl)': {
            "en": 'Stainless steel (wood, pellets, oil)',
            "tr": 'Paslanmaz çelik (odun, pelet, yağ)',
            "es": 'Acero inoxidable (leña, pellets, gasóleo)'},
        'Erdtank im Garten': {
            "en": 'Underground tank in the garden',
            "tr": 'Bahçede yeraltı tankı',
            "es": 'Depósito enterrado en el jardín'},
        'Erdwärme mit Flächenkollektor': {
            "en": 'Ground source with horizontal collector',
            "tr": 'Yatay kolektörlü toprak kaynaklı',
            "es": 'Geotermia con colector horizontal'},
        'Erdwärme mit Tiefenbohrung': {
            "en": 'Ground source with borehole',
            "tr": 'Derin sondajlı toprak kaynaklı',
            "es": 'Geotermia con sondeo profundo'},
        'Grundwasser (Brunnen)': {
            "en": 'Groundwater (wells)',
            "tr": 'Yeraltı suyu (kuyular)',
            "es": 'Agua subterránea (pozos)'},
        'Größer, mehrere Kessel oder Heizkreise': {
            "en": 'Larger, several boilers or heating circuits',
            "tr": 'Daha büyük, birden çok kazan veya ısıtma devresi',
            "es": 'Mayor, varias calderas o circuitos de calefacción'},
        'Kamin ist für Pellets geeignet, nur Anschluss': {
            "en": 'Chimney is suitable for pellets, connection only',
            "tr": 'Baca pelete uygun, sadece bağlantı',
            "es": 'La chimenea es apta para pellets, solo conexión'},
        'Kunststoff (für Brennwertgeräte)': {
            "en": 'Plastic (for condensing boilers)',
            "tr": 'Plastik (yoğuşmalı cihazlar için)',
            "es": 'Plástico (para calderas de condensación)'},
        'Kunststofftank im Keller': {
            "en": 'Plastic tank in the basement',
            "tr": 'Bodrumda plastik tank',
            "es": 'Depósito de plástico en el sótano'},
        'Luft (Außengerät)': {
            "en": 'Air (outdoor unit)',
            "tr": 'Hava (dış ünite)',
            "es": 'Aire (unidad exterior)'},
        'Neuer Warmwasserspeicher': {
            "en": 'New hot water cylinder',
            "tr": 'Yeni sıcak su deposu',
            "es": 'Acumulador de agua caliente nuevo'},
        'Neues Abgasrohr in den Kamin einziehen': {
            "en": 'Pull a new flue liner into the chimney',
            "tr": 'Bacaya yeni baca borusu çekme',
            "es": 'Entubar la chimenea con un conducto nuevo'},
        'Pelletkessel': {
            "en": 'Pellet boiler',
            "tr": 'Pelet kazanı',
            "es": 'Caldera de pellets'},
        'Stahltank im Keller (wird vor Ort zerlegt)': {
            "en": 'Steel tank in the basement (cut up on site)',
            "tr": 'Bodrumda çelik tank (yerinde parçalanır)',
            "es": 'Depósito de acero en el sótano (se despieza in situ)'},
        'Vorhandener Speicher bleibt oder eigene Lösung': {
            "en": 'Existing cylinder stays or own solution',
            "tr": 'Mevcut depo kalır veya kendi çözümü',
            "es": 'Se mantiene el acumulador existente o solución propia'},
        'Wärmepumpe': {
            "en": 'Heat pump',
            "tr": 'Isı pompası',
            "es": 'Bomba de calor'},
        'Ölkessel': {
            "en": 'Oil boiler',
            "tr": 'Yağ kazanı',
            "es": 'Caldera de gasóleo'},
    },
    "QUOTE_LINES": {
        'Abgasrohr aus Edelstahl in den Kamin einziehen und anschließen': {
            "en": 'Pull a stainless steel flue liner into the chimney and connect it',
            "tr": 'Bacaya paslanmaz çelik baca borusu çekme ve bağlama',
            "es": 'Entubar la chimenea con conducto de acero inoxidable y conectarlo'},
        'Abgasrohr mit Abstandshaltern in den Kamin einziehen': {
            "en": 'Pull the flue liner with spacers into the chimney',
            "tr": 'Baca borusunu mesafe tutucularla bacaya çekme',
            "es": 'Entubar el conducto con separadores en la chimenea'},
        'Anfahrt und Einrichten': {
            "en": 'Travel and setting up',
            "tr": 'Yol ve hazırlık',
            "es": 'Desplazamiento y preparación'},
        'Aufstellung und hydraulische Einbindung': {
            "en": 'Installation and hydraulic integration',
            "tr": 'Kurulum ve hidrolik entegrasyon',
            "es": 'Instalación e integración hidráulica'},
        'Aufstellung, hydraulische Einbindung und Elektroanschluss': {
            "en": 'Installation, hydraulic integration and electrical connection',
            "tr": 'Kurulum, hidrolik entegrasyon ve elektrik bağlantısı',
            "es": 'Instalación, integración hidráulica y conexión eléctrica'},
        'Brennraum, Heizflächen und Austragung reinigen, Asche entsorgen, Abgaswerte messen': {
            "en": 'Clean the combustion chamber, heating surfaces and feed, dispose of the ash, measure flue gas values',
            "tr": 'Yanma odası, ısıtma yüzeyleri ve besleme sistemini temizleme, külü atma, baca gazı değerlerini ölçme',
            "es": 'Limpiar cámara de combustión, superficies de intercambio y alimentación, retirar cenizas, medir gases de combustión'},
        'Brunnenpumpe, Brunnenleitungen und Hauseinführung': {
            "en": 'Well pump, well pipes and house entry',
            "tr": 'Kuyu pompası, kuyu boruları ve bina girişi',
            "es": 'Bomba de pozo, tuberías del pozo y entrada a la casa'},
        'Entsorgung ölverschmutzter Reststoffe': {
            "en": 'Disposal of oil-contaminated residues',
            "tr": 'Yağla kirlenmiş artıkların bertarafı',
            "es": 'Eliminación de residuos contaminados con gasóleo'},
        'Erdsonden-Tiefenbohrung inkl. Sonden und Verfüllung': {
            "en": 'Borehole for ground probes incl. probes and backfill',
            "tr": 'Sondalar ve dolgu dahil toprak sondası derin sondajı',
            "es": 'Perforación para sondas geotérmicas incl. sondas y relleno'},
        'Erdtank freilegen und ausbauen oder stilllegen und verfüllen': {
            "en": 'Uncover and remove the underground tank, or decommission and fill it',
            "tr": 'Yeraltı tankını açığa çıkarıp sökme veya devre dışı bırakıp doldurma',
            "es": 'Descubrir y retirar el depósito enterrado, o inutilizarlo y rellenarlo'},
        'Flächenkollektor verlegen inkl. Erdarbeiten': {
            "en": 'Lay a horizontal ground collector incl. earthworks',
            "tr": 'Toprak işleri dahil yatay kolektör döşeme',
            "es": 'Instalar colector horizontal incl. movimiento de tierras'},
        'Heizkreisverteiler setzen, an die Heizung anschließen, Druckprobe': {
            "en": 'Fit the heating manifold, connect to the heating, pressure test',
            "tr": 'Isıtma dağıtıcısını takma, ısıtmaya bağlama, basınç testi',
            "es": 'Colocar el colector de calefacción, conectarlo a la calefacción, prueba de presión'},
        'Heizkurve, Pumpe und Absenkzeiten einstellen': {
            "en": 'Set the heating curve, pump and setback times',
            "tr": 'Isıtma eğrisi, pompa ve düşürme sürelerini ayarlama',
            "es": 'Ajustar curva de calefacción, bomba y horarios de reducción'},
        'Heizkörper gegen einen größeren tauschen': {
            "en": 'Replace a radiator with a larger one',
            "tr": 'Radyatörü daha büyüğüyle değiştirme',
            "es": 'Cambiar un radiador por uno más grande'},
        'Heizrohr einlegen und befestigen': {
            "en": 'Lay and fix the heating pipe',
            "tr": 'Isıtma borusunu yerleştirme ve sabitleme',
            "es": 'Colocar y fijar el tubo de calefacción'},
        'Inbetriebnahme, Einregulierung und Einweisung': {
            "en": 'Commissioning, adjustment and handover',
            "tr": 'Devreye alma, ayar ve kullanım eğitimi',
            "es": 'Puesta en marcha, regulación e instrucción'},
        'Kanäle verfüllen und glätten': {
            "en": 'Fill and smooth the channels',
            "tr": 'Kanalları doldurma ve düzeltme',
            "es": 'Rellenar y alisar las rozas'},
        'Kleinmaterial und Dichtungen': {
            "en": 'Small parts and seals',
            "tr": 'Küçük malzeme ve contalar',
            "es": 'Material menudo y juntas'},
        'Mündungsabschluss, Reinigungsöffnung und Anschluss am Wärmeerzeuger': {
            "en": 'Chimney cap, cleaning opening and connection to the heat generator',
            "tr": 'Baca başlığı, temizleme kapağı ve ısı üretecine bağlantı',
            "es": 'Remate de chimenea, registro de limpieza y conexión al generador de calor'},
        'Pelletkessel bis 15 kW inkl. Regelung': {
            "en": 'Pellet boiler up to 15 kW incl. controls',
            "tr": "Kontrol ünitesi dahil 15 kW'a kadar pelet kazanı",
            "es": 'Caldera de pellets hasta 15 kW incl. regulación'},
        'Pelletlager (Gewebesilo oder Lagerraum-Ausbau)': {
            "en": 'Pellet store (fabric silo or storeroom fit-out)',
            "tr": 'Pelet deposu (kumaş silo veya depo odası düzenlemesi)',
            "es": 'Almacén de pellets (silo textil o adecuación de un cuarto)'},
        'Pelletzuführung (Saug- oder Schneckenaustragung)': {
            "en": 'Pellet feed (suction or auger system)',
            "tr": 'Pelet besleme (vakumlu veya helezonlu)',
            "es": 'Alimentación de pellets (por aspiración o sinfín)'},
        'Prüfergebnis schriftlich dokumentieren': {
            "en": 'Document the result in writing',
            "tr": 'Kontrol sonucunu yazılı belgeleme',
            "es": 'Documentar el resultado por escrito'},
        'Prüfung von Wärmeerzeuger, Umwälzpumpe, Dämmung und Vorlauftemperatur': {
            "en": 'Check of heat generator, circulation pump, insulation and flow temperature',
            "tr": 'Isı üreteci, sirkülasyon pompası, yalıtım ve gidiş suyu sıcaklığı kontrolü',
            "es": 'Revisión de generador de calor, bomba de circulación, aislamiento y temperatura de impulsión'},
        'Pufferspeicher': {
            "en": 'Buffer tank',
            "tr": 'Tampon tank',
            "es": 'Depósito de inercia'},
        'Pufferspeicher einbinden': {
            "en": 'Connect a buffer tank',
            "tr": 'Tampon tankı bağlama',
            "es": 'Integrar depósito de inercia'},
        'Rauchrohr zum vorhandenen Kamin anschließen': {
            "en": 'Connect the flue pipe to the existing chimney',
            "tr": 'Duman borusunu mevcut bacaya bağlama',
            "es": 'Conectar el tubo de humos a la chimenea existente'},
        'Raumweise Heizlastberechnung': {
            "en": 'Room-by-room heat load calculation',
            "tr": 'Oda bazında ısı yükü hesabı',
            "es": 'Cálculo de carga térmica por estancias'},
        'Reinigungs- und Entsorgungsnachweis ausstellen': {
            "en": 'Issue the cleaning and disposal certificate',
            "tr": 'Temizlik ve bertaraf belgesi düzenleme',
            "es": 'Emitir el certificado de limpieza y eliminación'},
        'Restöl abpumpen und entsorgen, je angefangene 1.000 l': {
            "en": 'Pump out and dispose of remaining oil, per started 1,000 l',
            "tr": 'Kalan yakıtı pompalayıp bertaraf etme, başlanan her 1.000 l',
            "es": 'Bombear y eliminar el gasóleo restante, por cada 1.000 l empezados'},
        'Rohrkanäle in den Estrich fräsen und absaugen': {
            "en": 'Mill pipe channels into the screed and vacuum',
            "tr": 'Şapaya boru kanalları frezeleme ve süpürme',
            "es": 'Fresar rozas en la solera y aspirar'},
        'Saug- und Schluckbrunnen bohren und ausbauen': {
            "en": 'Drill and complete the supply and return wells',
            "tr": 'Emme ve dönüş kuyularını açma ve donatma',
            "es": 'Perforar y equipar los pozos de captación y retorno'},
        'Soleleitungen, Soleverteiler und Hauseinführung': {
            "en": 'Brine pipes, brine manifold and house entry',
            "tr": 'Salamura boruları, salamura dağıtıcısı ve bina girişi',
            "es": 'Tuberías de salmuera, colector de salmuera y entrada a la casa'},
        'Stahltank vor Ort zerlegen (Kaltschnitt)': {
            "en": 'Cut up the steel tank on site (cold cutting)',
            "tr": 'Çelik tankı yerinde parçalama (soğuk kesim)',
            "es": 'Despiezar el depósito de acero in situ (corte en frío)'},
        'Tank absaugen, Ölschlamm entfernen und Tank reinigen': {
            "en": 'Pump out the tank, remove oil sludge and clean the tank',
            "tr": 'Tankı boşaltma, yağ çamurunu alma ve tankı temizleme',
            "es": 'Vaciar el depósito, retirar los lodos y limpiarlo'},
        'Tank, Leitungen und Armaturen demontieren und abtransportieren': {
            "en": 'Dismantle and remove tank, pipes and fittings',
            "tr": 'Tank, borular ve armatürleri sökme ve taşıma',
            "es": 'Desmontar y retirar depósito, tuberías y valvulería'},
        'Wartung nach Herstellervorgabe: Sichtprüfung, Reinigung, Funktions- und Dichtheitsprüfung, Wartungsprotokoll': {
            "en": "Service to manufacturer's instructions: visual check, cleaning, function and leak test, service report",
            "tr": 'Üretici talimatına göre bakım: gözle kontrol, temizlik, fonksiyon ve sızdırmazlık testi, bakım raporu',
            "es": 'Mantenimiento según el fabricante: inspección visual, limpieza, prueba de funcionamiento y estanqueidad, informe de mantenimiento'},
        'Zählerschrank bzw. Zählerplatz für die Wärmepumpe ertüchtigen': {
            "en": 'Upgrade the meter cabinet or meter position for the heat pump',
            "tr": 'Isı pompası için sayaç panosunu veya sayaç yerini güçlendirme',
            "es": 'Adecuar el cuadro o el emplazamiento del contador para la bomba de calor'},
        'Ölbrenner reinigen, Düse und Ölfilter tauschen, Verbrennung einstellen und Abgaswerte messen': {
            "en": 'Clean the oil burner, replace nozzle and oil filter, adjust combustion and measure flue gas values',
            "tr": 'Yağ brülörünü temizleme, meme ve yağ filtresini değiştirme, yanmayı ayarlama ve baca gazı değerlerini ölçme',
            "es": 'Limpiar el quemador de gasóleo, cambiar boquilla y filtro, ajustar la combustión y medir gases'},
    },
    "NOTES": {
        'Der vorhandene Estrich muss tragfähig und dick genug für die Rohrkanäle sein. Estrichstärke und Lage vorhandener Leitungen werden vor dem Fräsen geprüft.': {
            "en": 'The existing screed must be sound and thick enough for the pipe channels. Screed thickness and the position of existing pipes and cables are checked before milling.',
            "tr": 'Mevcut şap taşıyıcı olmalı ve boru kanalları için yeterince kalın olmalıdır. Şap kalınlığı ve mevcut hatların konumu frezelemeden önce kontrol edilir.',
            "es": 'La solera existente debe ser resistente y lo bastante gruesa para las rozas. El espesor y la posición de las instalaciones existentes se comprueban antes de fresar.'},
        'Geprüft werden die Einstellung des Wärmeerzeugers, die Umwälzpumpe, die Dämmung von Rohrleitungen und Armaturen und die mögliche Absenkung der Vorlauftemperatur. Das Ergebnis wird schriftlich dokumentiert.': {
            "en": "The check covers the heat generator's settings, the circulation pump, the insulation of pipes and fittings and a possible lowering of the flow temperature. The result is documented in writing.",
            "tr": 'Isı üretecinin ayarları, sirkülasyon pompası, boru ve armatürlerin yalıtımı ve gidiş suyu sıcaklığının olası düşürülmesi kontrol edilir. Sonuç yazılı olarak belgelenir.',
            "es": 'Se revisan los ajustes del generador de calor, la bomba de circulación, el aislamiento de tuberías y valvulería y la posible reducción de la temperatura de impulsión. El resultado se documenta por escrito.'},
        'Heizungsprüfung nach § 60b Gebäudemodernisierungsgesetz (bis Juli 2026 GEG; Stand 12/2026, bitte prüfen): vorgeschrieben für wasserführende Heizungen, die keine Wärmepumpe sind, in Gebäuden mit mindestens sechs Wohnungen oder Nutzungseinheiten; bei Einbau vor dem 1. Oktober 2009 bis zum 30. September 2027, sonst binnen eines Jahres nach Ablauf von 15 Jahren. Geprüft werden die Einstellung des Wärmeerzeugers, die Umwälzpumpe, die Dämmung von Rohrleitungen und Armaturen und die mögliche Absenkung der Vorlauftemperatur. Das Ergebnis wird schriftlich dokumentiert.': {
            "en": "Heating check under § 60b of the German Building Modernisation Act (GEG until July 2026; as of 12/2026, please verify): required for water-based heating systems other than heat pumps in buildings with at least six dwellings or units; if installed before 1 October 2009 by 30 September 2027, otherwise within one year after 15 years. The check covers the heat generator's settings, the circulation pump, the insulation of pipes and fittings and a possible lowering of the flow temperature. The result is documented in writing.",
            "tr": "Alman Bina Modernizasyon Kanunu § 60b uyarınca ısıtma kontrolü (Temmuz 2026'ya kadar GEG; durum 12/2026, lütfen kontrol edin): en az altı daire veya kullanım birimi bulunan binalarda ısı pompası olmayan sulu ısıtma sistemleri için zorunludur; 1 Ekim 2009'dan önce kurulduysa 30 Eylül 2027'ye kadar, aksi halde 15 yıl dolduktan sonraki bir yıl içinde. Isı üretecinin ayarları, sirkülasyon pompası, boru ve armatürlerin yalıtımı ve gidiş suyu sıcaklığının olası düşürülmesi kontrol edilir. Sonuç yazılı olarak belgelenir.",
            "es": 'Revisión de la calefacción según el § 60b de la Ley alemana de modernización de edificios (GEG hasta julio de 2026; estado 12/2026, compruébelo): obligatoria para calefacciones por agua que no sean bombas de calor en edificios con al menos seis viviendas o unidades; si se instaló antes del 1 de octubre de 2009, hasta el 30 de septiembre de 2027, y si no, en el plazo de un año tras cumplir 15 años. Se revisan los ajustes del generador de calor, la bomba de circulación, el aislamiento de tuberías y valvulería y la posible reducción de la temperatura de impulsión. El resultado se documenta por escrito.'},
        'Den alten Öltank gleich mit entsorgen lassen.': {
            "en": 'Have the old oil tank disposed of at the same time.',
            "tr": 'Eski yakıt tankını da aynı anda bertaraf ettirin.',
            "es": 'Retirar a la vez el depósito de gasóleo antiguo.'},
        'Jährliche Wartung der neuen Wärmepumpe.': {
            "en": 'Yearly service of the new heat pump.',
            "tr": 'Yeni ısı pompasının yıllık bakımı.',
            "es": 'Mantenimiento anual de la nueva bomba de calor.'},
        'Jährliche Wartung des neuen Pelletkessels.': {
            "en": 'Yearly service of the new pellet boiler.',
            "tr": 'Yeni pelet kazanının yıllık bakımı.',
            "es": 'Mantenimiento anual de la nueva caldera de pellets.'},
    },
}
for _name, _rows in _HEIZUNG_WAVE_E_P09A.items():
    _table = globals()[_name]
    assert not set(_rows) & set(_table), "Wave E P09a row duplicates an existing row"
    _table.update(_rows)
# The heat pump's unit and installation lines were split (wide3.py); their old
# wording is printed nowhere any more.
for _old in ('Wärmepumpe inkl. Speicher', 'Aufstellung, Hydraulik und Elektroanschluss'):
    for _table in (ESTIMATE_STRINGS, NOTES, QUOTE_LINES, OPTIONS, QUESTIONS, AXES, JOB_TITLES):
        _table.pop(_old, None)
# ── end Wave E P09a ──


# ── Wave E P09b: solar, Solarthermie, PV service, Klima Multisplit ──
_WAVE_E_P09B: dict[str, dict[str, dict[str, str]]] = {
    "JOB_TITLES": {
        'PV-Batteriespeicher nachrüsten': {
            "en": 'Retrofit a PV battery', "tr": 'GES batarya deposu sonradan ekleme',
            "es": 'Añadir una batería a la instalación fotovoltaica'},
        'PV-Anlage reinigen': {
            "en": 'Clean a PV system', "tr": 'GES panellerini temizleme',
            "es": 'Limpiar la instalación fotovoltaica'},
        'PV-Anlage prüfen (Anlagencheck)': {
            "en": 'Inspect a PV system (system check)', "tr": 'GES kontrolü (sistem kontrolü)',
            "es": 'Revisar la instalación fotovoltaica (revisión)'},
        'Solarthermie-Anlage einbauen': {
            "en": 'Install a solar thermal system', "tr": 'Güneş enerjili sıcak su sistemi kurma',
            "es": 'Instalar un sistema solar térmico'},
        'Dezentrale Wohnraumlüftung einbauen': {
            "en": 'Install decentralised home ventilation', "tr": 'Merkezi olmayan konut havalandırması kurma',
            "es": 'Instalar ventilación descentralizada'},
    },
    "QUESTIONS": {
        'Wechselrichter für den Speicher': {
            "en": 'Inverter for the battery', "tr": 'Batarya için invertör',
            "es": 'Inversor para la batería'},
        'Anlage speist bisher voll ein (Umbau auf Eigenverbrauch)': {
            "en": 'System currently feeds everything into the grid (convert to self-consumption)',
            "tr": 'Sistem şu an tüm elektriği şebekeye veriyor (öz tüketime dönüştürme)',
            "es": 'La instalación vierte hoy todo a la red (cambio a autoconsumo)'},
        'Not- oder Ersatzstrom gewünscht': {
            "en": 'Emergency or backup power wanted', "tr": 'Acil durum veya yedek elektrik isteniyor',
            "es": 'Se desea corriente de emergencia o de respaldo'},
        'Dach und Umgebung': {
            "en": 'Roof and surroundings', "tr": 'Çatı ve çevre',
            "es": 'Tejado y entorno'},
        'Anlass der Prüfung': {
            "en": 'Reason for the check', "tr": 'Kontrolün nedeni',
            "es": 'Motivo de la revisión'},
        'Batteriespeicher mitprüfen': {
            "en": 'Also check the battery', "tr": 'Bataryayı da kontrol et',
            "es": 'Revisar también la batería'},
        'Wofür soll die Anlage arbeiten?': {
            "en": 'What should the system do?', "tr": 'Sistem ne için çalışmalı?',
            "es": '¿Para qué debe servir la instalación?'},
        'Kollektorfläche für das Warmwasser (Richtwert 1,5 m² je Person)': {
            "en": 'Collector area for hot water (guide: 1.5 m² per person)',
            "tr": 'Sıcak su için kolektör alanı (yaklaşık kişi başı 1,5 m²)',
            "es": 'Superficie de captadores para agua caliente (orientativo: 1,5 m² por persona)'},
        'Kollektorart': {
            "en": 'Collector type', "tr": 'Kolektör türü',
            "es": 'Tipo de captador'},
        'Batteriespeicher dazu (kWh, 0 = ohne)': {
            "en": 'Battery as well (kWh, 0 = none)', "tr": 'Batarya da (kWh, 0 = yok)',
            "es": 'Con batería (kWh, 0 = sin)'},
        'Weitere Innengeräte (Multisplit)': {
            "en": 'Further indoor units (multi-split)', "tr": 'Ek iç üniteler (multi split)',
            "es": 'Unidades interiores adicionales (multisplit)'},
        'Soll die Anlage auch heizen?': {
            "en": 'Should the unit also heat?', "tr": 'Cihaz ısıtma da yapsın mı?',
            "es": '¿Debe el equipo también calentar?'},
        'Geräte, bei denen Kältemittel nachgefüllt wird': {
            "en": 'Units that need refrigerant topped up', "tr": 'Soğutucu akışkan eklenecek cihazlar',
            "es": 'Equipos a los que se recarga refrigerante'},
        # Buyer questions (lead form)
        'Wie viele Räume sollen zusätzlich ein Innengerät bekommen? (0, wenn es nur ein Raum ist)': {
            "en": 'How many more rooms should get an indoor unit? (0 if it is just one room)',
            "tr": 'Kaç oda daha iç ünite almalı? (Tek oda ise 0)',
            "es": '¿Cuántas habitaciones más deben tener unidad interior? (0 si es solo una)'},
        'Sollen wir das Klimagerät mitbringen? (Nein, wenn Sie es selbst kaufen)': {
            "en": 'Should we supply the air conditioner? (No if you buy it yourself)',
            "tr": 'Klimayı biz mi getirelim? (Kendiniz alıyorsanız hayır)',
            "es": '¿Traemos nosotros el aire acondicionado? (No, si lo compra usted)'},
        'Wo soll das Außengerät hin?': {
            "en": 'Where should the outdoor unit go?', "tr": 'Dış ünite nereye konsun?',
            "es": '¿Dónde irá la unidad exterior?'},
        'Soll die Anlage im Winter auch heizen?': {
            "en": 'Should the unit also heat in winter?', "tr": 'Cihaz kışın ısıtma da yapsın mı?',
            "es": '¿Debe el equipo calentar también en invierno?'},
        'Wie viele Innengeräte sollen gewartet werden?': {
            "en": 'How many indoor units should be serviced?', "tr": 'Kaç iç ünitenin bakımı yapılsın?',
            "es": '¿Cuántas unidades interiores hay que mantener?'},
        'Soll das Innengerät gründlich tiefengereinigt werden (z. B. weil es muffig riecht)?': {
            "en": 'Should the indoor unit get a deep clean (for example because it smells musty)?',
            "tr": 'İç ünite derinlemesine temizlensin mi (ör. küf kokusu varsa)?',
            "es": '¿Hay que limpiar a fondo la unidad interior (p. ej. porque huele a humedad)?'},
        'Wie groß soll der Speicher werden (kWh)?': {
            "en": 'How large should the battery be (kWh)?', "tr": 'Batarya ne kadar büyük olsun (kWh)?',
            "es": '¿De qué tamaño debe ser la batería (kWh)?'},
        'Hat Ihre Anlage schon einen speicherfähigen Hybridwechselrichter?': {
            "en": 'Does your system already have a battery-ready hybrid inverter?',
            "tr": 'Sisteminizde bataryaya uygun hibrit invertör var mı?',
            "es": '¿Tiene ya su instalación un inversor híbrido apto para batería?'},
        'Speist Ihre Anlage bisher den ganzen Strom ins Netz ein?': {
            "en": 'Does your system currently feed all its power into the grid?',
            "tr": 'Sisteminiz şu an tüm elektriği şebekeye mi veriyor?',
            "es": '¿Vierte hoy su instalación toda la electricidad a la red?'},
        'Möchten Sie bei einem Stromausfall Strom aus dem Speicher nutzen?': {
            "en": 'Would you like to use power from the battery during a power cut?',
            "tr": 'Elektrik kesintisinde bataryadan elektrik kullanmak ister misiniz?',
            "es": '¿Quiere usar la batería durante un corte de luz?'},
        'Wie groß ist Ihre PV-Anlage (kWp)? Das steht auf dem Datenblatt oder der Rechnung.': {
            "en": 'How large is your PV system (kWp)? It is on the data sheet or the invoice.',
            "tr": 'GES sisteminiz ne büyüklükte (kWp)? Bilgi formunda veya faturada yazar.',
            "es": '¿Qué potencia tiene su instalación (kWp)? Figura en la ficha técnica o la factura.'},
        'Wo liegt die Anlage?': {
            "en": 'Where is the system?', "tr": 'Sistem nerede?',
            "es": '¿Dónde está la instalación?'},
        'Warum soll die Anlage geprüft werden?': {
            "en": 'Why should the system be checked?', "tr": 'Sistem neden kontrol edilsin?',
            "es": '¿Por qué hay que revisar la instalación?'},
        'Gehört ein Batteriespeicher zur Anlage?': {
            "en": 'Is there a battery with the system?', "tr": 'Sistemde batarya var mı?',
            "es": '¿La instalación tiene batería?'},
        'Soll die Anlage nur Warmwasser liefern oder auch die Heizung unterstützen?': {
            "en": 'Should the system provide hot water only, or support the heating too?',
            "tr": 'Sistem sadece sıcak su mu versin, yoksa ısıtmaya da destek mi olsun?',
            "es": '¿Debe dar solo agua caliente o apoyar también la calefacción?'},
        'Wie steil ist das Dach?': {
            "en": 'How steep is the roof?', "tr": 'Çatı ne kadar dik?',
            "es": '¿Qué inclinación tiene el tejado?'},
    },
    "OPTIONS": {
        'Neuer Batterie- oder Hybridwechselrichter': {
            "en": 'New battery or hybrid inverter', "tr": 'Yeni batarya veya hibrit invertör',
            "es": 'Inversor de batería o híbrido nuevo'},
        'Speicherfähiger Hybridwechselrichter ist vorhanden': {
            "en": 'A battery-ready hybrid inverter is already there', "tr": 'Bataryaya uygun hibrit invertör mevcut',
            "es": 'Ya hay un inversor híbrido apto para batería'},
        'Notstrom-Steckdose am Speicher': {
            "en": 'Emergency socket on the battery', "tr": 'Batarya üzerinde acil durum prizi',
            "es": 'Toma de emergencia en la batería'},
        'Ersatzstrom für das ganze Haus': {
            "en": 'Backup power for the whole house', "tr": 'Tüm ev için yedek elektrik',
            "es": 'Corriente de respaldo para toda la casa'},
        'Schrägdach ab 20°, Wohngebiet': {
            "en": 'Pitched roof from 20°, residential area', "tr": '20° ve üzeri eğimli çatı, konut bölgesi',
            "es": 'Tejado inclinado desde 20°, zona residencial'},
        'Flachdach oder flach geneigt (unter 15°)': {
            "en": 'Flat or low-pitched roof (under 15°)', "tr": 'Düz veya az eğimli çatı (15° altı)',
            "es": 'Tejado plano o poco inclinado (menos de 15°)'},
        'Nähe Industrie, Hauptstraße, Bahn oder Landwirtschaft': {
            "en": 'Near industry, a main road, a railway or farming', "tr": 'Sanayi, ana yol, demiryolu veya tarım yakınında',
            "es": 'Cerca de industria, carretera principal, vía férrea o explotación agrícola'},
        'Regelmäßige Prüfung': {
            "en": 'Regular check', "tr": 'Düzenli kontrol',
            "es": 'Revisión periódica'},
        'Die Anlage bringt weniger Ertrag': {
            "en": 'The system yields less', "tr": 'Sistem daha az üretiyor',
            "es": 'La instalación rinde menos'},
        'Nach Sturm, Hagel oder Schnee': {
            "en": 'After a storm, hail or snow', "tr": 'Fırtına, dolu veya kar sonrası',
            "es": 'Tras tormenta, granizo o nieve'},
        'Nur Warmwasser': {
            "en": 'Hot water only', "tr": 'Sadece sıcak su',
            "es": 'Solo agua caliente'},
        'Warmwasser und Heizungsunterstützung': {
            "en": 'Hot water and heating support', "tr": 'Sıcak su ve ısıtma desteği',
            "es": 'Agua caliente y apoyo a la calefacción'},
        'Flachkollektor': {
            "en": 'Flat-plate collector', "tr": 'Düz kolektör',
            "es": 'Captador plano'},
        'Vakuumröhrenkollektor': {
            "en": 'Evacuated-tube collector', "tr": 'Vakum tüplü kolektör',
            "es": 'Captador de tubos de vacío'},
        # Buyer question options
        'Auf den Boden, z. B. Terrasse oder Garten': {
            "en": 'On the ground, for example terrace or garden', "tr": 'Yere, ör. teras veya bahçe',
            "es": 'En el suelo, p. ej. terraza o jardín'},
        'An die Hauswand': {
            "en": 'On the outside wall', "tr": 'Dış duvara',
            "es": 'En la fachada'},
        'Normal geneigt': {
            "en": 'Normal pitch', "tr": 'Normal eğimli',
            "es": 'Inclinación normal'},
        'Steil': {
            "en": 'Steep', "tr": 'Dik',
            "es": 'Empinado'},
        'Sehr steil oder mit vielen Gauben': {
            "en": 'Very steep or with many dormers', "tr": 'Çok dik veya çok sayıda çatı penceresi',
            "es": 'Muy empinado o con muchas buhardillas'},
        # Photo requests (lead form)
        'Die Wand innen, an die das Innengerät soll': {
            "en": 'The inside wall where the indoor unit should go', "tr": 'İç ünitenin takılacağı iç duvar',
            "es": 'La pared interior donde irá la unidad interior'},
        'Den Platz für das Außengerät von außen': {
            "en": 'The spot for the outdoor unit, from outside', "tr": 'Dış ünitenin yeri, dışarıdan',
            "es": 'El sitio de la unidad exterior, desde fuera'},
        'Das Innengerät': {
            "en": 'The indoor unit', "tr": 'İç ünite',
            "es": 'La unidad interior'},
        'Das Außengerät mit dem Typenschild': {
            "en": 'The outdoor unit with its rating plate', "tr": 'Etiketiyle birlikte dış ünite',
            "es": 'La unidad exterior con su placa de características'},
        'Den Wechselrichter mit dem Typenschild': {
            "en": 'The inverter with its rating plate', "tr": 'Etiketiyle birlikte invertör',
            "es": 'El inversor con su placa de características'},
        'Den geöffneten Zählerschrank': {
            "en": 'The meter cabinet, opened', "tr": 'Açık sayaç panosu',
            "es": 'El armario de contadores abierto'},
        'Den Raum, in dem der Speicher stehen soll': {
            "en": 'The room where the battery should stand', "tr": 'Bataryanın duracağı oda',
            "es": 'La habitación donde irá la batería'},
        'Die Module auf dem Dach, vom Boden aus': {
            "en": 'The modules on the roof, from the ground', "tr": 'Çatıdaki paneller, yerden',
            "es": 'Los módulos del tejado, desde el suelo'},
        'Eine verschmutzte Stelle aus der Nähe, falls möglich': {
            "en": 'A dirty spot close up, if possible', "tr": 'Mümkünse kirli bir yer yakından',
            "es": 'Una zona sucia de cerca, si es posible'},
        'Den Wechselrichter mit Typenschild und Anzeige': {
            "en": 'The inverter with its rating plate and display', "tr": 'Etiketi ve ekranıyla invertör',
            "es": 'El inversor con su placa y su pantalla'},
        'Die Dachfläche, auf die die Kollektoren sollen': {
            "en": 'The roof area where the collectors should go', "tr": 'Kolektörlerin konacağı çatı yüzeyi',
            "es": 'La parte del tejado donde irán los captadores'},
        'Den Heizraum mit dem Warmwasserspeicher': {
            "en": 'The boiler room with the hot water tank', "tr": 'Sıcak su deposuyla kazan dairesi',
            "es": 'La sala de calderas con el acumulador de agua caliente'},
    },
    "QUOTE_LINES": {
        'Batteriespeicher (Batteriemodule und Batteriemanagement)': {
            "en": 'Battery storage (battery modules and battery management)',
            "tr": 'Batarya deposu (batarya modülleri ve batarya yönetimi)',
            "es": 'Batería (módulos de batería y gestión de batería)'},
        'Batterie- bzw. Hybridwechselrichter': {
            "en": 'Battery or hybrid inverter', "tr": 'Batarya veya hibrit invertör',
            "es": 'Inversor de batería o híbrido'},
        'Speicher aufstellen, AC-/DC-Anschluss, Leitungen und Schutzorgane': {
            "en": 'Set up the battery, AC/DC connection, cables and protective devices',
            "tr": 'Bataryayı kurma, AC/DC bağlantı, kablolar ve koruma elemanları',
            "es": 'Colocar la batería, conexión CA/CC, cableado y protecciones'},
        'Inbetriebnahme, Energiemanagement einrichten, Einweisung': {
            "en": 'Commissioning, energy management set-up, handover',
            "tr": 'Devreye alma, enerji yönetimi kurulumu, bilgilendirme',
            "es": 'Puesta en marcha, configuración de la gestión energética, explicación'},
        'Umbau von Volleinspeisung auf Eigenverbrauch': {
            "en": 'Conversion from full grid feed-in to self-consumption',
            "tr": 'Tam şebeke beslemesinden öz tüketime dönüşüm',
            "es": 'Cambio de vertido total a autoconsumo'},
        'Anfahrt, Sicherung und Aufbau der Reinigungsanlage': {
            "en": 'Travel, safety set-up and cleaning rig', "tr": 'Yol, güvenlik önlemleri ve temizlik ekipmanının kurulumu',
            "es": 'Desplazamiento, aseguramiento y montaje del equipo de limpieza'},
        'Module mit Reinstwasser und weicher Bürste reinigen': {
            "en": 'Clean the modules with purified water and a soft brush',
            "tr": 'Panelleri saf su ve yumuşak fırçayla temizleme',
            "es": 'Limpiar los módulos con agua purificada y cepillo suave'},
        'Taubenschutz-Gitter rund um das Modulfeld montieren': {
            "en": 'Fit pigeon mesh around the module array', "tr": 'Panel alanının çevresine güvercin önleyici tel takma',
            "es": 'Montar malla antipalomas alrededor del campo de módulos'},
        'Thermografie- bzw. Drohnencheck der Module': {
            "en": 'Thermal imaging or drone check of the modules', "tr": 'Panellerin termografi veya drone kontrolü',
            "es": 'Termografía o revisión con dron de los módulos'},
        'Sicht- und Funktionsprüfung, Isolations- und Strangmessung nach DIN EN 62446-1': {
            "en": 'Visual and function check, insulation and string measurement to DIN EN 62446-1',
            "tr": 'DIN EN 62446-1 uyarınca gözle ve işlev kontrolü, yalıtım ve dizi ölçümü',
            "es": 'Inspección visual y funcional, medición de aislamiento y de strings según DIN EN 62446-1'},
        'Prüfprotokoll mit Messwerten': {
            "en": 'Test report with measured values', "tr": 'Ölçüm değerleriyle kontrol tutanağı',
            "es": 'Protocolo de revisión con valores medidos'},
        'Batteriespeicher und Schutzeinrichtungen prüfen': {
            "en": 'Check the battery and protective devices', "tr": 'Batarya ve koruma düzeneklerini kontrol etme',
            "es": 'Revisar la batería y las protecciones'},
        'Kollektoren auf dem Dach montieren': {
            "en": 'Mount the collectors on the roof', "tr": 'Kolektörleri çatıya monte etme',
            "es": 'Montar los captadores en el tejado'},
        'Zusätzliche Kollektorfläche für die Heizungsunterstützung': {
            "en": 'Additional collector area for heating support', "tr": 'Isıtma desteği için ek kolektör alanı',
            "es": 'Superficie de captadores adicional para apoyo a la calefacción'},
        'Solarspeicher (bivalent) mit Solarstation und Regelung': {
            "en": 'Solar tank (twin-coil) with solar station and controller',
            "tr": 'Güneş deposu (çift serpantinli), güneş istasyonu ve kontrol ünitesiyle',
            "es": 'Acumulador solar (bivalente) con estación solar y regulación'},
        'Kombi- bzw. Pufferspeicher mit Solarstation und Regelung': {
            "en": 'Combi or buffer tank with solar station and controller',
            "tr": 'Kombi veya tampon depo, güneş istasyonu ve kontrol ünitesiyle',
            "es": 'Acumulador combinado o de inercia con estación solar y regulación'},
        'Solarleitungen gedämmt vom Dach zum Speicher, Dachdurchführung': {
            "en": 'Insulated solar pipes from the roof to the tank, roof penetration',
            "tr": 'Çatıdan depoya yalıtımlı güneş boruları, çatı geçişi',
            "es": 'Tuberías solares aisladas del tejado al acumulador, pasatejados'},
        'Einbindung in die Heizung und Regelung': {
            "en": 'Connection to the heating and its controls', "tr": 'Isıtma sistemine ve kontrole bağlama',
            "es": 'Integración en la calefacción y su regulación'},
        'Befüllen mit Solarflüssigkeit, Entlüften, Inbetriebnahme': {
            "en": 'Fill with solar fluid, bleed, commission', "tr": 'Güneş sıvısıyla doldurma, hava alma, devreye alma',
            "es": 'Llenado con fluido solar, purgado, puesta en marcha'},
        'Kernbohrung durch die Außenwand': {
            "en": 'Core drilling through the outside wall', "tr": 'Dış duvardan karot delme',
            "es": 'Perforación con corona a través del muro exterior'},
        'Lüftungsgerät mit Wärmerückgewinnung': {
            "en": 'Ventilation unit with heat recovery', "tr": 'Isı geri kazanımlı havalandırma cihazı',
            "es": 'Equipo de ventilación con recuperación de calor'},
        'Gerät einsetzen, abdichten, Innenblende und Außenhaube montieren': {
            "en": 'Fit and seal the unit, mount the inner cover and outer hood',
            "tr": 'Cihazı yerleştirme, sızdırmazlık, iç kapak ve dış başlığı takma',
            "es": 'Colocar y sellar el equipo, montar embellecedor interior y sombrerete exterior'},
        'Batteriespeicher': {
            "en": 'Battery storage', "tr": 'Batarya deposu',
            "es": 'Batería'},
        'Weiteres Innengerät montieren, Leitungen und Wanddurchbruch': {
            "en": 'Mount a further indoor unit, pipes and wall opening',
            "tr": 'Ek iç ünite montajı, borular ve duvar delme',
            "es": 'Montar otra unidad interior, tuberías y paso por muro'},
        'Weiteres Innengerät (Multisplit, Mehrpreis Gerät)': {
            "en": 'Further indoor unit (multi-split, extra cost of the unit)',
            "tr": 'Ek iç ünite (multi split, cihaz fiyat farkı)',
            "es": 'Unidad interior adicional (multisplit, sobreprecio del equipo)'},
        'Kältemittel nachfüllen': {
            "en": 'Top up refrigerant', "tr": 'Soğutucu akışkan ekleme',
            "es": 'Recargar refrigerante'},
    },
    "NOTES": {
        'Reicht der vorhandene Zählerschrank für den Speicher nicht aus, wird seine Erneuerung gesondert angeboten.': {
            "en": 'If the existing meter cabinet is not adequate for the battery, its renewal is quoted separately.',
            "tr": 'Mevcut sayaç panosu batarya için yetersizse yenilenmesi ayrıca teklif edilir.',
            "es": 'Si el armario de contadores no es suficiente para la batería, su renovación se presupuesta aparte.'},
        'Entgelte und Auflagen des Netzbetreibers gehören nicht zu diesem Angebot.': {
            "en": 'Grid operator fees and requirements are not part of this quote.',
            "tr": 'Şebeke işletmecisinin ücretleri ve şartları bu teklifin parçası değildir.',
            "es": 'Las tasas y exigencias del operador de red no forman parte de este presupuesto.'},
        'Für Not- oder Ersatzstrom sind eine Umschalteinrichtung und zusätzliche Verdrahtung nötig; sie werden nach Besichtigung gesondert angeboten.': {
            "en": 'Emergency or backup power needs a changeover device and extra wiring; these are quoted separately after a site visit.',
            "tr": 'Acil durum veya yedek elektrik için bir aktarma düzeneği ve ek kablolama gerekir; bunlar keşiften sonra ayrıca teklif edilir.',
            "es": 'La corriente de emergencia o de respaldo requiere un conmutador y cableado adicional; se presupuestan aparte tras una visita.'},
        'Gereinigt wird mit aufbereitetem Wasser und weicher Bürste, ohne Reinigungsmittel.': {
            "en": 'Cleaning uses treated water and a soft brush, without cleaning agents.',
            "tr": 'Temizlik arıtılmış su ve yumuşak fırçayla, temizlik maddesi kullanmadan yapılır.',
            "es": 'Se limpia con agua tratada y cepillo suave, sin productos de limpieza.'},
        'Richtwert für die nächste Reinigung: auf einem Schrägdach ab 20° in einem Wohngebiet alle 3 bis 6 Jahre.': {
            "en": 'Guide for the next cleaning: on a pitched roof from 20° in a residential area, every 3 to 6 years.',
            "tr": 'Sonraki temizlik için yol gösterici değer: konut bölgesinde 20° ve üzeri eğimli çatıda 3 ila 6 yılda bir.',
            "es": 'Orientación para la próxima limpieza: en tejado inclinado desde 20° en zona residencial, cada 3 a 6 años.'},
        'Richtwert für die nächste Reinigung: auf einem Flachdach oder flach geneigten Dach alle 1 bis 3 Jahre.': {
            "en": 'Guide for the next cleaning: on a flat or low-pitched roof, every 1 to 3 years.',
            "tr": 'Sonraki temizlik için yol gösterici değer: düz veya az eğimli çatıda 1 ila 3 yılda bir.',
            "es": 'Orientación para la próxima limpieza: en tejado plano o poco inclinado, cada 1 a 3 años.'},
        'Richtwert für die nächste Reinigung: in der Nähe von Industrie, Hauptstraßen oder Bahnlinien alle 1 bis 2 Jahre, bei Tierhaltung in der Nähe häufiger.': {
            "en": 'Guide for the next cleaning: near industry, main roads or railways every 1 to 2 years, more often near livestock.',
            "tr": 'Sonraki temizlik için yol gösterici değer: sanayi, ana yol veya demiryolu yakınında 1 ila 2 yılda bir, yakında hayvancılık varsa daha sık.',
            "es": 'Orientación para la próxima limpieza: cerca de industria, carreteras principales o vías férreas cada 1 a 2 años, más a menudo cerca de ganado.'},
        'Mängel, die bei der Prüfung gefunden werden, werden nach Befund gesondert angeboten.': {
            "en": 'Defects found during the check are quoted separately according to the findings.',
            "tr": 'Kontrolde bulunan kusurlar tespite göre ayrıca teklif edilir.',
            "es": 'Los defectos que se encuentren en la revisión se presupuestan aparte según lo hallado.'},
        'Bei Ertragsverlust oder nach einem Unwetter wird zuerst gemessen; Ursache und Behebung stehen erst danach fest.': {
            "en": 'After a loss of yield or a storm, measurements come first; the cause and the fix are known only afterwards.',
            "tr": 'Verim kaybında veya fırtına sonrasında önce ölçüm yapılır; neden ve çözüm ancak sonra belli olur.',
            "es": 'Tras una pérdida de rendimiento o un temporal se mide primero; la causa y la solución se conocen después.'},
        'Die vorhandene Heizung und Warmwasserbereitung werden als funktionsfähig angenommen; Anpassungen daran werden nach Aufwand verrechnet.': {
            "en": 'The existing heating and hot water system are assumed to work; changes to them are charged as incurred.',
            "tr": 'Mevcut ısıtma ve sıcak su sisteminin çalıştığı varsayılır; bunlardaki uyarlamalar harcanan emeğe göre faturalanır.',
            "es": 'Se supone que la calefacción y el agua caliente existentes funcionan; los ajustes en ellas se facturan según el esfuerzo.'},
        'Der Stromanschluss der Lüftungsgeräte durch eine Elektrofachkraft gehört nicht zu diesem Angebot.': {
            "en": 'The electrical connection of the ventilation units by an electrician is not part of this quote.',
            "tr": 'Havalandırma cihazlarının bir elektrikçi tarafından elektrik bağlantısı bu teklifin parçası değildir.',
            "es": 'La conexión eléctrica de los equipos de ventilación por un electricista no forma parte de este presupuesto.'},
        'Zum Heizen wird ein Gerät mit Heizfunktion (Luft-Luft-Wärmepumpe) eingesetzt. Ob dafür eine Förderung möglich ist, ist vor Auftragserteilung bei der Förderstelle zu klären.': {
            "en": 'For heating, a unit with a heating function (air-to-air heat pump) is used. Whether a grant is possible must be checked with the funding body before ordering.',
            "tr": 'Isıtma için ısıtma işlevli bir cihaz (havadan havaya ısı pompası) kullanılır. Bunun için destek alınıp alınamayacağı sipariş öncesinde destek kurumuyla netleştirilmelidir.',
            "es": 'Para calentar se usa un equipo con función de calefacción (bomba de calor aire-aire). Si es posible una ayuda debe aclararse con el organismo correspondiente antes del encargo.'},
        'Fehlt Kältemittel, ist der Kältekreis meist undicht; eine Dichtheitsprüfung wird empfohlen.': {
            "en": 'If refrigerant is missing, the refrigerant circuit usually leaks; a leak test is recommended.',
            "tr": 'Soğutucu akışkan eksikse devre genellikle sızdırıyordur; sızdırmazlık testi önerilir.',
            "es": 'Si falta refrigerante, el circuito suele tener fugas; se recomienda una prueba de estanqueidad.'},
    },
    "ESTIMATE_STRINGS": {
        # "Passt dazu" reasons (links_gold.CROSS_SELL)
        'Regelmäßiger Anlagencheck der neuen PV-Anlage.': {
            "en": 'Regular system check of the new PV system.', "tr": 'Yeni GES sisteminin düzenli kontrolü.',
            "es": 'Revisión periódica de la nueva instalación fotovoltaica.'},
        'Die Module später reinigen lassen.': {
            "en": 'Have the modules cleaned later on.', "tr": 'Panelleri ileride temizletin.',
            "es": 'Hacer limpiar los módulos más adelante.'},
        'Wenn der Zählerschrank für den Speicher nicht ausreicht.': {
            "en": 'If the meter cabinet is not adequate for the battery.', "tr": 'Sayaç panosu batarya için yetersizse.',
            "es": 'Si el armario de contadores no basta para la batería.'},
        'Anlagencheck der PV-Anlage samt Speicher.': {
            "en": 'System check of the PV system including the battery.', "tr": 'Batarya dahil GES sistem kontrolü.',
            "es": 'Revisión de la instalación fotovoltaica con la batería.'},
        'Beim Reinigungstermin gleich die Anlage prüfen lassen.': {
            "en": 'Have the system checked at the same visit as the cleaning.', "tr": 'Temizlik randevusunda sistemi de kontrol ettirin.',
            "es": 'Aprovechar la limpieza para revisar la instalación.'},
    },
}
for _name, _rows in _WAVE_E_P09B.items():
    _table = globals()[_name]
    assert not set(_rows) & set(_table), "Wave E P09b row duplicates an existing row"
    _table.update(_rows)
# ── end Wave E P09b ──


# Wave E P10-data-elektrik ────────────────────────────────────────────────
# The new Elektrik jobs, their answers, quote lines, notes and lead forms
# (tools/catalogue/elektrik_gold.py), and the labels P10 reworded. A reworded
# label takes its old row with it, so no translation describes text the
# catalogue no longer has.
_ELEKTRIK_WAVE_E_P10: dict[str, dict[str, dict[str, str]]] = {
    "JOB_TITLES": {
        'Alarmanlage installieren': {
            "en": 'Install an alarm system',
            "tr": 'Alarm sistemi kurulumu',
            "es": 'Instalar un sistema de alarma'},
        'Balkonkraftwerk: Außensteckdose oder Einspeisesteckdose setzen': {
            "en": 'Balcony solar: fit an outdoor socket or feed-in socket',
            "tr": 'Balkon güneş sistemi: dış priz veya besleme prizi takma',
            "es": 'Solar de balcón: colocar un enchufe exterior o una toma de inyección'},
        'Blitzschutzanlage errichten (Einfamilienhaus)': {
            "en": 'Install a lightning protection system (detached house)',
            "tr": 'Yıldırımdan korunma sistemi kurulumu (müstakil ev)',
            "es": 'Instalar un sistema de protección contra rayos (vivienda unifamiliar)'},
        'Blitzschutzanlage prüfen (Wiederholungsprüfung)': {
            "en": 'Inspect a lightning protection system (periodic inspection)',
            "tr": 'Yıldırımdan korunma sistemi kontrolü (periyodik muayene)',
            "es": 'Revisar el sistema de protección contra rayos (inspección periódica)'},
        'Einzelnen Raum neu verkabeln': {
            "en": 'Rewire a single room',
            "tr": 'Tek bir odanın tesisatını yenileme',
            "es": 'Recablear una habitación'},
        'Elektroinstallation Neubau (Einfamilienhaus)': {
            "en": 'Electrical installation, new build (detached house)',
            "tr": 'Yeni yapı elektrik tesisatı (müstakil ev)',
            "es": 'Instalación eléctrica en obra nueva (vivienda unifamiliar)'},
        'Festanschluss mit eigener Zuleitung und Absicherung': {
            "en": 'Hard-wired connection with its own supply cable and fuse',
            "tr": 'Ayrı besleme hattı ve sigortayla sabit bağlantı',
            "es": 'Conexión fija con línea y protección propias'},
        'Herd, Kochfeld oder Geschirrspüler anschließen': {
            "en": 'Connect a cooker, hob or dishwasher',
            "tr": 'Ocak, set üstü ocak veya bulaşık makinesi bağlama',
            "es": 'Conectar cocina, placa o lavavajillas'},
        'Infrarotheizung montieren und anschließen': {
            "en": 'Mount and connect infrared heating',
            "tr": 'Kızılötesi ısıtıcı montajı ve bağlantısı',
            "es": 'Montar y conectar calefacción por infrarrojos'},
        'Nachtspeicheröfen abklemmen und ausbauen': {
            "en": 'Disconnect and remove storage heaters',
            "tr": 'Gece depolu sobaların bağlantısını kesme ve sökme',
            "es": 'Desconectar y retirar acumuladores de calor'},
        'Rauchwarnmelder warten (jährliche Prüfung)': {
            "en": 'Service smoke alarms (annual check)',
            "tr": 'Duman dedektörü bakımı (yıllık kontrol)',
            "es": 'Mantenimiento de detectores de humo (revisión anual)'},
        'SAT-Anlage montieren und ausrichten': {
            "en": 'Mount and align a satellite dish',
            "tr": 'Uydu çanağı montajı ve ayarı',
            "es": 'Montar y orientar una antena parabólica'},
        'Wallbox installieren (11 oder 22 kW)': {
            "en": 'Install a wallbox (11 or 22 kW)',
            "tr": 'Wallbox kurulumu (11 veya 22 kW)',
            "es": 'Instalar un wallbox (11 o 22 kW)'},
        'Überspannungsschutz im Verteiler nachrüsten': {
            "en": 'Add surge protection to the distribution board',
            "tr": 'Dağıtım panosuna aşırı gerilim koruması ekleme',
            "es": 'Añadir protección contra sobretensiones en el cuadro'},
        'Überwachungskameras montieren und einrichten': {
            "en": 'Mount and set up security cameras',
            "tr": 'Güvenlik kameralarının montajı ve kurulumu',
            "es": 'Montar y configurar cámaras de vigilancia'},
    },
    "QUESTIONS": {
        'Alte Leitungen zurückbauen?': {
            "en": 'Remove the old wiring?',
            "tr": 'Eski hatlar sökülsün mü?',
            "es": '¿Retirar la instalación antigua?'},
        'Anschluss an der Stelle vorhanden?': {
            "en": 'Is there a connection point there?',
            "tr": 'O noktada bağlantı var mı?',
            "es": '¿Hay una toma en ese punto?'},
        'Anschlüsse (Fernseher)': {
            "en": 'Connections (TVs)',
            "tr": 'Bağlantılar (televizyon)',
            "es": 'Conexiones (televisores)'},
        'Anzahl Heizpaneele': {
            "en": 'Number of heating panels',
            "tr": 'Isıtma paneli sayısı',
            "es": 'Número de paneles calefactores'},
        'Anzahl Kameras': {
            "en": 'Number of cameras',
            "tr": 'Kamera sayısı',
            "es": 'Número de cámaras'},
        'Anzahl Melder': {
            "en": 'Number of alarms',
            "tr": 'Dedektör sayısı',
            "es": 'Número de detectores'},
        'Arbeit': {
            "en": 'Work',
            "tr": 'İş',
            "es": 'Trabajo'},
        'Asbest im Gerät?': {
            "en": 'Asbestos in the unit?',
            "tr": 'Cihazda asbest var mı?',
            "es": '¿Contiene amianto el aparato?'},
        'Außensirene?': {
            "en": 'Outdoor siren?',
            "tr": 'Dış siren?',
            "es": '¿Sirena exterior?'},
        'Heizpaneele mitliefern?': {
            "en": 'Supply the heating panels?',
            "tr": 'Isıtma panelleri de temin edilsin mi?',
            "es": '¿Suministrar los paneles calefactores?'},
        'Innerer Blitzschutz (Überspannungsschutz)': {
            "en": 'Internal lightning protection (surge protection)',
            "tr": 'İç yıldırım koruması (aşırı gerilim koruması)',
            "es": 'Protección interna contra rayos (sobretensiones)'},
        'Kamera per WLAN statt Leitung?': {
            "en": 'Camera on Wi-Fi instead of a cable?',
            "tr": 'Kablo yerine Wi-Fi kamera mı?',
            "es": '¿Cámara por wifi en lugar de cable?'},
        'Kameras mitliefern?': {
            "en": 'Supply the cameras?',
            "tr": 'Kameralar da temin edilsin mi?',
            "es": '¿Suministrar las cámaras?'},
        'Koaxleitung gesamt': {
            "en": 'Total coaxial cable',
            "tr": 'Toplam koaksiyel kablo',
            "es": 'Cable coaxial en total'},
        'Ladeleistung': {
            "en": 'Charging power',
            "tr": 'Şarj gücü',
            "es": 'Potencia de carga'},
        'Leerrohr und Zuleitung für eine Wallbox vorbereiten?': {
            "en": 'Prepare conduit and supply cable for a wallbox?',
            "tr": 'Wallbox için boru ve besleme hattı hazırlansın mı?',
            "es": '¿Preparar tubo y línea de alimentación para un wallbox?'},
        'Leitungslänge im Raum': {
            "en": 'Cable length in the room',
            "tr": 'Odadaki kablo uzunluğu',
            "es": 'Longitud de cable en la habitación'},
        'Leitungslänge je Kamera': {
            "en": 'Cable length per camera',
            "tr": 'Kamera başına kablo uzunluğu',
            "es": 'Longitud de cable por cámara'},
        'Leitungslänge je Leuchte, wenn kein Anschluss da ist': {
            "en": 'Cable length per light if there is no connection',
            "tr": 'Bağlantı yoksa armatür başına kablo uzunluğu',
            "es": 'Longitud de cable por luminaria si no hay toma'},
        'Leitungslänge vom Verteiler': {
            "en": 'Cable length from the distribution board',
            "tr": 'Dağıtım panosundan kablo uzunluğu',
            "es": 'Longitud de cable desde el cuadro'},
        'Melder und Kontakte': {
            "en": 'Detectors and contacts',
            "tr": 'Dedektörler ve kontaklar',
            "es": 'Detectores y contactos'},
        'Mit Bewegungsmelder?': {
            "en": 'With a motion sensor?',
            "tr": 'Hareket sensörlü mü?',
            "es": '¿Con detector de movimiento?'},
        'Module mitmontieren': {
            "en": 'Also mount the modules',
            "tr": 'Modüller de monte edilsin',
            "es": 'Montar también los módulos'},
        'Prüfung': {
            "en": 'Inspection',
            "tr": 'Muayene',
            "es": 'Inspección'},
        'Raumfläche': {
            "en": 'Room area',
            "tr": 'Oda alanı',
            "es": 'Superficie de la habitación'},
        'Steckdosen, Schalter und Auslässe': {
            "en": 'Sockets, switches and outlets',
            "tr": 'Prizler, anahtarlar ve çıkışlar',
            "es": 'Enchufes, interruptores y puntos de luz'},
        'Stromversorgung': {
            "en": 'Power supply',
            "tr": 'Güç kaynağı',
            "es": 'Alimentación'},
        'Wanddurchführung nach außen nötig?': {
            "en": 'Need a hole through the outside wall?',
            "tr": 'Dış duvardan geçiş gerekli mi?',
            "es": '¿Hace falta atravesar el muro exterior?'},
        'Zählerschrank älter als etwa 30 Jahre?': {
            "en": 'Meter cabinet older than about 30 years?',
            "tr": 'Sayaç panosu yaklaşık 30 yıldan eski mi?',
            "es": '¿Armario de contadores de más de unos 30 años?'},
        'An wie viele Fernseher soll sie angeschlossen werden?': {
            "en": 'How many TVs should it serve?',
            "tr": 'Kaç televizyona bağlanacak?',
            "es": '¿A cuántos televisores se debe conectar?'},
        'Dach oder Wand, an die die Schüssel soll': {
            "en": 'The roof or wall where the dish should go',
            "tr": 'Çanağın takılacağı çatı veya duvar',
            "es": 'El tejado o la pared donde irá la antena'},
        'Das ganze Haus mit Dach, von außen': {
            "en": 'The whole house with its roof, from outside',
            "tr": 'Evin tamamı çatısıyla, dışarıdan',
            "es": 'La casa entera con el tejado, desde fuera'},
        'Den Balkon bzw. die Wand, an die die Steckdose soll': {
            "en": 'The balcony or wall where the socket should go',
            "tr": 'Prizin takılacağı balkon veya duvar',
            "es": 'El balcón o la pared donde irá el enchufe'},
        'Den Grundriss bzw. Einreichplan': {
            "en": 'The floor plan or planning drawings',
            "tr": 'Kat planı veya ruhsat projesi',
            "es": 'El plano de planta o el proyecto'},
        'Den Grundriss, falls vorhanden': {
            "en": 'The floor plan, if you have one',
            "tr": 'Varsa kat planı',
            "es": 'El plano de planta, si lo tiene'},
        'Den Rohbau, falls er schon steht': {
            "en": 'The shell, if it is already built',
            "tr": 'Kaba inşaat, eğer zaten varsa',
            "es": 'La obra en bruto, si ya está hecha'},
        'Den Zählerschrank': {
            "en": 'The meter cabinet',
            "tr": 'Sayaç panosu',
            "es": 'El armario de contadores'},
        'Den letzten Prüfbericht, falls vorhanden': {
            "en": 'The last inspection report, if you have one',
            "tr": 'Varsa son muayene raporu',
            "es": 'El último informe de inspección, si lo tiene'},
        'Die Blitzschutzanlage am Dach': {
            "en": 'The lightning protection on the roof',
            "tr": 'Çatıdaki yıldırımdan korunma sistemi',
            "es": 'La protección contra rayos del tejado'},
        'Die Decken der Räume, in die Melder sollen': {
            "en": 'The ceilings of the rooms that need alarms',
            "tr": 'Dedektör takılacak odaların tavanları',
            "es": 'Los techos de las habitaciones donde irán detectores'},
        'Die Hausseiten bzw. Räume, die überwacht werden sollen': {
            "en": 'The sides of the house or the rooms to be monitored',
            "tr": 'İzlenecek ev cepheleri veya odalar',
            "es": 'Los lados de la casa o las habitaciones a vigilar'},
        'Die Stelle, an der Router oder Rekorder stehen': {
            "en": 'Where the router or recorder is',
            "tr": 'Modem veya kayıt cihazının bulunduğu yer',
            "es": 'Donde están el router o el grabador'},
        'Die Stelle, an der das Gerät angeschlossen wird': {
            "en": 'Where the appliance will be connected',
            "tr": 'Cihazın bağlanacağı yer',
            "es": 'Donde se conectará el aparato'},
        'Die Stelle, an der die Leitungen ins Haus gehen': {
            "en": 'Where the cables enter the house',
            "tr": 'Kabloların eve girdiği yer',
            "es": 'Donde entran los cables en la casa'},
        'Einen der Melder aus der Nähe, mit Typenschild': {
            "en": 'One of the alarms close up, with its label',
            "tr": 'Dedektörlerden birinin etiketiyle yakın çekimi',
            "es": 'Uno de los detectores de cerca, con su placa'},
        'Eingangstür und gut erreichbare Fenster': {
            "en": 'The front door and easily reached windows',
            "tr": 'Giriş kapısı ve kolay ulaşılan pencereler',
            "es": 'La puerta de entrada y las ventanas de fácil acceso'},
        'Gibt es dort Steckdosen, oder soll fest angeschlossen werden?': {
            "en": 'Are there sockets there, or should it be hard-wired?',
            "tr": 'Orada priz var mı, yoksa sabit bağlantı mı yapılsın?',
            "es": '¿Hay enchufes allí o se debe conectar de forma fija?'},
        'Gibt es im Sicherungskasten schon einen Überspannungsschutz?': {
            "en": 'Is there already surge protection in the fuse box?',
            "tr": 'Sigorta kutusunda zaten aşırı gerilim koruması var mı?',
            "es": '¿Ya hay protección contra sobretensiones en el cuadro?'},
        'In wie vielen Räumen sollen Melder hängen?': {
            "en": 'How many rooms need alarms?',
            "tr": 'Kaç odaya dedektör takılacak?',
            "es": '¿En cuántas habitaciones irán detectores?'},
        'Ist im Sicherungskasten noch Platz frei?': {
            "en": 'Is there free space in the fuse box?',
            "tr": 'Sigorta kutusunda boş yer var mı?',
            "es": '¿Queda espacio libre en el cuadro?'},
        'Mit Batterie oder fest angeschlossen?': {
            "en": 'Battery or hard-wired?',
            "tr": 'Pilli mi, sabit bağlantılı mı?',
            "es": '¿Con pila o conectado de forma fija?'},
        'Muss die Leitung durch eine Außenwand?': {
            "en": 'Does the cable have to go through an outside wall?',
            "tr": 'Kablo dış duvardan geçmek zorunda mı?',
            "es": '¿Tiene que atravesar el cable un muro exterior?'},
        'Soll außen eine Sirene hängen?': {
            "en": 'Should there be a siren outside?',
            "tr": 'Dışarıya siren takılsın mı?',
            "es": '¿Quiere una sirena en el exterior?'},
        'Soll die Anlage per Funk arbeiten oder verkabelt werden?': {
            "en": 'Should the system be wireless or wired?',
            "tr": 'Sistem kablosuz mu, kablolu mu olsun?',
            "es": '¿El sistema debe ser inalámbrico o cableado?'},
        'Soll eine Wallbox vorbereitet werden?': {
            "en": 'Should a wallbox be prepared?',
            "tr": 'Wallbox için hazırlık yapılsın mı?',
            "es": '¿Se debe preparar un wallbox?'},
        'Sollen die Melder per Funk vernetzt sein?': {
            "en": 'Should the alarms be wirelessly linked?',
            "tr": 'Dedektörler kablosuz olarak birbirine bağlansın mı?',
            "es": '¿Deben estar interconectados por radio los detectores?'},
        'Sollen die alten Leitungen entfernt werden?': {
            "en": 'Should the old wiring be removed?',
            "tr": 'Eski hatlar kaldırılsın mı?',
            "es": '¿Se debe retirar la instalación antigua?'},
        'Sollen wir die Kameras mitbringen?': {
            "en": 'Should we bring the cameras?',
            "tr": 'Kameraları biz mi getirelim?',
            "es": '¿Llevamos nosotros las cámaras?'},
        'Sollen wir die Paneele mitbringen?': {
            "en": 'Should we bring the panels?',
            "tr": 'Panelleri biz mi getirelim?',
            "es": '¿Llevamos nosotros los paneles?'},
        'Steht auf dem Typenschild, dass das Gerät asbestfrei ist?': {
            "en": 'Does the rating plate say the unit is asbestos-free?',
            "tr": 'Etikette cihazın asbestsiz olduğu yazıyor mu?',
            "es": '¿Indica la placa que el aparato no contiene amianto?'},
        'Steht das Haus schon, oder ist es ein Neubau?': {
            "en": 'Is the house already built, or is it a new build?',
            "tr": 'Ev zaten var mı, yoksa yeni yapı mı?',
            "es": '¿La casa ya existe o es una obra nueva?'},
        'Welche Ausstattung planen Sie?': {
            "en": 'What level of fittings are you planning?',
            "tr": 'Hangi donanım düzeyini planlıyorsunuz?',
            "es": '¿Qué nivel de equipamiento tiene previsto?'},
        'Welche Prüfung brauchen Sie?': {
            "en": 'Which inspection do you need?',
            "tr": 'Hangi muayeneye ihtiyacınız var?',
            "es": '¿Qué inspección necesita?'},
        'Wie groß ist der Raum (m²)?': {
            "en": 'How big is the room (m²)?',
            "tr": 'Oda kaç m²?',
            "es": '¿Qué superficie tiene la habitación (m²)?'},
        'Wie groß wird die Wohnfläche (m²)?': {
            "en": 'How big will the living area be (m²)?',
            "tr": 'Yaşam alanı kaç m² olacak?',
            "es": '¿Qué superficie habitable tendrá (m²)?'},
        'Wie viel Modulleistung hat Ihr Balkonkraftwerk?': {
            "en": 'What is the module output of your balcony solar system?',
            "tr": 'Balkon güneş sisteminizin modül gücü ne kadar?',
            "es": '¿Qué potencia de módulos tiene su sistema solar de balcón?'},
        'Wie viele Gebäude haben eine Blitzschutzanlage?': {
            "en": 'How many buildings have lightning protection?',
            "tr": 'Kaç binada yıldırımdan korunma sistemi var?',
            "es": '¿Cuántos edificios tienen protección contra rayos?'},
        'Wie viele Heizpaneele sollen montiert werden?': {
            "en": 'How many heating panels should be mounted?',
            "tr": 'Kaç ısıtma paneli monte edilecek?',
            "es": '¿Cuántos paneles calefactores se deben montar?'},
        'Wie viele Kameras sollen es sein?': {
            "en": 'How many cameras do you want?',
            "tr": 'Kaç kamera olsun?',
            "es": '¿Cuántas cámaras quiere?'},
        'Wie viele Meter sind es vom Sicherungskasten bis zum Balkon?': {
            "en": 'How many metres is it from the fuse box to the balcony?',
            "tr": 'Sigorta kutusundan balkona kaç metre var?',
            "es": '¿Cuántos metros hay del cuadro al balcón?'},
        'Wie viele Meter sind es vom Sicherungskasten bis zum Gerät?': {
            "en": 'How many metres is it from the fuse box to the appliance?',
            "tr": 'Sigorta kutusundan cihaza kaç metre var?',
            "es": '¿Cuántos metros hay del cuadro al aparato?'},
        'Wie viele Module sollen wir mitmontieren?': {
            "en": 'How many modules should we mount as well?',
            "tr": 'Kaç modülü de biz monte edelim?',
            "es": '¿Cuántos módulos montamos también?'},
        'Wie viele Nachtspeicheröfen sollen raus?': {
            "en": 'How many storage heaters should come out?',
            "tr": 'Kaç gece depolu soba sökülecek?',
            "es": '¿Cuántos acumuladores hay que retirar?'},
        'Wie viele Rauchmelder sind es?': {
            "en": 'How many smoke alarms are there?',
            "tr": 'Kaç duman dedektörü var?',
            "es": '¿Cuántos detectores de humo hay?'},
        'Wie viele Sicherungskästen sollen einen Überspannungsschutz bekommen?': {
            "en": 'How many fuse boxes should get surge protection?',
            "tr": 'Kaç sigorta kutusuna aşırı gerilim koruması takılacak?',
            "es": '¿Cuántos cuadros deben llevar protección contra sobretensiones?'},
        'Wie viele Steckdosen, Schalter und Lampenauslässe soll der Raum haben?': {
            "en": 'How many sockets, switches and light points should the room have?',
            "tr": 'Odada kaç priz, anahtar ve lamba çıkışı olsun?',
            "es": '¿Cuántos enchufes, interruptores y puntos de luz debe tener la habitación?'},
        'Wie viele Türen, Fenster und Räume sollen gesichert werden?': {
            "en": 'How many doors, windows and rooms should be secured?',
            "tr": 'Kaç kapı, pencere ve oda korunacak?',
            "es": '¿Cuántas puertas, ventanas y habitaciones se deben proteger?'},
        'Wo soll die Schüssel hin?': {
            "en": 'Where should the dish go?',
            "tr": 'Çanak nereye takılacak?',
            "es": '¿Dónde irá la antena?'},
        'Wo sollen die Kameras hängen?': {
            "en": 'Where should the cameras go?',
            "tr": 'Kameralar nereye takılacak?',
            "es": '¿Dónde irán las cámaras?'},
    },
    "OPTIONS": {
        '11 kW': {
            "en": '11 kW',
            "tr": '11 kW',
            "es": '11 kW'},
        '22 kW': {
            "en": '22 kW',
            "tr": '22 kW',
            "es": '22 kW'},
        '230 V, fest angeschlossen': {
            "en": '230 V, hard-wired',
            "tr": '230 V, sabit bağlantılı',
            "es": '230 V, conexión fija'},
        'Alte Anlage erneuern': {
            "en": 'Replace the old system',
            "tr": 'Eski sistemi yenileme',
            "es": 'Renovar la instalación antigua'},
        'An Wand oder Balkon': {
            "en": 'On a wall or balcony',
            "tr": 'Duvara veya balkona',
            "es": 'En pared o balcón'},
        'Anlage reparieren': {
            "en": 'Repair the system',
            "tr": 'Sistemi onarma',
            "es": 'Reparar la instalación'},
        'Anlage tauschen': {
            "en": 'Replace the system',
            "tr": 'Sistemi değiştirme',
            "es": 'Sustituir la instalación'},
        'Auf dem Dach': {
            "en": 'On the roof',
            "tr": 'Çatıda',
            "es": 'En el tejado'},
        'Auf einer Stele bzw. einem Standfuß': {
            "en": 'On a post or stand',
            "tr": 'Direk veya ayak üzerinde',
            "es": 'En un poste o pie'},
        'Aufputz im Kabelkanal': {
            "en": 'Surface-mounted in trunking',
            "tr": 'Kablo kanalında sıva üstü',
            "es": 'En superficie, en canaleta'},
        'Aufputz oder im Kabelkanal': {
            "en": 'Surface-mounted or in trunking',
            "tr": 'Sıva üstü veya kablo kanalında',
            "es": 'En superficie o en canaleta'},
        'Außen an der Fassade': {
            "en": 'Outside on the façade',
            "tr": 'Dışarıda, cephede',
            "es": 'Fuera, en la fachada'},
        'Batterie (10-Jahres-Batterie)': {
            "en": 'Battery (10-year battery)',
            "tr": 'Pil (10 yıllık pil)',
            "es": 'Pila (pila de 10 años)'},
        'Bestehenden Zählerschrank ertüchtigen': {
            "en": 'Upgrade the existing meter cabinet',
            "tr": 'Mevcut sayaç panosunu güçlendirme',
            "es": 'Adecuar el armario de contadores existente'},
        'Bis 4 (Quad-LNB)': {
            "en": 'Up to 4 (quad LNB)',
            "tr": "4'e kadar (quad LNB)",
            "es": 'Hasta 4 (LNB quad)'},
        'Detaillierte Prüfung mit Messung': {
            "en": 'Full inspection with measurements',
            "tr": 'Ölçümlü ayrıntılı muayene',
            "es": 'Inspección detallada con mediciones'},
        'Einfamilien- oder Reihenhaus': {
            "en": 'Detached or terraced house',
            "tr": 'Müstakil veya sıra ev',
            "es": 'Vivienda unifamiliar o adosada'},
        'Festanschluss an neuer Anschlussdose': {
            "en": 'Hard-wired to a new connection box',
            "tr": 'Yeni bağlantı kutusuna sabit bağlantı',
            "es": 'Conexión fija a una caja de conexión nueva'},
        'Funk': {
            "en": 'Wireless',
            "tr": 'Kablosuz',
            "es": 'Inalámbrico'},
        'Gehoben': {
            "en": 'High-end',
            "tr": 'Üst segment',
            "es": 'Alto'},
        'Geschirrspüler oder Waschmaschine (230 V)': {
            "en": 'Dishwasher or washing machine (230 V)',
            "tr": 'Bulaşık veya çamaşır makinesi (230 V)',
            "es": 'Lavavajillas o lavadora (230 V)'},
        'Innen': {
            "en": 'Indoors',
            "tr": 'İç mekân',
            "es": 'Interior'},
        'Ja, asbesthaltig': {
            "en": 'Yes, contains asbestos',
            "tr": 'Evet, asbest içeriyor',
            "es": 'Sí, contiene amianto'},
        'Ja, mit Überspannungsschutz im Verteiler': {
            "en": 'Yes, with surge protection in the board',
            "tr": 'Evet, panoda aşırı gerilim korumasıyla',
            "es": 'Sí, con protección contra sobretensiones en el cuadro'},
        'Mehr als 4 (mit Multischalter)': {
            "en": 'More than 4 (with multiswitch)',
            "tr": "4'ten fazla (multiswitch ile)",
            "es": 'Más de 4 (con multiswitch)'},
        'Mehrparteienhaus oder Tiefgarage': {
            "en": 'Apartment building or underground car park',
            "tr": 'Çok daireli bina veya kapalı otopark',
            "es": 'Edificio plurifamiliar o garaje subterráneo'},
        'Nachrüstung am bestehenden Haus': {
            "en": 'Retrofit on an existing house',
            "tr": 'Mevcut eve sonradan ekleme',
            "es": 'Instalación en una casa existente'},
        'Nein, laut Typenschild schadstofffrei': {
            "en": 'No, free of pollutants per the rating plate',
            "tr": 'Hayır, etikete göre zararlı madde içermiyor',
            "es": 'No, sin sustancias nocivas según la placa'},
        'Neubau, Fundamenterder vorhanden': {
            "en": 'New build, foundation earth in place',
            "tr": 'Yeni yapı, temel topraklaması mevcut',
            "es": 'Obra nueva, con toma de tierra de cimentación'},
        'Neue Stromkreise setzen': {
            "en": 'Add new circuits',
            "tr": 'Yeni devreler ekleme',
            "es": 'Añadir circuitos nuevos'},
        'Neuer Zählerschrank': {
            "en": 'New meter cabinet',
            "tr": 'Yeni sayaç panosu',
            "es": 'Armario de contadores nuevo'},
        'Nur FI-Schutzschalter nachrüsten': {
            "en": 'Only add an RCD',
            "tr": 'Sadece kaçak akım rölesi ekleme',
            "es": 'Solo añadir un diferencial'},
        'Nur Sichtprüfung': {
            "en": 'Visual inspection only',
            "tr": 'Sadece gözle kontrol',
            "es": 'Solo inspección visual'},
        'Photovoltaik oder Speicher': {
            "en": 'Solar PV or battery storage',
            "tr": 'Güneş enerjisi veya enerji depolama',
            "es": 'Fotovoltaica o batería'},
        'Schuko-Außensteckdose (bis 960 Wp)': {
            "en": 'Schuko outdoor socket (up to 960 Wp)',
            "tr": "Schuko dış priz (960 Wp'ye kadar)",
            "es": 'Enchufe exterior Schuko (hasta 960 Wp)'},
        'Stecker an vorhandener Steckdose': {
            "en": 'Plug into an existing socket',
            "tr": 'Mevcut prize fişle',
            "es": 'Enchufado a una toma existente'},
        'Verkabelt': {
            "en": 'Wired',
            "tr": 'Kablolu',
            "es": 'Cableado'},
        'Wallbox': {
            "en": 'Wallbox',
            "tr": 'Wallbox',
            "es": 'Wallbox'},
        'Wieland-Einspeisesteckdose (über 960 Wp)': {
            "en": 'Wieland feed-in socket (over 960 Wp)',
            "tr": 'Wieland besleme prizi (960 Wp üzeri)',
            "es": 'Toma de inyección Wieland (más de 960 Wp)'},
        'Überspannungsschutz Typ 1 schon vorhanden': {
            "en": 'Type 1 surge protection already fitted',
            "tr": 'Tip 1 aşırı gerilim koruması zaten var',
            "es": 'Ya hay protección contra sobretensiones tipo 1'},
        'Am Abend oder am Samstag': {
            "en": 'In the evening or on Saturday',
            "tr": 'Akşam veya cumartesi',
            "es": 'Por la tarde-noche o el sábado'},
        'Außen am Haus': {
            "en": 'Outside on the house',
            "tr": 'Evin dışında',
            "es": 'Fuera, en la casa'},
        'Bis 960 Wp': {
            "en": 'Up to 960 Wp',
            "tr": "960 Wp'ye kadar",
            "es": 'Hasta 960 Wp'},
        'Bis zu 4': {
            "en": 'Up to 4',
            "tr": "4'e kadar",
            "es": 'Hasta 4'},
        'Das Haus steht schon': {
            "en": 'The house is already built',
            "tr": 'Ev zaten var',
            "es": 'La casa ya existe'},
        'Fest an 230 V': {
            "en": 'Hard-wired to 230 V',
            "tr": "230 V'a sabit bağlı",
            "es": 'Fijo a 230 V'},
        'Fest anschließen': {
            "en": 'Hard-wire it',
            "tr": 'Sabit bağlansın',
            "es": 'Conectar de forma fija'},
        'Ja, asbestfrei': {
            "en": 'Yes, asbestos-free',
            "tr": 'Evet, asbestsiz',
            "es": 'Sí, sin amianto'},
        'Mehr als 4': {
            "en": 'More than 4',
            "tr": "4'ten fazla",
            "es": 'Más de 4'},
        'Mehr als 960 Wp': {
            "en": 'More than 960 Wp',
            "tr": "960 Wp'den fazla",
            "es": 'Más de 960 Wp'},
        'Mit Batterie': {
            "en": 'Battery',
            "tr": 'Pilli',
            "es": 'Con pila'},
        'Nein oder weiß nicht': {
            "en": "No, or I don't know",
            "tr": 'Hayır veya bilmiyorum',
            "es": 'No o no lo sé'},
        'Nein, es ist asbesthaltig': {
            "en": 'No, it contains asbestos',
            "tr": 'Hayır, asbest içeriyor',
            "es": 'No, contiene amianto'},
        'Neubau': {
            "en": 'New build',
            "tr": 'Yeni yapı',
            "es": 'Obra nueva'},
        'Nur eine Sichtprüfung': {
            "en": 'Just a visual inspection',
            "tr": 'Yalnızca gözle kontrol',
            "es": 'Solo una inspección visual'},
        'Prüfung mit Messung': {
            "en": 'Inspection with measurements',
            "tr": 'Ölçümlü muayene',
            "es": 'Inspección con mediciones'},
        'Steckdose vorhanden': {
            "en": 'There is a socket',
            "tr": 'Priz var',
            "es": 'Hay enchufe'},
        'Weiß nicht': {
            "en": "Don't know",
            "tr": 'Bilmiyorum',
            "es": 'No lo sé'},
    },
    "QUOTE_LINES": {
        '230-V-Anschluss des Melders (Elektrofachkraft)': {
            "en": '230 V connection of the alarm (electrician)',
            "tr": 'Dedektörün 230 V bağlantısı (elektrik teknisyeni)',
            "es": 'Conexión a 230 V del detector (electricista)'},
        'Anschlussdose setzen und fest anschließen': {
            "en": 'Fit a connection box and hard-wire',
            "tr": 'Bağlantı kutusu takma ve sabit bağlama',
            "es": 'Colocar caja de conexión y conectar de forma fija'},
        'Außen- bzw. Einspeisesteckdose setzen und anschließen': {
            "en": 'Fit and connect the outdoor or feed-in socket',
            "tr": 'Dış priz veya besleme prizi takma ve bağlama',
            "es": 'Colocar y conectar el enchufe exterior o la toma de inyección'},
        'Außensirene mit Blitzleuchte setzen': {
            "en": 'Fit an outdoor siren with strobe',
            "tr": 'Flaşörlü dış siren takma',
            "es": 'Colocar sirena exterior con luz destellante'},
        'Bewegungsmelder setzen und einstellen': {
            "en": 'Fit and adjust the motion sensor',
            "tr": 'Hareket sensörü takma ve ayarlama',
            "es": 'Colocar y ajustar el detector de movimiento'},
        'Dachsparren- bzw. Wandhalter': {
            "en": 'Rafter or wall bracket',
            "tr": 'Çatı kirişi veya duvar tutucusu',
            "es": 'Soporte de cabio o de pared'},
        'Dosen setzen, verdrahten und anschließen': {
            "en": 'Fit, wire and connect the boxes',
            "tr": 'Kutuları takma, kablolama ve bağlama',
            "es": 'Colocar, cablear y conectar las cajas'},
        'Entsorgung der Geräte': {
            "en": 'Disposal of the units',
            "tr": 'Cihazların bertarafı',
            "es": 'Eliminación de los aparatos'},
        'Erdung und Potentialausgleich': {
            "en": 'Earthing and equipotential bonding',
            "tr": 'Topraklama ve eş potansiyel bağlantı',
            "es": 'Puesta a tierra y equipotencialidad'},
        'Erdungsanlage (Tiefen- oder Ringerder) herstellen': {
            "en": 'Install the earthing system (rod or ring earth)',
            "tr": 'Topraklama sistemi kurma (derin veya halka topraklama)',
            "es": 'Ejecutar la puesta a tierra (pica o anillo)'},
        'Fangeinrichtung und Ableitungen montieren': {
            "en": 'Mount air terminals and down conductors',
            "tr": 'Yakalama ucu ve iniş iletkenlerini monte etme',
            "es": 'Montar captadores y bajantes'},
        'Fehlersuche, Reparatur und Funktionsprüfung': {
            "en": 'Fault finding, repair and function test',
            "tr": 'Arıza tespiti, onarım ve fonksiyon testi',
            "es": 'Localización de averías, reparación y prueba de funcionamiento'},
        'Funktionstest und Einweisung': {
            "en": 'Function test and handover',
            "tr": 'Fonksiyon testi ve kullanım bilgilendirmesi',
            "es": 'Prueba de funcionamiento e instrucciones'},
        'Gerät anschließen und prüfen': {
            "en": 'Connect and test the appliance',
            "tr": 'Cihazı bağlama ve test etme',
            "es": 'Conectar y comprobar el aparato'},
        'Gerät ausbauen und abtransportieren': {
            "en": 'Remove and take away the unit',
            "tr": 'Cihazı sökme ve götürme',
            "es": 'Desmontar y retirar el aparato'},
        'Geräte abklemmen und Anschlüsse sichern': {
            "en": 'Disconnect the units and make the connections safe',
            "tr": 'Cihazların bağlantısını kesme ve uçları emniyete alma',
            "es": 'Desconectar los aparatos y asegurar las conexiones'},
        'Heizpaneel an Wand oder Decke montieren': {
            "en": 'Mount the heating panel on the wall or ceiling',
            "tr": 'Isıtma panelini duvara veya tavana monte etme',
            "es": 'Montar el panel calefactor en pared o techo'},
        'IP-Kamera liefern': {
            "en": 'Supply IP camera',
            "tr": 'IP kamera temini',
            "es": 'Suministro de cámara IP'},
        'Infrarot-Heizpaneel liefern': {
            "en": 'Supply infrared heating panel',
            "tr": 'Kızılötesi ısıtma paneli temini',
            "es": 'Suministro de panel calefactor de infrarrojos'},
        'Innensirene setzen': {
            "en": 'Fit the indoor siren',
            "tr": 'İç siren takma',
            "es": 'Colocar la sirena interior'},
        'Innerer Blitzschutz: Überspannungsschutz und Potentialausgleich': {
            "en": 'Internal lightning protection: surge protection and equipotential bonding',
            "tr": 'İç yıldırım koruması: aşırı gerilim koruması ve eş potansiyel bağlantı',
            "es": 'Protección interna contra rayos: sobretensiones y equipotencialidad'},
        'Kamera montieren und ausrichten': {
            "en": 'Mount and align the camera',
            "tr": 'Kamerayı monte etme ve ayarlama',
            "es": 'Montar y orientar la cámara'},
        'Koaxleitung': {
            "en": 'Coaxial cable',
            "tr": 'Koaksiyel kablo',
            "es": 'Cable coaxial'},
        'Leerrohre, Schlitze und Dosen im Rohbau': {
            "en": 'Conduits, chases and boxes in the shell',
            "tr": 'Kaba inşaatta borular, kanallar ve kutular',
            "es": 'Tubos, rozas y cajas en obra bruta'},
        'Melder bzw. Kontakt setzen und einlernen': {
            "en": 'Fit and pair the detector or contact',
            "tr": 'Dedektör veya kontak takma ve eşleştirme',
            "es": 'Colocar y emparejar el detector o contacto'},
        'Melder tauschen (nach 10 Jahren)': {
            "en": 'Replace the alarm (after 10 years)',
            "tr": 'Dedektör değişimi (10 yıl sonra)',
            "es": 'Sustituir el detector (a los 10 años)'},
        'Melderleitung verlegen und auflegen': {
            "en": 'Lay and terminate the detector cable',
            "tr": 'Dedektör kablosunu döşeme ve bağlama',
            "es": 'Tender y conectar el cable de detectores'},
        'Messung der Erdungs- und Übergangswiderstände': {
            "en": 'Measure earth and contact resistances',
            "tr": 'Topraklama ve geçiş dirençlerinin ölçümü',
            "es": 'Medición de resistencias de tierra y de contacto'},
        'Messung und Prüfprotokoll': {
            "en": 'Measurements and test report',
            "tr": 'Ölçüm ve test tutanağı',
            "es": 'Mediciones y acta de prueba'},
        'Messung, Prüfbericht und Übergabe': {
            "en": 'Measurements, test report and handover',
            "tr": 'Ölçüm, test raporu ve teslim',
            "es": 'Mediciones, informe de prueba y entrega'},
        'Modul am Balkon bzw. an der Wand befestigen': {
            "en": 'Fix the module to the balcony or wall',
            "tr": 'Modülü balkona veya duvara sabitleme',
            "es": 'Fijar el módulo al balcón o a la pared'},
        'Montagestele bzw. Standfuß': {
            "en": 'Mounting post or stand',
            "tr": 'Montaj direği veya ayak',
            "es": 'Poste o pie de montaje'},
        'Montieren, ausrichten und Leitungen anschließen': {
            "en": 'Mount, align and connect the cables',
            "tr": 'Monte etme, ayarlama ve kabloları bağlama',
            "es": 'Montar, orientar y conectar los cables'},
        'Multischalter setzen': {
            "en": 'Fit a multiswitch',
            "tr": 'Multiswitch takma',
            "es": 'Colocar un multiswitch'},
        'Netzwerkleitung verlegen': {
            "en": 'Lay network cable',
            "tr": 'Ağ kablosu döşeme',
            "es": 'Tender cable de red'},
        'Prüfbericht': {
            "en": 'Inspection report',
            "tr": 'Muayene raporu',
            "es": 'Informe de inspección'},
        'Rekorder bzw. App einrichten und einweisen': {
            "en": 'Set up the recorder or app and explain it',
            "tr": 'Kayıt cihazını veya uygulamayı kurma ve anlatma',
            "es": 'Configurar el grabador o la app e instruir'},
        'Schutzausrüstung und Verpackung': {
            "en": 'Protective equipment and packaging',
            "tr": 'Koruyucu ekipman ve ambalaj',
            "es": 'Equipo de protección y embalaje'},
        'Schüssel 80 cm mit Quad-LNB': {
            "en": '80 cm dish with quad LNB',
            "tr": "Quad LNB'li 80 cm çanak",
            "es": 'Antena de 80 cm con LNB quad'},
        'Sicht- und Funktionsprüfung je Melder': {
            "en": 'Visual and function check per alarm',
            "tr": 'Dedektör başına gözle ve fonksiyon kontrolü',
            "es": 'Revisión visual y de funcionamiento por detector'},
        'Sichtprüfung der Fang-, Ableit- und Erdungsanlage': {
            "en": 'Visual inspection of air terminals, down conductors and earthing',
            "tr": 'Yakalama, iniş ve topraklama sisteminin gözle kontrolü',
            "es": 'Inspección visual de captadores, bajantes y puesta a tierra'},
        'Wallbox-Check vor Ort (Machbarkeit und Angebot)': {
            "en": 'On-site wallbox check (feasibility and quote)',
            "tr": 'Yerinde wallbox kontrolü (uygulanabilirlik ve teklif)',
            "es": 'Revisión del wallbox in situ (viabilidad y presupuesto)'},
        'Zentrale mit Bedienteil montieren und programmieren': {
            "en": 'Mount and program the control panel and keypad',
            "tr": 'Kontrol paneli ve tuş takımını monte etme ve programlama',
            "es": 'Montar y programar la central con teclado'},
        'Zuleitung 5×6 mm² für eine Wallbox vorbereiten': {
            "en": 'Prepare a 5×6 mm² supply cable for a wallbox',
            "tr": 'Wallbox için 5×6 mm² besleme hattı hazırlama',
            "es": 'Preparar una línea de 5×6 mm² para un wallbox'},
        'Zählerplatz umbauen und Bestand ertüchtigen': {
            "en": 'Rebuild the meter position and upgrade the existing cabinet',
            "tr": 'Sayaç yerini yeniden düzenleme ve mevcut panoyu güçlendirme',
            "es": 'Reformar el emplazamiento del contador y adecuar el existente'},
        'Überspannungsschutz Typ 1+2 setzen und anschließen': {
            "en": 'Fit and connect type 1+2 surge protection',
            "tr": 'Tip 1+2 aşırı gerilim koruması takma ve bağlama',
            "es": 'Colocar y conectar protección contra sobretensiones tipo 1+2'},
    },
    "NOTES": {
        'Absicherung und Leitungsquerschnitt richten sich nach der Herstellerangabe des Geräts. Ein Gerät mit 400 V braucht einen dreipoligen Leitungsschutzschalter und eine fünfadrige Leitung; das wird vor Ort abgestimmt.': {
            "en": "Fuse rating and cable size follow the appliance manufacturer's specification. A 400 V appliance needs a three-pole circuit breaker and a five-core cable; this is agreed on site.",
            "tr": "Sigorta ve kablo kesiti cihaz üreticisinin verilerine göre belirlenir. 400 V'luk bir cihaz üç kutuplu bir hat koruma şalteri ve beş damarlı bir kablo gerektirir; bu yerinde netleştirilir.",
            "es": 'La protección y la sección del cable dependen de los datos del fabricante del aparato. Un aparato de 400 V necesita un magnetotérmico tripolar y un cable de cinco hilos; se acuerda in situ.'},
        'Das Balkonkraftwerk selbst gehört nicht zu diesem Angebot. Eine Anmeldung beim Netzbetreiber ist nicht mehr nötig; die Registrierung im Marktstammdatenregister genügt (Verbraucherzentrale Niedersachsen, Stand 24.08.2026).': {
            "en": 'The balcony solar system itself is not part of this quote. Notifying the grid operator is no longer required; registering in the Marktstammdatenregister is enough (Verbraucherzentrale Niedersachsen, as of 24.08.2026).',
            "tr": 'Balkon güneş sisteminin kendisi bu teklife dahil değildir. Şebeke işletmecisine bildirim artık gerekli değildir; Marktstammdatenregister kaydı yeterlidir (Verbraucherzentrale Niedersachsen, 24.08.2026 itibarıyla).',
            "es": 'El sistema solar de balcón en sí no forma parte de esta oferta. Ya no hace falta notificarlo a la distribuidora; basta con registrarlo en el Marktstammdatenregister (Verbraucherzentrale Niedersachsen, a 24.08.2026).'},
        'Das Balkonkraftwerk selbst gehört nicht zu diesem Angebot; die Meldung beim Netzbetreiber bitte vorab klären.': {
            "en": 'The balcony solar system itself is not part of this quote; please check notification to the grid operator beforehand.',
            "tr": 'Balkon güneş sisteminin kendisi bu teklife dahil değildir; şebeke işletmecisine bildirimi lütfen önceden netleştirin.',
            "es": 'El sistema solar de balcón en sí no forma parte de esta oferta; aclare antes la notificación a la distribuidora.'},
        'Das Balkonkraftwerk selbst gehört nicht zu diesem Angebot; ob und wo es anzumelden ist, bitte vorab klären.': {
            "en": 'The balcony solar system itself is not part of this quote; please check beforehand whether and where it must be registered.',
            "tr": 'Balkon güneş sisteminin kendisi bu teklife dahil değildir; kaydının gerekip gerekmediğini ve nereye yapılacağını lütfen önceden netleştirin.',
            "es": 'El sistema solar de balcón en sí no forma parte de esta oferta; aclare antes si debe registrarse y dónde.'},
        'Das Gerät stellt der Auftraggeber; Montage und Anschluss erfolgen nach Herstellerangabe.': {
            "en": "The client supplies the appliance; mounting and connection follow the manufacturer's instructions.",
            "tr": 'Cihazı iş veren temin eder; montaj ve bağlantı üretici talimatlarına göre yapılır.',
            "es": 'El cliente aporta el aparato; el montaje y la conexión se hacen según las indicaciones del fabricante.'},
        'Den Bildbereich der Kameras vor der Montage festlegen: Ob Gehweg oder Nachbargrundstück im Bild sein dürfen, regelt das Datenschutzrecht.': {
            "en": "Decide the cameras' field of view before mounting: data protection law governs whether the pavement or a neighbour's property may be in the picture.",
            "tr": 'Kameraların görüş alanını montajdan önce belirleyin: Kaldırımın veya komşu arsanın görüntüde olup olamayacağını veri koruma hukuku düzenler.',
            "es": 'Defina el campo de visión de las cámaras antes del montaje: la normativa de protección de datos regula si la acera o la parcela vecina pueden aparecer en la imagen.'},
        'Ein fest angeschlossener 230-V-Melder wird von einer Elektrofachkraft angeschlossen; ein Anschluss an der Decke wird vorausgesetzt.': {
            "en": 'A hard-wired 230 V alarm is connected by a qualified electrician; a supply point on the ceiling is assumed.',
            "tr": "Sabit bağlantılı 230 V'luk bir dedektörü elektrik teknisyeni bağlar; tavanda bir bağlantı noktası olduğu varsayılır.",
            "es": 'Un detector fijo de 230 V lo conecta un electricista cualificado; se presupone una toma en el techo.'},
        'Für Wärmepumpe, Wallbox oder Speicher kann in Deutschland die Anmeldung als steuerbare Verbrauchseinrichtung (§ 14a EnWG) und Platz für eine Steuerbox im Zählerschrank nötig sein; bitte mit dem Netzbetreiber klären (Stand 12/2026, bitte prüfen).': {
            "en": 'In Germany a heat pump, wallbox or battery may need registering as a controllable consumer (§ 14a EnWG) and space for a control box in the meter cabinet; please check with the grid operator (as of 12/2026, please verify).',
            "tr": "Almanya'da ısı pompası, wallbox veya depolama için kontrol edilebilir tüketim cihazı olarak kayıt (§ 14a EnWG) ve sayaç panosunda kontrol kutusu için yer gerekebilir; lütfen şebeke işletmecisiyle netleştirin (12/2026 itibarıyla, lütfen kontrol edin).",
            "es": 'En Alemania, una bomba de calor, un wallbox o una batería pueden requerir el registro como consumidor controlable (§ 14a EnWG) y espacio para una caja de control en el armario de contadores; consúltelo con la distribuidora (a 12/2026, verifíquelo).'},
        'Für außen eine Leuchte mit passender Schutzart wählen, mindestens IP44.': {
            "en": 'For outdoors choose a light with a suitable protection rating, at least IP44.',
            "tr": 'Dış mekân için uygun koruma sınıfına sahip, en az IP44 bir armatür seçin.',
            "es": 'Para exterior elija una luminaria con el grado de protección adecuado, como mínimo IP44.'},
        'Für eine Wallbox mit 22 kW bitte vor der Bestellung die Zustimmung des Netzbetreibers einholen.': {
            "en": "For a 22 kW wallbox please obtain the grid operator's approval before ordering.",
            "tr": "22 kW'lık bir wallbox için lütfen sipariş vermeden önce şebeke işletmecisinin onayını alın.",
            "es": 'Para un wallbox de 22 kW, obtenga la autorización de la distribuidora antes de pedirlo.'},
        'Im Mehrparteienhaus vorab klären: Zustimmung von Eigentümergemeinschaft oder Vermieter, Leitungsweg in der Tiefgarage und Lastmanagement.': {
            "en": "In an apartment building, check beforehand: consent of the owners' association or landlord, the cable route in the underground car park, and load management.",
            "tr": 'Çok daireli binada önceden netleştirin: kat malikleri kurulu veya ev sahibinin onayı, kapalı otoparktaki kablo güzergâhı ve yük yönetimi.',
            "es": 'En un edificio plurifamiliar, aclare antes: el consentimiento de la comunidad de propietarios o del arrendador, el recorrido del cable en el garaje y la gestión de carga.'},
        'Im Neubau wird ein Fundamenterder vorausgesetzt, an den die Ableitungen angeschlossen werden.': {
            "en": 'In a new build, a foundation earth electrode is assumed, to which the down conductors are connected.',
            "tr": 'Yeni yapıda, iniş iletkenlerinin bağlanacağı bir temel topraklaması olduğu varsayılır.',
            "es": 'En obra nueva se presupone una toma de tierra de cimentación a la que se conectan las bajantes.'},
        'In Miet- und Eigentumswohnungen vor der Montage die Zustimmung von Vermieter bzw. Eigentümergemeinschaft einholen.': {
            "en": "In rented or owner-occupied flats, obtain the consent of the landlord or owners' association before mounting.",
            "tr": 'Kiralık veya mülk dairelerde montajdan önce ev sahibinin veya kat malikleri kurulunun onayını alın.',
            "es": 'En pisos de alquiler o en propiedad horizontal, obtenga antes del montaje el consentimiento del arrendador o de la comunidad.'},
        'Kabelkanal und Aufputzmaterial werden nach Aufmaß verrechnet.': {
            "en": 'Trunking and surface-mounting material are charged by measurement.',
            "tr": 'Kablo kanalı ve sıva üstü malzeme ölçüme göre faturalandırılır.',
            "es": 'La canaleta y el material de superficie se facturan según medición.'},
        'Klassische Nullung ohne getrennten Schutzleiter entspricht nicht dem Stand der Technik. Ein Weiterbetrieb nach Eingriff ist unzulässig; die betroffenen Stromkreise sind zu sanieren. Die Sanierung ist nicht Teil dieses Angebots und wird je Raum als eigene Position angeboten.': {
            "en": 'Classic protective neutralling without a separate earth conductor does not meet current technical standards. Continued operation after any intervention is not permissible; the affected circuits have to be rewired. The rewiring is not part of this quote and is offered room by room as a separate item.',
            "tr": 'Ayrı koruma iletkeni olmayan klasik sıfırlama, günümüz tekniğine uygun değildir. Müdahale sonrası kullanıma devam edilmesi caiz değildir; ilgili devreler yenilenmelidir. Yenileme bu teklifin parçası değildir ve oda bazında ayrı bir kalem olarak sunulur.',
            "es": 'La puesta a neutro clásica sin conductor de protección independiente no se ajusta al estado de la técnica. No se admite seguir utilizándola tras una intervención; los circuitos afectados deben sanearse. El saneamiento no forma parte de esta oferta y se ofrece por habitación como partida aparte.'},
        'Laufende Kosten für eine Aufschaltung auf eine Notrufzentrale oder einen Wachdienst kommen gesondert dazu.': {
            "en": 'Running costs for connection to an alarm receiving centre or security service come on top.',
            "tr": 'Bir alarm merkezine veya güvenlik hizmetine bağlantının sürekli maliyetleri ayrıca eklenir.',
            "es": 'Los costes periódicos de conexión a una central receptora de alarmas o a un servicio de vigilancia se suman aparte.'},
        'Mehrere Heizpaneele brauchen meist einen eigenen, passend abgesicherten Stromkreis. Ob der vorhandene reicht, wird vor Ort geprüft; ein neuer Stromkreis wird gesondert angeboten.': {
            "en": 'Several heating panels usually need their own, suitably fused circuit. Whether the existing one is enough is checked on site; a new circuit is quoted separately.',
            "tr": 'Birden fazla ısıtma paneli genellikle kendine ait, uygun sigortalı bir devre gerektirir. Mevcut devrenin yeterli olup olmadığı yerinde kontrol edilir; yeni bir devre ayrıca teklif edilir.',
            "es": 'Varios paneles calefactores suelen necesitar un circuito propio con la protección adecuada. Se comprueba in situ si basta el existente; un circuito nuevo se presupuesta aparte.'},
        'Ob für das Gebäude ein Blitzschutz vorgeschrieben ist, regeln Bauordnung und Normen des Landes; bitte vorab prüfen.': {
            "en": 'Whether the building must have lightning protection is set by the building code and standards of the state or country; please check beforehand.',
            "tr": 'Bina için yıldırımdan korunmanın zorunlu olup olmadığını eyaletin veya ülkenin yapı yönetmeliği ve normları belirler; lütfen önceden kontrol edin.',
            "es": 'Si el edificio debe tener protección contra rayos lo determinan la normativa de construcción y las normas del país o región; compruébelo antes.'},
        'Rauchwarnmelder sind spätestens nach zehn Jahren zu tauschen (Verbraucherzentrale, Stand 30.03.2026); der Tausch steht als Position auf Wunsch im Angebot.': {
            "en": 'Smoke alarms must be replaced after ten years at the latest (Verbraucherzentrale, as of 30.03.2026); the replacement is listed in the quote as an optional item.',
            "tr": 'Duman dedektörleri en geç on yıl sonra değiştirilmelidir (Verbraucherzentrale, 30.03.2026 itibarıyla); değişim teklifte isteğe bağlı kalem olarak yer alır.',
            "es": 'Los detectores de humo deben sustituirse a más tardar a los diez años (Verbraucherzentrale, a 30.03.2026); la sustitución figura en la oferta como partida opcional.'},
        'Reicht der alte Zählerschrank für die Wallbox nicht aus, wird seine Erneuerung gesondert angeboten.': {
            "en": 'If the old meter cabinet is not adequate for the wallbox, replacing it is quoted separately.',
            "tr": 'Eski sayaç panosu wallbox için yeterli değilse, yenilenmesi ayrıca teklif edilir.',
            "es": 'Si el armario de contadores antiguo no basta para el wallbox, su renovación se presupuesta aparte.'},
        'Zählerschrank, Hausanschluss und Fundamenterder sind eigene Positionen und werden gesondert angeboten.': {
            "en": 'Meter cabinet, service connection and foundation earth are separate items and are quoted separately.',
            "tr": 'Sayaç panosu, bina bağlantısı ve temel topraklaması ayrı kalemlerdir ve ayrıca teklif edilir.',
            "es": 'El armario de contadores, la acometida y la toma de tierra de cimentación son partidas propias y se presupuestan aparte.'},
        'Ältere Nachtspeicheröfen können asbesthaltig sein. Ob ein Gerät belastet ist, zeigt das Typenschild oder eine Prüfung vorab; belastete Geräte baut nur ein dafür zugelassener Fachbetrieb aus.': {
            "en": 'Older storage heaters can contain asbestos. The rating plate or a prior test shows whether a unit is contaminated; contaminated units may only be removed by a specialist firm licensed for it.',
            "tr": 'Eski gece depolu sobalar asbest içerebilir. Cihazın kirli olup olmadığını etiket veya önceden yapılan bir test gösterir; kirli cihazları yalnızca bu iş için yetkili bir uzman firma söker.',
            "es": 'Los acumuladores antiguos pueden contener amianto. La placa de características o una prueba previa indican si un aparato está contaminado; los aparatos contaminados solo los retira una empresa autorizada para ello.'},
        'Über 12 kVA Summen-Bemessungsleistung ist die vorherige Zustimmung des Netzbetreibers nötig (§ 19 Abs. 2 NAV); eine 22-kW-Wallbox daher vor der Bestellung beantragen.': {
            "en": "Above 12 kVA total rated power the grid operator's prior approval is required (§ 19(2) NAV); so apply for a 22 kW wallbox before ordering it.",
            "tr": "Toplam anma gücü 12 kVA'yı aşarsa şebeke işletmecisinin önceden onayı gerekir (§ 19 fıkra 2 NAV); bu nedenle 22 kW'lık wallbox için sipariş öncesinde başvurun.",
            "es": 'Por encima de 12 kVA de potencia nominal total se necesita la autorización previa de la distribuidora (§ 19 apdo. 2 NAV); solicite por tanto un wallbox de 22 kW antes de pedirlo.'},
        'Über 960 Wp Modulleistung ist eine Einspeisesteckdose (Wieland) nötig; bitte die Vorgaben des Landes prüfen.': {
            "en": 'Above 960 Wp module output a feed-in socket (Wieland) is needed; please check the national rules.',
            "tr": '960 Wp modül gücünün üzerinde bir besleme prizi (Wieland) gerekir; lütfen ülkenin kurallarını kontrol edin.',
            "es": 'Por encima de 960 Wp de potencia de módulos se necesita una toma de inyección (Wieland); compruebe la normativa del país.'},
        'Über 960 Wp bis höchstens 2.000 Wp Modulleistung und 800 VA Wechselrichterleistung ist ein Wieland-Stecker vorgeschrieben (Verbraucherzentrale Niedersachsen, Stand 24.08.2026).': {
            "en": 'From over 960 Wp up to at most 2,000 Wp module output and 800 VA inverter output, a Wieland plug is required (Verbraucherzentrale Niedersachsen, as of 24.08.2026).',
            "tr": '960 Wp üzeri en fazla 2.000 Wp modül gücü ve 800 VA inverter gücünde Wieland fişi zorunludur (Verbraucherzentrale Niedersachsen, 24.08.2026 itibarıyla).',
            "es": 'Por encima de 960 Wp y hasta 2.000 Wp de potencia de módulos y 800 VA de inversor, es obligatorio un conector Wieland (Verbraucherzentrale Niedersachsen, a 24.08.2026).'},
        'Blitz- und Überspannungsschutz für Haus und PV-Anlage.': {
            "en": 'Lightning and surge protection for the house and the PV system.',
            "tr": 'Ev ve güneş sistemi için yıldırım ve aşırı gerilim koruması.',
            "es": 'Protección contra rayos y sobretensiones para la casa y la instalación fotovoltaica.'},
        'Ein eigener Stromkreis für die Heizpaneele.': {
            "en": 'A dedicated circuit for the heating panels.',
            "tr": 'Isıtma panelleri için ayrı bir devre.',
            "es": 'Un circuito propio para los paneles calefactores.'},
        'Eine Alarmanlage zu den Kameras.': {
            "en": 'An alarm system to go with the cameras.',
            "tr": 'Kameralara ek bir alarm sistemi.',
            "es": 'Un sistema de alarma junto a las cámaras.'},
        'Kameras zur Alarmanlage.': {
            "en": 'Cameras to go with the alarm system.',
            "tr": 'Alarm sistemine ek kameralar.',
            "es": 'Cámaras junto al sistema de alarma.'},
        'Netzwerkdosen in den Wohnräumen.': {
            "en": 'Network sockets in the living rooms.',
            "tr": 'Yaşam alanlarında ağ prizleri.',
            "es": 'Tomas de red en las estancias.'},
        'Rauchwarnmelder für Schlafräume und Flure.': {
            "en": 'Smoke alarms for bedrooms and hallways.',
            "tr": 'Yatak odaları ve koridorlar için duman dedektörleri.',
            "es": 'Detectores de humo para dormitorios y pasillos.'},
        'Statt der Nachtspeicher: Infrarot-Heizpaneele.': {
            "en": 'Instead of the storage heaters: infrared heating panels.',
            "tr": 'Gece depolu sobalar yerine: kızılötesi ısıtma panelleri.',
            "es": 'En lugar de los acumuladores: paneles calefactores de infrarrojos.'},
        'Statt der Nachtspeicher: eine Wärmepumpe.': {
            "en": 'Instead of the storage heaters: a heat pump.',
            "tr": 'Gece depolu sobalar yerine: bir ısı pompası.',
            "es": 'En lugar de los acumuladores: una bomba de calor.'},
        'Wiederkehrende Prüfung der neuen Anlage.': {
            "en": 'Periodic inspection of the new system.',
            "tr": 'Yeni sistemin periyodik muayenesi.',
            "es": 'Inspección periódica de la nueva instalación.'},
        'Zählerschrank für den Neubau.': {
            "en": 'A meter cabinet for the new build.',
            "tr": 'Yeni yapı için sayaç panosu.',
            "es": 'Un armario de contadores para la obra nueva.'},
    },
}
_P10_REWORDED = (
    'Herd- oder Kochfeldanschluss',
    'Wallbox installieren (11 kW)',
    'Werktag',
    'Nacht/Sonntag',
    'Klassische Nullung ohne getrennten Schutzleiter entspricht nicht dem Stand der Technik. Ein Weiterbetrieb nach Eingriff ist unzulässig; die betroffenen Stromkreise sind zu sanieren. Nicht im Angebot enthalten.',
)
for _old in _P10_REWORDED:
    _owner = [t for t in (NOTES, QUOTE_LINES, OPTIONS, QUESTIONS, JOB_TITLES) if _old in t]
    assert len(_owner) == 1, f"Wave E P10: {_old!r} is not in exactly one table"
    del _owner[0][_old]
for _name, _rows in _ELEKTRIK_WAVE_E_P10.items():
    _table = globals()[_name]
    assert not set(_rows) & set(_table), "Wave E P10 row duplicates an existing row"
    _table.update(_rows)
# ── end Wave E P10-data-elektrik ──


# ── Wave E P11-data-fenster-montage ──────────────────────────────────────
# The new Fenster, Montage and barrier-free jobs (tools/catalogue/
# fenster_gold.py, montage_gold.py): titles, questions, answers, quote lines,
# notes, lead-form questions and photo requests. (en, tr, es) per German row.
_P11_WAVE_E: dict[str, dict[str, tuple[str, str, str]]] = {
    "JOB_TITLES": {
        "Einbruchschutz nachrüsten (Fenster und Türen)": ("Retrofitting burglary protection (windows and doors)", "Hırsızlık korumasını sonradan eklemek (pencere ve kapılar)", "Instalar protección antirrobo (ventanas y puertas)"),
        "Fenster warten und einstellen (Fensterservice)": ("Servicing and adjusting windows (window service)", "Pencere bakımı ve ayarı (pencere servisi)", "Mantenimiento y ajuste de ventanas (servicio de ventanas)"),
        "Garagentor warten und einstellen": ("Servicing and adjusting a garage door", "Garaj kapısı bakımı ve ayarı", "Mantenimiento y ajuste de la puerta de garaje"),
        "Gardinenstange oder Vorhangschiene montieren": ("Fitting a curtain pole or curtain track", "Perde çubuğu veya perde rayı montajı", "Montar una barra o un riel de cortina"),
        "Haltegriffe montieren (Bad und WC)": ("Fitting grab bars (bathroom and WC)", "Tutunma barı montajı (banyo ve WC)", "Montar asideros (baño y WC)"),
        "Hebeschiebetür einbauen (2-flügelig, inkl. Element)": ("Installing a lift-and-slide door (2 leaves, unit included)", "Kaldır-kaydır kapı montajı (2 kanatlı, ünite dahil)", "Instalar una puerta elevadora corredera (2 hojas, elemento incluido)"),
        "Katzennetz am Balkon anbringen": ("Fitting a cat net on the balcony", "Balkona kedi filesi takmak", "Colocar una red para gatos en el balcón"),
        "Küchenarbeitsplatte tauschen (Schichtstoff, inkl. Platte)": ("Replacing a kitchen worktop (laminate, worktop included)", "Mutfak tezgahını değiştirmek (laminat, tezgah dahil)", "Cambiar la encimera de cocina (laminado, encimera incluida)"),
        "Küchenfronten tauschen (Melamin, inkl. Fronten)": ("Replacing kitchen fronts (melamine, fronts included)", "Mutfak kapaklarını değiştirmek (melamin, kapaklar dahil)", "Cambiar los frentes de cocina (melamina, frentes incluidos)"),
        "Markise neu bespannen (Tuch tauschen)": ("Re-covering an awning (replacing the fabric)", "Tenteyi yeniden kaplamak (kumaş değişimi)", "Retapizar un toldo (cambiar la lona)"),
        "Raffstore (Außenjalousie) nachrüsten, elektrisch": ("Retrofitting external venetian blinds, electric", "Dış jaluzi sonradan eklemek, elektrikli", "Instalar persianas venecianas exteriores, eléctricas"),
        "Rampe für Rollstuhl oder Rollator liefern und anpassen": ("Supplying and fitting a ramp for a wheelchair or rollator", "Tekerlekli sandalye veya yürüteç için rampa teslimi ve uyarlanması", "Suministrar y ajustar una rampa para silla de ruedas o andador"),
        "Rollbalken auf Motor umrüsten": ("Converting a roller shutter to a motor", "Panjuru motora dönüştürmek", "Motorizar una persiana enrollable"),
        "Rollladen auf Motor umrüsten": ("Converting a roller shutter to a motor", "Panjuru motora dönüştürmek", "Motorizar una persiana enrollable"),
        "Sicherheitstür einbauen (Wohnungseingangstür, WK3)": ("Installing a security door (flat entrance door, RC3)", "Çelik kapı montajı (daire giriş kapısı, RC3)", "Instalar una puerta de seguridad (puerta de entrada del piso, RC3)"),
        "Treppenlift einbauen (Sitzlift, gerade Treppe)": ("Installing a stairlift (seat lift, straight staircase)", "Merdiven asansörü montajı (oturmalı, düz merdiven)", "Instalar un salvaescaleras (de silla, escalera recta)"),
        "Türöffnung verbreitern (barrierefrei)": ("Widening a door opening (step-free)", "Kapı açıklığını genişletmek (engelsiz)", "Ensanchar el hueco de una puerta (accesible)"),
    },
    "QUESTIONS": {
        "Alte Terrassentür ausbauen und entsorgen": ("Remove and dispose of the old patio door", "Eski teras kapısını sökmek ve bertaraf etmek", "Desmontar y eliminar la puerta de terraza antigua"),
        "Anzahl Fenster oder Türen": ("Number of windows or doors", "Pencere veya kapı sayısı", "Número de ventanas o puertas"),
        "Anzahl Fenster und Fenstertüren": ("Number of windows and French windows", "Pencere ve balkon kapısı sayısı", "Número de ventanas y puertas balconeras"),
        "Anzahl Fronten (Türen und Schubladen)": ("Number of fronts (doors and drawers)", "Kapak sayısı (kapılar ve çekmeceler)", "Número de frentes (puertas y cajones)"),
        "Anzahl Griffe": ("Number of grab bars", "Tutunma barı sayısı", "Número de asideros"),
        "Anzahl Rollbalken": ("Number of roller shutters", "Panjur sayısı", "Número de persianas"),
        "Art der Rampe": ("Type of ramp", "Rampa türü", "Tipo de rampa"),
        "Art des Griffs": ("Type of grab bar", "Tutunma barı türü", "Tipo de asidero"),
        "Art des Lifts": ("Type of lift", "Asansör türü", "Tipo de elevador"),
        "Ausführung der neuen Fronten": ("Finish of the new fronts", "Yeni kapakların türü", "Acabado de los frentes nuevos"),
        "Bedienung": ("Operation", "Kumanda", "Accionamiento"),
        "Bekannter Mangel": ("Known fault", "Bilinen arıza", "Defecto conocido"),
        "Beschlagteile tauschen (z. B. Griff, Schere, Ecklager)": ("Replace hardware parts (e.g. handle, stay arm, corner hinge)", "Donanım parçalarını değiştirmek (ör. kol, makas, köşe yatağı)", "Cambiar piezas del herraje (p. ej. manilla, compás, bisagra de esquina)"),
        "Breite der Markise": ("Width of the awning", "Tente genişliği", "Ancho del toldo"),
        "Breite der Tür": ("Width of the door", "Kapı genişliği", "Ancho de la puerta"),
        "Breite des Balkons": ("Width of the balcony", "Balkon genişliği", "Ancho del balcón"),
        "Dichtungen erneuern": ("Renew the seals", "Contaları yenilemek", "Renovar las juntas"),
        "Die Platte ist schon gekauft": ("The worktop has already been bought", "Tezgah zaten satın alındı", "La encimera ya está comprada"),
        "Fassade gedämmt (WDVS) oder Bohren nicht erlaubt": ("Façade insulated (ETICS) or drilling not allowed", "Cephe yalıtımlı (ETICS) veya delmek yasak", "Fachada aislada (SATE) o no se permite taladrar"),
        "Höhe, die überwunden werden soll": ("Height to be bridged", "Aşılacak yükseklik", "Altura a salvar"),
        "Ist die Wand tragend?": ("Is the wall load-bearing?", "Duvar taşıyıcı mı?", "¿Es un muro de carga?"),
        "Länge der Arbeitsplatte": ("Length of the worktop", "Tezgah uzunluğu", "Longitud de la encimera"),
        "Material der neuen Platte": ("Material of the new worktop", "Yeni tezgahın malzemesi", "Material de la encimera nueva"),
        "Neue Griffe": ("New handles", "Yeni kulplar", "Tiradores nuevos"),
        "Neue Tür mit Zarge einsetzen": ("Fit a new door with frame", "Kasasıyla yeni kapı takmak", "Colocar una puerta nueva con marco"),
        "Sicherheitsprüfung mit Protokoll": ("Safety inspection with report", "Raporlu güvenlik kontrolü", "Inspección de seguridad con informe"),
        "Stange oder Schiene soll mitgebracht werden": ("Pole or track to be supplied", "Çubuk veya ray getirilsin", "Hay que traer la barra o el riel"),
        "Steckdose oder Stromanschluss am Fenster vorhanden": ("Socket or power supply at the window", "Pencerenin yanında priz veya elektrik bağlantısı var", "Hay enchufe o toma de corriente junto a la ventana"),
        "Tuchqualität": ("Fabric quality", "Kumaş kalitesi", "Calidad de la lona"),
        "Türschwelle entfernen": ("Remove the door threshold", "Kapı eşiğini kaldırmak", "Quitar el umbral de la puerta"),
        "Umrüstung": ("Conversion", "Dönüşüm", "Conversión"),
        "Verlauf der Treppe": ("Course of the staircase", "Merdivenin şekli", "Trazado de la escalera"),
        "Wand an der Stelle": ("Wall at that spot", "O noktadaki duvar", "Pared en ese punto"),
        "Was soll nachgerüstet werden?": ("What should be retrofitted?", "Ne sonradan eklenecek?", "¿Qué hay que instalar?"),
        "Widerstandsklasse": ("Resistance class", "Direnç sınıfı", "Clase de resistencia"),
        "Wo wird montiert?": ("Where is it fitted?", "Nereye monte edilecek?", "¿Dónde se monta?"),
        "Zweiflügelige Altbautür": ("Double-leaf door in an old building", "Eski binada çift kanatlı kapı", "Puerta de dos hojas en edificio antiguo"),
        "An welcher Wand sollen die Griffe sitzen?": ("On which wall should the grab bars go?", "Tutunma barları hangi duvara takılacak?", "¿En qué pared deben ir los asideros?"),
        "An wie vielen Fenstern?": ("At how many windows?", "Kaç pencerede?", "¿En cuántas ventanas?"),
        "Aus welchem Material soll die Tür sein?": ("What material should the door be?", "Kapı hangi malzemeden olsun?", "¿De qué material debe ser la puerta?"),
        "Aus welchem Material soll die neue Platte sein?": ("What material should the new worktop be?", "Yeni tezgah hangi malzemeden olsun?", "¿De qué material debe ser la encimera nueva?"),
        "Brauchen Sie ein Prüfprotokoll?": ("Do you need an inspection report?", "Kontrol raporuna ihtiyacınız var mı?", "¿Necesita un informe de inspección?"),
        "Für wie viele Fenster?": ("For how many windows?", "Kaç pencere için?", "¿Para cuántas ventanas?"),
        "Gibt es einen bekannten Mangel?": ("Is there a known fault?", "Bilinen bir arıza var mı?", "¿Hay algún defecto conocido?"),
        "Gibt es neben dem Fenster eine Steckdose oder einen Stromanschluss?": ("Is there a socket or power supply next to the window?", "Pencerenin yanında priz veya elektrik bağlantısı var mı?", "¿Hay un enchufe o una toma de corriente junto a la ventana?"),
        "Haben Sie die Platte schon gekauft?": ("Have you already bought the worktop?", "Tezgahı zaten satın aldınız mı?", "¿Ya ha comprado la encimera?"),
        "Ist die Fassade gedämmt oder ist Bohren nicht erlaubt?": ("Is the façade insulated, or is drilling not allowed?", "Cephe yalıtımlı mı veya delmek yasak mı?", "¿Está aislada la fachada o no se permite taladrar?"),
        "Ist die Treppe gerade oder hat sie eine Kurve?": ("Is the staircase straight or does it have a curve?", "Merdiven düz mü, yoksa dönüşlü mü?", "¿La escalera es recta o tiene una curva?"),
        "Ist es eine zweiflügelige Altbautür?": ("Is it a double-leaf door in an old building?", "Eski binada çift kanatlı bir kapı mı?", "¿Es una puerta de dos hojas de un edificio antiguo?"),
        "Sind Dichtungen spröde oder zieht es?": ("Are the seals brittle, or is there a draught?", "Contalar sertleşmiş mi veya hava mı alıyor?", "¿Están las juntas resecas o entra corriente?"),
        "Soll die Stange oder Schiene mitgebracht werden?": ("Should the pole or track be brought along?", "Çubuk veya ray getirilsin mi?", "¿Hay que traer la barra o el riel?"),
        "Soll die alte Terrassentür ausgebaut werden?": ("Should the old patio door be removed?", "Eski teras kapısı sökülsün mü?", "¿Hay que desmontar la puerta de terraza antigua?"),
        "Sollen auch neue Griffe montiert werden?": ("Should new handles be fitted too?", "Yeni kulplar da takılsın mı?", "¿Hay que montar también tiradores nuevos?"),
        "Welche Art von Lift brauchen Sie?": ("What kind of lift do you need?", "Ne tür bir asansöre ihtiyacınız var?", "¿Qué tipo de elevador necesita?"),
        "Welche Fronten wünschen Sie?": ("Which fronts would you like?", "Hangi kapakları istiyorsunuz?", "¿Qué frentes desea?"),
        "Welche Griffe brauchen Sie?": ("Which grab bars do you need?", "Hangi tutunma barlarına ihtiyacınız var?", "¿Qué asideros necesita?"),
        "Welche Tuchqualität wünschen Sie?": ("Which fabric quality would you like?", "Hangi kumaş kalitesini istiyorsunuz?", "¿Qué calidad de lona desea?"),
        "Welche Widerstandsklasse wünschen Sie?": ("Which resistance class would you like?", "Hangi direnç sınıfını istiyorsunuz?", "¿Qué clase de resistencia desea?"),
        "Wie breit ist der Balkon?": ("How wide is the balcony?", "Balkon ne kadar geniş?", "¿Qué ancho tiene el balcón?"),
        "Wie breit ist die Markise?": ("How wide is the awning?", "Tente ne kadar geniş?", "¿Qué ancho tiene el toldo?"),
        "Wie breit ist die Öffnung?": ("How wide is the opening?", "Açıklık ne kadar geniş?", "¿Qué ancho tiene el hueco?"),
        "Wie hoch ist die Stufe oder Schwelle?": ("How high is the step or threshold?", "Basamak veya eşik ne kadar yüksek?", "¿Qué altura tiene el escalón o el umbral?"),
        "Wie möchten Sie den Rollladen bedienen?": ("How would you like to operate the shutter?", "Panjuru nasıl kumanda etmek istiyorsunuz?", "¿Cómo desea accionar la persiana?"),
        "Wie soll der Raffstore bedient werden?": ("How should the blind be operated?", "Jaluzi nasıl kumanda edilsin?", "¿Cómo debe accionarse la persiana veneciana?"),
        "Wie viele Fenster oder Türen sollen gesichert werden?": ("How many windows or doors should be secured?", "Kaç pencere veya kapı emniyete alınacak?", "¿Cuántas ventanas o puertas hay que asegurar?"),
        "Wie viele Fenster und Fenstertüren sind es?": ("How many windows and French windows are there?", "Kaç pencere ve balkon kapısı var?", "¿Cuántas ventanas y puertas balconeras hay?"),
        "Wie viele Griffe sollen montiert werden?": ("How many grab bars should be fitted?", "Kaç tutunma barı takılacak?", "¿Cuántos asideros hay que montar?"),
        "Wie viele Meter Arbeitsplatte sind es ungefähr?": ("Roughly how many metres of worktop are there?", "Yaklaşık kaç metre tezgah var?", "¿Cuántos metros de encimera hay aproximadamente?"),
        "Wie viele Rollläden sollen einen Motor bekommen?": ("How many shutters should get a motor?", "Kaç panjura motor takılacak?", "¿Cuántas persianas deben llevar motor?"),
        "Wie viele Türen und Schubladen hat die Küche?": ("How many doors and drawers does the kitchen have?", "Mutfakta kaç kapak ve çekmece var?", "¿Cuántas puertas y cajones tiene la cocina?"),
        "Wird an der Wand oder an der Decke montiert?": ("Is it fitted to the wall or the ceiling?", "Duvara mı yoksa tavana mı monte edilecek?", "¿Se monta en la pared o en el techo?"),
        "Wofür brauchen Sie die Rampe?": ("What do you need the ramp for?", "Rampaya ne için ihtiyacınız var?", "¿Para qué necesita la rampa?"),
        "Das Fenster mit der Wand darüber": ("The window with the wall above it", "Pencere ve üstündeki duvar", "La ventana con la pared de encima"),
        "Das Tor von innen, mit Federn und Antrieb": ("The door from inside, with springs and opener", "Kapı içeriden, yaylar ve motorla birlikte", "La puerta desde dentro, con muelles y motor"),
        "Das Typenschild der Markise": ("The awning's rating plate", "Tentenin tip etiketi", "La placa de características del toldo"),
        "Den Gurt und die Wand daneben": ("The strap and the wall next to it", "Kayış ve yanındaki duvar", "La cinta y la pared de al lado"),
        "Den Sturz über dem Fenster": ("The lintel above the window", "Pencerenin üstündeki lento", "El dintel sobre la ventana"),
        "Den Türstock bzw. die Zarge aus der Nähe": ("The door frame up close", "Kapı kasası yakından", "El marco de la puerta de cerca"),
        "Den geöffneten Rollladenkasten": ("The opened shutter box", "Açılmış panjur kutusu", "La caja de la persiana abierta"),
        "Die Balkondecke und die Brüstung": ("The balcony ceiling and the parapet", "Balkon tavanı ve korkuluk", "El techo del balcón y el antepecho"),
        "Die Stufe oder Schwelle mit einem Zollstock daneben": ("The step or threshold with a folding rule next to it", "Yanında katlanır metre ile basamak veya eşik", "El escalón o el umbral con un metro plegable al lado"),
        "Die Treppe von oben": ("The staircase from above", "Merdiven yukarıdan", "La escalera desde arriba"),
        "Die Tür mit dem Schloss": ("The door with its lock", "Kilidiyle birlikte kapı", "La puerta con la cerradura"),
        "Die Tür von außen, ganz im Bild": ("The door from outside, fully in frame", "Kapı dışarıdan, tamamı görünecek şekilde", "La puerta desde fuera, entera en la imagen"),
        "Die Tür von beiden Seiten, ganz im Bild": ("The door from both sides, fully in frame", "Kapı her iki taraftan, tamamı görünecek şekilde", "La puerta por ambos lados, entera en la imagen"),
        "Die Wand, an die die Griffe kommen": ("The wall the grab bars go on", "Tutunma barlarının takılacağı duvar", "La pared donde irán los asideros"),
        "Die ausgefahrene Markise": ("The awning extended", "Açılmış tente", "El toldo extendido"),
        "Die ganze Küche": ("The whole kitchen", "Mutfağın tamamı", "Toda la cocina"),
        "Die ganze Küchenzeile": ("The whole kitchen run", "Mutfak dolaplarının tamamı", "Todo el frente de la cocina"),
        "Die jetzige Terrassentür von innen und von außen": ("The current patio door from inside and outside", "Mevcut teras kapısı içeriden ve dışarıdan", "La puerta de terraza actual por dentro y por fuera"),
        "Ein Fenster offen, mit dem Beschlag im Bild": ("One window open, with the hardware in frame", "Bir pencere açık, donanımı görünecek şekilde", "Una ventana abierta, con el herraje en la imagen"),
        "Eine Tür offen, mit dem Scharnier": ("One door open, with the hinge", "Bir kapak açık, menteşesiyle birlikte", "Una puerta abierta, con la bisagra"),
        "Jedes Fenster von außen, ganz im Bild": ("Each window from outside, fully in frame", "Her pencere dışarıdan, tamamı görünecek şekilde", "Cada ventana desde fuera, entera en la imagen"),
        "Spüle und Kochfeld": ("Sink and hob", "Evye ve ocak", "Fregadero y placa de cocción"),
    },
    "OPTIONS": {
        "5 bis 10 m": ("5 to 10 m", "5 ila 10 m", "De 5 a 10 m"),
        "Abschließbarer Fenstergriff": ("Lockable window handle", "Kilitlenebilir pencere kolu", "Manilla de ventana con llave"),
        "An der Decke": ("On the ceiling", "Tavana", "En el techo"),
        "Antrieb defekt (tauschen)": ("Opener faulty (replace)", "Motor arızalı (değiştirmek)", "Motor averiado (cambiar)"),
        "Bis 20 cm": ("Up to 20 cm", "20 cm'ye kadar", "Hasta 20 cm"),
        "Bis 4 m": ("Up to 4 m", "4 m'ye kadar", "Hasta 4 m"),
        "Bis 5 m": ("Up to 5 m", "5 m'ye kadar", "Hasta 5 m"),
        "Bis etwa 120 × 140 cm": ("Up to about 120 × 140 cm", "Yaklaşık 120 × 140 cm'ye kadar", "Hasta unos 120 × 140 cm"),
        "Dichtungen undicht": ("Seals leaking", "Contalar sızdırıyor", "Juntas con fugas"),
        "Echtholzfurnier": ("Real wood veneer", "Gerçek ahşap kaplama", "Chapa de madera natural"),
        "Elektrischer Gurtwickler": ("Electric strap winder", "Elektrikli kayış sarıcı", "Recogedor de cinta eléctrico"),
        "Feder gebrochen (Torsionsfedern tauschen)": ("Spring broken (replace torsion springs)", "Yay kırık (burulma yaylarını değiştirmek)", "Muelle roto (cambiar los muelles de torsión)"),
        "Funk mit Handsender": ("Radio with hand transmitter", "Uzaktan kumandalı telsiz", "Radio con mando a distancia"),
        "Gemauert oder Beton, gefliest": ("Masonry or concrete, tiled", "Tuğla veya beton, fayanslı", "De obra u hormigón, alicatada"),
        "Gerader Haltegriff": ("Straight grab bar", "Düz tutunma barı", "Asidero recto"),
        "Größer, z. B. Terrassentür": ("Larger, e.g. patio door", "Daha büyük, ör. teras kapısı", "Más grande, p. ej. puerta de terraza"),
        "Handkurbel": ("Hand crank", "El kolu", "Manivela"),
        "Hochglanz-Folie": ("High-gloss foil", "Parlak folyo", "Lámina de alto brillo"),
        "Holz-Aluminium": ("Wood-aluminium", "Ahşap-alüminyum", "Madera-aluminio"),
        "Kein bekannter Mangel": ("No known fault", "Bilinen arıza yok", "Ningún defecto conocido"),
        "Lack matt": ("Matt lacquer", "Mat lake", "Lacado mate"),
        "Massivholz": ("Solid wood", "Masif ahşap", "Madera maciza"),
        "Mehr als 20 cm": ("More than 20 cm", "20 cm'den fazla", "Más de 20 cm"),
        "Melamin": ("Melamine", "Melamin", "Melamina"),
        "Mit Kurve oder Podest": ("With a curve or landing", "Dönüşlü veya sahanlıklı", "Con curva o rellano"),
        "Mobile Rampe (Stufe oder Eingang)": ("Portable ramp (step or entrance)", "Taşınabilir rampa (basamak veya giriş)", "Rampa móvil (escalón o entrada)"),
        "Motor mit Schalter": ("Motor with switch", "Anahtarlı motor", "Motor con interruptor"),
        "Motor mit Smart-Home-Steuerung": ("Motor with smart home control", "Akıllı ev kontrollü motor", "Motor con control domótico"),
        "Motor mit Wind- und Sonnensensor": ("Motor with wind and sun sensor", "Rüzgar ve güneş sensörlü motor", "Motor con sensor de viento y sol"),
        "Nein, Zwischenwand": ("No, partition wall", "Hayır, bölme duvar", "No, tabique"),
        "Panzerriegel an der Tür": ("Security bar across the door", "Kapıya emniyet sürgüsü", "Barra de seguridad en la puerta"),
        "Pilzkopfverriegelung am Fenster": ("Mushroom-head locking on the window", "Pencereye mantar başlı kilitleme", "Cierre de bulón de seta en la ventana"),
        "Plattformlift für Rollstuhl": ("Platform lift for a wheelchair", "Tekerlekli sandalye için platform asansör", "Plataforma elevadora para silla de ruedas"),
        "Premium": ("Premium", "Premium", "Premium"),
        "Rohrmotor in der Welle": ("Tubular motor in the shaft", "Mil içinde boru motor", "Motor tubular en el eje"),
        "Schalter": ("Switch", "Anahtar", "Interruptor"),
        "Schichtstoff": ("Laminate", "Laminat", "Laminado"),
        "Schwellenrampe (Türschwelle)": ("Threshold ramp (door sill)", "Eşik rampası (kapı eşiği)", "Rampa de umbral (umbral de puerta)"),
        "Sitzlift": ("Seat lift", "Oturmalı asansör", "Silla salvaescaleras"),
        "Standard (Acryl)": ("Standard (acrylic)", "Standart (akrilik)", "Estándar (acrílico)"),
        "Stehlift": ("Standing lift", "Ayakta kullanılan asansör", "Elevador de pie"),
        "Stützklappgriff am WC": ("Hinged support rail at the WC", "WC'de katlanır destek barı", "Asidero abatible en el WC"),
        "Vorwand oder Trockenbau": ("Pre-wall or drywall", "Ön duvar veya alçıpan", "Trasdosado o pladur"),
        "WK3 / RC3": ("RC3 (WK3)", "RC3 (WK3)", "RC3 (WK3)"),
        "WK4 / RC4": ("RC4 (WK4)", "RC4 (WK4)", "RC4 (WK4)"),
        "Winkelgriff": ("Angled grab bar", "Açılı tutunma barı", "Asidero en ángulo"),
        "Zeitschaltuhr": ("Timer", "Zaman saati", "Temporizador"),
        "Zusatzschloss an der Tür": ("Additional lock on the door", "Kapıya ek kilit", "Cerradura adicional en la puerta"),
        "Ganzglastür (ESG)": ("All-glass door (toughened glass)", "Tam cam kapı (temperli cam)", "Puerta de vidrio templado"),
        "Schallschutztür": ("Soundproof door", "Ses yalıtımlı kapı", "Puerta acústica"),
        "Isolierglas mit Verbundsicherheitsglas (VSG)": ("Insulating glass with laminated safety glass (VSG)", "Lamine güvenlik camlı (VSG) yalıtım camı", "Vidrio aislante con vidrio laminado de seguridad (VSG)"),
    },
    "QUOTE_LINES": {
        "Alte Front abnehmen, neue Front montieren und einstellen": ("Remove old front, fit and adjust new front", "Eski kapağı sökmek, yeni kapağı takmak ve ayarlamak", "Quitar el frente antiguo, montar y ajustar el nuevo"),
        "Alte Platte ausbauen": ("Remove old worktop", "Eski tezgahı sökmek", "Desmontar la encimera antigua"),
        "Alte Terrassentür ausbauen": ("Remove old patio door", "Eski teras kapısını sökmek", "Desmontar la puerta de terraza antigua"),
        "Alte Tür samt Zarge ausbauen": ("Remove old door with frame", "Eski kapıyı kasasıyla birlikte sökmek", "Desmontar la puerta antigua con su marco"),
        "Altes Tuch abnehmen, neues Tuch einziehen, einstellen": ("Remove old fabric, fit new fabric, adjust", "Eski kumaşı çıkarmak, yeni kumaşı geçirmek, ayarlamak", "Quitar la lona antigua, colocar la nueva y ajustar"),
        "Antrieb tauschen und einlernen": ("Replace and programme opener", "Motoru değiştirmek ve programlamak", "Cambiar y programar el motor"),
        "Anzeichnen, bohren, Träger und Stange oder Schiene montieren": ("Mark out, drill, fit brackets and pole or track", "İşaretlemek, delmek, tutucuları ve çubuk veya rayı takmak", "Marcar, taladrar, montar soportes y barra o riel"),
        "Arbeitsplatte Schichtstoff, 38 mm": ("Laminate worktop, 38 mm", "Laminat tezgah, 38 mm", "Encimera laminada, 38 mm"),
        "Ausschnitte für Spüle und Kochfeld, Geräte wieder einsetzen": ("Cut-outs for sink and hob, refit appliances", "Evye ve ocak için kesimler, cihazları yeniden takmak", "Recortes para fregadero y placa, volver a colocar los aparatos"),
        "Beschlag umrüsten, Schließteile setzen, einstellen": ("Convert hardware, fit keepers, adjust", "Donanımı dönüştürmek, karşılıkları takmak, ayarlamak", "Adaptar el herraje, colocar cerraderos y ajustar"),
        "Beschlagteile tauschen": ("Replace hardware parts", "Donanım parçalarını değiştirmek", "Cambiar piezas del herraje"),
        "Beschläge prüfen, schmieren und einstellen": ("Check, lubricate and adjust hardware", "Donanımı kontrol etmek, yağlamak ve ayarlamak", "Revisar, lubricar y ajustar los herrajes"),
        "Dichtungen tauschen": ("Replace seals", "Contaları değiştirmek", "Cambiar las juntas"),
        "Entsorgung Bauschutt": ("Disposal of rubble", "Moloz bertarafı", "Eliminación de escombros"),
        "Fahrschiene montieren, Lift einrichten, Einweisung": ("Fit rail, set up lift, instruction", "Rayı monte etmek, asansörü kurmak, kullanım eğitimi", "Montar el raíl, instalar el elevador, instrucción"),
        "Front nach Maß": ("Made-to-measure front", "Ölçüye göre kapak", "Frente a medida"),
        "Funkempfänger und Handsender": ("Radio receiver and hand transmitter", "Telsiz alıcı ve el vericisi", "Receptor de radio y mando a distancia"),
        "Gardinenstange oder Vorhangschiene": ("Curtain pole or curtain track", "Perde çubuğu veya perde rayı", "Barra o riel de cortina"),
        "Griff bohren und montieren": ("Drill and fit handle", "Kulp için delmek ve takmak", "Taladrar y montar el tirador"),
        "Haltegriff 40 cm, Edelstahl oder Kunststoff": ("Grab bar 40 cm, stainless steel or plastic", "Tutunma barı 40 cm, paslanmaz çelik veya plastik", "Asidero de 40 cm, acero inoxidable o plástico"),
        "Halter setzen, Seil spannen, Netz befestigen": ("Fit brackets, tension cable, fix net", "Tutucuları takmak, halatı germek, fileyi sabitlemek", "Colocar soportes, tensar el cable, fijar la red"),
        "Halter, Spannseil und Befestigungsmaterial": ("Brackets, tension cable and fixings", "Tutucular, germe halatı ve bağlantı malzemesi", "Soportes, cable tensor y material de fijación"),
        "Hebeschiebetür Kunststoff, 2-flügelig, 3-fach verglast": ("Lift-and-slide door, uPVC, 2 leaves, triple-glazed", "Kaldır-kaydır kapı, PVC, 2 kanatlı, üçlü cam", "Puerta elevadora corredera de PVC, 2 hojas, triple acristalamiento"),
        "Innentür CPL mit Zarge einsetzen": ("Fit CPL interior door with frame", "Kasasıyla CPL iç kapı takmak", "Colocar puerta interior CPL con marco"),
        "Kasten öffnen, Motor einbauen, Endlagen einstellen": ("Open box, fit motor, set end positions", "Kutuyu açmak, motoru takmak, son konumları ayarlamak", "Abrir la caja, montar el motor, ajustar los finales de carrera"),
        "Katzennetz, transparent": ("Cat net, transparent", "Kedi filesi, şeffaf", "Red para gatos, transparente"),
        "Konsolen und Führungsschienen setzen, Behang montieren": ("Fit brackets and guide rails, mount the blind", "Konsolları ve kılavuz rayları takmak, jaluziyi monte etmek", "Colocar consolas y guías, montar la persiana"),
        "Markisentuch nach Maß (ca. 12 m²)": ("Made-to-measure awning fabric (approx. 12 m²)", "Ölçüye göre tente kumaşı (yaklaşık 12 m²)", "Lona de toldo a medida (aprox. 12 m²)"),
        "Position anzeichnen, Fliesen bohren, Griff verschrauben": ("Mark position, drill tiles, screw on grab bar", "Konumu işaretlemek, fayansı delmek, barı vidalamak", "Marcar la posición, taladrar el azulejo, atornillar el asidero"),
        "Raffstore mit Kasten, Führungsschienen und Motor": ("External venetian blind with box, guide rails and motor", "Kutu, kılavuz raylar ve motorlu dış jaluzi", "Persiana veneciana exterior con caja, guías y motor"),
        "Rampe anpassen, sichern und einweisen": ("Adjust and secure ramp, instruction", "Rampayı uyarlamak, sabitlemek ve kullanımı göstermek", "Ajustar y asegurar la rampa, instrucción"),
        "Rampe aus Aluminium, Lieferung": ("Aluminium ramp, delivery", "Alüminyum rampa, teslimat", "Rampa de aluminio, entrega"),
        "Rohrmotor mit Adapter und Lager": ("Tubular motor with adapter and bearing", "Adaptör ve yataklı boru motor", "Motor tubular con adaptador y soporte"),
        "Schwelle entfernen, Boden angleichen": ("Remove threshold, level the floor", "Eşiği kaldırmak, zemini düzlemek", "Quitar el umbral, nivelar el suelo"),
        "Setzen, Schwelle einbauen, abdichten (RAL), einstellen": ("Set in place, fit threshold, seal (RAL), adjust", "Yerleştirmek, eşiği takmak, sızdırmazlık (RAL), ayarlamak", "Colocar, montar el umbral, sellar (RAL), ajustar"),
        "Sicherheitsprüfung und Prüfprotokoll": ("Safety inspection and inspection report", "Güvenlik kontrolü ve kontrol raporu", "Inspección de seguridad e informe"),
        "Sicherheitstür WK3 mit Stahlzarge, Beschlag und Zylinder": ("Security door RC3 with steel frame, hardware and cylinder", "Çelik kasa, donanım ve silindirli RC3 çelik kapı", "Puerta de seguridad RC3 con marco de acero, herraje y cilindro"),
        "Sicherungsbeschlag (Pilzkopfzapfen, Sicherheitsschließteile)": ("Security hardware (mushroom-head bolts, security keepers)", "Emniyet donanımı (mantar başlı pimler, emniyet karşılıkları)", "Herraje de seguridad (bulones de seta, cerraderos de seguridad)"),
        "Sturz setzen": ("Fit lintel", "Lento yerleştirmek", "Colocar el dintel"),
        "Tor prüfen, schmieren, Federspannung und Antrieb einstellen": ("Check and lubricate door, adjust spring tension and opener", "Kapıyı kontrol etmek, yağlamak, yay gerginliğini ve motoru ayarlamak", "Revisar y lubricar la puerta, ajustar la tensión de muelles y el motor"),
        "Torsionsfedern beidseitig tauschen": ("Replace torsion springs on both sides", "Burulma yaylarını iki tarafta değiştirmek", "Cambiar los muelles de torsión de ambos lados"),
        "Treppenlift mit Fahrschiene, Lieferung": ("Stairlift with rail, delivery", "Raylı merdiven asansörü, teslimat", "Salvaescaleras con raíl, entrega"),
        "Zarge verankern, Tür einhängen, einstellen": ("Anchor frame, hang door, adjust", "Kasayı sabitlemek, kapıyı takmak, ayarlamak", "Anclar el marco, colgar la puerta, ajustar"),
        "Zuschneiden, Kanten versiegeln, verschrauben, Wandabschluss": ("Cut to size, seal edges, screw down, wall trim", "Ölçüye kesmek, kenarları yalıtmak, vidalamak, duvar bitişi", "Cortar a medida, sellar cantos, atornillar, remate de pared"),
        "Öffnung aufweiten, Zarge ausbauen": ("Widen opening, remove frame", "Açıklığı genişletmek, kasayı sökmek", "Ensanchar el hueco, desmontar el marco"),
    },
    "NOTES": {
        "Für Rollstuhlfahrer wird eine Steigung von höchstens 6 % empfohlen: eine Höhe von 36 cm braucht rund 6 m Rampe. Für größere Höhen wird eine feste Rampe nach Besichtigung angeboten.": ("For wheelchair users a gradient of no more than 6 % is recommended: a height of 36 cm needs about 6 m of ramp. For greater heights a fixed ramp is offered after a site visit.", "Tekerlekli sandalye kullananlar için en fazla %6 eğim önerilir: 36 cm yükseklik için yaklaşık 6 m rampa gerekir. Daha büyük yükseklikler için yerinde inceleme sonrası sabit rampa teklif edilir.", "Para usuarios de silla de ruedas se recomienda una pendiente máxima del 6 %: una altura de 36 cm necesita unos 6 m de rampa. Para alturas mayores se ofrece una rampa fija tras una visita."),
        "In Wien wurde der Einbau von Sicherheitstüren gefördert. Ob und in welcher Höhe diese Förderung derzeit gilt, ist vor Auftragserteilung bei der MA 50 zu prüfen (Stand: unbelegt, bitte prüfen). Antragstellung ist nicht enthalten.": ("In Vienna the installation of security doors has been subsidised. Whether and in what amount this subsidy currently applies must be checked with MA 50 before placing the order (status: unverified, please check). The application is not included.", "Viyana'da çelik kapı montajı desteklenmiştir. Bu desteğin şu anda geçerli olup olmadığı ve tutarı, sipariş öncesinde MA 50'de kontrol edilmelidir (durum: doğrulanmadı, lütfen kontrol edin). Başvuru dahil değildir.", "En Viena se ha subvencionado la instalación de puertas de seguridad. Si esta ayuda sigue vigente y por qué importe debe comprobarse en la MA 50 antes del encargo (estado: sin verificar, compruébelo). La solicitud no está incluida."),
        "Ob für eine Sicherheitstür eine Förderung in Frage kommt, ist vor Auftragserteilung bei der zuständigen Förderstelle zu klären. Antragstellung ist nicht enthalten.": ("Whether a subsidy is available for a security door must be clarified with the responsible funding body before placing the order. The application is not included.", "Çelik kapı için destek alınıp alınamayacağı, sipariş öncesinde yetkili destek kurumuyla netleştirilmelidir. Başvuru dahil değildir.", "Si hay una ayuda para una puerta de seguridad debe aclararse con el organismo competente antes del encargo. La solicitud no está incluida."),
        "Ohne Bohren in die Fassade wird das Netz an Klemmstangen zwischen Boden und Decke des Balkons befestigt. Die Decke muss dafür tragfähig sein.": ("Without drilling into the façade, the net is fixed to clamping poles between the balcony floor and ceiling. The ceiling must be able to take the load.", "Cepheye delik açmadan file, balkon zemini ile tavanı arasındaki sıkıştırma çubuklarına sabitlenir. Tavanın bunun için taşıyıcı olması gerekir.", "Sin taladrar la fachada, la red se fija a barras de presión entre el suelo y el techo del balcón. El techo debe poder soportarlo."),
    },
}
for _name, _rows in _P11_WAVE_E.items():
    _table = globals()[_name]
    assert not set(_rows) & set(_table), "Wave E P11 row duplicates an existing row"
    _table.update({de: dict(zip(LANGS, row)) for de, row in _rows.items()})
# ── end Wave E P11 ──


# ── Wave E P12-data-dach-bau: the new Dach, Überdachung, Dämmung, Keller,
# Putz, Beton, Abbruch, Asbest, Steinmetz and iSFP jobs (rows as (en, tr, es)).
# The Faserzement note was reworded (the asbestos removal is now priced), so
# its old row is retired here rather than left describing a text that is gone.
NOTES.pop('Faserzementplatten aus der Zeit vor 1990 können Asbest enthalten. Abnehmen und Entsorgen der Altdeckung sind nicht enthalten; sie erfolgen durch einen dafür zugelassenen Fachbetrieb.')
_P12_ROWS: dict[str, dict[str, tuple[str, str, str]]] = {
    "JOB_TITLES": {
        'Asbesthaltigen Bodenbelag entfernen': (
            'Remove asbestos-containing floor covering',
            'Asbest içeren zemin kaplamasını sökme',
            'Retirar revestimiento de suelo con amianto'),
        'Bodenplatte betonieren (Garage, Gartenhaus)': (
            'Pour a concrete base slab (garage, garden shed)',
            'Beton zemin plakası dökme (garaj, bahçe evi)',
            'Hormigonar una losa de cimentación (garaje, caseta de jardín)'),
        'Carport aufbauen (inkl. Bausatz)': (
            'Build a carport (kit included)',
            'Carport kurma (kit dahil)',
            'Montar un carport (kit incluido)'),
        'Dach reinigen (Moos entfernen)': (
            'Clean the roof (remove moss)',
            'Çatı temizliği (yosun temizleme)',
            'Limpiar el tejado (quitar musgo)'),
        'Dach reparieren (Ziegel, undichte Stelle, Sturmschaden)': (
            'Repair the roof (tiles, leak, storm damage)',
            'Çatı onarımı (kiremit, sızıntı, fırtına hasarı)',
            'Reparar el tejado (tejas, gotera, daños por tormenta)'),
        'Dachgaube einbauen (Schleppgaube)': (
            'Build a dormer (shed dormer)',
            'Çatı penceresi (asma çatı penceresi) yapma',
            'Construir una buhardilla (buhardilla de faldón)'),
        'Dachrinne reinigen': (
            'Clean the gutter',
            'Yağmur oluğu temizliği',
            'Limpiar el canalón'),
        'Dachschräge dämmen und verkleiden (Zwischensparren)': (
            'Insulate and line a sloping ceiling (between rafters)',
            'Eğimli çatıyı yalıtma ve kaplama (mertekler arası)',
            'Aislar y revestir la buhardilla (entre cabios)'),
        'Dachwartung mit Protokoll': (
            'Roof maintenance with report',
            'Tutanaklı çatı bakımı',
            'Mantenimiento del tejado con informe'),
        'Energieberatung mit Sanierungsfahrplan (iSFP)': (
            'Energy consultation with renovation roadmap (iSFP)',
            'Yenileme yol haritalı enerji danışmanlığı (iSFP)',
            'Asesoría energética con hoja de ruta de rehabilitación (iSFP)'),
        'Fassade neu verputzen (Unter- und Oberputz)': (
            'Re-render the facade (base coat and finish coat)',
            'Cepheyi yeniden sıvama (alt ve üst sıva)',
            'Revocar de nuevo la fachada (capa base y de acabado)'),
        'Flachdach begrünen (Gründach)': (
            'Green a flat roof (green roof)',
            'Düz çatıyı yeşillendirme (yeşil çatı)',
            'Ajardinar una cubierta plana (cubierta verde)'),
        'Garage oder Nebengebäude abreißen': (
            'Demolish a garage or outbuilding',
            'Garaj veya müştemilat yıkımı',
            'Demoler un garaje o edificio auxiliar'),
        'Grabmal abbauen und entsorgen': (
            'Remove and dispose of a grave monument',
            'Mezar anıtını sökme ve bertaraf etme',
            'Desmontar y eliminar un monumento funerario'),
        'Grabstein liefern und aufstellen': (
            'Supply and set a headstone',
            'Mezar taşı teslimi ve dikimi',
            'Suministrar y colocar una lápida'),
        'Grabstein nachbeschriften (vor Ort)': (
            'Add an inscription to a headstone (on site)',
            'Mezar taşına ek yazı (yerinde)',
            'Añadir inscripción a una lápida (in situ)'),
        'Horizontalsperre (Injektion) gegen aufsteigende Feuchte': (
            'Damp-proof course (injection) against rising damp',
            'Yükselen neme karşı yatay yalıtım (enjeksiyon)',
            'Barrera horizontal (inyección) contra la humedad ascendente'),
        'Kellerdecke dämmen': (
            'Insulate the basement ceiling',
            'Bodrum tavanı yalıtımı',
            'Aislar el techo del sótano'),
        'Kellerwand außen abdichten (aufgraben, Bitumendickbeschichtung)': (
            'Waterproof a basement wall from outside (excavate, thick bitumen coating)',
            'Bodrum duvarını dıştan yalıtma (kazı, kalın bitüm kaplama)',
            'Impermeabilizar el muro del sótano por fuera (excavar, recubrimiento bituminoso grueso)'),
        'Kellerwand innen abdichten (Dichtschlämme, Sanierputz)': (
            'Waterproof a basement wall from inside (sealing slurry, renovation plaster)',
            'Bodrum duvarını içten yalıtma (yalıtım harcı, sanasyon sıvası)',
            'Impermeabilizar el muro del sótano por dentro (mortero impermeable, revoco de saneamiento)'),
        'Kernbohrung (Beton, bis 20 cm)': (
            'Core drilling (concrete, up to 20 cm)',
            "Karot delme (beton, 20 cm'e kadar)",
            'Perforación con corona (hormigón, hasta 20 cm)'),
        'Kerndämmung einblasen (zweischaliges Mauerwerk)': (
            'Blow-in cavity wall insulation (double-leaf masonry)',
            'Boşluk yalıtımı üfleme (çift cidarlı duvar)',
            'Insuflar aislamiento en cámara (muro de doble hoja)'),
        'Lamellenpergola (bioklimatisch) montieren': (
            'Install a louvred pergola (bioclimatic)',
            'Lamelli pergola (biyoklimatik) montajı',
            'Instalar una pérgola de lamas (bioclimática)'),
        'Materialprobe auf Asbest (Probenahme)': (
            'Asbestos material sample (sampling)',
            'Asbest için malzeme numunesi (numune alma)',
            'Muestra de material para amianto (toma de muestra)'),
        'Oberste Geschossdecke dämmen': (
            'Insulate the top-floor ceiling (loft floor)',
            'En üst kat tavanını yalıtma',
            'Aislar el forjado del último piso'),
        'Schneefanggitter nachrüsten': (
            'Retrofit snow guards',
            'Kar tutucu ızgara ekleme',
            'Instalar paranieves'),
        'Terrassenüberdachung (Alu mit Glas)': (
            'Patio roof (aluminium with glass)',
            'Teras çatısı (alüminyum ve cam)',
            'Techo de terraza (aluminio con vidrio)'),
        'Vordach liefern und montieren (Glas)': (
            'Supply and install a door canopy (glass)',
            'Giriş saçağı teslimi ve montajı (cam)',
            'Suministrar e instalar una marquesina (vidrio)'),
        'Wohnung oder Haus entkernen': (
            'Strip out a flat or house',
            'Daire veya evin iç sökümü',
            'Vaciar un piso o una casa'),
        'Wände innen verputzen (Gipsputz)': (
            'Plaster interior walls (gypsum plaster)',
            'İç duvarları sıvama (alçı sıva)',
            'Enlucir paredes interiores (yeso)'),
        'Überdachung oder Carport aus Bausatz montieren': (
            'Assemble a canopy or carport from a kit',
            'Kitten çatı veya carport montajı',
            'Montar un techo o carport a partir de un kit'),
    },
    "QUESTIONS": {
        'Alten Putz abschlagen': (
            'Hack off old plaster',
            'Eski sıvayı kazıma',
            'Picar el revoco antiguo'),
        'Asbesthaltiges Dach (Wellplatten)': (
            'Asbestos-containing roof (corrugated sheets)',
            'Asbestli çatı (oluklu levhalar)',
            'Tejado con amianto (placas onduladas)'),
        'Bausatz': (
            'Kit',
            'Kit',
            'Kit'),
        'Begrünung': (
            'Planting',
            'Yeşillendirme',
            'Vegetación'),
        'Bodenfläche': (
            'Floor area',
            'Zemin alanı',
            'Superficie del suelo'),
        'Bodentreppe gedämmt erneuern': (
            'Replace loft ladder with an insulated one',
            'Çatı merdivenini yalıtımlı olarak yenileme',
            'Renovar la escalera del desván con aislamiento'),
        'Buchstaben und Zeichen': (
            'Letters and characters',
            'Harf ve işaretler',
            'Letras y caracteres'),
        'Carport': (
            'Carport',
            'Carport',
            'Carport'),
        'Dachart': (
            'Roof type',
            'Çatı türü',
            'Tipo de tejado'),
        'Dachbegrünung': (
            'Green roof',
            'Çatı yeşillendirmesi',
            'Cubierta verde'),
        'Dachfläche': (
            'Roof area',
            'Çatı alanı',
            'Superficie del tejado'),
        'Dachrinne mit Fallrohr': (
            'Gutter with downpipe',
            'İnişli yağmur oluğu',
            'Canalón con bajante'),
        'Dachschrägenfläche': (
            'Sloping ceiling area',
            'Eğimli çatı alanı',
            'Superficie de la buhardilla'),
        'Deckenfläche': (
            'Ceiling area',
            'Tavan alanı',
            'Superficie del techo'),
        'Durchmesser': (
            'Diameter',
            'Çap',
            'Diámetro'),
        'Dämmung beim Umdecken': (
            'Insulation when re-roofing',
            'Çatı yenilemede yalıtım',
            'Aislamiento al recubrir el tejado'),
        'Dämmung in der Wand': (
            'Insulation in the wall',
            'Duvar içi yalıtım',
            'Aislamiento en la pared'),
        'Dämmung unter der Platte': (
            'Insulation under the slab',
            'Plaka altı yalıtım',
            'Aislamiento bajo la losa'),
        'Fallrohre mitreinigen': (
            'Also clean downpipes',
            'İniş borularını da temizleme',
            'Limpiar también las bajantes'),
        'Fassadenfläche': (
            'Facade area',
            'Cephe alanı',
            'Superficie de fachada'),
        'Fundament': (
            'Foundation',
            'Temel',
            'Cimentación'),
        'Fundament oder Bodenplatte entfernen': (
            'Remove foundation or base slab',
            'Temel veya zemin plakasını kaldırma',
            'Retirar cimentación o losa'),
        'Gaubenart': (
            'Dormer type',
            'Çatı penceresi türü',
            'Tipo de buhardilla'),
        'Gedämmte Fassade (WDVS)': (
            'Insulated facade (ETICS)',
            'Yalıtımlı cephe (mantolama)',
            'Fachada aislada (SATE)'),
        'Glasschiebewand': (
            'Sliding glass wall',
            'Sürgülü cam duvar',
            'Pared corredera de vidrio'),
        'Grab': (
            'Grave',
            'Mezar',
            'Tumba'),
        'Grabeinfassung': (
            'Grave surround',
            'Mezar çerçevesi',
            'Bordillo de tumba'),
        'Grabstein reinigen und aufarbeiten': (
            'Clean and restore the headstone',
            'Mezar taşını temizleme ve yenileme',
            'Limpiar y restaurar la lápida'),
        'Hubsteiger nötig': (
            'Aerial work platform needed',
            'Personel yükseltici gerekli',
            'Se necesita plataforma elevadora'),
        'Inschrift (Buchstaben)': (
            'Inscription (letters)',
            'Yazı (harf)',
            'Inscripción (letras)'),
        'Konstruktion und Eindeckung': (
            'Frame and roofing',
            'Konstrüksiyon ve kaplama',
            'Estructura y cubierta'),
        'LED-Beleuchtung': (
            'LED lighting',
            'LED aydınlatma',
            'Iluminación LED'),
        'Laubschutz': (
            'Leaf guard',
            'Yaprak koruma',
            'Protección contra hojas'),
        'Mauerwerk': (
            'Masonry',
            'Duvar örgüsü',
            'Mampostería'),
        'Mit Einfassung und Abdeckplatten': (
            'With surround and cover slabs',
            'Çerçeve ve kapak plakalarıyla',
            'Con bordillo y losas de cubierta'),
        'Motorisierte Lamellen': (
            'Motorised louvres',
            'Motorlu lameller',
            'Lamas motorizadas'),
        'Perimeterdämmung (XPS)': (
            'Perimeter insulation (XPS)',
            'Perimetre yalıtımı (XPS)',
            'Aislamiento perimetral (XPS)'),
        'Plattenart': (
            'Board type',
            'Levha türü',
            'Tipo de placa'),
        'Punktfundamente herstellen': (
            'Make pad foundations',
            'Tekil temel yapma',
            'Hacer zapatas aisladas'),
        'Putz': (
            'Plaster',
            'Sıva',
            'Revoco'),
        'Schaden': (
            'Damage',
            'Hasar',
            'Daño'),
        'Schneefanggitter': (
            'Snow guards',
            'Kar tutucu ızgara',
            'Paranieves'),
        'Schwarzer Kleber unter dem Belag': (
            'Black adhesive under the covering',
            'Kaplama altında siyah yapıştırıcı',
            'Adhesivo negro bajo el revestimiento'),
        'Seitenwand': (
            'Side wall',
            'Yan duvar',
            'Pared lateral'),
        'Sockelputz': (
            'Plinth render',
            'Subasman sıvası',
            'Revoco de zócalo'),
        'Sparren aufdoppeln (zu geringe Sparrenhöhe)': (
            'Deepen rafters (rafters too shallow)',
            'Mertekleri yükseltme (mertek yüksekliği yetersiz)',
            'Recrecer cabios (altura insuficiente)'),
        'Stahlbeton (bewehrt)': (
            'Reinforced concrete',
            'Betonarme',
            'Hormigón armado'),
        'Unterdachmarkise': (
            'Under-roof awning',
            'Çatı altı tente',
            'Toldo bajo techo'),
        'Verdachtsmaterial': (
            'Suspect material',
            'Şüpheli malzeme',
            'Material sospechoso'),
        'Wandfläche': (
            'Wall area',
            'Duvar alanı',
            'Superficie de pared'),
        'Wandlänge': (
            'Wall length',
            'Duvar uzunluğu',
            'Longitud del muro'),
        'ZIP-Screens (Seiten)': (
            'ZIP screens (sides)',
            'ZIP perdeler (yanlar)',
            'Screens ZIP (laterales)'),
        'Überkopf (in die Decke)': (
            'Overhead (into the ceiling)',
            'Baş üstü (tavana)',
            'En techo (sobre la cabeza)'),
        'Bad und Küche, je ein Foto': (
            'Bathroom and kitchen, one photo each',
            'Banyo ve mutfak, her birinden bir fotoğraf',
            'Baño y cocina, una foto de cada uno'),
        'Bitte einblasen (Holzbalkendecke)': (
            'Please blow it in (timber joist ceiling)',
            'Lütfen üfleyin (ahşap kirişli tavan)',
            'Por favor, insuflado (forjado de vigas de madera)'),
        'Das Dach aus der Nähe': (
            'The roof up close',
            'Çatı yakından',
            'El tejado de cerca'),
        'Das Flachdach von oben': (
            'The flat roof from above',
            'Düz çatı yukarıdan',
            'La cubierta plana desde arriba'),
        'Das Gebäude von allen Seiten': (
            'The building from all sides',
            'Bina her yönden',
            'El edificio desde todos los lados'),
        'Das Haus von außen, jede Seite': (
            'The house from outside, every side',
            'Ev dışarıdan, her yönü',
            'La casa por fuera, cada lado'),
        'Das Verdachtsmaterial aus der Nähe': (
            'The suspect material up close',
            'Şüpheli malzeme yakından',
            'El material sospechoso de cerca'),
        'Das ganze Dach von unten': (
            'The whole roof from below',
            'Tüm çatı aşağıdan',
            'Todo el tejado desde abajo'),
        'Das ganze Dach von unten, jede Seite': (
            'The whole roof from below, every side',
            'Tüm çatı aşağıdan, her yönü',
            'Todo el tejado desde abajo, cada lado'),
        'Das ganze Grab mit Stein und Einfassung': (
            'The whole grave with stone and surround',
            'Taşı ve çerçevesiyle tüm mezar',
            'Toda la tumba con lápida y bordillo'),
        'Den Aufstellort, ganz im Bild': (
            'The installation spot, fully in the picture',
            'Kurulum yeri, tamamı kadrajda',
            'El lugar de montaje, entero en la imagen'),
        'Den Bausatz bzw. das Datenblatt': (
            'The kit or its data sheet',
            'Kit veya teknik föyü',
            'El kit o su ficha técnica'),
        'Den Bewuchs aus der Nähe': (
            'The growth up close',
            'Bitki örtüsü yakından',
            'La vegetación de cerca'),
        'Den Boden am Aufstellort': (
            'The ground at the installation spot',
            'Kurulum yerindeki zemin',
            'El suelo en el lugar de montaje'),
        'Den Boden am Stellplatz aus der Nähe': (
            'The ground at the parking space up close',
            'Park yerindeki zemin yakından',
            'El suelo de la plaza de aparcamiento de cerca'),
        'Den Boden des Dachbodens aus der Nähe': (
            'The loft floor up close',
            'Çatı arasının zemini yakından',
            'El suelo del desván de cerca'),
        'Den Boden im ganzen Raum': (
            'The floor of the whole room',
            'Tüm odanın zemini',
            'El suelo de toda la habitación'),
        'Den Dachboden, ganz im Bild': (
            'The loft, fully in the picture',
            'Çatı arası, tamamı kadrajda',
            'El desván, entero en la imagen'),
        'Den Dachrand und den Abfluss': (
            'The roof edge and the drain',
            'Çatı kenarı ve gider',
            'El borde del tejado y el desagüe'),
        'Den Dachraum innen an dieser Stelle': (
            'The roof space inside at this spot',
            'Bu noktada çatı arası içeriden',
            'El espacio bajo cubierta por dentro en ese punto'),
        'Den Heizraum mit der Heizung': (
            'The boiler room with the heating',
            'Isıtma sistemiyle kazan dairesi',
            'La sala de calderas con la calefacción'),
        'Den Platz für die Bodenplatte, ganz im Bild': (
            'The spot for the base slab, fully in the picture',
            'Zemin plakasının yeri, tamamı kadrajda',
            'El lugar de la losa, entero en la imagen'),
        'Den Sockel außen an derselben Stelle': (
            'The plinth outside at the same spot',
            'Aynı noktada dıştaki subasman',
            'El zócalo exterior en el mismo punto'),
        'Den Stellplatz, ganz im Bild': (
            'The parking space, fully in the picture',
            'Park yeri, tamamı kadrajda',
            'La plaza de aparcamiento, entera en la imagen'),
        'Den Weg von der Straße zum Platz': (
            'The route from the street to the spot',
            'Sokaktan yere giden yol',
            'El camino de la calle al lugar'),
        'Den alten Putz aus der Nähe, mit Schäden': (
            'The old render up close, with damage',
            'Eski sıva yakından, hasarlarıyla',
            'El revoco antiguo de cerca, con los daños'),
        'Den ganzen Grabstein mit der Inschrift': (
            'The whole headstone with the inscription',
            'Yazısıyla tüm mezar taşı',
            'Toda la lápida con la inscripción'),
        'Den geplanten Platz, ganz im Bild': (
            'The planned spot, fully in the picture',
            'Planlanan yer, tamamı kadrajda',
            'El lugar previsto, entero en la imagen'),
        'Die Bäume in der Nähe des Daches': (
            'The trees near the roof',
            'Çatıya yakın ağaçlar',
            'Los árboles cerca del tejado'),
        'Die Dachschräge innen, ganz im Bild': (
            'The sloping ceiling inside, fully in the picture',
            'Eğimli çatı içeriden, tamamı kadrajda',
            'La buhardilla por dentro, entera en la imagen'),
        'Die Dachseite über dem Eingang oder Gehweg': (
            'The roof side above the entrance or footpath',
            'Giriş veya kaldırımın üstündeki çatı yüzü',
            'El faldón sobre la entrada o la acera'),
        'Die Dachseite, auf der die Gaube entstehen soll': (
            'The roof side where the dormer will go',
            'Çatı penceresinin yapılacağı çatı yüzü',
            'El faldón donde irá la buhardilla'),
        'Die Fassade aus der Nähe': (
            'The facade up close',
            'Cephe yakından',
            'La fachada de cerca'),
        'Die Fassade über der Tür aus der Nähe': (
            'The facade above the door up close',
            'Kapının üstündeki cephe yakından',
            'La fachada sobre la puerta de cerca'),
        'Die Grabstelle, ganz im Bild': (
            'The grave plot, fully in the picture',
            'Mezar yeri, tamamı kadrajda',
            'La parcela de la tumba, entera en la imagen'),
        'Die Hausseite mit dem feuchten Keller, außen': (
            'The side of the house with the damp basement, outside',
            'Nemli bodrumun olduğu ev cephesi, dışarıdan',
            'El lado de la casa con el sótano húmedo, por fuera'),
        'Die Haustür mit der Wand darüber': (
            'The front door with the wall above it',
            'Üstündeki duvarla birlikte giriş kapısı',
            'La puerta de entrada con la pared encima'),
        'Die Hauswand dort, wo das Dach befestigt wird': (
            'The house wall where the roof will be fixed',
            'Çatının sabitleneceği ev duvarı',
            'La pared de la casa donde se fijará el techo'),
        'Die Kellerdecke mit Leitungen und Lampen': (
            'The basement ceiling with pipes and lights',
            'Hatları ve lambalarıyla bodrum tavanı',
            'El techo del sótano con tuberías y lámparas'),
        'Die Rinne vom Boden aus, mit Fallrohr': (
            'The gutter from the ground, with the downpipe',
            'Oluk yerden, iniş borusuyla',
            'El canalón desde el suelo, con la bajante'),
        'Die Schadstelle, so nah wie möglich': (
            'The damaged spot, as close as possible',
            'Hasarlı yer, mümkün olduğunca yakından',
            'La zona dañada, lo más cerca posible'),
        'Die Schrift aus der Nähe': (
            'The lettering up close',
            'Yazı yakından',
            'La inscripción de cerca'),
        'Die Stelle, an der gebohrt wird': (
            'The spot to be drilled',
            'Delinecek yer',
            'El punto donde se perforará'),
        'Die Terrasse mit der Hauswand dahinter': (
            'The patio with the house wall behind it',
            'Arkasındaki ev duvarıyla teras',
            'La terraza con la pared de la casa detrás'),
        'Die Wand aus der Nähe': (
            'The wall up close',
            'Duvar yakından',
            'La pared de cerca'),
        'Die Wand oder Decke im Ganzen': (
            'The whole wall or ceiling',
            'Duvarın veya tavanın tamamı',
            'La pared o el techo entero'),
        'Die Zufahrt zum Gebäude': (
            'The access road to the building',
            'Binaya giriş yolu',
            'El acceso al edificio'),
        'Die feuchte Kellerwand, ganz im Bild': (
            'The damp basement wall, fully in the picture',
            'Nemli bodrum duvarı, tamamı kadrajda',
            'El muro húmedo del sótano, entero en la imagen'),
        'Die feuchte Wand mit dem Feuchterand': (
            'The damp wall with the tide mark',
            'Nem izi görünen nemli duvar',
            'La pared húmeda con la marca de humedad'),
        'Die feuchten Stellen aus der Nähe': (
            'The damp spots up close',
            'Nemli yerler yakından',
            'Las zonas húmedas de cerca'),
        'Eine Ecke, an der der Belag lose ist': (
            'A corner where the covering is loose',
            'Kaplamanın gevşek olduğu bir köşe',
            'Una esquina donde el revestimiento está suelto'),
        'Einen offenen Sparren, falls sichtbar': (
            'An exposed rafter, if visible',
            'Görünüyorsa açık bir mertek',
            'Un cabio a la vista, si se ve'),
        'Feuchte Stellen innen, falls vorhanden': (
            'Damp spots inside, if any',
            'Varsa içerideki nemli yerler',
            'Zonas húmedas en el interior, si las hay'),
        'Für welches Grab ist der Stein?': (
            'Which grave is the stone for?',
            'Taş hangi mezar için?',
            '¿Para qué tumba es la lápida?'),
        'Für wie viele Gebäude?': (
            'For how many buildings?',
            'Kaç bina için?',
            '¿Para cuántos edificios?'),
        'Gibt es eine Einfassung oder Abdeckplatten?': (
            'Is there a surround or cover slabs?',
            'Çerçeve veya kapak plakaları var mı?',
            '¿Hay bordillo o losas de cubierta?'),
        'Gibt es schon ein Fundament?': (
            'Is there already a foundation?',
            'Zaten bir temel var mı?',
            '¿Ya hay cimientos?'),
        'Haben Sie einen Wunsch beim Dämmstoff?': (
            'Do you have a preference for the insulation material?',
            'Yalıtım malzemesi konusunda bir tercihiniz var mı?',
            '¿Tiene alguna preferencia de material aislante?'),
        'Ist auf der Wand alter Putz, der abbröckelt?': (
            'Is there old plaster on the wall that is crumbling?',
            'Duvarda dökülen eski sıva var mı?',
            '¿Hay revoco antiguo en la pared que se desmorona?'),
        'Ist die Dachschräge innen schon verkleidet und soll das bleiben?': (
            'Is the sloping ceiling already lined inside, and should that stay?',
            'Eğimli çatı içeriden zaten kaplı mı ve öyle kalmalı mı?',
            '¿La buhardilla ya está revestida por dentro y debe quedarse así?'),
        'Ist die Fassade gedämmt (Vollwärmeschutz)?': (
            'Is the facade insulated (external insulation)?',
            'Cephe yalıtımlı mı (mantolama)?',
            '¿Está aislada la fachada (aislamiento exterior)?'),
        'Ist es ein Steildach oder ein Flachdach?': (
            'Is it a pitched roof or a flat roof?',
            'Eğimli çatı mı, düz çatı mı?',
            '¿Es un tejado inclinado o una cubierta plana?'),
        'Ist unter dem Belag schwarzer Kleber?': (
            'Is there black adhesive under the covering?',
            'Kaplamanın altında siyah yapıştırıcı var mı?',
            '¿Hay adhesivo negro bajo el revestimiento?'),
        'Ja, als Abstellfläche': (
            'Yes, as storage space',
            'Evet, depolama alanı olarak',
            'Sí, como zona de almacenaje'),
        'Ja, an der Hauswand': (
            'Yes, on the house wall',
            'Evet, ev duvarına',
            'Sí, en la pared de la casa'),
        'Ja, bis aufs Mauerwerk': (
            'Yes, down to the masonry',
            'Evet, duvar örgüsüne kadar',
            'Sí, hasta la mampostería'),
        'Ja, bitte einblasen': (
            'Yes, please blow it in',
            'Evet, lütfen üfleyin',
            'Sí, por favor insuflado'),
        'Ja, gleich mit reparieren': (
            'Yes, repair at the same time',
            'Evet, hemen onarın',
            'Sí, repararlo a la vez'),
        'Ja, oder ich lasse es selbst machen': (
            'Yes, or I will have it made myself',
            'Evet, ya da kendim yaptıracağım',
            'Sí, o lo encargo yo mismo'),
        'Kommt ein Bagger bis an die Hauswand?': (
            'Can a digger get right up to the house wall?',
            'Ekskavatör ev duvarına kadar gelebilir mi?',
            '¿Puede llegar una excavadora hasta la pared de la casa?'),
        'Kommt man an die Fassade vom Boden aus heran?': (
            'Can the facade be reached from the ground?',
            'Cepheye yerden ulaşılabiliyor mu?',
            '¿Se llega a la fachada desde el suelo?'),
        'Muss alter Putz vorher abgeschlagen werden?': (
            'Does old plaster have to be hacked off first?',
            'Önce eski sıvanın kazınması gerekiyor mu?',
            '¿Hay que picar antes el revoco antiguo?'),
        'Nein, bitte Punktfundamente': (
            'No, pad foundations please',
            'Hayır, lütfen tekil temel',
            'No, zapatas aisladas por favor'),
        'Nein, bitte eine Bodenplatte': (
            'No, a base slab please',
            'Hayır, lütfen zemin plakası',
            'No, una losa por favor'),
        'Nein, bitte neu verkleiden': (
            'No, please line it new',
            'Hayır, lütfen yeniden kaplayın',
            'No, por favor revestir de nuevo'),
        'Nein, freistehend': (
            'No, freestanding',
            'Hayır, bağımsız',
            'No, independiente'),
        'Nein, nur Einbauten und Beläge': (
            'No, only fittings and coverings',
            'Hayır, yalnızca gömme donanım ve kaplamalar',
            'No, solo instalaciones y revestimientos'),
        'Nein, nur prüfen': (
            'No, just inspect',
            'Hayır, yalnızca kontrol',
            'No, solo revisar'),
        'Soll auch der Putz runter?': (
            'Should the plaster come off too?',
            'Sıva da sökülsün mü?',
            '¿Hay que quitar también el revoco?'),
        'Soll der Dachboden danach begehbar sein?': (
            'Should the loft be walkable afterwards?',
            'Çatı arası sonrasında üzerinde yürünebilir olmalı mı?',
            '¿Debe ser transitable el desván después?'),
        'Soll der Stein dabei gereinigt und aufgearbeitet werden?': (
            'Should the stone be cleaned and restored at the same time?',
            'Taş bu sırada temizlenip yenilensin mi?',
            '¿Se debe limpiar y restaurar la piedra a la vez?'),
        'Soll die Platte gedämmt werden (z. B. für ein beheiztes Gartenhaus)?': (
            'Should the slab be insulated (e.g. for a heated garden building)?',
            'Plaka yalıtılsın mı (ör. ısıtılan bahçe evi için)?',
            '¿Debe aislarse la losa (p. ej. para una caseta calefactada)?'),
        'Soll in die Decke gebohrt werden?': (
            'Is the hole going into the ceiling?',
            'Tavana mı delinecek?',
            '¿Se perforará en el techo?'),
        'Sollen kleine Schäden gleich behoben werden?': (
            'Should minor damage be fixed straight away?',
            'Küçük hasarlar hemen giderilsin mi?',
            '¿Se deben reparar ya los pequeños daños?'),
        'Sollen sich die Lamellen per Motor drehen?': (
            'Should the louvres turn by motor?',
            'Lameller motorla mı dönsün?',
            '¿Deben girar las lamas con motor?'),
        'Um welches Gebäude geht es?': (
            'Which building is it about?',
            'Hangi bina söz konusu?',
            '¿De qué edificio se trata?'),
        'Was am Boden vor der Wand liegt (Pflaster, Beet)': (
            'What is on the ground in front of the wall (paving, bed)',
            'Duvarın önündeki zeminde ne var (kaldırım, tarh)',
            'Qué hay en el suelo delante del muro (pavimento, parterre)'),
        'Was ist am Dach kaputt?': (
            'What is broken on the roof?',
            'Çatıda ne bozuk?',
            '¿Qué está roto en el tejado?'),
        'Was soll auf Asbest geprüft werden?': (
            'What should be tested for asbestos?',
            'Neyin asbest açısından test edilmesi gerekiyor?',
            '¿Qué se debe analizar por amianto?'),
        'Was soll aufgebaut werden?': (
            'What should be assembled?',
            'Ne kurulacak?',
            '¿Qué hay que montar?'),
        'Was soll gemacht werden?': (
            'What needs doing?',
            'Ne yapılmalı?',
            '¿Qué hay que hacer?'),
        'Welche Ausführung wünschen Sie?': (
            'Which version would you like?',
            'Hangi uygulamayı istiyorsunuz?',
            '¿Qué ejecución desea?'),
        'Welche Begrünung wünschen Sie?': (
            'Which kind of planting would you like?',
            'Hangi yeşillendirmeyi istiyorsunuz?',
            '¿Qué tipo de vegetación desea?'),
        'Welche Gaube wünschen Sie?': (
            'Which dormer would you like?',
            'Hangi çatı penceresini istiyorsunuz?',
            '¿Qué buhardilla desea?'),
        'Welchen Carport wünschen Sie?': (
            'Which carport would you like?',
            'Hangi carportu istiyorsunuz?',
            '¿Qué carport desea?'),
        'Welchen Putz wünschen Sie?': (
            'Which plaster would you like?',
            'Hangi sıvayı istiyorsunuz?',
            '¿Qué revoco desea?'),
        'Welches Vordach wünschen Sie?': (
            'Which door canopy would you like?',
            'Hangi saçağı istiyorsunuz?',
            '¿Qué marquesina desea?'),
        'Wie groß ist der Dachboden (m²)?': (
            'How large is the loft (m²)?',
            'Çatı arası ne kadar büyük (m²)?',
            '¿Qué tamaño tiene el desván (m²)?'),
        'Wie groß ist die Außenwandfläche ungefähr (m²)?': (
            'Roughly how large is the external wall area (m²)?',
            'Dış duvar alanı yaklaşık ne kadar (m²)?',
            '¿Qué superficie aproximada tienen los muros exteriores (m²)?'),
        'Wie groß ist die Dachfläche (m²)?': (
            'How large is the roof area (m²)?',
            'Çatı alanı ne kadar (m²)?',
            '¿Qué superficie tiene el tejado (m²)?'),
        'Wie groß ist die Dachfläche ungefähr (m²)?': (
            'Roughly how large is the roof area (m²)?',
            'Çatı alanı yaklaşık ne kadar (m²)?',
            '¿Qué superficie aproximada tiene el tejado (m²)?'),
        'Wie groß ist die Fassadenfläche ungefähr (m²)?': (
            'Roughly how large is the facade area (m²)?',
            'Cephe alanı yaklaşık ne kadar (m²)?',
            '¿Qué superficie aproximada tiene la fachada (m²)?'),
        'Wie groß ist die Kellerdecke (m²)?': (
            'How large is the basement ceiling (m²)?',
            'Bodrum tavanı ne kadar büyük (m²)?',
            '¿Qué superficie tiene el techo del sótano (m²)?'),
        'Wie groß soll das Loch sein?': (
            'How large should the hole be?',
            'Delik ne büyüklükte olmalı?',
            '¿De qué tamaño debe ser el agujero?'),
        'Wie groß soll die Bodenplatte werden (m²)?': (
            'How large should the base slab be (m²)?',
            'Zemin plakası ne kadar büyük olmalı (m²)?',
            '¿Qué tamaño debe tener la losa (m²)?'),
        'Wie groß soll die Pergola werden?': (
            'How large should the pergola be?',
            'Pergola ne büyüklükte olmalı?',
            '¿Qué tamaño debe tener la pérgola?'),
        'Wie groß soll die Überdachung werden (m²)?': (
            'How large should the patio roof be (m²)?',
            'Çatı ne büyüklükte olmalı (m²)?',
            '¿Qué tamaño debe tener el techo (m²)?'),
        'Wie kommt man mit dem Material zum Aufstellort?': (
            'How does the material get to the installation spot?',
            'Malzeme kurulum yerine nasıl getirilir?',
            '¿Cómo llega el material al lugar de montaje?'),
        'Wie stark ist die Rinne verschmutzt?': (
            'How dirty is the gutter?',
            'Oluk ne kadar kirli?',
            '¿Qué tan sucio está el canalón?'),
        'Wie viele Buchstaben soll die Inschrift ungefähr haben?': (
            'Roughly how many letters should the inscription have?',
            'Yazı yaklaşık kaç harften oluşmalı?',
            '¿Cuántas letras aproximadamente debe tener la inscripción?'),
        'Wie viele Buchstaben und Zahlen kommen dazu?': (
            'How many letters and numbers are being added?',
            'Kaç harf ve rakam eklenecek?',
            '¿Cuántas letras y números se añaden?'),
        'Wie viele Fallrohre sollen mitgereinigt werden?': (
            'How many downpipes should be cleaned as well?',
            'Kaç iniş borusu da temizlenmeli?',
            '¿Cuántas bajantes hay que limpiar también?'),
        'Wie viele Grabsteine sollen abgebaut werden?': (
            'How many headstones should be removed?',
            'Kaç mezar taşı sökülmeli?',
            '¿Cuántas lápidas hay que desmontar?'),
        'Wie viele Meter Kellerwand sollen außen abgedichtet werden?': (
            'How many metres of basement wall should be waterproofed from outside?',
            'Kaç metre bodrum duvarı dıştan yalıtılmalı?',
            '¿Cuántos metros de muro del sótano hay que impermeabilizar por fuera?'),
        'Wie viele Meter Schneefanggitter brauchen Sie?': (
            'How many metres of snow guard do you need?',
            'Kaç metre kar tutucu ızgaraya ihtiyacınız var?',
            '¿Cuántos metros de paranieves necesita?'),
        'Wie viele Meter Wand sind feucht?': (
            'How many metres of wall are damp?',
            'Kaç metre duvar nemli?',
            '¿Cuántos metros de muro están húmedos?'),
        'Wie viele Quadratmeter Boden sind es?': (
            'How many square metres of floor are there?',
            'Kaç metrekare zemin var?',
            '¿Cuántos metros cuadrados de suelo son?'),
        'Wie viele Quadratmeter Boden- oder Fundamentplatte sollen mit weg?': (
            'How many square metres of floor or foundation slab should go too?',
            'Kaç metrekare zemin veya temel plakası da kaldırılmalı?',
            '¿Cuántos metros cuadrados de losa o cimentación hay que quitar también?'),
        'Wie viele Quadratmeter Dachschräge sind es ungefähr?': (
            'Roughly how many square metres of sloping ceiling are there?',
            'Yaklaşık kaç metrekare eğimli çatı var?',
            '¿Cuántos metros cuadrados de buhardilla hay aproximadamente?'),
        'Wie viele Quadratmeter Kellerwand sind feucht?': (
            'How many square metres of basement wall are damp?',
            'Kaç metrekare bodrum duvarı nemli?',
            '¿Cuántos metros cuadrados de muro del sótano están húmedos?'),
        'Wie viele Quadratmeter des Dachs sind aus Wellplatten (vor 1990)?': (
            'How many square metres of the roof are corrugated sheets (before 1990)?',
            'Çatının kaç metrekaresi oluklu levha (1990 öncesi)?',
            '¿Cuántos metros cuadrados del tejado son placas onduladas (anteriores a 1990)?'),
        'Wie viele Stellen sollen geprüft werden?': (
            'How many spots should be tested?',
            'Kaç nokta test edilmeli?',
            '¿Cuántos puntos hay que analizar?'),
        'Wird die Überdachung an der Hauswand befestigt?': (
            'Will the patio roof be fixed to the house wall?',
            'Çatı ev duvarına sabitlenecek mi?',
            '¿Se fijará el techo a la pared de la casa?'),
        'Woraus ist die Mauer?': (
            'What is the wall made of?',
            'Duvar neyden yapılmış?',
            '¿De qué es el muro?'),
        'Wünschen Sie auch eine Grabeinfassung?': (
            'Would you also like a grave surround?',
            'Mezar çerçevesi de istiyor musunuz?',
            '¿Desea también un bordillo para la tumba?'),
    },
    "OPTIONS": {
        '125 bis 150 mm (z. B. Dunstabzug)': (
            '125 to 150 mm (e.g. extractor hood)',
            '125 ila 150 mm (ör. davlumbaz)',
            '125 a 150 mm (p. ej. campana extractora)'),
        '3 x 3 m': (
            '3 x 3 m',
            '3 x 3 m',
            '3 x 3 m'),
        '3 x 4 m': (
            '3 x 4 m',
            '3 x 4 m',
            '3 x 4 m'),
        'Altputz abschlagen, Unter- und Oberputz neu': (
            'Hack off old render, new base and finish coat',
            'Eski sıvayı kazıma, yeni alt ve üst sıva',
            'Picar el revoco antiguo, capa base y de acabado nuevas'),
        'Aluminium mit Glas (VSG)': (
            'Aluminium with glass (laminated safety glass)',
            'Alüminyum ve cam (lamine güvenlik camı)',
            'Aluminio con vidrio (laminado de seguridad)'),
        'Aluminium mit Stegplatten': (
            'Aluminium with multiwall sheets',
            'Alüminyum ve polikarbonat levha',
            'Aluminio con placas alveolares'),
        'Aluminium-Lamellendach': (
            'Aluminium louvred roof',
            'Alüminyum lamelli çatı',
            'Techo de lamas de aluminio'),
        'An der Hauswand befestigt': (
            'Fixed to the house wall',
            'Ev duvarına sabitlenmiş',
            'Fijado a la pared de la casa'),
        'Aufsparrendämmung': (
            'Above-rafter insulation',
            'Mertek üstü yalıtım',
            'Aislamiento sobre cabios'),
        'Bestehende Dämmung bleibt': (
            'Existing insulation stays',
            'Mevcut yalıtım kalıyor',
            'Se mantiene el aislamiento existente'),
        'Bis 100 mm': (
            'Up to 100 mm',
            "100 mm'ye kadar",
            'Hasta 100 mm'),
        'Bis 200 mm': (
            'Up to 200 mm',
            "200 mm'ye kadar",
            'Hasta 200 mm'),
        'Bitumenbahnen, zweilagig': (
            'Bitumen membranes, two layers',
            'Bitümlü membran, iki kat',
            'Láminas bituminosas, dos capas'),
        'Bodenbelag oder Kleber': (
            'Floor covering or adhesive',
            'Zemin kaplaması veya yapıştırıcı',
            'Revestimiento de suelo o adhesivo'),
        'Bodenplatte': (
            'Base slab',
            'Zemin plakası',
            'Losa de cimentación'),
        'Bruchstein oder Mischmauerwerk': (
            'Rubble stone or mixed masonry',
            'Moloz taş veya karışık duvar',
            'Mampostería de piedra o mixta'),
        'Böden, Verkleidungen, Sanitär und Türen': (
            'Floors, linings, sanitary fittings and doors',
            'Zeminler, kaplamalar, sıhhi tesisat ve kapılar',
            'Suelos, revestimientos, sanitarios y puertas'),
        'Carport mit Abstellraum': (
            'Carport with storage room',
            'Depolu carport',
            'Carport con trastero'),
        'Doppelcarport aus Aluminium': (
            'Double carport, aluminium',
            'Alüminyum çift carport',
            'Carport doble de aluminio'),
        'Doppelcarport aus Holz': (
            'Double carport, timber',
            'Ahşap çift carport',
            'Carport doble de madera'),
        'Doppelgrab': (
            'Double grave',
            'Çift mezar',
            'Tumba doble'),
        'Dämmmatten, Dampfbremse und neue Verkleidung': (
            'Insulation batts, vapour retarder and new lining',
            'Yalıtım şiltesi, buhar freni ve yeni kaplama',
            'Mantas aislantes, freno de vapor y revestimiento nuevo'),
        'Dämmmatten, nicht begehbar': (
            'Insulation batts, not walkable',
            'Yalıtım şiltesi, üzerinde yürünemez',
            'Mantas aislantes, no transitable'),
        'Dämmplatten mit begehbarem Belag': (
            'Insulation boards with walkable decking',
            'Üzerinde yürünebilir kaplamalı yalıtım levhası',
            'Paneles aislantes con suelo transitable'),
        'EPDM-Kautschukbahn': (
            'EPDM rubber membrane',
            'EPDM kauçuk membran',
            'Lámina de caucho EPDM'),
        'EPS (Styropor)': (
            'EPS (polystyrene)',
            'EPS (strafor)',
            'EPS (poliestireno)'),
        'Edelstahl mit Glas': (
            'Stainless steel with glass',
            'Paslanmaz çelik ve cam',
            'Acero inoxidable con vidrio'),
        'Ein- oder Zweifamilienhaus, Standard': (
            'Detached or two-family house, standard',
            'Tek veya iki aileli ev, standart',
            'Vivienda unifamiliar o bifamiliar, estándar'),
        'Ein- oder Zweifamilienhaus, einfach': (
            'Detached or two-family house, simple',
            'Tek veya iki aileli ev, basit',
            'Vivienda unifamiliar o bifamiliar, sencilla'),
        'Ein- oder Zweifamilienhaus, verwinkelt oder groß': (
            'Detached or two-family house, complex or large',
            'Tek veya iki aileli ev, girintili çıkıntılı veya büyük',
            'Vivienda unifamiliar o bifamiliar, compleja o grande'),
        'Einblasdämmung (Zellulose)': (
            'Blown-in insulation (cellulose)',
            'Üfleme yalıtım (selüloz)',
            'Aislamiento insuflado (celulosa)'),
        'Einblasen hinter die bestehende Verkleidung': (
            'Blow in behind the existing lining',
            'Mevcut kaplamanın arkasına üfleme',
            'Insuflar detrás del revestimiento existente'),
        'Einzelcarport aus Aluminium': (
            'Single carport, aluminium',
            'Alüminyum tekli carport',
            'Carport individual de aluminio'),
        'Einzelcarport aus Holz': (
            'Single carport, timber',
            'Ahşap tekli carport',
            'Carport individual de madera'),
        'Einzelgrab': (
            'Single grave',
            'Tekli mezar',
            'Tumba individual'),
        'Einzelne Ziegel kaputt oder verrutscht': (
            'Individual tiles broken or slipped',
            'Tek tük kiremit kırık veya kaymış',
            'Tejas sueltas rotas o desplazadas'),
        'Extensiv (Sedum, Kräuter)': (
            'Extensive (sedum, herbs)',
            'Ekstansif (sedum, otlar)',
            'Extensiva (sedum, hierbas)'),
        'Extensiv begrünen': (
            'Extensive green roof',
            'Ekstansif yeşillendirme',
            'Ajardinamiento extensivo'),
        'Fertiggaube': (
            'Prefabricated dormer',
            'Hazır çatı penceresi',
            'Buhardilla prefabricada'),
        'Flachdach': (
            'Flat roof',
            'Düz çatı',
            'Cubierta plana'),
        'Flüssigkunststoff': (
            'Liquid plastic coating',
            'Sıvı plastik kaplama',
            'Impermeabilizante líquido'),
        'Gipsfaser': (
            'Gypsum fibreboard',
            'Alçı elyaf levha',
            'Placa de fibra de yeso'),
        'Gipskarton imprägniert (Feuchtraum)': (
            'Moisture-resistant plasterboard (wet room)',
            'Neme dayanıklı alçıpan (ıslak hacim)',
            'Placa de yeso hidrófuga (zona húmeda)'),
        'Gipsputz': (
            'Gypsum plaster',
            'Alçı sıva',
            'Enlucido de yeso'),
        'Glas (VSG) mit Wandhaltern': (
            'Glass (laminated safety glass) with wall brackets',
            'Duvar tutuculu cam (lamine güvenlik camı)',
            'Vidrio (laminado de seguridad) con soportes de pared'),
        'Holz mit Glas': (
            'Timber with glass',
            'Ahşap ve cam',
            'Madera con vidrio'),
        'Holz mit Stegplatten': (
            'Timber with multiwall sheets',
            'Ahşap ve polikarbonat levha',
            'Madera con placas alveolares'),
        'Holzfaser oder Kork': (
            'Wood fibre or cork',
            'Ahşap elyaf veya mantar',
            'Fibra de madera o corcho'),
        'Intensiv (Stauden, Rasen, Gehölze)': (
            'Intensive (perennials, lawn, shrubs)',
            'Entansif (çok yıllık bitkiler, çim, çalılar)',
            'Intensiva (vivaces, césped, arbustos)'),
        'Intensiv begrünen': (
            'Intensive green roof',
            'Entansif yeşillendirme',
            'Ajardinamiento intensivo'),
        'Intensiv reinigen, starker Moosbewuchs': (
            'Deep clean, heavy moss growth',
            'Yoğun temizlik, yoğun yosun',
            'Limpieza intensa, mucho musgo'),
        'Kalkzementputz': (
            'Lime-cement plaster',
            'Kireç-çimento sıva',
            'Revoco de cal y cemento'),
        'Kein Laubschutz': (
            'No leaf guard',
            'Yaprak koruma yok',
            'Sin protección contra hojas'),
        'Kunststoffbahn (PVC oder FPO)': (
            'Plastic membrane (PVC or FPO)',
            'Plastik membran (PVC veya FPO)',
            'Lámina sintética (PVC o FPO)'),
        'Laubschutzgitter neu montieren': (
            'Fit new leaf guards',
            'Yeni yaprak koruma ızgarası takma',
            'Instalar rejillas nuevas contra hojas'),
        'Laubschutzgitter vorhanden, abnehmen und wieder einsetzen': (
            'Leaf guards present, remove and refit',
            'Yaprak koruma ızgarası var, sökme ve geri takma',
            'Rejillas existentes, retirar y volver a colocar'),
        'Lehmputz': (
            'Clay plaster',
            'Kil sıva',
            'Revoco de arcilla'),
        'Leicht, Laub obenauf': (
            'Light, leaves on top',
            'Hafif, üstte yapraklar',
            'Ligero, hojas por encima'),
        'Mehrfamilienhaus mit 3 bis 6 Wohnungen': (
            'Apartment building with 3 to 6 flats',
            '3 ila 6 daireli apartman',
            'Edificio de 3 a 6 viviendas'),
        'Mit Dämmung (XPS)': (
            'With insulation (XPS)',
            'Yalıtımlı (XPS)',
            'Con aislamiento (XPS)'),
        'Mittel, Laub und Schlamm': (
            'Medium, leaves and sludge',
            'Orta, yaprak ve çamur',
            'Medio, hojas y lodo'),
        'Noch offen, bitte beraten': (
            'Not decided yet, please advise',
            'Henüz belli değil, lütfen danışmanlık verin',
            'Aún sin decidir, por favor asesóreme'),
        'Nur neuer Oberputz auf den Bestand': (
            'New finish coat on the existing render only',
            'Yalnızca mevcut sıva üzerine yeni üst sıva',
            'Solo capa de acabado nueva sobre lo existente'),
        'Ohne Dämmung': (
            'Without insulation',
            'Yalıtımsız',
            'Sin aislamiento'),
        'PUR/PIR': (
            'PUR/PIR',
            'PUR/PIR',
            'PUR/PIR'),
        'Pergola oder Lamellendach': (
            'Pergola or louvred roof',
            'Pergola veya lamelli çatı',
            'Pérgola o techo de lamas'),
        'Prüfung mit kleinen Reparaturen': (
            'Inspection with minor repairs',
            'Küçük onarımlarla kontrol',
            'Revisión con pequeñas reparaciones'),
        'Reinigen': (
            'Clean',
            'Temizleme',
            'Limpiar'),
        'Reinigen und farbig beschichten': (
            'Clean and apply a coloured coating',
            'Temizleme ve renkli kaplama',
            'Limpiar y aplicar un recubrimiento de color'),
        'Reinigen und imprägnieren': (
            'Clean and impregnate',
            'Temizleme ve emprenye',
            'Limpiar e impermeabilizar'),
        'Satteldachgaube': (
            'Gabled dormer',
            'Beşik çatılı çatı penceresi',
            'Buhardilla a dos aguas'),
        'Schallschutzplatte': (
            'Acoustic board',
            'Ses yalıtım levhası',
            'Placa acústica'),
        'Schleppgaube': (
            'Shed dormer',
            'Asma çatı penceresi',
            'Buhardilla de faldón'),
        'Sichtprüfung mit Protokoll': (
            'Visual inspection with report',
            'Tutanaklı gözle kontrol',
            'Inspección visual con informe'),
        'Stark, verstopft oder bewachsen': (
            'Heavy, blocked or overgrown',
            'Yoğun, tıkalı veya bitki bürümüş',
            'Fuerte, obstruido o con vegetación'),
        'Steildach': (
            'Pitched roof',
            'Eğimli çatı',
            'Tejado inclinado'),
        'Streifenfundament': (
            'Strip foundation',
            'Şerit temel',
            'Zapata corrida'),
        'Sturmschaden an einem Teilbereich': (
            'Storm damage to part of the roof',
            'Bir bölümde fırtına hasarı',
            'Daños por tormenta en una parte'),
        'Terrassenüberdachung': (
            'Patio roof',
            'Teras çatısı',
            'Techo de terraza'),
        'Undichte Stelle suchen und abdichten': (
            'Find and seal the leak',
            'Sızıntıyı bulma ve kapatma',
            'Localizar y sellar la gotera'),
        'Unterputz mit Gewebe und Oberputz': (
            'Base coat with mesh and finish coat',
            'Fileli alt sıva ve üst sıva',
            'Capa base con malla y capa de acabado'),
        'Urnengrab': (
            'Urn grave',
            'Küllük mezarı',
            'Tumba de urna'),
        'Vorhanden oder bauseits': (
            'Existing or provided by the client',
            'Mevcut veya müşteri tarafından',
            'Existente o a cargo del cliente'),
        'Wand, Decke, Rohrisolierung oder Dachplatten': (
            'Wall, ceiling, pipe lagging or roof sheets',
            'Duvar, tavan, boru yalıtımı veya çatı levhaları',
            'Pared, techo, aislamiento de tuberías o placas de cubierta'),
        'XPS': (
            'XPS',
            'XPS',
            'XPS'),
        'Zusätzlich Putz und Fliesen bis auf das Mauerwerk': (
            'Also plaster and tiles down to the masonry',
            'Ayrıca sıva ve fayansları duvara kadar',
            'Además revoco y azulejos hasta la mampostería'),
        'Zwischensparrendämmung von außen': (
            'Between-rafter insulation from outside',
            'Dışarıdan mertekler arası yalıtım',
            'Aislamiento entre cabios desde fuera'),
    },
    "QUOTE_LINES": {
        'Altputz abschlagen und entsorgen': (
            'Hack off and dispose of old plaster',
            'Eski sıvayı kazıma ve bertaraf etme',
            'Picar y eliminar el revoco antiguo'),
        'Anfahrt zum Friedhof und Einrichten': (
            'Travel to the cemetery and setup',
            'Mezarlığa ulaşım ve hazırlık',
            'Desplazamiento al cementerio y preparación'),
        'Anfahrt, Leiter oder Dachzugang sichern': (
            'Travel, secure ladder or roof access',
            'Ulaşım, merdiven veya çatı erişimini emniyete alma',
            'Desplazamiento, asegurar escalera o acceso al tejado'),
        'Arbeitsraum verfüllen und verdichten': (
            'Backfill and compact the working space',
            'Çalışma boşluğunu doldurma ve sıkıştırma',
            'Rellenar y compactar la zanja de trabajo'),
        'Asbestzement-Altdeckung emissionsarm abnehmen und verpacken': (
            'Remove and pack old asbestos-cement roofing with low emissions',
            'Eski asbestli çimento kaplamayı düşük emisyonla sökme ve paketleme',
            'Retirar y embalar la cubierta antigua de fibrocemento con amianto con baja emisión'),
        'Aufgraben bis Fundament (Bagger und Handschachtung)': (
            'Excavate down to the foundation (digger and hand digging)',
            'Temele kadar kazı (ekskavatör ve el kazısı)',
            'Excavar hasta la cimentación (excavadora y a mano)'),
        'Aufsparrendämmung (PIR) mit Dampfbremse und Konterlattung': (
            'Above-rafter insulation (PIR) with vapour retarder and counter-battens',
            'Buhar freni ve karşı çıtalı mertek üstü yalıtım (PIR)',
            'Aislamiento sobre cabios (PIR) con freno de vapor y contrarrastrel'),
        'Bausatz aufbauen, ausrichten und befestigen (zwei Monteure)': (
            'Assemble, align and fix the kit (two fitters)',
            'Kiti kurma, hizalama ve sabitleme (iki montajcı)',
            'Montar, alinear y fijar el kit (dos montadores)'),
        'Befestigungs- und Kleinmaterial': (
            'Fixings and sundries',
            'Bağlantı ve küçük malzeme',
            'Fijaciones y material menor'),
        'Begehbaren Belag (Verlegeplatten) verlegen': (
            'Lay walkable decking (flooring boards)',
            'Üzerinde yürünebilir kaplama (döşeme levhası) serme',
            'Colocar suelo transitable (tableros)'),
        'Begehung, Materialprobe entnehmen und Befund': (
            'Site visit, take material sample and findings',
            'Yerinde inceleme, malzeme numunesi alma ve bulgu',
            'Visita, toma de muestra de material y dictamen'),
        'Belag emissionsarm entfernen, Untergrund reinigen': (
            'Remove covering with low emissions, clean the substrate',
            'Kaplamayı düşük emisyonla sökme, zemini temizleme',
            'Retirar el revestimiento con baja emisión, limpiar el soporte'),
        'Beton C25/30 einbringen und abziehen (ca. 20 cm)': (
            'Place and screed C25/30 concrete (approx. 20 cm)',
            'C25/30 beton dökme ve mastarlama (yakl. 20 cm)',
            'Verter y reglear hormigón C25/30 (aprox. 20 cm)'),
        'Bitumendickbeschichtung zweilagig': (
            'Thick bitumen coating, two layers',
            'Kalın bitüm kaplama, iki kat',
            'Recubrimiento bituminoso grueso, dos capas'),
        'Bohren, Wandhalter setzen, Vordach montieren und abdichten': (
            'Drill, set wall brackets, mount and seal the canopy',
            'Delme, duvar tutucularını takma, saçağı monte etme ve yalıtma',
            'Taladrar, colocar soportes, montar y sellar la marquesina'),
        'Bohrlöcher setzen und ausblasen': (
            'Drill and blow out holes',
            'Delik açma ve üfleyerek temizleme',
            'Taladrar y soplar los agujeros'),
        'Bohrlöcher setzen, Granulat einblasen, Löcher verschließen': (
            'Drill holes, blow in granules, close holes',
            'Delik açma, granül üfleme, delikleri kapatma',
            'Taladrar, insuflar granulado, cerrar los agujeros'),
        'Buchstabe einhauen bzw. setzen und ausmalen': (
            'Carve or set and paint a letter',
            'Harf oyma veya yerleştirme ve boyama',
            'Grabar o colocar y pintar una letra'),
        'Carport aufstellen und eindecken': (
            'Erect and roof the carport',
            'Carportu kurma ve örtme',
            'Montar y cubrir el carport'),
        'Carport-Bausatz mit Dacheindeckung liefern': (
            'Supply carport kit with roofing',
            'Çatı kaplamalı carport kiti teslimi',
            'Suministrar kit de carport con cubierta'),
        'Dach begehen, prüfen und Protokoll erstellen': (
            'Walk and inspect the roof, write a report',
            'Çatıyı gezme, kontrol etme ve tutanak hazırlama',
            'Recorrer e inspeccionar el tejado, redactar informe'),
        'Dach öffnen, Sparren auswechseln, Gaube abbinden und aufstellen': (
            'Open the roof, trim rafters, frame and erect the dormer',
            'Çatıyı açma, mertekleri değiştirme, çatı penceresini çatma ve kurma',
            'Abrir el tejado, cambiar cabios, armar y levantar la buhardilla'),
        'Dachbeschichtung in zwei Lagen': (
            'Roof coating in two coats',
            'İki kat çatı kaplaması',
            'Recubrimiento del tejado en dos capas'),
        'Dachfläche reinigen, Moos und Ablagerungen entfernen': (
            'Clean the roof surface, remove moss and deposits',
            'Çatı yüzeyini temizleme, yosun ve birikintileri giderme',
            'Limpiar el tejado, quitar musgo y depósitos'),
        'Dampfbremse verlegen und luftdicht verkleben': (
            'Lay vapour retarder and tape airtight',
            'Buhar frenini serme ve hava geçirmez yapıştırma',
            'Colocar freno de vapor y sellar hermético'),
        'Drainage mit Kiespackung': (
            'Drainage with gravel pack',
            'Çakıl dolgulu drenaj',
            'Drenaje con relleno de grava'),
        'Drainage, Filtervlies, Substrat und Bepflanzung': (
            'Drainage, filter fleece, substrate and planting',
            'Drenaj, filtre keçesi, substrat ve bitkilendirme',
            'Drenaje, geotextil filtrante, sustrato y plantación'),
        'Dämmmatten mit Dampfbremse verlegen': (
            'Lay insulation batts with vapour retarder',
            'Buhar frenli yalıtım şiltesi serme',
            'Colocar mantas aislantes con freno de vapor'),
        'Dämmmatten zwischen die Sparren klemmen': (
            'Fit insulation batts between rafters',
            'Yalıtım şiltelerini mertekler arasına sıkıştırma',
            'Encajar mantas aislantes entre cabios'),
        'Dämmplatten an die Kellerdecke kleben und dübeln': (
            'Glue and dowel insulation boards to the basement ceiling',
            'Yalıtım levhalarını bodrum tavanına yapıştırma ve dübelleme',
            'Pegar y fijar paneles aislantes al techo del sótano'),
        'Dämmstoff einblasen (Dämmsack-Verfahren)': (
            'Blow in insulation (membrane bag method)',
            'Yalıtım malzemesi üfleme (yalıtım torbası yöntemi)',
            'Insuflar aislamiento (método de bolsa)'),
        'Einbauten, Beläge und Verkleidungen ausbauen, sortieren': (
            'Remove and sort fittings, coverings and linings',
            'Gömme donanım, kaplama ve panelleri sökme, ayrıştırma',
            'Desmontar y clasificar instalaciones, revestimientos y forros'),
        'Einblasmaschine, Anfahrt und Einrichtung': (
            'Blowing machine, travel and setup',
            'Üfleme makinesi, ulaşım ve hazırlık',
            'Máquina de insuflado, desplazamiento y preparación'),
        'Entsorgung des Steins': (
            'Disposal of the stone',
            'Taşın bertarafı',
            'Eliminación de la piedra'),
        'Extensive Begrünung (Drainage, Substrat, Sedum)': (
            'Extensive greening (drainage, substrate, sedum)',
            'Ekstansif yeşillendirme (drenaj, substrat, sedum)',
            'Ajardinamiento extensivo (drenaje, sustrato, sedum)'),
        'Fallrohr reinigen und durchspülen': (
            'Clean and flush the downpipe',
            'İniş borusunu temizleme ve yıkama',
            'Limpiar y enjuagar la bajante'),
        'Faserzement-Wellplatten emissionsarm abnehmen und verpacken': (
            'Remove and pack corrugated fibre-cement sheets with low emissions',
            'Oluklu elyaf çimento levhaları düşük emisyonla sökme ve paketleme',
            'Retirar y embalar placas onduladas de fibrocemento con baja emisión'),
        'Fundament bzw. Bodenplatte abbrechen': (
            'Break out foundation or base slab',
            'Temel veya zemin plakasını kırma',
            'Demoler cimentación o losa'),
        'Fundament setzen, Grabstein aufstellen und verdübeln': (
            'Set the foundation, erect and dowel the headstone',
            'Temel atma, mezar taşını dikme ve dübelleme',
            'Hacer el cimiento, colocar y anclar la lápida'),
        'Gebäude maschinell abbrechen, Material trennen': (
            'Demolish the building by machine, separate materials',
            'Binayı makineyle yıkma, malzemeleri ayırma',
            'Demoler el edificio con máquina, separar materiales'),
        'Gedämmte Bodentreppe einbauen': (
            'Install an insulated loft ladder',
            'Yalıtımlı çatı merdiveni takma',
            'Instalar escalera de desván aislada'),
        'Grabeinfassung aus Naturstein': (
            'Natural stone grave surround',
            'Doğal taş mezar çerçevesi',
            'Bordillo de tumba de piedra natural'),
        'Grabmal und Fundament abbauen, abtransportieren': (
            'Dismantle the monument and foundation, remove',
            'Mezar anıtını ve temelini sökme, taşıma',
            'Desmontar el monumento y el cimiento, retirar'),
        'Grabstein aus Naturstein, bearbeitet': (
            'Natural stone headstone, worked',
            'İşlenmiş doğal taş mezar taşı',
            'Lápida de piedra natural, labrada'),
        'Grabstein reinigen, schleifen und Schrift nachziehen': (
            'Clean and grind the headstone, renew the lettering',
            'Mezar taşını temizleme, zımparalama ve yazıyı yenileme',
            'Limpiar y pulir la lápida, repasar la inscripción'),
        'Holz, Dämmung, Eindeckung und Verblechung': (
            'Timber, insulation, roofing and metal flashing',
            'Ahşap, yalıtım, kaplama ve sac işleri',
            'Madera, aislamiento, cubierta y chapa'),
        'Hubsteiger mit Bedienung': (
            'Aerial work platform with operator',
            'Operatörlü personel yükseltici',
            'Plataforma elevadora con operador'),
        'Imprägnierung auftragen': (
            'Apply impregnation',
            'Emprenye uygulama',
            'Aplicar impregnación'),
        'Injektionscreme einbringen, Bohrlöcher verschließen': (
            'Inject cream, close the holes',
            'Enjeksiyon kremi verme, delikleri kapatma',
            'Inyectar crema, cerrar los agujeros'),
        'Inschrift je Buchstabe': (
            'Inscription per letter',
            'Harf başına yazı',
            'Inscripción por letra'),
        'Intensive Begrünung (Drainage, Substrat, Bepflanzung)': (
            'Intensive greening (drainage, substrate, planting)',
            'Entansif yeşillendirme (drenaj, substrat, bitkilendirme)',
            'Ajardinamiento intensivo (drenaje, sustrato, plantación)'),
        'Kernbohrung nass, Bohrkern entfernen': (
            'Wet core drilling, remove the core',
            'Islak karot delme, karotu çıkarma',
            'Perforación en húmedo, retirar el testigo'),
        'Kleber und Dübel': (
            'Adhesive and dowels',
            'Yapıştırıcı ve dübel',
            'Adhesivo y tacos'),
        'Kleine Reparaturen (Ziegel, Anschlüsse, Rinnenhalter)': (
            'Minor repairs (tiles, junctions, gutter brackets)',
            'Küçük onarımlar (kiremit, bağlantılar, oluk tutucuları)',
            'Pequeñas reparaciones (tejas, encuentros, soportes de canalón)'),
        'Lamellenpergola aus Aluminium liefern': (
            'Supply aluminium louvred pergola',
            'Alüminyum lamelli pergola teslimi',
            'Suministrar pérgola de lamas de aluminio'),
        'Laubschutzgitter liefern und montieren': (
            'Supply and fit leaf guards',
            'Yaprak koruma ızgarası teslimi ve montajı',
            'Suministrar e instalar rejillas contra hojas'),
        'Leiter stellen, sichern und Einrichten': (
            'Set up and secure ladder, setup',
            'Merdiveni kurma, emniyete alma ve hazırlık',
            'Colocar y asegurar la escalera, preparación'),
        'Lieferung': (
            'Delivery',
            'Teslimat',
            'Entrega'),
        'Mineralische Dichtschlämme zweilagig': (
            'Mineral sealing slurry, two coats',
            'Mineral yalıtım harcı, iki kat',
            'Mortero impermeable mineral, dos capas'),
        'Montage der Überdachung (zwei Monteure)': (
            'Installation of the canopy (two fitters)',
            'Çatının montajı (iki montajcı)',
            'Montaje del techo (dos montadores)'),
        'Motor mit Steuerung, Montage und Einstellen': (
            'Motor with control, fitting and adjustment',
            'Kumandalı motor, montaj ve ayar',
            'Motor con control, montaje y ajuste'),
        'Mutterboden abtragen, Planum herstellen': (
            'Strip topsoil, prepare the formation',
            'Üst toprağı alma, tesviye yapma',
            'Retirar tierra vegetal, nivelar la explanada'),
        'Noppenbahn als Schutzschicht': (
            'Dimpled membrane as protection layer',
            'Koruma katmanı olarak kabarcıklı membran',
            'Lámina de nódulos como capa protectora'),
        'Oberputz (Silikatputz) auftragen und strukturieren': (
            'Apply and texture finish coat (silicate render)',
            'Üst sıvayı (silikat sıva) uygulama ve dokulandırma',
            'Aplicar y texturizar la capa de acabado (revoco de silicato)'),
        'Pergola aufstellen, ausrichten und verankern': (
            'Erect, align and anchor the pergola',
            'Pergolayı kurma, hizalama ve sabitleme',
            'Montar, alinear y anclar la pérgola'),
        'Perimeterdämmung XPS kleben': (
            'Glue XPS perimeter insulation',
            'XPS perimetre yalıtımı yapıştırma',
            'Pegar aislamiento perimetral XPS'),
        'Perimeterdämmung XPS unter der Platte': (
            'XPS perimeter insulation under the slab',
            'Plaka altı XPS perimetre yalıtımı',
            'Aislamiento perimetral XPS bajo la losa'),
        'Punktfundament je Pfosten': (
            'Pad foundation per post',
            'Dikme başına tekil temel',
            'Zapata por poste'),
        'Punktfundamente (6 Stück)': (
            'Pad foundations (6)',
            'Tekil temeller (6 adet)',
            'Zapatas aisladas (6 unidades)'),
        'Putz maschinell auftragen und glätten (ca. 10 mm)': (
            'Machine-apply and smooth plaster (approx. 10 mm)',
            'Sıvayı makineyle uygulama ve perdahlama (yakl. 10 mm)',
            'Aplicar a máquina y alisar el enlucido (aprox. 10 mm)'),
        'Rinne reinigen, Laub und Schlamm entsorgen': (
            'Clean the gutter, dispose of leaves and sludge',
            'Oluğu temizleme, yaprak ve çamuru bertaraf etme',
            'Limpiar el canalón, eliminar hojas y lodo'),
        'Sanierputz auftragen': (
            'Apply renovation plaster',
            'Sanasyon sıvası uygulama',
            'Aplicar revoco de saneamiento'),
        'Schadstelle reparieren, Ziegel tauschen': (
            'Repair the damaged area, replace tiles',
            'Hasarlı yeri onarma, kiremitleri değiştirme',
            'Reparar la zona dañada, cambiar tejas'),
        'Schalung und Bewehrung': (
            'Formwork and reinforcement',
            'Kalıp ve donatı',
            'Encofrado y armadura'),
        'Schneefanggitter mit Haltern montieren': (
            'Fit snow guards with brackets',
            'Tutuculu kar tutucu ızgara montajı',
            'Instalar paranieves con soportes'),
        'Schottertragschicht einbauen und verdichten': (
            'Place and compact the gravel sub-base',
            'Kırmataş taşıyıcı tabakayı serme ve sıkıştırma',
            'Colocar y compactar la base de grava'),
        'Schutzmaßnahmen, Baustelleneinrichtung und Transport Asbest': (
            'Protective measures, site setup and asbestos transport',
            'Koruma önlemleri, şantiye kurulumu ve asbest taşıma',
            'Medidas de protección, instalación de obra y transporte del amianto'),
        'Schwarzbereich, Unterdruckhaltung, Einrichtung und Transport': (
            'Contaminated zone, negative pressure, setup and transport',
            'Kirli bölge, negatif basınç, kurulum ve taşıma',
            'Zona contaminada, depresión, instalación y transporte'),
        'Seitenwand (Glas oder Stegplatte)': (
            'Side wall (glass or multiwall sheet)',
            'Yan duvar (cam veya polikarbonat levha)',
            'Pared lateral (vidrio o placa alveolar)'),
        'Sockelputz mit Sockelabdichtung': (
            'Plinth render with plinth waterproofing',
            'Subasman yalıtımlı subasman sıvası',
            'Revoco de zócalo con impermeabilización'),
        'Sparren aufdoppeln': (
            'Deepen rafters',
            'Mertekleri yükseltme',
            'Recrecer cabios'),
        'Statiker: Bemessung des Sturzes und Freigabe (Pauschale)': (
            'Structural engineer: lintel design and approval (flat fee)',
            'Statik mühendisi: lento hesabı ve onay (götürü)',
            'Ingeniero de estructuras: cálculo del dintel y aprobación (tarifa fija)'),
        'Teilfläche neu eindecken, Lattung und Unterspannbahn ergänzen': (
            'Re-roof part of the area, add battens and underlay',
            'Kısmi alanı yeniden kaplama, çıta ve altlık membranı tamamlama',
            'Recubrir una zona, completar rastreles y lámina bajo teja'),
        'Transport zum Friedhof': (
            'Transport to the cemetery',
            'Mezarlığa taşıma',
            'Transporte al cementerio'),
        'Untergrund reinigen, grundieren, Haftbrücke': (
            'Clean and prime the substrate, bonding coat',
            'Zemini temizleme, astarlama, aderans köprüsü',
            'Limpiar e imprimar el soporte, puente de adherencia'),
        'Untergrund vorbereiten, Eckschienen setzen': (
            'Prepare the substrate, set corner beads',
            'Zemini hazırlama, köşe profillerini takma',
            'Preparar el soporte, colocar guardavivos'),
        'Unterkonstruktion und Gipskarton, gespachtelt Q2': (
            'Substructure and plasterboard, filled to Q2',
            'Alt konstrüksiyon ve alçıpan, Q2 macunlu',
            'Subestructura y placa de yeso, emplastecida Q2'),
        'Unterputz mit Armierungsgewebe': (
            'Base coat with reinforcing mesh',
            'Donatı fileli alt sıva',
            'Capa base con malla de refuerzo'),
        'Vor-Ort-Termin, Bestandsaufnahme, Berechnung und Sanierungsfahrplan': (
            'On-site visit, survey, calculation and renovation roadmap',
            'Yerinde ziyaret, mevcut durum tespiti, hesaplama ve yenileme yol haritası',
            'Visita in situ, levantamiento, cálculo y hoja de ruta de rehabilitación'),
        'Vordach liefern': (
            'Supply the canopy',
            'Saçak teslimi',
            'Suministrar la marquesina'),
        'Wand reinigen, Fehlstellen schließen': (
            'Clean the wall, fill defects',
            'Duvarı temizleme, kusurlu yerleri kapatma',
            'Limpiar el muro, rellenar defectos'),
        'Wurzelschutzbahn und Schutzvlies': (
            'Root barrier membrane and protection fleece',
            'Kök koruma membranı ve koruma keçesi',
            'Lámina antirraíces y geotextil protector'),
        'ZIP-Screen je Seite': (
            'ZIP screen per side',
            'Yan başına ZIP perde',
            'Screen ZIP por lado'),
        'Zellulose einblasen': (
            'Blow in cellulose',
            'Selüloz üfleme',
            'Insuflar celulosa'),
        'Zwischensparrendämmung (Mineralwolle) mit Dampfbremse': (
            'Between-rafter insulation (mineral wool) with vapour retarder',
            'Buhar frenli mertekler arası yalıtım (mineral yün)',
            'Aislamiento entre cabios (lana mineral) con freno de vapor'),
        'Überdachung (Konstruktion, Eindeckung, Rinne) liefern': (
            'Supply the canopy (frame, roofing, gutter)',
            'Çatıyı teslim etme (konstrüksiyon, kaplama, oluk)',
            'Suministrar el techo (estructura, cubierta, canalón)'),
    },
    "NOTES": {
        'An einer gedämmten Fassade (Wärmedämmverbundsystem) sind besondere Abstandsmontagesysteme nötig; der Mehraufwand wird nach Befund angeboten.': (
            'On an insulated facade (ETICS) special stand-off mounting systems are needed; the extra work is quoted after inspection.',
            'Yalıtımlı bir cephede (mantolama) özel mesafeli montaj sistemleri gerekir; ek iş inceleme sonrası teklif edilir.',
            'En una fachada aislada (SATE) se necesitan sistemas de montaje con separación especiales; el trabajo adicional se presupuesta tras la inspección.'),
        'Angebot gilt für tragfähigen, ebenen Baugrund. Ein Bodengutachten ist nicht im Angebot enthalten.': (
            'The quote assumes load-bearing, level ground. A soil survey is not included in the quote.',
            'Teklif taşıyıcı ve düz zemin için geçerlidir. Zemin etüdü teklife dahil değildir.',
            'La oferta vale para un terreno portante y nivelado. Un estudio geotécnico no está incluido en la oferta.'),
        'Asbestarbeiten erfolgen durch einen dafür befugten Betrieb. Der Preis ist ein Richtwert; verbindlich wird er nach Begehung und Materialanalyse.': (
            'Asbestos work is carried out by a company authorised for it. The price is a guide; it becomes binding after a site visit and material analysis.',
            'Asbest işleri bu konuda yetkili bir firma tarafından yapılır. Fiyat tahminidir; yerinde inceleme ve malzeme analizinden sonra bağlayıcı olur.',
            'Los trabajos con amianto los realiza una empresa autorizada. El precio es orientativo; será vinculante tras la visita y el análisis del material.'),
        'Asbestarbeiten erfolgen nach TRGS 519 durch einen Betrieb mit sachkundiger Person. Der Preis ist ein Richtwert; verbindlich wird er nach Begehung und Materialanalyse.': (
            'Asbestos work is carried out under TRGS 519 by a company with a qualified person. The price is a guide; it becomes binding after a site visit and material analysis.',
            "Asbest işleri TRGS 519'a göre uzman kişisi olan bir firma tarafından yapılır. Fiyat tahminidir; yerinde inceleme ve malzeme analizinden sonra bağlayıcı olur.",
            'Los trabajos con amianto se realizan según TRGS 519 por una empresa con persona competente. El precio es orientativo; será vinculante tras la visita y el análisis del material.'),
        'Bei Bruchstein- oder Mischmauerwerk ist der Verbrauch an Injektionsmittel schwer vorherzusagen; Mehrverbrauch wird nach Aufwand verrechnet.': (
            'With rubble stone or mixed masonry the amount of injection agent is hard to predict; extra consumption is charged as incurred.',
            'Moloz taş veya karışık duvarda enjeksiyon malzemesi tüketimi önceden kestirilemez; fazla tüketim harcanan emeğe göre faturalanır.',
            'En mampostería de piedra o mixta el consumo de producto de inyección es difícil de prever; el consumo adicional se factura según el esfuerzo.'),
        'Bei einer Dacherneuerung können Mindestanforderungen an die Dämmung gelten; bitte prüfen. Die Dämmung wird als eigene Position angeboten.': (
            'When a roof is renewed, minimum insulation requirements may apply; please check. Insulation is quoted as a separate item.',
            'Çatı yenilemede yalıtım için asgari gereksinimler geçerli olabilir; lütfen kontrol edin. Yalıtım ayrı kalem olarak teklif edilir.',
            'Al renovar un tejado pueden aplicarse requisitos mínimos de aislamiento; compruébelo. El aislamiento se presupuesta como partida aparte.'),
        'Bei einer Dacherneuerung können nach der Bauordnung des Bundeslandes Mindestanforderungen an die Dämmung gelten; bitte prüfen. Die Dämmung wird als eigene Position angeboten.': (
            'When a roof is renewed, the state building code may set minimum insulation requirements; please check. Insulation is quoted as a separate item.',
            'Çatı yenilemede eyalet yapı yönetmeliğine göre yalıtım için asgari gereksinimler geçerli olabilir; lütfen kontrol edin. Yalıtım ayrı kalem olarak teklif edilir.',
            'Al renovar un tejado, la normativa de edificación del estado federado puede fijar requisitos mínimos de aislamiento; compruébelo. El aislamiento se presupuesta como partida aparte.'),
        'Bohrungen durch tragende Decken und Wände nur nach Freigabe; die Lage der Bewehrung und von Leitungen ist vorher zu klären.': (
            'Drilling through load-bearing ceilings and walls only after approval; the position of reinforcement and services must be clarified first.',
            'Taşıyıcı tavan ve duvarlardan delme yalnızca onaydan sonra; donatı ve hatların yeri önceden netleştirilmelidir.',
            'Perforaciones en forjados y muros portantes solo tras aprobación; antes debe aclararse la posición de la armadura y de las instalaciones.'),
        'Der individuelle Sanierungsfahrplan ist ein deutsches Förderinstrument. In Österreich bitte die Förderstellen von Bund und Land anfragen; die Antragstellung ist nicht im Angebot enthalten.': (
            'The individual renovation roadmap is a German funding instrument. In Austria please ask the federal and state funding bodies; the application is not included in the quote.',
            "Bireysel yenileme yol haritası bir Alman teşvik aracıdır. Avusturya'da lütfen federal ve eyalet teşvik kurumlarına danışın; başvuru teklife dahil değildir.",
            'La hoja de ruta individual de rehabilitación es un instrumento de ayudas alemán. En Austria consulte a los organismos de ayudas federales y regionales; la solicitud no está incluida en la oferta.'),
        'Die Energieberatung für Wohngebäude mit Sanierungsfahrplan wird vom Bund bezuschusst; Höhe und Bedingungen bitte vor Auftrag prüfen (Stand: 42watt.de, 22.12.2026). Die Antragstellung ist nicht im Angebot enthalten.': (
            'Energy consultation for residential buildings with a renovation roadmap is subsidised by the federal government; please check the amount and conditions before ordering (as of: 42watt.de, 22.12.2026). The application is not included in the quote.',
            'Yenileme yol haritalı konut enerji danışmanlığı federal hükümetçe desteklenir; tutar ve koşulları sipariş öncesi kontrol edin (Durum: 42watt.de, 22.12.2026). Başvuru teklife dahil değildir.',
            'La asesoría energética para viviendas con hoja de ruta de rehabilitación está subvencionada por el Estado federal; compruebe importe y condiciones antes del encargo (a fecha: 42watt.de, 22.12.2026). La solicitud no está incluida en la oferta.'),
        'Die Laboranalyse wird je Probe zum Laborpreis gesondert verrechnet; sie ist nicht im Angebot enthalten.': (
            "The laboratory analysis is charged separately per sample at the laboratory's price; it is not included in the quote.",
            'Laboratuvar analizi numune başına laboratuvar fiyatıyla ayrıca faturalanır; teklife dahil değildir.',
            'El análisis de laboratorio se factura aparte por muestra al precio del laboratorio; no está incluido en la oferta.'),
        'Die Tragfähigkeit des Dachs für die zusätzliche Last des Gründachs ist vorab bauseits bzw. durch einen Statiker zu bestätigen; die statische Prüfung ist nicht im Angebot enthalten.': (
            "The roof's capacity for the extra load of the green roof must be confirmed beforehand by the client or a structural engineer; the structural check is not included in the quote.",
            'Çatının yeşil çatının ek yükünü taşıyabileceği önceden müşteri veya bir statik mühendisi tarafından onaylanmalıdır; statik kontrol teklife dahil değildir.',
            'La capacidad del tejado para la carga adicional de la cubierta verde debe confirmarla antes el cliente o un ingeniero de estructuras; la comprobación estructural no está incluida en la oferta.'),
        'Die Ursache der Feuchte (aufsteigend, seitlich eindringend, Kondensat oder Leitungsschaden) ist vor Beginn zu klären; ein Feuchtegutachten ist nicht im Angebot enthalten.': (
            'The cause of the damp (rising, penetrating from the side, condensation or a leaking pipe) must be clarified before work starts; a damp survey is not included in the quote.',
            'Nemin nedeni (yükselen, yandan sızan, yoğuşma veya boru hasarı) işe başlamadan netleştirilmelidir; nem raporu teklife dahil değildir.',
            'La causa de la humedad (ascendente, filtración lateral, condensación o fuga de tubería) debe aclararse antes de empezar; un informe de humedad no está incluido en la oferta.'),
        'Eingriffe in tragende Bauteile erfordern eine statische Berechnung und Freigabe vor Arbeitsbeginn. Eine Pauschale für den Statiker ist kalkuliert; aufwendigere Nachweise werden nach Aufwand verrechnet.': (
            'Work on load-bearing elements requires a structural calculation and approval before work starts. A flat fee for the structural engineer is included; more complex verifications are charged as incurred.',
            'Taşıyıcı elemanlara müdahale, işe başlamadan önce statik hesap ve onay gerektirir. Statik mühendisi için götürü bedel hesaba katılmıştır; daha kapsamlı kanıtlar harcanan emeğe göre faturalanır.',
            'Intervenir en elementos portantes requiere cálculo estructural y aprobación antes de empezar. Se ha calculado una tarifa fija para el ingeniero de estructuras; las justificaciones más complejas se facturan según el esfuerzo.'),
        'Faserzementplatten aus der Zeit vor 1990 können Asbest enthalten. Abnehmen, Verpacken und Entsorgen der Altdeckung durch einen dafür befugten Betrieb sind im Angebot enthalten (Schutzmaßnahmen, Baustelleneinrichtung, Deponie).': (
            'Fibre-cement sheets from before 1990 may contain asbestos. Removal, packing and disposal of the old roofing by an authorised company are included in the quote (protective measures, site setup, landfill).',
            '1990 öncesine ait elyaf çimento levhalar asbest içerebilir. Eski kaplamanın yetkili bir firma tarafından sökülmesi, paketlenmesi ve bertarafı teklife dahildir (koruma önlemleri, şantiye kurulumu, döküm alanı).',
            'Las placas de fibrocemento anteriores a 1990 pueden contener amianto. La retirada, el embalaje y la eliminación de la cubierta antigua por una empresa autorizada están incluidos en la oferta (medidas de protección, instalación de obra, vertedero).'),
        'Faserzementplatten aus der Zeit vor 1990 können Asbest enthalten. Abnehmen, Verpacken und Entsorgen der Altdeckung nach TRGS 519 durch eine sachkundige Person sind im Angebot enthalten (Schutzmaßnahmen, Baustelleneinrichtung, Deponie).': (
            'Fibre-cement sheets from before 1990 may contain asbestos. Removal, packing and disposal of the old roofing under TRGS 519 by a qualified person are included in the quote (protective measures, site setup, landfill).',
            "1990 öncesine ait elyaf çimento levhalar asbest içerebilir. Eski kaplamanın TRGS 519'a göre uzman bir kişi tarafından sökülmesi, paketlenmesi ve bertarafı teklife dahildir (koruma önlemleri, şantiye kurulumu, döküm alanı).",
            'Las placas de fibrocemento anteriores a 1990 pueden contener amianto. La retirada, el embalaje y la eliminación de la cubierta antigua según TRGS 519 por una persona competente están incluidos en la oferta (medidas de protección, instalación de obra, vertedero).'),
        'Fenster, Innenausbau der Gaube und die Baugenehmigung sind nicht im Angebot enthalten und werden gesondert angeboten.': (
            "Windows, the dormer's interior finishing and the building permit are not included in the quote and are quoted separately.",
            'Pencereler, çatı penceresinin iç donanımı ve yapı ruhsatı teklife dahil değildir ve ayrıca teklif edilir.',
            'Las ventanas, el acabado interior de la buhardilla y la licencia de obra no están incluidos en la oferta y se presupuestan aparte.'),
        'Flachdächer sollten zweimal im Jahr kontrolliert werden, im Frühjahr und im Herbst.': (
            'Flat roofs should be inspected twice a year, in spring and in autumn.',
            'Düz çatılar yılda iki kez, ilkbaharda ve sonbaharda kontrol edilmelidir.',
            'Las cubiertas planas deben revisarse dos veces al año, en primavera y en otoño.'),
        'Folgeschäden durch eingedrungenes Wasser an Dämmung, Decken und Innenräumen sind nicht enthalten.': (
            'Consequential damage from water ingress to insulation, ceilings and interiors is not included.',
            'Sızan suyun yalıtım, tavan ve iç mekânlarda yol açtığı sonraki hasarlar dahil değildir.',
            'Los daños derivados del agua infiltrada en aislamiento, techos e interiores no están incluidos.'),
        'Fundamente sind vorhanden bzw. werden bauseits hergestellt; sie sind nicht im Angebot enthalten.': (
            'Foundations exist or are made by the client; they are not included in the quote.',
            'Temeller mevcuttur veya müşteri tarafından yapılır; teklife dahil değildir.',
            'Los cimientos existen o los hace el cliente; no están incluidos en la oferta.'),
        'Für das Aufstellen und Abbauen ist eine Genehmigung der Friedhofsverwaltung nötig; deren Gebühr ist nicht im Angebot enthalten.': (
            'Setting and removing require a permit from the cemetery administration; its fee is not included in the quote.',
            'Dikme ve sökme için mezarlık idaresinin izni gerekir; bu iznin harcı teklife dahil değildir.',
            'Colocar y desmontar requiere un permiso de la administración del cementerio; su tasa no está incluida en la oferta.'),
        'Laub und Schlamm aus der Rinne werden mitgenommen und entsorgt. Schäden an Rinne, Rinnenhaltern oder Fallrohren werden gemeldet und gesondert angeboten.': (
            'Leaves and sludge from the gutter are taken away and disposed of. Damage to the gutter, brackets or downpipes is reported and quoted separately.',
            'Oluktaki yaprak ve çamur alınıp bertaraf edilir. Oluk, oluk tutucuları veya iniş borularındaki hasarlar bildirilir ve ayrıca teklif edilir.',
            'Las hojas y el lodo del canalón se retiran y eliminan. Los daños en canalón, soportes o bajantes se comunican y se presupuestan aparte.'),
        'Leitungen im Erdreich (Wasser, Strom, Gas, Kanal) sind vor dem Aufgraben bauseits anzugeben. Pflaster, Beete und Wege an der Hauswand werden nicht wiederhergestellt.': (
            'Underground services (water, power, gas, sewer) must be indicated by the client before excavation. Paving, beds and paths along the house wall are not reinstated.',
            'Topraktaki hatlar (su, elektrik, gaz, kanalizasyon) kazıdan önce müşteri tarafından bildirilmelidir. Ev duvarı boyunca kaldırım, tarh ve yollar eski hâline getirilmez.',
            'Las instalaciones enterradas (agua, electricidad, gas, alcantarillado) debe indicarlas el cliente antes de excavar. El pavimento, los parterres y los caminos junto a la casa no se reponen.'),
        'Nach § 35 GModG ist die oberste Geschossdecke auf einen U-Wert von höchstens 0,24 W/(m²K) zu dämmen. Bei selbst bewohnten Ein- und Zweifamilienhäusern gilt die Pflicht für neue Eigentümer innerhalb von zwei Jahren nach dem Eigentümerwechsel (Stand: 42watt.de 12/2026 und co2online.de 04.09.2025, bitte prüfen).': (
            'Under § 35 GModG the top-floor ceiling must be insulated to a U-value of at most 0.24 W/(m²K). For owner-occupied detached and two-family houses the duty applies to new owners within two years of the change of ownership (as of: 42watt.de 12/2026 and co2online.de 04.09.2025, please check).',
            "§ 35 GModG'ye göre en üst kat tavanı en fazla 0,24 W/(m²K) U değerine kadar yalıtılmalıdır. Sahibinin oturduğu tek ve iki aileli evlerde yükümlülük, yeni sahipler için mülkiyet değişikliğinden sonraki iki yıl içinde geçerlidir (Durum: 42watt.de 12/2026 ve co2online.de 04.09.2025, lütfen kontrol edin).",
            'Según el § 35 GModG el forjado del último piso debe aislarse hasta un valor U máximo de 0,24 W/(m²K). En viviendas unifamiliares y bifamiliares ocupadas por sus dueños la obligación rige para los nuevos propietarios en los dos años siguientes al cambio de titularidad (a fecha: 42watt.de 12/2026 y co2online.de 04.09.2025, compruébelo).'),
        'Ob eine Baubewilligung oder Bauanzeige nötig ist, regelt die Bauordnung des Bundeslandes; bitte vor Auftrag bei der Gemeinde prüfen. Einreichung und Gebühren sind nicht im Angebot enthalten.': (
            'Whether a building permit or building notice is needed is set by the state building code; please check with the municipality before ordering. Submission and fees are not included in the quote.',
            'Yapı ruhsatı veya yapı bildirimi gerekip gerekmediğini eyalet yapı yönetmeliği belirler; lütfen sipariş öncesi belediyeye danışın. Başvuru ve harçlar teklife dahil değildir.',
            'Si se necesita licencia o comunicación de obra lo regula la normativa de edificación del estado federado; consulte al ayuntamiento antes del encargo. La presentación y las tasas no están incluidas en la oferta.'),
        'Ob eine Baugenehmigung nötig ist, regelt die Landesbauordnung; Größe, Abstand zur Grenze und Lage entscheiden. Bitte vor Auftrag beim Bauamt prüfen. Antrag und Gebühren sind nicht im Angebot enthalten.': (
            'Whether a building permit is needed is set by the state building code; size, distance to the boundary and location decide. Please check with the building authority before ordering. Application and fees are not included in the quote.',
            'Yapı ruhsatı gerekip gerekmediğini eyalet yapı yönetmeliği belirler; boyut, sınıra mesafe ve konum belirleyicidir. Lütfen sipariş öncesi yapı dairesine danışın. Başvuru ve harçlar teklife dahil değildir.',
            'Si se necesita licencia de obra lo regula la normativa de edificación del estado federado; deciden el tamaño, la distancia al lindero y la ubicación. Consulte a la oficina de urbanismo antes del encargo. La solicitud y las tasas no están incluidas en la oferta.'),
        'Ob eine Förderung möglich ist, bitte vor Auftrag bei der Förderstelle prüfen; die Antragstellung ist nicht im Angebot enthalten.': (
            'Please check with the funding body before ordering whether funding is possible; the application is not included in the quote.',
            'Teşvik mümkün olup olmadığını lütfen sipariş öncesi teşvik kurumuna danışın; başvuru teklife dahil değildir.',
            'Compruebe con el organismo de ayudas antes del encargo si hay subvención posible; la solicitud no está incluida en la oferta.'),
        'Ob eine Genehmigung nötig ist, regelt die Bauordnung; bitte vor Auftrag bei der Gemeinde prüfen. Antrag und Gebühren sind nicht im Angebot enthalten.': (
            'Whether a permit is needed is set by the building code; please check with the municipality before ordering. Application and fees are not included in the quote.',
            'İzin gerekip gerekmediğini yapı yönetmeliği belirler; lütfen sipariş öncesi belediyeye danışın. Başvuru ve harçlar teklife dahil değildir.',
            'Si se necesita permiso lo regula la normativa de edificación; consulte al ayuntamiento antes del encargo. La solicitud y las tasas no están incluidas en la oferta.'),
        'Ob eine Pflicht zur Dämmung der obersten Geschossdecke besteht, bitte vor Auftrag prüfen.': (
            'Please check before ordering whether there is a duty to insulate the top-floor ceiling.',
            'En üst kat tavanını yalıtma yükümlülüğü olup olmadığını lütfen sipariş öncesi kontrol edin.',
            'Compruebe antes del encargo si existe obligación de aislar el forjado del último piso.'),
        'Ob eine Pflicht zur Dämmung der obersten Geschossdecke besteht, richtet sich nach der Bauordnung des Bundeslandes; bitte prüfen.': (
            'Whether there is a duty to insulate the top-floor ceiling depends on the state building code; please check.',
            'En üst kat tavanını yalıtma yükümlülüğü olup olmadığı eyalet yapı yönetmeliğine bağlıdır; lütfen kontrol edin.',
            'Si existe obligación de aislar el forjado del último piso depende de la normativa de edificación del estado federado; compruébelo.'),
        'Ob für den Abbruch eine Anzeige oder Genehmigung nötig ist, regelt die Bauordnung des Bundeslandes; die Abklärung ist nicht im Angebot enthalten.': (
            'Whether the demolition needs a notice or permit is set by the state building code; clarifying this is not included in the quote.',
            'Yıkım için bildirim veya izin gerekip gerekmediğini eyalet yapı yönetmeliği belirler; bunun açıklığa kavuşturulması teklife dahil değildir.',
            'Si la demolición requiere comunicación o licencia lo regula la normativa de edificación del estado federado; la gestión no está incluida en la oferta.'),
        'Ob für den Abbruch eine Anzeige oder Genehmigung nötig ist, regelt die Bauordnung; die Abklärung ist nicht im Angebot enthalten.': (
            'Whether the demolition needs a notice or permit is set by the building code; clarifying this is not included in the quote.',
            'Yıkım için bildirim veya izin gerekip gerekmediğini yapı yönetmeliği belirler; bunun açıklığa kavuşturulması teklife dahil değildir.',
            'Si la demolición requiere comunicación o licencia lo regula la normativa de edificación; la gestión no está incluida en la oferta.'),
        'Ob für den Abbruch eine Anzeige oder Genehmigung nötig ist, regelt die Landesbauordnung; die Abklärung ist nicht im Angebot enthalten.': (
            'Whether the demolition needs a notice or permit is set by the state building regulations; clarifying this is not included in the quote.',
            'Yıkım için bildirim veya izin gerekip gerekmediğini eyalet yapı mevzuatı belirler; bunun açıklığa kavuşturulması teklife dahil değildir.',
            'Si la demolición requiere comunicación o licencia lo regula la ley de edificación del estado federado; la gestión no está incluida en la oferta.'),
        'Voraussetzung ist eine durchgehende, trockene Luftschicht im zweischaligen Mauerwerk; sie wird vor Beginn geprüft. Ein Gerüst oder eine Hubarbeitsbühne wird bei Bedarf gesondert angeboten.': (
            'A continuous, dry cavity in the double-leaf masonry is required; it is checked before work starts. Scaffolding or an aerial platform is quoted separately if needed.',
            'Çift cidarlı duvarda kesintisiz ve kuru bir hava boşluğu gerekir; işe başlamadan kontrol edilir. Gerekirse iskele veya yükseltici platform ayrıca teklif edilir.',
            'Se requiere una cámara de aire continua y seca en el muro de doble hoja; se comprueba antes de empezar. Si hace falta, el andamio o la plataforma elevadora se presupuestan aparte.'),
        'Wird mehr als 10 % der Dachfläche erneuert, verlangt § 36 GModG eine Dämmung auf einen U-Wert von höchstens 0,24 W/(m²K) (Steildach; Stand: 42watt.de, 12/2026, bitte prüfen). Die Dämmung wird als eigene Position angeboten.': (
            'If more than 10 % of the roof area is renewed, § 36 GModG requires insulation to a U-value of at most 0.24 W/(m²K) (pitched roof; as of: 42watt.de, 12/2026, please check). Insulation is quoted as a separate item.',
            "Çatı alanının %10'undan fazlası yenilenirse § 36 GModG en fazla 0,24 W/(m²K) U değerine kadar yalıtım ister (eğimli çatı; Durum: 42watt.de, 12/2026, lütfen kontrol edin). Yalıtım ayrı kalem olarak teklif edilir.",
            'Si se renueva más del 10 % de la superficie del tejado, el § 36 GModG exige aislar hasta un valor U máximo de 0,24 W/(m²K) (tejado inclinado; a fecha: 42watt.de, 12/2026, compruébelo). El aislamiento se presupuesta como partida aparte.'),
    },
}
for _name, _rows in _P12_ROWS.items():
    _table = globals()[_name]
    assert not set(_rows) & set(_table), "Wave E P12 row duplicates an existing row"
    _table.update({_de: dict(zip(LANGS, _row)) for _de, _row in _rows.items()})
_P12_ROWS_2: dict[str, dict[str, tuple[str, str, str]]] = {
    "QUESTIONS": {
        'Außenschale': ('Outer leaf', 'Dış cidar', 'Hoja exterior'),
        'Stein entsorgen': ('Dispose of the stone', 'Taşı bertaraf etme', 'Eliminar la piedra'),
        'Viele Leitungen oder Lampen an der Decke': ('Many pipes or lights on the ceiling', 'Tavanda çok sayıda hat veya lamba', 'Muchas tuberías o lámparas en el techo'),
        'Wandstärke': ('Wall thickness', 'Duvar kalınlığı', 'Grosor del muro'),
    },
    "OPTIONS": {
        '39 bis 60 cm': ('39 to 60 cm', '39 ila 60 cm', '39 a 60 cm'),
        'Bis 38 cm': ('Up to 38 cm', "38 cm'ye kadar", 'Hasta 38 cm'),
        'Klinker oder Sichtmauerwerk': ('Clinker or fair-faced brickwork', 'Klinker veya brüt tuğla duvar', 'Ladrillo clinker o caravista'),
        'Verputzt': ('Rendered', 'Sıvalı', 'Revocado'),
    },
    "ESTIMATE_STRINGS": {
        'Die neue Rinne jedes Jahr nach dem Laubfall reinigen lassen.': ('Have the new gutter cleaned every year after the leaves fall.', 'Yeni oluğu her yıl yaprak dökümünden sonra temizletin.', 'Haga limpiar el canalón nuevo cada año tras la caída de las hojas.'),
        'Ist der Befund positiv, den Belag fachgerecht entfernen lassen.': ('If the result is positive, have the covering removed properly.', 'Sonuç pozitifse kaplamayı usulüne uygun söktürün.', 'Si el resultado es positivo, haga retirar el revestimiento correctamente.'),
        'Liegt über der Dachschräge ein Spitzboden, dessen Decke gleich mit dämmen.': ('If there is a loft space above the sloping ceiling, insulate its floor at the same time.', 'Eğimli çatının üstünde bir tavan arası varsa, onun tabanını da aynı anda yalıtın.', 'Si hay un desván sobre la buhardilla, aísle a la vez su forjado.'),
        'Nach dem Entkernen die Wände neu verputzen.': ('Re-plaster the walls after stripping out.', 'İç sökümden sonra duvarları yeniden sıvatın.', 'Enlucir de nuevo las paredes tras el vaciado.'),
        'Steigt die Feuchte aus dem Fundament auf, hilft zusätzlich eine Horizontalsperre.': ('If the damp rises from the foundation, a damp-proof course helps as well.', 'Nem temelden yükseliyorsa ek olarak yatay yalıtım yardımcı olur.', 'Si la humedad sube desde la cimentación, ayuda además una barrera horizontal.'),
    },
}
for _name, _rows in _P12_ROWS_2.items():
    _table = globals()[_name]
    assert not set(_rows) & set(_table), "Wave E P12 row duplicates an existing row"
    _table.update({_de: dict(zip(LANGS, _row)) for _de, _row in _rows.items()})
# ── end Wave E P12-data-dach-bau ──


# ── Wave E P13-data-garten: the new garden jobs, their answers, quote
# lines, notes, lead forms and "Passt dazu" reasons (garten_gold.py), in one
# block. The Tor note was reworded (the drive is an answer now), so its old
# row goes with it.
_GARTEN_WAVE_E_P13: dict[str, dict[str, dict[str, str]]] = {
    'JOB_TITLES': {
        'Baumstumpf fräsen (Wurzelstock)': {
            "en": 'Stump grinding',
            "tr": 'Ağaç kütüğü frezeleme',
            "es": 'Fresado de tocón'},
        'Hecke entfernen (roden, mit Wurzeln)': {
            "en": 'Removing a hedge (grubbing out, with roots)',
            "tr": 'Çit sökme (köklerle birlikte)',
            "es": 'Retirar un seto (arrancar con raíces)'},
        'Mähroboter installieren (Begrenzungsdraht, Ladestation)': {
            "en": 'Installing a robotic mower (boundary wire, charging station)',
            "tr": 'Robot çim biçme makinesi kurulumu (sınır teli, şarj istasyonu)',
            "es": 'Instalar un robot cortacésped (cable perimetral, estación de carga)'},
        'Zisterne einbauen (Erdtank, 5.000 l)': {
            "en": 'Installing a rainwater tank (underground, 5,000 l)',
            "tr": 'Yağmur suyu sarnıcı kurulumu (yeraltı tankı, 5.000 l)',
            "es": 'Instalar una cisterna (depósito enterrado, 5.000 l)'},
        'Stützmauer bauen (Schalstein, verfüllt)': {
            "en": 'Building a retaining wall (filled formwork blocks)',
            "tr": 'İstinat duvarı yapımı (dolgulu kalıp blok)',
            "es": 'Construir un muro de contención (bloques de encofrado rellenos)'},
        'Gartenteich anlegen (Folienteich)': {
            "en": 'Building a garden pond (lined pond)',
            "tr": 'Bahçe havuzu yapımı (folyolu havuz)',
            "es": 'Construir un estanque de jardín (con lámina)'},
        'Pflaster und Terrasse reinigen': {
            "en": 'Cleaning paving and patios',
            "tr": 'Parke taşı ve teras temizliği',
            "es": 'Limpiar pavimento y terraza'},
        'Minibagger mit Fahrer (Regiestunde)': {
            "en": 'Mini excavator with operator (hourly rate)',
            "tr": 'Operatörlü mini ekskavatör (saatlik)',
            "es": 'Miniexcavadora con operador (por hora)'},
        'Grünschnitt abholen und entsorgen': {
            "en": 'Collecting and disposing of green waste',
            "tr": 'Bahçe atığının alınması ve bertarafı',
            "es": 'Recoger y eliminar restos de poda'},
        'Verwilderten Garten roden und räumen': {
            "en": 'Clearing an overgrown garden',
            "tr": 'Yabanileşmiş bahçeyi temizleme',
            "es": 'Desbrozar y despejar un jardín abandonado'},
        'Kiesweg anlegen': {
            "en": 'Laying a gravel path',
            "tr": 'Çakıl yol yapımı',
            "es": 'Hacer un camino de grava'},
        'Gartenhaus aufbauen (Bausatz, mit Fundament)': {
            "en": 'Assembling a garden shed (kit, with base)',
            "tr": 'Bahçe kulübesi kurulumu (kit, temel dahil)',
            "es": 'Montar una caseta de jardín (kit, con cimentación)'},
        'Baum pflanzen (mit Pflanzware)': {
            "en": 'Planting a tree (tree supplied)',
            "tr": 'Ağaç dikimi (fidan dahil)',
            "es": 'Plantar un árbol (árbol incluido)'},
        'Sträucher schneiden': {
            "en": 'Pruning shrubs',
            "tr": 'Çalı budama',
            "es": 'Podar arbustos'},
        'Kunstrasen verlegen': {
            "en": 'Laying artificial grass',
            "tr": 'Suni çim döşeme',
            "es": 'Instalar césped artificial'},
        'Beete pflegen (jäten, hacken, zurückschneiden)': {
            "en": 'Bed maintenance (weeding, hoeing, cutting back)',
            "tr": 'Tarh bakımı (ot alma, çapalama, budama)',
            "es": 'Mantenimiento de parterres (desherbar, escardar, recortar)'},
    },
    'QUESTIONS': {
        'Anzahl Baumstümpfe': {
            "en": 'Number of stumps',
            "tr": 'Kütük sayısı',
            "es": 'Número de tocones'},
        'Stammdurchmesser': {
            "en": 'Trunk diameter',
            "tr": 'Gövde çapı',
            "es": 'Diámetro del tronco'},
        'Fräsgut': {
            "en": 'Grindings',
            "tr": 'Freze talaşı',
            "es": 'Restos del fresado'},
        'Wurzeln': {
            "en": 'Roots',
            "tr": 'Kökler',
            "es": 'Raíces'},
        'Mähroboter': {
            "en": 'Robotic mower',
            "tr": 'Robot çim biçme makinesi',
            "es": 'Robot cortacésped'},
        'Tankgröße': {
            "en": 'Tank size',
            "tr": 'Tank boyutu',
            "es": 'Tamaño del depósito'},
        'Pumpe': {
            "en": 'Pump',
            "tr": 'Pompa',
            "es": 'Bomba'},
        'Mauerfläche (Länge mal Höhe)': {
            "en": 'Wall area (length times height)',
            "tr": 'Duvar alanı (uzunluk çarpı yükseklik)',
            "es": 'Superficie del muro (largo por alto)'},
        'Mauerhöhe': {
            "en": 'Wall height',
            "tr": 'Duvar yüksekliği',
            "es": 'Altura del muro'},
        'Wasserfläche': {
            "en": 'Water surface',
            "tr": 'Su yüzeyi',
            "es": 'Superficie de agua'},
        'Anschließend versiegeln': {
            "en": 'Seal afterwards',
            "tr": 'Ardından koruyucu kaplama',
            "es": 'Sellar a continuación'},
        'Fugen neu einsanden': {
            "en": 'Re-sand the joints',
            "tr": 'Derzlere yeniden kum doldurma',
            "es": 'Rellenar de nuevo las juntas con arena'},
        'Stunden': {
            "en": 'Hours',
            "tr": 'Saat',
            "es": 'Horas'},
        'Menge Grünschnitt je Abholung': {
            "en": 'Amount of green waste per collection',
            "tr": 'Alım başına bahçe atığı miktarı',
            "es": 'Cantidad de restos de poda por recogida'},
        'Anzahl Abholungen': {
            "en": 'Number of collections',
            "tr": 'Alım sayısı',
            "es": 'Número de recogidas'},
        'Anzahl Gartenhäuser': {
            "en": 'Number of garden sheds',
            "tr": 'Bahçe kulübesi sayısı',
            "es": 'Número de casetas de jardín'},
        'Anzahl Mähroboter': {
            "en": 'Number of robotic mowers',
            "tr": 'Robot çim biçme makinesi sayısı',
            "es": 'Número de robots cortacésped'},
        'Anzahl Zisternen': {
            "en": 'Number of rainwater tanks',
            "tr": 'Sarnıç sayısı',
            "es": 'Número de cisternas'},
        'Wegfläche': {
            "en": 'Path area',
            "tr": 'Yol alanı',
            "es": 'Superficie del camino'},
        'Randeinfassung (Meter)': {
            "en": 'Edging (metres)',
            "tr": 'Kenar bordürü (metre)',
            "es": 'Bordillo (metros)'},
        'Holz lasieren': {
            "en": 'Stain the wood',
            "tr": 'Ahşabı vernikleme',
            "es": 'Barnizar la madera'},
        'Strom im Gartenhaus gewünscht': {
            "en": 'Electricity wanted in the shed',
            "tr": 'Kulübede elektrik isteniyor',
            "es": 'Se desea electricidad en la caseta'},
        'Anzahl Sträucher': {
            "en": 'Number of shrubs',
            "tr": 'Çalı sayısı',
            "es": 'Número de arbustos'},
        'Strauchhöhe': {
            "en": 'Shrub height',
            "tr": 'Çalı yüksekliği',
            "es": 'Altura de los arbustos'},
        'Baum': {
            "en": 'Tree',
            "tr": 'Ağaç',
            "es": 'Árbol'},
        'Zaunart': {
            "en": 'Fence type',
            "tr": 'Çit türü',
            "es": 'Tipo de valla'},
        'Sichtschutzstreifen einflechten (Doppelstabmatte)': {
            "en": 'Weave in privacy strips (twin-wire panels)',
            "tr": 'Gizlilik şeridi örme (çift telli panel)',
            "es": 'Trenzar tiras de ocultación (paneles de doble varilla)'},
        'Fundament der Pfosten': {
            "en": 'Post foundations',
            "tr": 'Direk temeli',
            "es": 'Cimentación de los postes'},
        'Pflasterstein': {
            "en": 'Paving stone',
            "tr": 'Parke taşı',
            "es": 'Adoquín'},
        'Mutterboden liefern (ca. 20 cm)': {
            "en": 'Topsoil delivered (approx. 20 cm)',
            "tr": 'Üst toprak teslimi (yakl. 20 cm)',
            "es": 'Suministro de tierra vegetal (aprox. 20 cm)'},
        'Abrechnung': {
            "en": 'Billing',
            "tr": 'Faturalama',
            "es": 'Facturación'},
        'Vertikutierer': {
            "en": 'Scarifier',
            "tr": 'Tırmıklama makinesi',
            "es": 'Escarificador'},
        'Wie viele Baumstümpfe sollen weg?': {
            "en": 'How many stumps need to go?',
            "tr": 'Kaç kütük sökülecek?',
            "es": '¿Cuántos tocones hay que quitar?'},
        'Wie dick ist der Stamm ungefähr?': {
            "en": 'Roughly how thick is the trunk?',
            "tr": 'Gövde yaklaşık ne kalınlıkta?',
            "es": '¿Qué grosor tiene el tronco aproximadamente?'},
        'Kann eine kleine Maschine bis zum Baumstumpf fahren?': {
            "en": 'Can a small machine drive up to the stump?',
            "tr": 'Küçük bir makine kütüğe kadar gidebilir mi?',
            "es": '¿Puede llegar una máquina pequeña hasta el tocón?'},
        'Sollen auch die Wurzeln heraus?': {
            "en": 'Should the roots come out too?',
            "tr": 'Kökler de çıkarılsın mı?',
            "es": '¿Hay que sacar también las raíces?'},
        'Wie groß ist der Rasen?': {
            "en": 'How big is the lawn?',
            "tr": 'Çim ne büyüklükte?',
            "es": '¿Qué tamaño tiene el césped?'},
        'Haben Sie den Mähroboter schon?': {
            "en": 'Do you already have the robotic mower?',
            "tr": 'Robot çim biçme makineniz var mı?',
            "es": '¿Ya tiene el robot cortacésped?'},
        'Wie groß soll der Tank sein?': {
            "en": 'How big should the tank be?',
            "tr": 'Tank ne büyüklükte olsun?',
            "es": '¿De qué tamaño debe ser el depósito?'},
        'Wofür soll das Regenwasser genutzt werden?': {
            "en": 'What will the rainwater be used for?',
            "tr": 'Yağmur suyu ne için kullanılacak?',
            "es": '¿Para qué se usará el agua de lluvia?'},
        'Kann ein Minibagger bis zur Stelle fahren?': {
            "en": 'Can a mini excavator drive up to the spot?',
            "tr": 'Mini ekskavatör o noktaya kadar gidebilir mi?',
            "es": '¿Puede llegar una miniexcavadora hasta el lugar?'},
        'Wie lang und wie hoch soll die Mauer werden (m²)?': {
            "en": 'How long and how high will the wall be (m²)?',
            "tr": 'Duvar ne uzunlukta ve ne yükseklikte olacak (m²)?',
            "es": '¿Qué largo y alto tendrá el muro (m²)?'},
        'Wie hoch wird die Mauer?': {
            "en": 'How high will the wall be?',
            "tr": 'Duvar ne yükseklikte olacak?',
            "es": '¿Qué altura tendrá el muro?'},
        'Wie groß soll der Teich werden (m²)?': {
            "en": 'How big should the pond be (m²)?',
            "tr": 'Havuz ne büyüklükte olsun (m²)?',
            "es": '¿Qué tamaño debe tener el estanque (m²)?'},
        'Soll eine Pumpe dazu?': {
            "en": 'Should a pump be included?',
            "tr": 'Pompa da eklensin mi?',
            "es": '¿Se incluye una bomba?'},
        'Wie viele Quadratmeter sollen gereinigt werden?': {
            "en": 'How many square metres need cleaning?',
            "tr": 'Kaç metrekare temizlenecek?',
            "es": '¿Cuántos metros cuadrados hay que limpiar?'},
        'Soll die Fläche danach versiegelt werden?': {
            "en": 'Should the surface be sealed afterwards?',
            "tr": 'Alan ardından koruyucuyla kaplansın mı?',
            "es": '¿Se debe sellar la superficie después?'},
        'Wie stark ist die Fläche verschmutzt?': {
            "en": 'How dirty is the surface?',
            "tr": 'Alan ne kadar kirli?',
            "es": '¿Qué tan sucia está la superficie?'},
        'Wie viele Stunden brauchen Sie den Bagger ungefähr?': {
            "en": 'Roughly how many hours do you need the excavator?',
            "tr": 'Ekskavatöre yaklaşık kaç saat ihtiyacınız var?',
            "es": '¿Cuántas horas necesita la excavadora aproximadamente?'},
        'Wissen Sie, ob dort Leitungen im Boden liegen?': {
            "en": 'Do you know whether there are pipes or cables in the ground there?',
            "tr": 'Orada toprakta hat olup olmadığını biliyor musunuz?',
            "es": '¿Sabe si hay tuberías o cables en el suelo?'},
        'Wie viel Grünschnitt ist es ungefähr (m³)?': {
            "en": 'Roughly how much green waste is there (m³)?',
            "tr": 'Yaklaşık ne kadar bahçe atığı var (m³)?',
            "es": '¿Cuántos restos de poda hay aproximadamente (m³)?'},
        'Wie kommt man mit dem Fahrzeug zum Grünschnitt?': {
            "en": 'How can a vehicle get to the green waste?',
            "tr": 'Araçla bahçe atığına nasıl ulaşılır?',
            "es": '¿Cómo se llega con el vehículo a los restos de poda?'},
        'Wie groß ist die Fläche (m²)?': {
            "en": 'How big is the area (m²)?',
            "tr": 'Alan ne büyüklükte (m²)?',
            "es": '¿Qué tamaño tiene la superficie (m²)?'},
        'Wie stark ist der Garten verwildert?': {
            "en": 'How overgrown is the garden?',
            "tr": 'Bahçe ne kadar yabanileşmiş?',
            "es": '¿Qué tan abandonado está el jardín?'},
        'Wie viele Quadratmeter soll der Weg haben?': {
            "en": 'How many square metres will the path be?',
            "tr": 'Yol kaç metrekare olacak?',
            "es": '¿Cuántos metros cuadrados tendrá el camino?'},
        'Wie viele Meter Randeinfassung braucht der Weg?': {
            "en": 'How many metres of edging does the path need?',
            "tr": 'Yol için kaç metre kenar bordürü gerekiyor?',
            "es": '¿Cuántos metros de bordillo necesita el camino?'},
        'Soll Strom ins Gartenhaus?': {
            "en": 'Should the shed have electricity?',
            "tr": 'Kulübeye elektrik çekilsin mi?',
            "es": '¿Debe tener electricidad la caseta?'},
        'Wie viele Bäume sollen gepflanzt werden?': {
            "en": 'How many trees should be planted?',
            "tr": 'Kaç ağaç dikilecek?',
            "es": '¿Cuántos árboles hay que plantar?'},
        'Wie groß sollen die Bäume sein?': {
            "en": 'How big should the trees be?',
            "tr": 'Ağaçlar ne boyda olsun?',
            "es": '¿De qué tamaño deben ser los árboles?'},
        'Haben Sie die Bäume schon?': {
            "en": 'Do you already have the trees?',
            "tr": 'Ağaçlarınız hazır mı?',
            "es": '¿Ya tiene los árboles?'},
        'Wie viele Sträucher sollen geschnitten werden?': {
            "en": 'How many shrubs need pruning?',
            "tr": 'Kaç çalı budanacak?',
            "es": '¿Cuántos arbustos hay que podar?'},
        'Wie hoch sind die Sträucher?': {
            "en": 'How tall are the shrubs?',
            "tr": 'Çalılar ne yükseklikte?',
            "es": '¿Qué altura tienen los arbustos?'},
        'Wie viele Quadratmeter Kunstrasen?': {
            "en": 'How many square metres of artificial grass?',
            "tr": 'Kaç metrekare suni çim?',
            "es": '¿Cuántos metros cuadrados de césped artificial?'},
        'Wie groß sind die Beete zusammen (m²)?': {
            "en": 'How big are the beds in total (m²)?',
            "tr": 'Tarhlar toplam ne büyüklükte (m²)?',
            "es": '¿Qué tamaño tienen los parterres en total (m²)?'},
        'Wie sehen die Beete jetzt aus?': {
            "en": 'What do the beds look like now?',
            "tr": 'Tarhlar şu an nasıl görünüyor?',
            "es": '¿Cómo están ahora los parterres?'},
        'Jeden Baumstumpf mit einem Zollstock daneben': {
            "en": 'Each stump with a folding rule next to it',
            "tr": 'Her kütük, yanında bir metreyle',
            "es": 'Cada tocón con un metro plegable al lado'},
        'Die ganze Hecke': {
            "en": 'The whole hedge',
            "tr": 'Çitin tamamı',
            "es": 'Todo el seto'},
        'Die Stelle, an der der Tank in den Boden soll': {
            "en": 'The spot where the tank will go into the ground',
            "tr": 'Tankın toprağa gireceği yer',
            "es": 'El lugar donde se enterrará el depósito'},
        'Den Hang, an dem die Mauer stehen soll': {
            "en": 'The slope where the wall will stand',
            "tr": 'Duvarın yapılacağı yamaç',
            "es": 'La pendiente donde irá el muro'},
        'Die Stelle, an der der Teich entstehen soll': {
            "en": 'The spot where the pond will be',
            "tr": 'Havuzun yapılacağı yer',
            "es": 'El lugar donde irá el estanque'},
        'Eine verschmutzte Stelle aus der Nähe': {
            "en": 'A dirty spot close up',
            "tr": 'Kirli bir yerin yakından görüntüsü',
            "es": 'Una zona sucia de cerca'},
        'Die Stelle, an der gegraben werden soll': {
            "en": 'The spot where digging is needed',
            "tr": 'Kazılacak yer',
            "es": 'El lugar donde hay que excavar'},
        'Den Grünschnitt-Haufen': {
            "en": 'The pile of green waste',
            "tr": 'Bahçe atığı yığını',
            "es": 'El montón de restos de poda'},
        'Den Garten im Ganzen': {
            "en": 'The whole garden',
            "tr": 'Bahçenin tamamı',
            "es": 'Todo el jardín'},
        'Den Verlauf des Wegs': {
            "en": 'The route of the path',
            "tr": 'Yolun güzergâhı',
            "es": 'El recorrido del camino'},
        'Die Stelle, an der das Gartenhaus stehen soll': {
            "en": 'The spot where the shed will stand',
            "tr": 'Kulübenin kurulacağı yer',
            "es": 'El lugar donde irá la caseta'},
        'Den Bausatz bzw. das Datenblatt des Gartenhauses': {
            "en": 'The shed kit or its data sheet',
            "tr": 'Kulübe kiti veya teknik föyü',
            "es": 'El kit de la caseta o su ficha técnica'},
        'Die Stelle, an der der Baum stehen soll': {
            "en": 'The spot where the tree will stand',
            "tr": 'Ağacın dikileceği yer',
            "es": 'El lugar donde irá el árbol'},
        'Die Sträucher im Ganzen': {
            "en": 'The shrubs as a whole',
            "tr": 'Çalıların tamamı',
            "es": 'Los arbustos en conjunto'},
        'Die Beete im Ganzen': {
            "en": 'The beds as a whole',
            "tr": 'Tarhların tamamı',
            "es": 'Los parterres en conjunto'},
    },
    'OPTIONS': {
        '1 bis 2 m': {
            "en": '1 to 2 m',
            "tr": '1 ila 2 m',
            "es": 'De 1 a 2 m'},
        '2 bis 3 m': {
            "en": '2 to 3 m',
            "tr": '2 ila 3 m',
            "es": 'De 2 a 3 m'},
        '2 bis 4 m': {
            "en": '2 to 4 m',
            "tr": '2 ila 4 m',
            "es": 'De 2 a 4 m'},
        '30 bis 50 cm': {
            "en": '30 to 50 cm',
            "tr": '30 ila 50 cm',
            "es": 'De 30 a 50 cm'},
        '50 bis 80 cm': {
            "en": '50 to 80 cm',
            "tr": '50 ila 80 cm',
            "es": 'De 50 a 80 cm'},
        'Bis 2 m': {
            "en": 'Up to 2 m',
            "tr": "2 m'ye kadar",
            "es": 'Hasta 2 m'},
        'Bis 30 cm': {
            "en": 'Up to 30 cm',
            "tr": "30 cm'ye kadar",
            "es": 'Hasta 30 cm'},
        'Bis 4.000 l': {
            "en": 'Up to 4,000 l',
            "tr": "4.000 l'ye kadar",
            "es": 'Hasta 4.000 l'},
        'Bis etwa 1 m': {
            "en": 'Up to about 1 m',
            "tr": "Yaklaşık 1 m'ye kadar",
            "es": 'Hasta aprox. 1 m'},
        'Bis etwa 400 m²': {
            "en": 'Up to about 400 m²',
            "tr": "Yaklaşık 400 m²'ye kadar",
            "es": 'Hasta aprox. 400 m²'},
        'Etwa 400 bis 800 m²': {
            "en": 'About 400 to 800 m²',
            "tr": 'Yaklaşık 400 ila 800 m²',
            "es": 'Aprox. de 400 a 800 m²'},
        'Etwa 5.000 l': {
            "en": 'About 5,000 l',
            "tr": 'Yaklaşık 5.000 l',
            "es": 'Aprox. 5.000 l'},
        'Etwa 8.000 l': {
            "en": 'About 8,000 l',
            "tr": 'Yaklaşık 8.000 l',
            "es": 'Aprox. 8.000 l'},
        'Über 1 m': {
            "en": 'Over 1 m',
            "tr": "1 m'nin üzerinde",
            "es": 'Más de 1 m'},
        'Über 3 m': {
            "en": 'Over 3 m',
            "tr": "3 m'nin üzerinde",
            "es": 'Más de 3 m'},
        'Über 4 m': {
            "en": 'Over 4 m',
            "tr": "4 m'nin üzerinde",
            "es": 'Más de 4 m'},
        'Über 80 cm': {
            "en": 'Over 80 cm',
            "tr": "80 cm'nin üzerinde",
            "es": 'Más de 80 cm'},
        'Befestigte, ebene Fläche': {
            "en": 'Paved, level surface',
            "tr": 'Sağlam, düz zemin',
            "es": 'Superficie firme y nivelada'},
        'Erdreich, Unterbau wird hergestellt': {
            "en": 'Soil, sub-base is built',
            "tr": 'Toprak, alt yapı yapılır',
            "es": 'Tierra, se construye la subbase'},
        'Betonmauer, geschalt': {
            "en": 'Concrete wall, formed',
            "tr": 'Kalıplı beton duvar',
            "es": 'Muro de hormigón encofrado'},
        'Schalsteinmauer': {
            "en": 'Formwork block wall',
            "tr": 'Kalıp bloklu duvar',
            "es": 'Muro de bloques de encofrado'},
        'Betonstein': {
            "en": 'Concrete paver',
            "tr": 'Beton parke',
            "es": 'Adoquín de hormigón'},
        'Pflasterklinker': {
            "en": 'Clay paver',
            "tr": 'Klinker parke',
            "es": 'Adoquín de clínker'},
        'Naturstein (Granit)': {
            "en": 'Natural stone (granite)',
            "tr": 'Doğal taş (granit)',
            "es": 'Piedra natural (granito)'},
        'Doppelstabmatte': {
            "en": 'Twin-wire panel',
            "tr": 'Çift telli panel',
            "es": 'Panel de doble varilla'},
        'Maschendraht': {
            "en": 'Chain-link',
            "tr": 'Tel örgü',
            "es": 'Malla metálica'},
        'Holz (Lärche)': {
            "en": 'Wood (larch)',
            "tr": 'Ahşap (karaçam)',
            "es": 'Madera (alerce)'},
        'Tor zweiflügelig mit Antrieb': {
            "en": 'Double gate with drive',
            "tr": 'Motorlu çift kanatlı kapı',
            "es": 'Puerta de dos hojas con motor'},
        'Eigenes Gerät': {
            "en": 'Own machine',
            "tr": 'Kendi makinesi',
            "es": 'Máquina propia'},
        'Gerät wird gemietet': {
            "en": 'Machine is hired',
            "tr": 'Makine kiralanır',
            "es": 'Se alquila la máquina'},
        'Gerät ist vorhanden': {
            "en": 'Device is already there',
            "tr": 'Cihaz mevcut',
            "es": 'El aparato ya está'},
        'Gerät soll mitgeliefert werden': {
            "en": 'Device to be supplied',
            "tr": 'Cihaz da teslim edilsin',
            "es": 'Se debe suministrar el aparato'},
        'Gartenpumpe': {
            "en": 'Garden pump',
            "tr": 'Bahçe pompası',
            "es": 'Bomba de jardín'},
        'Hauswasserwerk (Haus und Garten)': {
            "en": 'Domestic water system (house and garden)',
            "tr": 'Hidrofor (ev ve bahçe)',
            "es": 'Grupo de presión (casa y jardín)'},
        'Mit Teichpumpe': {
            "en": 'With pond pump',
            "tr": 'Havuz pompası ile',
            "es": 'Con bomba de estanque'},
        'Ohne Pumpe': {
            "en": 'Without pump',
            "tr": 'Pompasız',
            "es": 'Sin bomba'},
        'Wurzelstöcke ausfräsen': {
            "en": 'Grind out the root stocks',
            "tr": 'Kök kütüklerini frezeleme',
            "es": 'Fresar los tocones de raíz'},
        'Nur oberirdisch entfernen': {
            "en": 'Remove above ground only',
            "tr": 'Yalnızca toprak üstünü sökme',
            "es": 'Retirar solo la parte aérea'},
        'Saisonpauschale': {
            "en": 'Flat rate per season',
            "tr": 'Sezonluk götürü ücret',
            "es": 'Tarifa plana por temporada'},
        'Je Einsatz': {
            "en": 'Per call-out',
            "tr": 'Müdahale başına',
            "es": 'Por servicio'},
        'Monatliche Bereitschaft und je Einsatz': {
            "en": 'Monthly standby plus per call-out',
            "tr": 'Aylık hazırbulunuşluk ve müdahale başına',
            "es": 'Disponibilidad mensual más por servicio'},
        'Wird mitgeliefert': {
            "en": 'Supplied with the job',
            "tr": 'Birlikte teslim edilir',
            "es": 'Se suministra'},
        'Ist vorhanden': {
            "en": 'Already there',
            "tr": 'Mevcut',
            "es": 'Ya existe'},
        'Wird neu gemacht': {
            "en": 'Will be built new',
            "tr": 'Yeniden yapılır',
            "es": 'Se hace nuevo'},
        'Ja, mit Wurzeln': {
            "en": 'Yes, with the roots',
            "tr": 'Evet, köklerle birlikte',
            "es": 'Sí, con las raíces'},
        'Nein, nur oberirdisch': {
            "en": 'No, above ground only',
            "tr": 'Hayır, yalnızca toprak üstü',
            "es": 'No, solo la parte aérea'},
        'Nur für den Garten': {
            "en": 'Only for the garden',
            "tr": 'Yalnızca bahçe için',
            "es": 'Solo para el jardín'},
        'Auch für WC oder Waschmaschine': {
            "en": 'Also for the toilet or washing machine',
            "tr": 'Tuvalet veya çamaşır makinesi için de',
            "es": 'También para el inodoro o la lavadora'},
        'Erde oder Wiese': {
            "en": 'Soil or grass',
            "tr": 'Toprak veya çimen',
            "es": 'Tierra o hierba'},
        'Eine ebene, befestigte Fläche': {
            "en": 'A level, paved surface',
            "tr": 'Düz, sağlam bir zemin',
            "es": 'Una superficie nivelada y firme'},
        'Nein, bitte mit herstellen': {
            "en": 'No, please build it too',
            "tr": 'Hayır, lütfen onu da yapın',
            "es": 'No, háganla también, por favor'},
    },
    'QUOTE_LINES': {
        'Wurzelstock ausfräsen, ca. 20–30 cm tief': {
            "en": 'Grinding out the stump, approx. 20–30 cm deep',
            "tr": 'Kütüğü yakl. 20–30 cm derinliğe kadar frezeleme',
            "es": 'Fresar el tocón, aprox. 20–30 cm de profundidad'},
        'Stubbenfräse': {
            "en": 'Stump grinder',
            "tr": 'Kütük frezesi',
            "es": 'Fresadora de tocones'},
        'Loch mit Erde verfüllen': {
            "en": 'Backfilling the hole with soil',
            "tr": 'Çukuru toprakla doldurma',
            "es": 'Rellenar el hueco con tierra'},
        'Hecke abschneiden und häckseln': {
            "en": 'Cutting down and shredding the hedge',
            "tr": 'Çiti kesme ve parçalama',
            "es": 'Cortar y triturar el seto'},
        'Wurzelfräse bzw. Minibagger': {
            "en": 'Root grinder or mini excavator',
            "tr": 'Kök frezesi veya mini ekskavatör',
            "es": 'Fresadora de raíces o miniexcavadora'},
        'Begrenzungs- und Suchdraht verlegen': {
            "en": 'Laying boundary and guide wire',
            "tr": 'Sınır ve kılavuz teli döşeme',
            "es": 'Tender el cable perimetral y guía'},
        'Ladestation setzen, Mähroboter einrichten': {
            "en": 'Placing the charging station, setting up the mower',
            "tr": 'Şarj istasyonunu kurma, robotu ayarlama',
            "es": 'Colocar la estación de carga y configurar el robot'},
        'Baugrube ausheben (Minibagger)': {
            "en": 'Digging the pit (mini excavator)',
            "tr": 'Çukur kazma (mini ekskavatör)',
            "es": 'Excavar el foso (miniexcavadora)'},
        'Minibagger': {
            "en": 'Mini excavator',
            "tr": 'Mini ekskavatör',
            "es": 'Miniexcavadora'},
        'Erdtank aus Kunststoff, 5.000 l': {
            "en": 'Plastic underground tank, 5,000 l',
            "tr": 'Plastik yeraltı tankı, 5.000 l',
            "es": 'Depósito enterrado de plástico, 5.000 l'},
        'Tank setzen, verfüllen, Zulauf und Überlauf anschließen': {
            "en": 'Setting the tank, backfilling, connecting inlet and overflow',
            "tr": 'Tankı yerleştirme, doldurma, giriş ve taşma hattını bağlama',
            "es": 'Colocar el depósito, rellenar, conectar entrada y rebosadero'},
        'Filter, Pumpe und Anschlussteile': {
            "en": 'Filter, pump and fittings',
            "tr": 'Filtre, pompa ve bağlantı parçaları',
            "es": 'Filtro, bomba y accesorios de conexión'},
        'Aushub für Fundament und Hinterfüllung': {
            "en": 'Excavation for foundation and backfill',
            "tr": 'Temel ve arka dolgu için kazı',
            "es": 'Excavación para cimentación y relleno'},
        'Streifenfundament betonieren': {
            "en": 'Pouring the strip foundation',
            "tr": 'Şerit temel betonu dökme',
            "es": 'Hormigonar la zapata corrida'},
        'Schalsteine setzen, bewehren und verfüllen': {
            "en": 'Laying, reinforcing and filling formwork blocks',
            "tr": 'Kalıp blokları dizme, donatılandırma ve doldurma',
            "es": 'Colocar, armar y rellenar bloques de encofrado'},
        'Drainage und Hinterfüllung': {
            "en": 'Drainage and backfill',
            "tr": 'Drenaj ve arka dolgu',
            "es": 'Drenaje y relleno'},
        'Teichmulde ausheben und Stufen modellieren': {
            "en": 'Digging the pond basin and shaping the shelves',
            "tr": 'Havuz çukurunu kazma ve basamakları şekillendirme',
            "es": 'Excavar el vaso del estanque y modelar los escalones'},
        'Schutzvlies und Teichfolie verlegen': {
            "en": 'Laying protective fleece and pond liner',
            "tr": 'Koruyucu keçe ve havuz folyosu serme',
            "es": 'Colocar geotextil y lámina de estanque'},
        'Uferrand mit Steinen gestalten': {
            "en": 'Edging the bank with stones',
            "tr": 'Kıyı kenarını taşlarla düzenleme',
            "es": 'Rematar la orilla con piedras'},
        'Wasserpflanzen setzen': {
            "en": 'Planting water plants',
            "tr": 'Su bitkileri dikme',
            "es": 'Plantar plantas acuáticas'},
        'Teichpumpe': {
            "en": 'Pond pump',
            "tr": 'Havuz pompası',
            "es": 'Bomba de estanque'},
        'Fläche mit Flächenreiniger reinigen, Schmutz aufnehmen': {
            "en": 'Cleaning with a surface cleaner, picking up the dirt',
            "tr": 'Yüzey temizleyiciyle temizleme, kiri toplama',
            "es": 'Limpiar con limpiador de superficies y recoger la suciedad'},
        'Versiegelung auftragen': {
            "en": 'Applying the sealant',
            "tr": 'Koruyucu kaplama uygulama',
            "es": 'Aplicar el sellador'},
        'Fugen mit Fugensand neu füllen': {
            "en": 'Refilling the joints with jointing sand',
            "tr": 'Derzleri derz kumuyla yeniden doldurma',
            "es": 'Rellenar las juntas con arena de juntas'},
        'Minibagger mit Fahrer': {
            "en": 'Mini excavator with operator',
            "tr": 'Operatörlü mini ekskavatör',
            "es": 'Miniexcavadora con operador'},
        'Maschinentransport': {
            "en": 'Machine transport',
            "tr": 'Makine nakliyesi',
            "es": 'Transporte de la máquina'},
        'Grünschnitt aufladen und abtransportieren': {
            "en": 'Loading and carting away the green waste',
            "tr": 'Bahçe atığını yükleme ve taşıma',
            "es": 'Cargar y retirar los restos de poda'},
        'Entsorgung Grünschnitt je m³': {
            "en": 'Green waste disposal per m³',
            "tr": 'm³ başına bahçe atığı bertarafı',
            "es": 'Eliminación de restos de poda por m³'},
        'Gestrüpp, Unkraut und Wurzeln entfernen': {
            "en": 'Removing scrub, weeds and roots',
            "tr": 'Çalılık, yabani ot ve kökleri temizleme',
            "es": 'Quitar maleza, malas hierbas y raíces'},
        'Freischneider, Häcksler, Wurzelfräse': {
            "en": 'Brush cutter, shredder, root grinder',
            "tr": 'Tırpan makinesi, parçalayıcı, kök frezesi',
            "es": 'Desbrozadora, trituradora, fresadora de raíces'},
        'Boden ca. 15 cm ausheben': {
            "en": 'Digging out the ground approx. 15 cm',
            "tr": 'Zemini yakl. 15 cm kazma',
            "es": 'Excavar el terreno unos 15 cm'},
        'Unkrautvlies und Schotter einbauen, verdichten': {
            "en": 'Laying weed fleece and hardcore, compacting',
            "tr": 'Ot önleyici örtü ve mıcır serme, sıkıştırma',
            "es": 'Colocar malla antihierbas y zahorra, compactar'},
        'Kies aufbringen und abziehen': {
            "en": 'Spreading and levelling the gravel',
            "tr": 'Çakılı serme ve düzeltme',
            "es": 'Extender y nivelar la grava'},
        'Randeinfassung (Kantensteine) setzen': {
            "en": 'Setting the edging (kerb stones)',
            "tr": 'Kenar bordürü (bordür taşı) döşeme',
            "es": 'Colocar el bordillo (piezas de borde)'},
        'Punkt- oder Plattenfundament herstellen': {
            "en": 'Building point or slab foundation',
            "tr": 'Tekil veya radye temel yapma',
            "es": 'Hacer zapatas o losa de cimentación'},
        'Bausatz aufbauen, Dach eindecken': {
            "en": 'Assembling the kit, covering the roof',
            "tr": 'Kiti kurma, çatıyı kaplama',
            "es": 'Montar el kit y cubrir el tejado'},
        'Holzschutzlasur auftragen': {
            "en": 'Applying wood stain',
            "tr": 'Ahşap koruyucu vernik uygulama',
            "es": 'Aplicar lasur protector para madera'},
        'Pflanzgrube ausheben, Baum setzen, angießen': {
            "en": 'Digging the planting pit, setting and watering the tree',
            "tr": 'Dikim çukuru kazma, ağacı dikme, sulama',
            "es": 'Cavar el hoyo, plantar y regar el árbol'},
        'Pflanzerde, Baumpfahl und Bindung': {
            "en": 'Planting soil, tree stake and tie',
            "tr": 'Dikim toprağı, ağaç kazığı ve bağı',
            "es": 'Tierra de plantación, tutor y atadura'},
        'Baum, 2 bis 4 m': {
            "en": 'Tree, 2 to 4 m',
            "tr": 'Ağaç, 2 ila 4 m',
            "es": 'Árbol, de 2 a 4 m'},
        'Strauch schneiden, Schnittgut aufnehmen': {
            "en": 'Pruning the shrub, picking up the cuttings',
            "tr": 'Çalıyı budama, budama atığını toplama',
            "es": 'Podar el arbusto y recoger los restos'},
        'Aushub, Schotter und Splitt einbauen, verdichten': {
            "en": 'Excavating, laying hardcore and grit, compacting',
            "tr": 'Kazı, mıcır ve kırma taş serme, sıkıştırma',
            "es": 'Excavar, colocar zahorra y gravilla, compactar'},
        'Kunstrasen verlegen, verkleben und einsanden': {
            "en": 'Laying, bonding and sand-filling the artificial grass',
            "tr": 'Suni çimi döşeme, yapıştırma ve kumlama',
            "es": 'Colocar, pegar y lastrar con arena el césped artificial'},
        'Unkraut jäten, Boden hacken, Stauden zurückschneiden': {
            "en": 'Weeding, hoeing, cutting back perennials',
            "tr": 'Ot alma, çapalama, çok yıllık bitkileri budama',
            "es": 'Desherbar, escardar y recortar vivaces'},
        'Sichtschutzstreifen einflechten': {
            "en": 'Weaving in privacy strips',
            "tr": 'Gizlilik şeridi örme',
            "es": 'Trenzar tiras de ocultación'},
        'Streifenfundament, Mehrpreis zu Punktfundamenten': {
            "en": 'Strip foundation, extra over point foundations',
            "tr": 'Şerit temel, tekil temellere ek fiyat',
            "es": 'Zapata corrida, sobrecoste frente a zapatas aisladas'},
        'Torantrieb mit Montage': {
            "en": 'Gate drive, installed',
            "tr": 'Montajlı kapı motoru',
            "es": 'Motor de puerta con montaje'},
        'Mutterboden liefern, ca. 20 cm': {
            "en": 'Topsoil delivered, approx. 20 cm',
            "tr": 'Üst toprak teslimi, yakl. 20 cm',
            "es": 'Suministro de tierra vegetal, aprox. 20 cm'},
        'Räumen und Streuen, je Einsatz': {
            "en": 'Clearing and gritting, per call-out',
            "tr": 'Temizleme ve tuzlama, müdahale başına',
            "es": 'Despejar y esparcir, por servicio'},
        'Bereitschaftspauschale, 5 Monate (November bis März)': {
            "en": 'Standby fee, 5 months (November to March)',
            "tr": 'Hazırbulunuşluk ücreti, 5 ay (Kasım–Mart)',
            "es": 'Tarifa de disponibilidad, 5 meses (noviembre a marzo)'},
        'Vertikutierer, Miete ein Tag': {
            "en": "Scarifier, one day's hire",
            "tr": 'Tırmıklama makinesi, bir günlük kira',
            "es": 'Escarificador, alquiler de un día'},
    },
    'NOTES': {
        'Der Mähroboter selbst ist nicht im Preis; er wird nach Modell gesondert angeboten.': {
            "en": 'The robotic mower itself is not in the price; it is quoted separately by model.',
            "tr": 'Robot çim biçme makinesinin kendisi fiyata dahil değildir; modele göre ayrıca teklif edilir.',
            "es": 'El robot cortacésped no está incluido; se presupuesta aparte según el modelo.'},
        'Ob für die Mauer eine statische Bemessung oder eine Bewilligung nötig ist, hängt von Höhe, Hang und Bauordnung ab und ist vor Auftragserteilung zu klären. Eine Statik ist nicht enthalten.': {
            "en": 'Whether the wall needs a structural calculation or a permit depends on its height, the slope and the building regulations, and must be clarified before the order. A structural calculation is not included.',
            "tr": 'Duvar için statik hesap veya izin gerekip gerekmediği yüksekliğe, eğime ve yapı yönetmeliğine bağlıdır ve sipariş öncesinde netleştirilmelidir. Statik hesap dahil değildir.',
            "es": 'Si el muro necesita cálculo estructural o licencia depende de la altura, la pendiente y la normativa de construcción, y debe aclararse antes del encargo. El cálculo estructural no está incluido.'},
        'Der Bausatz des Gartenhauses wird bauseits gestellt und ist nicht im Preis.': {
            "en": 'The shed kit is provided by the customer and is not in the price.',
            "tr": 'Bahçe kulübesi kiti müşteri tarafından sağlanır ve fiyata dahil değildir.',
            "es": 'El kit de la caseta lo aporta el cliente y no está incluido.'},
        'Ob das Gartenhaus bewilligungs- oder anzeigepflichtig ist, regeln Bauordnung und Gemeinde; das ist bauseits zu klären.': {
            "en": 'Whether the shed needs a permit or a notification is set by the building regulations and the municipality; the customer must clarify this.',
            "tr": 'Bahçe kulübesinin izne veya bildirime tabi olup olmadığını yapı yönetmeliği ve belediye belirler; bunu müşteri netleştirmelidir.',
            "es": 'Si la caseta requiere licencia o comunicación previa lo regulan la normativa y el ayuntamiento; debe aclararlo el cliente.'},
        'Der Stromanschluss des Gartenhauses ist nicht enthalten und wird von einem Elektrofachbetrieb gesondert angeboten.': {
            "en": "The shed's electrical connection is not included and is quoted separately by an electrician.",
            "tr": 'Bahçe kulübesinin elektrik bağlantısı dahil değildir ve bir elektrik firması tarafından ayrıca teklif edilir.',
            "es": 'La conexión eléctrica de la caseta no está incluida; la presupuesta aparte un electricista.'},
        'Der Torantrieb ist mit Gerät und Montage kalkuliert. Der Stromanschluss bis zum Tor ist nicht enthalten.': {
            "en": 'The gate drive is priced with the unit and installation. The power supply to the gate is not included.',
            "tr": 'Kapı motoru cihaz ve montaj dahil hesaplanmıştır. Kapıya kadar elektrik bağlantısı dahil değildir.',
            "es": 'El motor de la puerta está calculado con aparato y montaje. La acometida eléctrica hasta la puerta no está incluida.'},
        'Abgerechnet wird je Einsatz: Der Preis gilt für einen Einsatz auf der angegebenen Fläche. Eine vereinbarte Bereitschaftspauschale wird für die Saison verrechnet.': {
            "en": 'Billing is per call-out: the price is for one call-out on the stated area. An agreed standby fee is charged for the season.',
            "tr": 'Faturalama müdahale başınadır: fiyat, belirtilen alanda tek bir müdahale içindir. Kararlaştırılan hazırbulunuşluk ücreti sezon için faturalandırılır.',
            "es": 'Se factura por servicio: el precio corresponde a un servicio en la superficie indicada. La tarifa de disponibilidad acordada se factura por temporada.'},
        'Das Tor ist als handbetätigtes Standardtor kalkuliert. Ein Antrieb für das zweiflügelige Tor ist als eigene Antwort wählbar; Antriebe für Schiebetore, Sondermaße und Sonderanfertigungen werden gesondert angeboten.': {
            "en": 'The gate is priced as a standard manual gate. A drive for the double gate can be chosen as its own answer; drives for sliding gates, special sizes and custom builds are quoted separately.',
            "tr": 'Kapı, elle kullanılan standart kapı olarak hesaplanmıştır. Çift kanatlı kapı için motor ayrı bir cevap olarak seçilebilir; sürgülü kapı motorları, özel ölçüler ve özel imalatlar ayrıca teklif edilir.',
            "es": 'La puerta está calculada como puerta manual estándar. El motor para la puerta de dos hojas se puede elegir como respuesta propia; los motores de puertas correderas, medidas especiales y fabricaciones a medida se presupuestan aparte.'},
    },
    'ESTIMATE_STRINGS': {
        'Den Baumstumpf gleich mit ausfräsen lassen.': {
            "en": 'Have the stump ground out at the same time.',
            "tr": 'Kütüğü de aynı anda frezeletin.',
            "es": 'Encargue también el fresado del tocón.'},
        'An der Stelle einen neuen Baum pflanzen lassen.': {
            "en": 'Have a new tree planted in its place.',
            "tr": 'Yerine yeni bir ağaç diktirin.',
            "es": 'Encargue plantar un árbol nuevo en ese lugar.'},
        'Die Fläche später regelmäßig reinigen lassen.': {
            "en": 'Have the surface cleaned regularly later on.',
            "tr": 'Alanı ileride düzenli olarak temizletin.',
            "es": 'Encargue más adelante una limpieza periódica de la superficie.'},
        'Das Regenwasser aus einer Zisterne zum Gießen nutzen.': {
            "en": 'Use rainwater from a tank for watering.',
            "tr": 'Sulama için sarnıçtaki yağmur suyunu kullanın.',
            "es": 'Usar el agua de lluvia de una cisterna para regar.'},
        'Den Grünschnitt abholen und entsorgen lassen.': {
            "en": 'Have the green waste collected and disposed of.',
            "tr": 'Bahçe atığını aldırıp bertaraf ettirin.',
            "es": 'Encargue recoger y eliminar los restos de poda.'},
        'Auf der geräumten Fläche Rollrasen verlegen lassen.': {
            "en": 'Have turf laid on the cleared area.',
            "tr": 'Temizlenen alana hazır çim serdirin.',
            "es": 'Encargue colocar césped en tepes en la zona despejada.'},
        'Statt der Hecke einen Sichtschutz setzen lassen.': {
            "en": 'Have a privacy screen put up instead of the hedge.',
            "tr": 'Çitin yerine bir gizlilik perdesi kurdurun.',
            "es": 'Encargue una pantalla de ocultación en lugar del seto.'},
        'Den Rasen vor dem Start vertikutieren lassen.': {
            "en": 'Have the lawn scarified before starting.',
            "tr": 'Başlamadan önce çimi tırmıklatın.',
            "es": 'Encargue escarificar el césped antes de empezar.'},
        'Die Hecke im selben Pflegetermin schneiden lassen.': {
            "en": 'Have the hedge cut during the same visit.',
            "tr": 'Çiti aynı bakım ziyaretinde kestirin.',
            "es": 'Encargue cortar el seto en la misma visita.'},
    },
}
_old_tor = ('Das Tor ist als handbetätigtes Standardtor kalkuliert; Antrieb, Sondermaße und '
            'Sonderanfertigung werden gesondert angeboten.')
assert QUESTIONS.pop(_old_tor, None), "the old Tor note row has moved"
for _name, _rows in _GARTEN_WAVE_E_P13.items():
    _table = globals()[_name]
    assert not set(_rows) & set(_table), "Wave E P13 row duplicates an existing row"
    _table.update(_rows)
# ── end Wave E P13 ──


# ── Wave E P14-data-service: Hausmeister, Haushaltsreinigung, Schädlinge,
# Klavier, Einlagerung, Umzugshelfer, Teppichwäsche and the new Umzug and
# Reinigung answers (tools/catalogue/service_gold.py, wide3.py). The fitted
# carpet's title was reworded (critic: in-place cleaning, not the rug wash),
# so its old translation goes. ──
QUESTIONS.pop('Teppichreinigung (Sprühextraktion)')
_SERVICE_WAVE_E_P14: dict[str, dict[str, dict[str, str]]] = {
    "JOB_TITLES": {
        'Fettabscheider warten': {
            "en": 'Grease trap servicing',
            "tr": 'Yağ ayırıcı bakımı',
            "es": 'Mantenimiento del separador de grasas'},
        'Feuerlöscher warten (Prüfung)': {
            "en": 'Fire extinguisher servicing (inspection)',
            "tr": 'Yangın söndürücü bakımı (kontrol)',
            "es": 'Mantenimiento de extintores (revisión)'},
        'Grundreinigung Hartboden mit Einpflege': {
            "en": 'Deep clean of hard floors with protective care',
            "tr": 'Sert zemin derin temizliği ve bakım uygulaması',
            "es": 'Limpieza a fondo de suelo duro con tratamiento protector'},
        'Haushaltsreinigung regelmäßig (je Stunde)': {
            "en": 'Regular household cleaning (per hour)',
            "tr": 'Düzenli ev temizliği (saat başı)',
            "es": 'Limpieza doméstica periódica (por hora)'},
        'Hausmeisterservice (Pauschale je Wohneinheit und Monat)': {
            "en": 'Caretaker service (flat rate per unit and month)',
            "tr": 'Kapıcı hizmeti (daire ve ay başına sabit ücret)',
            "es": 'Servicio de conserjería (tarifa fija por vivienda y mes)'},
        'Klaviertransport': {
            "en": 'Piano removal',
            "tr": 'Piyano taşıma',
            "es": 'Transporte de piano'},
        'Möbeleinlagerung (je m² Lagerfläche und Monat)': {
            "en": 'Furniture storage (per m² of storage space and month)',
            "tr": 'Mobilya depolama (depo alanı m² ve ay başına)',
            "es": 'Guardamuebles (por m² de superficie y mes)'},
        'Sonderreinigung (Tatort, Leichenfund, Messie)': {
            "en": 'Specialist cleaning (crime scene, unattended death, hoarding)',
            "tr": 'Özel temizlik (olay yeri, ceset bulunan yer, istifçi evi)',
            "es": 'Limpieza especial (escena del crimen, hallazgo de cadáver, síndrome de acumulación)'},
        'Taubenabwehr montieren': {
            "en": 'Install pigeon deterrents',
            "tr": 'Güvercin önleyici montajı',
            "es": 'Instalar sistemas antipalomas'},
        'Teppichbodenreinigung vor Ort (Sprühextraktion)': {
            "en": 'Fitted carpet cleaning on site (spray extraction)',
            "tr": 'Yerinde halıfleks temizliği (püskürtmeli emme)',
            "es": 'Limpieza de moqueta in situ (inyección-extracción)'},
        'Teppichwäsche (Abholung und Wäsche)': {
            "en": 'Rug washing (collection and wash)',
            "tr": 'Halı yıkama (alma ve yıkama)',
            "es": 'Lavado de alfombras (recogida y lavado)'},
        'Umzugshelfer (je Helferstunde)': {
            "en": 'Removal helpers (per helper hour)',
            "tr": 'Taşıma yardımcısı (yardımcı saati başına)',
            "es": 'Ayudantes de mudanza (por hora de ayudante)'},
        'Wespennest entfernen': {
            "en": 'Wasp nest removal',
            "tr": 'Eşek arısı yuvası temizleme',
            "es": 'Retirar un nido de avispas'},
    },
    "QUESTIONS": {
        'Bodenbelag': {
            "en": 'Floor covering',
            "tr": 'Zemin kaplaması',
            "es": 'Revestimiento del suelo'},
        'Fahrzeug': {
            "en": 'Vehicle',
            "tr": 'Araç',
            "es": 'Vehículo'},
        'Gartenpflege oder Winterdienst gewünscht': {
            "en": 'Garden care or winter service wanted',
            "tr": 'Bahçe bakımı veya kış hizmeti isteniyor',
            "es": 'Se desea jardinería o servicio invernal'},
        'Halteverbotszone durch die Firma': {
            "en": 'No-parking zone arranged by the firm',
            "tr": 'Park yasağı bölgesini firma ayarlıyor',
            "es": 'Zona de prohibido aparcar gestionada por la empresa'},
        'Helferstunden': {
            "en": 'Helper hours',
            "tr": 'Yardımcı saatleri',
            "es": 'Horas de ayudante'},
        'Höherversicherung (Instrument über etwa 2.000 €)': {
            "en": 'Additional insurance (instrument worth over about €2,000)',
            "tr": 'Ek sigorta (yaklaşık 2.000 € üzeri enstrüman)',
            "es": 'Seguro adicional (instrumento de más de unos 2.000 €)'},
        'Instrument': {
            "en": 'Instrument',
            "tr": 'Enstrüman',
            "es": 'Instrumento'},
        'Klavier oder Flügel mitnehmen': {
            "en": 'Take a piano or grand piano along',
            "tr": 'Piyano veya kuyruklu piyano da taşınacak',
            "es": 'Llevar también un piano o piano de cola'},
        'Mit Desinfektion': {
            "en": 'With disinfection',
            "tr": 'Dezenfeksiyonlu',
            "es": 'Con desinfección'},
        'Möbel ab- und aufbauen': {
            "en": 'Dismantle and reassemble furniture',
            "tr": 'Mobilya sökme ve kurma',
            "es": 'Desmontar y montar muebles'},
        'Nach dem Transport stimmen': {
            "en": 'Tune after the move',
            "tr": 'Taşımadan sonra akort',
            "es": 'Afinar después del transporte'},
        'Stockwerke ohne Lift (beide Adressen zusammen)': {
            "en": 'Floors without a lift (both addresses together)',
            "tr": 'Asansörsüz katlar (iki adres toplam)',
            "es": 'Plantas sin ascensor (ambas direcciones juntas)'},
        'Stunden je Termin': {
            "en": 'Hours per visit',
            "tr": 'Randevu başına saat',
            "es": 'Horas por visita'},
        'Teppich': {
            "en": 'Rug',
            "tr": 'Halı',
            "es": 'Alfombra'},
        'Was wird gereinigt?': {
            "en": 'What is being cleaned?',
            "tr": 'Ne temizlenecek?',
            "es": '¿Qué se limpia?'},
        'Was wird geräumt?': {
            "en": 'What is being cleared?',
            "tr": 'Neresi boşaltılacak?',
            "es": '¿Qué se vacía?'},
        'Wespen oder Hornissen?': {
            "en": 'Wasps or hornets?',
            "tr": 'Eşek arısı mı, büyük eşek arısı mı?',
            "es": '¿Avispas o avispones?'},
        'Wie oft?': {
            "en": 'How often?',
            "tr": 'Ne sıklıkla?',
            "es": '¿Con qué frecuencia?'},
        'Wintergarten oder Glasdach': {
            "en": 'Conservatory or glass roof',
            "tr": 'Kış bahçesi veya cam çatı',
            "es": 'Invernadero o techo de cristal'},
        'Wo hängt das Nest?': {
            "en": 'Where is the nest?',
            "tr": 'Yuva nerede?',
            "es": '¿Dónde está el nido?'},
        'Wohneinheiten': {
            "en": 'Residential units',
            "tr": 'Konut birimleri',
            "es": 'Viviendas'},
        'Wohnfläche der Wohnung': {
            "en": 'Living area of the flat',
            "tr": 'Dairenin yaşam alanı',
            "es": 'Superficie de la vivienda'},
        'Zusätzliche Transportversicherung': {
            "en": 'Additional transit insurance',
            "tr": 'Ek taşıma sigortası',
            "es": 'Seguro de transporte adicional'},
        'Zweite Behandlung gleich mitbeauftragen': {
            "en": 'Book the second treatment now',
            "tr": 'İkinci uygulamayı da şimdiden sipariş et',
            "es": 'Encargar ya el segundo tratamiento'},
        'Brauchen Sie auch ein Fahrzeug?': {
            "en": 'Do you also need a vehicle?',
            "tr": 'Araç da gerekiyor mu?',
            "es": '¿Necesita también un vehículo?'},
        'Das Haus von außen': {
            "en": 'The building from outside',
            "tr": 'Binanın dışarıdan görünümü',
            "es": 'El edificio desde fuera'},
        'Das Instrument von vorne und von der Seite': {
            "en": 'The instrument from the front and from the side',
            "tr": 'Enstrümanın önden ve yandan görünümü',
            "es": 'El instrumento de frente y de lado'},
        'Das Nest aus sicherem Abstand': {
            "en": 'The nest from a safe distance',
            "tr": 'Yuva, güvenli bir mesafeden',
            "es": 'El nido desde una distancia segura'},
        'Der ganze Teppich von oben': {
            "en": 'The whole rug from above',
            "tr": 'Halının tamamı yukarıdan',
            "es": 'La alfombra entera desde arriba'},
        'Die Möbel, die eingelagert werden': {
            "en": 'The furniture to be stored',
            "tr": 'Depolanacak mobilyalar',
            "es": 'Los muebles que se van a guardar'},
        'Die Stelle am Haus, ganz im Bild': {
            "en": 'The spot on the building, fully in frame',
            "tr": 'Binadaki yer, tamamı kadrajda',
            "es": 'El lugar del edificio, entero en la imagen'},
        'Die Wohnung, ein Foto je Raum': {
            "en": 'The flat, one photo per room',
            "tr": 'Daire, her oda için bir fotoğraf',
            "es": 'La vivienda, una foto por habitación'},
        'Die vollsten Räume, je ein Foto': {
            "en": 'The fullest rooms, one photo each',
            "tr": 'En dolu odalar, her biri için bir fotoğraf',
            "es": 'Las habitaciones más llenas, una foto de cada una'},
        'Flecken oder Schäden aus der Nähe': {
            "en": 'Stains or damage close up',
            "tr": 'Lekeler veya hasarlar yakından',
            "es": 'Manchas o daños de cerca'},
        'Hauseingang und Treppenhaus': {
            "en": 'Building entrance and staircase',
            "tr": 'Bina girişi ve merdiven boşluğu',
            "es": 'Entrada del edificio y escalera'},
        'In welchem Stock liegt die alte Wohnung?': {
            "en": 'Which floor is the old flat on?',
            "tr": 'Eski daire kaçıncı katta?',
            "es": '¿En qué planta está la vivienda antigua?'},
        'In welchem Stock liegt die neue Wohnung?': {
            "en": 'Which floor is the new flat on?',
            "tr": 'Yeni daire kaçıncı katta?',
            "es": '¿En qué planta está la vivienda nueva?'},
        'Jeder Raum mit seinem Inhalt': {
            "en": 'Every room with its contents',
            "tr": 'Her oda içindekilerle birlikte',
            "es": 'Cada habitación con su contenido'},
        'Keller oder Dachboden, falls dabei': {
            "en": 'Cellar or loft, if included',
            "tr": 'Dahilse bodrum veya çatı arası',
            "es": 'Sótano o desván, si se incluye'},
        'Sind es Wespen oder Hornissen?': {
            "en": 'Are they wasps or hornets?',
            "tr": 'Eşek arısı mı, büyük eşek arısı mı?',
            "es": '¿Son avispas o avispones?'},
        'Soll das Instrument danach gestimmt werden?': {
            "en": 'Should the instrument be tuned afterwards?',
            "tr": 'Enstrüman sonrasında akort edilsin mi?',
            "es": '¿Hay que afinar el instrumento después?'},
        'Soll die Firma die Halteverbotszone beantragen?': {
            "en": 'Should the firm apply for the no-parking zone?',
            "tr": 'Park yasağı bölgesi için başvuruyu firma mı yapsın?',
            "es": '¿Debe la empresa solicitar la zona de prohibido aparcar?'},
        'Sollen auch Garten und Winterdienst übernommen werden?': {
            "en": 'Should garden care and winter service be included too?',
            "tr": 'Bahçe bakımı ve kış hizmeti de üstlenilsin mi?',
            "es": '¿Debe asumirse también el jardín y el servicio invernal?'},
        'Treppenhaus oder Zugang an beiden Adressen': {
            "en": 'Staircase or access at both addresses',
            "tr": 'Her iki adreste merdiven boşluğu veya giriş',
            "es": 'Escalera o acceso en ambas direcciones'},
        'Treppenhaus und Eingangsbereich': {
            "en": 'Staircase and entrance area',
            "tr": 'Merdiven boşluğu ve giriş alanı',
            "es": 'Escalera y zona de entrada'},
        'Treppenhaus und Hauseingang an der alten Adresse': {
            "en": 'Staircase and building entrance at the old address',
            "tr": 'Eski adreste merdiven boşluğu ve bina girişi',
            "es": 'Escalera y entrada del edificio en la dirección antigua'},
        'Treppenhaus und Zugang': {
            "en": 'Staircase and access',
            "tr": 'Merdiven boşluğu ve giriş',
            "es": 'Escalera y acceso'},
        'Was für ein Teppich ist es?': {
            "en": 'What kind of rug is it?',
            "tr": 'Nasıl bir halı?',
            "es": '¿Qué tipo de alfombra es?'},
        'Was getragen werden soll': {
            "en": 'What is to be carried',
            "tr": 'Taşınacak eşyalar',
            "es": 'Lo que hay que cargar'},
        'Was soll geräumt werden?': {
            "en": 'What should be cleared?',
            "tr": 'Neresi boşaltılmalı?',
            "es": '¿Qué hay que vaciar?'},
        'Welches Instrument?': {
            "en": 'Which instrument?',
            "tr": 'Hangi enstrüman?',
            "es": '¿Qué instrumento?'},
        'Wie groß ist der Teppich (m²)?': {
            "en": 'How big is the rug (m²)?',
            "tr": 'Halı ne büyüklükte (m²)?',
            "es": '¿Qué tamaño tiene la alfombra (m²)?'},
        'Wie groß ist die Wohnfläche ungefähr (m²)?': {
            "en": 'Roughly how big is the living area (m²)?',
            "tr": 'Yaşam alanı yaklaşık ne kadar (m²)?',
            "es": '¿Qué superficie tiene la vivienda aproximadamente (m²)?'},
        'Wie groß ist die Wohnung, deren Möbel eingelagert werden (m²)?': {
            "en": 'How big is the flat whose furniture is being stored (m²)?',
            "tr": 'Mobilyaları depolanacak daire ne büyüklükte (m²)?',
            "es": '¿Qué superficie tiene la vivienda cuyos muebles se guardan (m²)?'},
        'Wie kommt man zu den Räumen?': {
            "en": 'How do you get to the rooms?',
            "tr": 'Odalara nasıl ulaşılıyor?',
            "es": '¿Cómo se llega a las habitaciones?'},
        'Wie oft soll geputzt werden?': {
            "en": 'How often should cleaning be done?',
            "tr": 'Ne sıklıkla temizlik yapılsın?',
            "es": '¿Con qué frecuencia hay que limpiar?'},
        'Wie viel Lagerfläche brauchen Sie (m²), falls bekannt?': {
            "en": 'How much storage space do you need (m²), if known?',
            "tr": 'Biliyorsanız ne kadar depo alanına ihtiyacınız var (m²)?',
            "es": '¿Cuánta superficie de almacenaje necesita (m²), si lo sabe?'},
        'Wie viel Umzugsgut ungefähr (m³)?': {
            "en": 'Roughly how much is being moved (m³)?',
            "tr": 'Yaklaşık ne kadar eşya taşınacak (m³)?',
            "es": '¿Aproximadamente cuánto hay que mudar (m³)?'},
        'Wie viele Helferstunden ungefähr?': {
            "en": 'Roughly how many helper hours?',
            "tr": 'Yaklaşık kaç yardımcı saati?',
            "es": '¿Aproximadamente cuántas horas de ayudante?'},
        'Wie viele Stockwerke ohne Lift, beide Adressen zusammen?': {
            "en": 'How many floors without a lift, both addresses together?',
            "tr": 'İki adres toplam, asansörsüz kaç kat?',
            "es": '¿Cuántas plantas sin ascensor, ambas direcciones juntas?'},
        'Wie viele Stunden je Termin?': {
            "en": 'How many hours per visit?',
            "tr": 'Randevu başına kaç saat?',
            "es": '¿Cuántas horas por visita?'},
        'Wie viele Wohnungen hat das Haus?': {
            "en": 'How many flats does the building have?',
            "tr": 'Binada kaç daire var?',
            "es": '¿Cuántas viviendas tiene el edificio?'},
        'Wie voll sind die Räume?': {
            "en": 'How full are the rooms?',
            "tr": 'Odalar ne kadar dolu?',
            "es": '¿Cómo de llenas están las habitaciones?'},
    },
    "OPTIONS": {
        'Alle zwei Wochen': {
            "en": 'Every two weeks',
            "tr": 'İki haftada bir',
            "es": 'Cada dos semanas'},
        'Endreinigung zur Wohnungsübergabe': {
            "en": 'Final clean for handing over the flat',
            "tr": 'Daire teslimi için son temizlik',
            "es": 'Limpieza final para la entrega de la vivienda'},
        'Frei hängend, gut erreichbar': {
            "en": 'Hanging free, easy to reach',
            "tr": 'Serbest asılı, kolay ulaşılır',
            "es": 'Colgando libre, fácil de alcanzar'},
        'Grundreinigung': {
            "en": 'Deep clean',
            "tr": 'Derin temizlik',
            "es": 'Limpieza a fondo'},
        'Handwäsche (Orient- oder Knüpfteppich)': {
            "en": 'Hand wash (oriental or hand-knotted rug)',
            "tr": 'Elde yıkama (şark veya el dokuma halı)',
            "es": 'Lavado a mano (alfombra oriental o anudada)'},
        'Haus': {
            "en": 'House',
            "tr": 'Ev',
            "es": 'Casa'},
        'Hornissen': {
            "en": 'Hornets',
            "tr": 'Büyük eşek arıları',
            "es": 'Avispones'},
        'Ich packe selbst, Kartons von der Firma': {
            "en": 'I pack myself, boxes from the firm',
            "tr": 'Kendim paketliyorum, kutular firmadan',
            "es": 'Embalo yo, las cajas las pone la empresa'},
        'Im Rollladenkasten oder in der Fassade': {
            "en": 'In the shutter box or in the facade',
            "tr": 'Panjur kutusunda veya cephede',
            "es": 'En la caja de la persiana o en la fachada'},
        'Kein Fahrzeug nötig': {
            "en": 'No vehicle needed',
            "tr": 'Araç gerekmiyor',
            "es": 'No hace falta vehículo'},
        'Keller oder Dachboden': {
            "en": 'Cellar or loft',
            "tr": 'Bodrum veya çatı arası',
            "es": 'Sótano o desván'},
        'Klavier (Pianino)': {
            "en": 'Upright piano',
            "tr": 'Duvar piyanosu',
            "es": 'Piano vertical'},
        'Konzertflügel': {
            "en": 'Concert grand',
            "tr": 'Konser kuyruklu piyanosu',
            "es": 'Piano de cola de concierto'},
        'Köder, Gel oder Spritzmittel': {
            "en": 'Bait, gel or spray',
            "tr": 'Yem, jel veya sprey',
            "es": 'Cebo, gel o pulverizado'},
        'Linoleum': {
            "en": 'Linoleum',
            "tr": 'Linolyum',
            "es": 'Linóleo'},
        'Marder': {
            "en": 'Martens',
            "tr": 'Sansarlar',
            "es": 'Garduñas'},
        'Maschinell waschbar (Kurzflor, Synthetik, Wolle)': {
            "en": 'Machine washable (short pile, synthetic, wool)',
            "tr": 'Makinede yıkanabilir (kısa tüylü, sentetik, yün)',
            "es": 'Lavable a máquina (pelo corto, sintética, lana)'},
        'Matratzen': {
            "en": 'Mattresses',
            "tr": 'Yataklar',
            "es": 'Colchones'},
        'Mit Kleintransporter': {
            "en": 'With a small van',
            "tr": 'Küçük kamyonetle',
            "es": 'Con furgoneta'},
        'Nur mit Gerüst oder Hubsteiger erreichbar': {
            "en": 'Only reachable with scaffolding or a lift platform',
            "tr": 'Yalnızca iskele veya platformla ulaşılır',
            "es": 'Solo accesible con andamio o plataforma elevadora'},
        'PVC oder Vinyl': {
            "en": 'PVC or vinyl',
            "tr": 'PVC veya vinil',
            "es": 'PVC o vinilo'},
        'Parkett (nachölen)': {
            "en": 'Parquet (re-oiling)',
            "tr": 'Parke (yeniden yağlama)',
            "es": 'Parqué (reaceitado)'},
        'Seide oder Viskose': {
            "en": 'Silk or viscose',
            "tr": 'İpek veya viskon',
            "es": 'Seda o viscosa'},
        'Sofa, Sessel oder Stühle': {
            "en": 'Sofa, armchairs or chairs',
            "tr": 'Kanepe, koltuk veya sandalye',
            "es": 'Sofá, sillones o sillas'},
        'Stutzflügel': {
            "en": 'Baby grand',
            "tr": 'Kısa kuyruklu piyano',
            "es": 'Piano de media cola'},
        'Unter Dachziegeln oder im Dachboden': {
            "en": 'Under roof tiles or in the loft',
            "tr": 'Kiremit altında veya çatı arasında',
            "es": 'Bajo las tejas o en el desván'},
        'Wespen': {
            "en": 'Wasps',
            "tr": 'Eşek arıları',
            "es": 'Avispas'},
        'Wärmebehandlung': {
            "en": 'Heat treatment',
            "tr": 'Isıl işlem',
            "es": 'Tratamiento térmico'},
        'Über einen Möbellift (Außenaufzug)': {
            "en": 'Via a furniture lift (external hoist)',
            "tr": 'Mobilya asansörüyle (dış asansör)',
            "es": 'Con elevador de muebles (montacargas exterior)'},
    },
    "QUOTE_LINES": {
        'Abholung und Rücklieferung': {
            "en": 'Collection and return delivery',
            "tr": 'Alma ve geri teslim',
            "es": 'Recogida y devolución'},
        'Anfahrt und Bereitstellung des Fahrzeugs': {
            "en": 'Travel and providing the vehicle',
            "tr": 'Yolculuk ve aracın hazırlanması',
            "es": 'Desplazamiento y puesta a disposición del vehículo'},
        'Besichtigung und Befund': {
            "en": 'Site visit and assessment',
            "tr": 'Yerinde inceleme ve tespit',
            "es": 'Visita y diagnóstico'},
        'Betreuung je Wohneinheit (je Monat)': {
            "en": 'Care per residential unit (per month)',
            "tr": 'Konut birimi başına bakım (aylık)',
            "es": 'Atención por vivienda (al mes)'},
        'Grundreinigen und einpflegen': {
            "en": 'Deep clean and apply protective care',
            "tr": 'Derin temizlik ve bakım uygulaması',
            "es": 'Limpiar a fondo y aplicar tratamiento'},
        'Haushaltsreinigung': {
            "en": 'Household cleaning',
            "tr": 'Ev temizliği',
            "es": 'Limpieza doméstica'},
        'Höherversicherung': {
            "en": 'Additional insurance',
            "tr": 'Ek sigorta',
            "es": 'Seguro adicional'},
        'Kartons und Packmaterial (Pauschale)': {
            "en": 'Boxes and packing material (flat rate)',
            "tr": 'Kutular ve ambalaj malzemesi (sabit ücret)',
            "es": 'Cajas y material de embalaje (tarifa fija)'},
        'Klavier oder Flügel (Schwerlasttransport)': {
            "en": 'Piano or grand piano (heavy-load transport)',
            "tr": 'Piyano veya kuyruklu piyano (ağır yük taşıma)',
            "es": 'Piano o piano de cola (transporte de carga pesada)'},
        'Klavier stimmen': {
            "en": 'Tune the piano',
            "tr": 'Piyano akordu',
            "es": 'Afinar el piano'},
        'Klavier tragen, sichern und transportieren': {
            "en": 'Carry, secure and transport the piano',
            "tr": 'Piyanoyu taşıma, sabitleme ve nakletme',
            "es": 'Cargar, asegurar y transportar el piano'},
        'Lagerfläche (je Monat)': {
            "en": 'Storage space (per month)',
            "tr": 'Depo alanı (aylık)',
            "es": 'Superficie de almacenaje (al mes)'},
        'Möbel ab- und wieder aufbauen': {
            "en": 'Dismantle and reassemble furniture',
            "tr": 'Mobilyayı sökme ve yeniden kurma',
            "es": 'Desmontar y volver a montar muebles'},
        'Möbellift mit Bedienung (Auszug)': {
            "en": 'Furniture lift with operator (moving out)',
            "tr": 'Operatörlü mobilya asansörü (çıkış)',
            "es": 'Elevador de muebles con operario (salida)'},
        'Möbellift mit Bedienung (Einzug)': {
            "en": 'Furniture lift with operator (moving in)',
            "tr": 'Operatörlü mobilya asansörü (giriş)',
            "es": 'Elevador de muebles con operario (entrada)'},
        'Nest entfernen oder behandeln': {
            "en": 'Remove or treat the nest',
            "tr": 'Yuvayı kaldırma veya ilaçlama',
            "es": 'Retirar o tratar el nido'},
        'Objektbegehungen und Kontrollgänge (je Monat)': {
            "en": 'Property walk-throughs and inspection rounds (per month)',
            "tr": 'Bina gezileri ve kontrol turları (aylık)',
            "es": 'Recorridos e inspecciones del inmueble (al mes)'},
        'Teppich waschen und trocknen': {
            "en": 'Wash and dry the rug',
            "tr": 'Halıyı yıkama ve kurutma',
            "es": 'Lavar y secar la alfombra'},
        'Tragen je Stockwerk ohne Lift': {
            "en": 'Carrying per floor without a lift',
            "tr": 'Asansörsüz kat başına taşıma',
            "es": 'Carga por planta sin ascensor'},
        'Tragen, Laden und Packen': {
            "en": 'Carrying, loading and packing',
            "tr": 'Taşıma, yükleme ve paketleme',
            "es": 'Cargar, subir al vehículo y embalar'},
        'Wintergarten oder Glasdach reinigen': {
            "en": 'Clean the conservatory or glass roof',
            "tr": 'Kış bahçesi veya cam çatı temizliği',
            "es": 'Limpiar el invernadero o el techo de cristal'},
        'Zweite Behandlung (Folgetermin)': {
            "en": 'Second treatment (follow-up visit)',
            "tr": 'İkinci uygulama (takip randevusu)',
            "es": 'Segundo tratamiento (visita de seguimiento)'},
    },
    "NOTES": {
        'Bei Mardern werden Zugang und Maßnahmen bei einer Besichtigung festgelegt; der Preis steht erst danach fest.': {
            "en": 'For martens, the way in and the measures are decided at a site visit; the price is only fixed after that.',
            "tr": 'Sansarlarda giriş yolu ve önlemler yerinde incelemede belirlenir; fiyat ancak bundan sonra kesinleşir.',
            "es": 'Con garduñas, el acceso y las medidas se determinan en una visita; el precio solo se fija después.'},
        'Der Kleintransporter wird gesondert angeboten.': {
            "en": 'The small van is quoted separately.',
            "tr": 'Küçük kamyonet ayrıca teklif edilir.',
            "es": 'La furgoneta se presupuesta aparte.'},
        'Der Möbellift wird mit Bedienung für bis zu drei Stunden je Adresse angesetzt; längere Einsätze werden nach Aufwand verrechnet.': {
            "en": 'The furniture lift is allowed for with an operator for up to three hours per address; longer use is charged as incurred.',
            "tr": 'Mobilya asansörü adres başına en fazla üç saat operatörlü olarak öngörülür; daha uzun kullanım harcanan emeğe göre faturalanır.',
            "es": 'El elevador de muebles se prevé con operario hasta tres horas por dirección; un uso más largo se factura según el esfuerzo.'},
        'Der Möbellift wird nach Angebot des Liftverleihs gesondert verrechnet.': {
            "en": 'The furniture lift is charged separately as quoted by the lift hire firm.',
            "tr": 'Mobilya asansörü, kiralama firmasının teklifine göre ayrıca faturalanır.',
            "es": 'El elevador de muebles se factura aparte según el presupuesto de la empresa de alquiler.'},
        'Der Preis wird nach einer Besichtigung festgelegt.': {
            "en": 'The price is set after a site visit.',
            "tr": 'Fiyat yerinde incelemeden sonra belirlenir.',
            "es": 'El precio se fija tras una visita.'},
        'Die Pauschale gilt je Wohneinheit und Monat für Kontrollgänge und Betreuung; Reparaturen und Material werden nach Aufwand verrechnet.': {
            "en": 'The flat rate applies per residential unit and month for inspection rounds and care; repairs and materials are charged as incurred.',
            "tr": 'Sabit ücret, kontrol turları ve bakım için konut birimi ve ay başına geçerlidir; onarımlar ve malzeme harcanan emeğe göre faturalanır.',
            "es": 'La tarifa fija rige por vivienda y mes para inspecciones y atención; reparaciones y materiales se facturan según el esfuerzo.'},
        'Die Termine folgen dem vereinbarten Rhythmus; ein ausgefallener Termin wird nach Absprache nachgeholt.': {
            "en": 'Visits follow the agreed rhythm; a missed visit is made up by arrangement.',
            "tr": 'Randevular kararlaştırılan düzene göre yapılır; kaçırılan bir randevu anlaşmaya göre telafi edilir.',
            "es": 'Las visitas siguen el ritmo acordado; una visita perdida se recupera según lo acordado.'},
        'Ein Hornissennest wird nur mit Genehmigung des zuständigen Umweltamts umgesiedelt; sie ist vorab einzuholen.': {
            "en": 'A hornet nest is only relocated with permission from the responsible environmental authority; it has to be obtained beforehand.',
            "tr": 'Bir büyük eşek arısı yuvası yalnızca yetkili çevre dairesinin izniyle taşınır; izin önceden alınmalıdır.',
            "es": 'Un nido de avispones solo se traslada con autorización de la autoridad medioambiental competente; debe obtenerse antes.'},
        'Ein- und Auslagerung sowie der Transport zum Lager werden gesondert angeboten.': {
            "en": 'Moving the items into and out of storage, and transport to the store, are quoted separately.',
            "tr": 'Depoya yerleştirme ve depodan çıkarma ile depoya taşıma ayrıca teklif edilir.',
            "es": 'La entrada y salida del almacén y el transporte hasta él se presupuestan aparte.'},
        'Eine Wärmebehandlung wird nach Besichtigung gesondert angeboten.': {
            "en": 'A heat treatment is quoted separately after a site visit.',
            "tr": 'Isıl işlem yerinde incelemeden sonra ayrıca teklif edilir.',
            "es": 'Un tratamiento térmico se presupuesta aparte tras una visita.'},
        'Fernstrecken werden als Beiladung gesondert angeboten.': {
            "en": 'Long distances are quoted separately as a shared load.',
            "tr": 'Uzun mesafeler ortak yük olarak ayrıca teklif edilir.',
            "es": 'Las largas distancias se presupuestan aparte como carga compartida.'},
        'Für die Wohnungsübergabe kann eine Nachreinigung bei Beanstandung durch den Vermieter vereinbart werden (Abnahmegarantie).': {
            "en": 'For the handover, a re-clean can be agreed in case the landlord objects (acceptance guarantee).',
            "tr": 'Daire teslimi için ev sahibi itiraz ederse yeniden temizlik kararlaştırılabilir (kabul garantisi).',
            "es": 'Para la entrega se puede acordar una nueva limpieza si el arrendador pone objeciones (garantía de aceptación).'},
        'Gartenpflege und Winterdienst werden als eigene Leistungen angeboten.': {
            "en": 'Garden care and winter service are quoted as services of their own.',
            "tr": 'Bahçe bakımı ve kış hizmeti ayrı hizmetler olarak teklif edilir.',
            "es": 'La jardinería y el servicio invernal se presupuestan como servicios propios.'},
        'Gerüst oder Hubsteiger werden nach Besichtigung gesondert angeboten.': {
            "en": 'Scaffolding or a lift platform is quoted separately after a site visit.',
            "tr": 'İskele veya platform yerinde incelemeden sonra ayrıca teklif edilir.',
            "es": 'El andamio o la plataforma elevadora se presupuestan aparte tras una visita.'},
        'Halten Sie bis zum Termin Abstand zum Nest und lassen Sie Fenster in der Nähe geschlossen.': {
            "en": 'Until the appointment, keep away from the nest and keep nearby windows closed.',
            "tr": 'Randevuya kadar yuvadan uzak durun ve yakındaki pencereleri kapalı tutun.',
            "es": 'Hasta la cita, manténgase lejos del nido y deje cerradas las ventanas cercanas.'},
        'Ob für ein Hornissennest eine behördliche Genehmigung nötig ist, ist vorab bei der zuständigen Behörde zu klären.': {
            "en": 'Whether a hornet nest needs official permission has to be checked with the responsible authority beforehand.',
            "tr": 'Bir büyük eşek arısı yuvası için resmi izin gerekip gerekmediği önceden yetkili makamla netleştirilmelidir.',
            "es": 'Si un nido de avispones requiere autorización oficial debe aclararse antes con la autoridad competente.'},
        'Reinigungsmittel und Geräte stellt der Haushalt, wenn nicht anders vereinbart.': {
            "en": 'Cleaning products and equipment are provided by the household unless agreed otherwise.',
            "tr": 'Aksi kararlaştırılmadıkça temizlik malzemeleri ve aletleri ev sahibi sağlar.',
            "es": 'Los productos y útiles de limpieza los pone el hogar, salvo acuerdo distinto.'},
        'Wäsche und Trocknung erfolgen in der Werkstatt; den Liefertermin nennt der Betrieb bei der Abholung.': {
            "en": 'Washing and drying are done in the workshop; the firm gives the delivery date at collection.',
            "tr": 'Yıkama ve kurutma atölyede yapılır; teslim tarihini firma alım sırasında bildirir.',
            "es": 'El lavado y el secado se hacen en el taller; la empresa indica la fecha de entrega al recoger.'},
        'Das Klavier zieht mit dem übrigen Hausrat um.': {
            "en": 'The piano moves with the rest of the household goods.',
            "tr": 'Piyano diğer ev eşyalarıyla birlikte taşınır.',
            "es": 'El piano se muda con el resto del mobiliario.'},
        'Die Treppenhausreinigung im selben Vertrag.': {
            "en": 'Staircase cleaning in the same contract.',
            "tr": 'Merdiven boşluğu temizliği aynı sözleşmede.',
            "es": 'La limpieza de la escalera en el mismo contrato.'},
        'Ein Klavier transportiert ein Fachbetrieb.': {
            "en": 'A piano is moved by a specialist firm.',
            "tr": 'Piyanoyu uzman bir firma taşır.',
            "es": 'Un piano lo transporta una empresa especializada.'},
        'Kontrollgänge und Betreuung als Monatspauschale.': {
            "en": 'Inspection rounds and care as a monthly flat rate.',
            "tr": 'Aylık sabit ücretle kontrol turları ve bakım.',
            "es": 'Inspecciones y atención como tarifa fija mensual.'},
        'Möbel, die nicht gleich mit einziehen, einlagern.': {
            "en": 'Store furniture that is not moving in straight away.',
            "tr": 'Hemen taşınmayacak mobilyaları depolayın.',
            "es": 'Guardar los muebles que no entran enseguida en la vivienda nueva.'},
        'Nach dem Räumen die Wohnung reinigen lassen.': {
            "en": 'Have the flat cleaned after clearing.',
            "tr": 'Boşaltmadan sonra daireyi temizletin.',
            "es": 'Encargar la limpieza de la vivienda tras vaciarla.'},
        'Rasenpflege der Außenanlagen.': {
            "en": 'Lawn care for the grounds.',
            "tr": 'Dış alanların çim bakımı.',
            "es": 'Cuidado del césped de las zonas exteriores.'},
        'Teppiche gleich mitwaschen lassen.': {
            "en": 'Have the rugs washed at the same time.',
            "tr": 'Halıları da aynı anda yıkatın.',
            "es": 'Encargar a la vez el lavado de las alfombras.'},
        'Winterdienst für Gehwege und Zufahrt.': {
            "en": 'Winter service for footpaths and driveway.',
            "tr": 'Yaya yolları ve giriş yolu için kış hizmeti.',
            "es": 'Servicio invernal para aceras y acceso.'},
    },
}
for _name, _rows in _SERVICE_WAVE_E_P14.items():
    _table = globals()[_name]
    assert not set(_rows) & set(_table), "Wave E P14 row duplicates an existing row"
    _table.update(_rows)
# ── end Wave E P14-data-service ──


# ── Wave E merge: the picker labels of the three trades it offers
# (estimator.TRADE_LABELS). 'Gerüst' is translated already (QUESTIONS). ──
_MERGE_WAVE_E_TRADES: dict[str, dict[str, dict[str, str]]] = {
    "QUESTIONS": {
        'Wie viele Quadratmeter Fassade sollen eingerüstet werden?': {
            "en": 'How many square metres of façade need scaffolding?',
            "tr": 'Cephenin kaç metrekaresine iskele kurulsun?',
            "es": '¿Cuántos metros cuadrados de fachada hay que andamiar?'},
        'Wie lange wird das Gerüst gebraucht?': {
            "en": 'How long is the scaffolding needed?',
            "tr": 'İskele ne kadar süre gerekli?',
            "es": '¿Cuánto tiempo se necesita el andamio?'},
        'Braucht das Gerüst ein Netz oder eine Plane?': {
            "en": 'Does the scaffolding need a net or a sheet?',
            "tr": 'İskeleye ağ veya branda gerekli mi?',
            "es": '¿Necesita el andamio una red o una lona?'},
        'Wie groß soll die Anlage werden (kWp)?': {
            "en": 'How large should the system be (kWp)?',
            "tr": 'Sistem ne kadar büyük olsun (kWp)?',
            "es": '¿De qué tamaño debe ser la instalación (kWp)?'},
        'Womit ist das Dach gedeckt?': {
            "en": 'What is the roof covered with?',
            "tr": 'Çatı neyle kaplı?',
            "es": '¿Con qué está cubierto el tejado?'},
        'Soll ein Batteriespeicher dazu? Wenn ja, wie groß (kWh, 0 = ohne)?': {
            "en": 'Should a battery be added? If so, how large (kWh, 0 = none)?',
            "tr": 'Batarya eklensin mi? Eklenecekse ne büyüklükte (kWh, 0 = yok)?',
            "es": '¿Se añade una batería? Si es así, ¿de qué tamaño (kWh, 0 = ninguna)?'},
        'Muss der Zählerschrank erneuert werden?': {
            "en": 'Does the meter cabinet need replacing?',
            "tr": 'Sayaç panosunun yenilenmesi gerekiyor mu?',
            "es": '¿Hay que renovar el armario de contadores?'},
        'Geht es um einen Schaden oder um mehrere bzw. das ganze Gebäude?': {
            "en": 'Is it about one defect, or several or the whole building?',
            "tr": 'Tek bir hasar mı, yoksa birkaç hasar ya da binanın tamamı mı söz konusu?',
            "es": '¿Se trata de un daño o de varios, o de todo el edificio?'},
        'Für wie viele Gebäude oder Wohnungen?': {
            "en": 'For how many buildings or flats?',
            "tr": 'Kaç bina veya daire için?',
            "es": '¿Para cuántos edificios o viviendas?'},
        'Die Fassade, die eingerüstet werden soll, ganz im Bild': {
            "en": 'The whole façade to be scaffolded, in one shot',
            "tr": 'İskele kurulacak cephenin tamamı, tek karede',
            "es": 'Toda la fachada que se va a andamiar, en una foto'},
        'Den Boden vor der Fassade (Zufahrt, Garten oder Gehweg)': {
            "en": 'The ground in front of the façade (driveway, garden or pavement)',
            "tr": 'Cephenin önündeki zemin (giriş yolu, bahçe veya kaldırım)',
            "es": 'El suelo delante de la fachada (acceso, jardín o acera)'},
        'Die Dachfläche, auf die die Module sollen': {
            "en": 'The roof area where the modules should go',
            "tr": 'Modüllerin konulacağı çatı yüzeyi',
            "es": 'La superficie del tejado donde irán los módulos'},
        'Den Schaden aus der Nähe': {
            "en": 'The damage close up',
            "tr": 'Hasar yakından',
            "es": 'El daño de cerca'},
        'Den Raum oder die Fassade mit dem Schaden im Überblick': {
            "en": 'The room or façade with the damage, as an overview',
            "tr": 'Hasarlı oda veya cephe, genel görünüm',
            "es": 'La habitación o la fachada con el daño, vista general'},
    },
    "ESTIMATE_STRINGS": {
        'Photovoltaik': {"en": 'Solar PV', "tr": 'Güneş enerjisi (PV)', "es": 'Fotovoltaica'},
        'Gutachter': {"en": 'Surveyors', "tr": 'Bilirkişi', "es": 'Peritos'},
    },
}
for _name, _rows in _MERGE_WAVE_E_TRADES.items():
    _table = globals()[_name]
    assert not set(_rows) & set(_table), "Wave E merge row duplicates an existing row"
    _table.update(_rows)
# ── end Wave E merge ──


# ── Maler audit ──────────────────────────────────────────────────────────
# The strings of tools/catalogue/audit_maler.py and of the corrected Maler jobs,
# added after every other block.
_AUDIT_MALER: dict[str, dict] = {
    "JOB_TITLES": {
        "Fensterläden streichen": {
            "en": "Painting shutters",
            "tr": "Panjur kanatlarını boyama",
            "es": "Pintar contraventanas"},
        "Fliesen lackieren": {
            "en": "Painting tiles with tile lacquer",
            "tr": "Fayans boyama",
            "es": "Pintar azulejos"},
        "Haustür oder Wohnungstür lackieren": {
            "en": "Lacquering an entrance or flat door",
            "tr": "Dış kapı veya daire kapısı lakeleme",
            "es": "Lacar puerta de entrada o del piso"},
        "Holzdecke oder Paneele streichen": {
            "en": "Painting a wooden ceiling or panelling",
            "tr": "Ahşap tavan veya lambri boyama",
            "es": "Pintar techo de madera o paneles"},
        "Holzstiege lackieren": {
            "en": "Lacquering wooden stairs",
            "tr": "Ahşap merdiven lakeleme",
            "es": "Lacar escalera de madera"},
        "Holztreppe lackieren": {
            "en": "Lacquering wooden stairs",
            "tr": "Ahşap merdiven lakeleme",
            "es": "Lacar escalera de madera"},
        "Klimaplatten innen anbringen (Kalziumsilikat)": {
            "en": "Fitting climate boards indoors (calcium silicate)",
            "tr": "İç mekâna klima plakası (kalsiyum silikat) montajı",
            "es": "Colocar placas climáticas interiores (silicato cálcico)"},
        "Küchenfronten oder Möbel lackieren": {
            "en": "Lacquering kitchen fronts or furniture",
            "tr": "Mutfak kapakları veya mobilya lakeleme",
            "es": "Lacar frentes de cocina o muebles"},
        "Malerarbeiten nach Stunden (Regie)": {
            "en": "Painting work by the hour",
            "tr": "Saat ücretiyle boya işi",
            "es": "Trabajos de pintura por horas"},
        "Stuckleisten montieren": {
            "en": "Fitting cornice mouldings",
            "tr": "Kartonpiyer montajı",
            "es": "Montar molduras decorativas"},
        "Wasserfleck oder Wandschaden ausbessern": {
            "en": "Repairing a water stain or wall damage",
            "tr": "Su lekesi veya duvar hasarı onarımı",
            "es": "Reparar mancha de agua o daño en la pared"},
    },
    "QUESTIONS": {
        "Alter Anstrich": {
            "en": "Old coating",
            "tr": "Eski boya",
            "es": "Pintura antigua"},
        "Anstrich": {
            "en": "Finish",
            "tr": "Boya türü",
            "es": "Acabado"},
        "Anzahl Ecken": {
            "en": "Number of corners",
            "tr": "Köşe sayısı",
            "es": "Número de esquinas"},
        "Anzahl Flügel": {
            "en": "Number of shutter leaves",
            "tr": "Kanat sayısı",
            "es": "Número de hojas"},
        "Anzahl Schadstellen": {
            "en": "Number of damaged spots",
            "tr": "Hasarlı yer sayısı",
            "es": "Número de zonas dañadas"},
        "Arbeitshöhe": {
            "en": "Working height",
            "tr": "Çalışma yüksekliği",
            "es": "Altura de trabajo"},
        "Brandschutztür": {
            "en": "Fire door",
            "tr": "Yangın kapısı",
            "es": "Puerta cortafuegos"},
        "Farbe und Material": {
            "en": "Paint and materials",
            "tr": "Boya ve malzeme",
            "es": "Pintura y material"},
        "Farbton und Hersteller bekannt": {
            "en": "Colour and maker known",
            "tr": "Renk tonu ve üretici biliniyor",
            "es": "Se conocen el tono y el fabricante"},
        "Fensterlaibungen mitdämmen": {
            "en": "Insulate window reveals too",
            "tr": "Pencere yanlarını da yalıt",
            "es": "Aislar también los derrames de ventana"},
        "Fliesenfläche": {
            "en": "Tiled area",
            "tr": "Fayans alanı",
            "es": "Superficie de azulejos"},
        "Fronten mit Rahmen oder Profil": {
            "en": "Fronts with frame or profile",
            "tr": "Çerçeveli veya profilli kapaklar",
            "es": "Frentes con marco o relieve"},
        "Frontfläche (eine Seite)": {
            "en": "Front area (one side)",
            "tr": "Kapak alanı (tek yüz)",
            "es": "Superficie de frentes (una cara)"},
        "Ganze Wand oder Decke mitstreichen": {
            "en": "Also paint the whole wall or ceiling",
            "tr": "Tüm duvarı veya tavanı da boya",
            "es": "Pintar también toda la pared o el techo"},
        "Geländer aus": {
            "en": "Banister made of",
            "tr": "Korkuluk malzemesi",
            "es": "Barandilla de"},
        "Geländer mitlackieren": {
            "en": "Lacquer the banister too",
            "tr": "Korkuluğu da lakele",
            "es": "Lacar también la barandilla"},
        "Geschätzte Arbeitszeit": {
            "en": "Estimated working time",
            "tr": "Tahmini çalışma süresi",
            "es": "Tiempo de trabajo estimado"},
        "Glaseinsatz abkleben": {
            "en": "Mask the glass panel",
            "tr": "Cam bölümü bantlama",
            "es": "Proteger el vidrio con cinta"},
        "Größe je Stelle": {
            "en": "Size of each spot",
            "tr": "Her yerin boyutu",
            "es": "Tamaño de cada zona"},
        "Holzfläche": {
            "en": "Wood area",
            "tr": "Ahşap alanı",
            "es": "Superficie de madera"},
        "Leisten nach der Montage streichen": {
            "en": "Paint the mouldings after fitting",
            "tr": "Montajdan sonra çıtaları boya",
            "es": "Pintar las molduras tras el montaje"},
        "Leisten stellt der Auftraggeber": {
            "en": "Customer supplies the mouldings",
            "tr": "Çıtaları müşteri sağlar",
            "es": "El cliente aporta las molduras"},
        "Läden können abgenommen werden": {
            "en": "Shutters can be taken off",
            "tr": "Kanatlar sökülebilir",
            "es": "Las contraventanas se pueden quitar"},
        "Mit Lichtkanal (LED-Profil)": {
            "en": "With light channel (LED profile)",
            "tr": "Işık kanallı (LED profil)",
            "es": "Con canal de luz (perfil LED)"},
        "Neue Griffe montieren": {
            "en": "Fit new handles",
            "tr": "Yeni kulp takma",
            "es": "Montar tiradores nuevos"},
        "Oberfläche jetzt": {
            "en": "Surface now",
            "tr": "Şu anki yüzey",
            "es": "Superficie actual"},
        "Plattenstärke": {
            "en": "Board thickness",
            "tr": "Plaka kalınlığı",
            "es": "Grosor de la placa"},
        "Rosetten": {
            "en": "Ceiling roses",
            "tr": "Tavan göbekleri",
            "es": "Rosetones"},
        "Rutschhemmung gewünscht": {
            "en": "Anti-slip wanted",
            "tr": "Kaymazlık isteniyor",
            "es": "Se desea antideslizante"},
        "Schaden wird der Versicherung gemeldet": {
            "en": "Damage is reported to the insurer",
            "tr": "Hasar sigortaya bildiriliyor",
            "es": "El daño se comunica al seguro"},
        "Schimmel an der Wand": {
            "en": "Mould on the wall",
            "tr": "Duvarda küf",
            "es": "Moho en la pared"},
        "Sitzen die Fliesen fest?": {
            "en": "Are the tiles firmly fixed?",
            "tr": "Fayanslar sağlam mı?",
            "es": "¿Están firmes los azulejos?"},
        "Tiefe Nuten oder Kassetten": {
            "en": "Deep grooves or coffers",
            "tr": "Derin oluklar veya kasetler",
            "es": "Ranuras profundas o casetones"},
        "Ursache behoben und Stelle trocken": {
            "en": "Cause fixed and spot dry",
            "tr": "Neden giderildi ve yer kuru",
            "es": "Causa resuelta y zona seca"},
        "Ursache der Feuchte geklärt": {
            "en": "Cause of the damp is known",
            "tr": "Nemin nedeni belli",
            "es": "Causa de la humedad aclarada"},
        "Von dunkel auf hell (ein Anstrich mehr)": {
            "en": "From dark to light (one more coat)",
            "tr": "Koyudan açığa (bir kat fazla)",
            "es": "De oscuro a claro (una mano más)"},
        "Was ist zu tun?": {
            "en": "What needs doing?",
            "tr": "Ne yapılacak?",
            "es": "¿Qué hay que hacer?"},
        "Welche Flächen?": {
            "en": "Which surfaces?",
            "tr": "Hangi yüzeyler?",
            "es": "¿Qué superficies?"},
        "Welche Seiten?": {
            "en": "Which sides?",
            "tr": "Hangi yüzler?",
            "es": "¿Qué caras?"},
        "Welche Tür?": {
            "en": "Which door?",
            "tr": "Hangi kapı?",
            "es": "¿Qué puerta?"},
        "Wer arbeitet?": {
            "en": "Who is working?",
            "tr": "Kim çalışıyor?",
            "es": "¿Quién trabaja?"},
        "Wie soll es werden?": {
            "en": "What should it look like?",
            "tr": "Nasıl olsun?",
            "es": "¿Cómo debe quedar?"},
        "Wie wird lackiert?": {
            "en": "How is it lacquered?",
            "tr": "Nasıl lakelenecek?",
            "es": "¿Cómo se laca?"},
        "Wo ist der Schaden?": {
            "en": "Where is the damage?",
            "tr": "Hasar nerede?",
            "es": "¿Dónde está el daño?"},
        "Wo sind die Fliesen?": {
            "en": "Where are the tiles?",
            "tr": "Fayanslar nerede?",
            "es": "¿Dónde están los azulejos?"},
        "Wohnung ist gemietet": {
            "en": "The flat is rented",
            "tr": "Daire kiralık",
            "es": "La vivienda es de alquiler"},
        "Woraus ist die Tür?": {
            "en": "What is the door made of?",
            "tr": "Kapı neden yapılmış?",
            "es": "¿De qué es la puerta?"},
        "Aus welchem Material sollen die Leisten sein?": {
            "en": "Which material should the mouldings be?",
            "tr": "Çıtalar hangi malzemeden olsun?",
            "es": "¿De qué material deben ser las molduras?"},
        "Die Außenwand mit Fenster und Ecken": {
            "en": "The outside wall with window and corners",
            "tr": "Pencere ve köşeleriyle dış duvar",
            "es": "La pared exterior con ventana y esquinas"},
        "Die Küche oder das Möbel im Ganzen": {
            "en": "The whole kitchen or piece of furniture",
            "tr": "Mutfağın veya mobilyanın tamamı",
            "es": "La cocina o el mueble entero"},
        "Die Treppe von unten und von oben": {
            "en": "The stairs from below and above",
            "tr": "Merdiven alttan ve üstten",
            "es": "La escalera desde abajo y desde arriba"},
        "Die ganze Wand oder Decke mit der Stelle": {
            "en": "The whole wall or ceiling with the spot",
            "tr": "Hasarlı yerle birlikte tüm duvar veya tavan",
            "es": "Toda la pared o el techo con la zona"},
        "Eine Ecke zwischen Wand und Decke": {
            "en": "A corner between wall and ceiling",
            "tr": "Duvar ile tavan arasında bir köşe",
            "es": "Una esquina entre pared y techo"},
        "Eine Front aus der Nähe": {
            "en": "One front close up",
            "tr": "Bir kapak yakından",
            "es": "Un frente de cerca"},
        "Einen Fensterladen aus der Nähe": {
            "en": "One shutter close up",
            "tr": "Bir kanat yakından",
            "es": "Una contraventana de cerca"},
        "Hält der alte Anstrich noch?": {
            "en": "Is the old coating still holding?",
            "tr": "Eski boya hâlâ tutuyor mu?",
            "es": "¿Aguanta todavía la pintura antigua?"},
        "Ist Schimmel an der Wand?": {
            "en": "Is there mould on the wall?",
            "tr": "Duvarda küf var mı?",
            "es": "¿Hay moho en la pared?"},
        "Ist es an der Wand oder an der Decke?": {
            "en": "Is it on the wall or the ceiling?",
            "tr": "Duvarda mı, tavanda mı?",
            "es": "¿Está en la pared o en el techo?"},
        "Sitzen alle Fliesen fest?": {
            "en": "Are all tiles firmly fixed?",
            "tr": "Tüm fayanslar sağlam mı?",
            "es": "¿Están firmes todos los azulejos?"},
        "Sollen auch die Innenseiten lackiert werden?": {
            "en": "Should the insides be lacquered too?",
            "tr": "İç yüzler de lakelensin mi?",
            "es": "¿Se lacan también las caras interiores?"},
        "Sollen die Leisten auch gestrichen werden?": {
            "en": "Should the mouldings be painted too?",
            "tr": "Çıtalar da boyansın mı?",
            "es": "¿Se pintan también las molduras?"},
        "Was ist beschädigt?": {
            "en": "What is damaged?",
            "tr": "Ne hasar gördü?",
            "es": "¿Qué está dañado?"},
        "Was ist jetzt auf der Wand?": {
            "en": "What is on the wall now?",
            "tr": "Duvarda şu an ne var?",
            "es": "¿Qué hay ahora en la pared?"},
        "Welche Form hat die Treppe?": {
            "en": "What shape are the stairs?",
            "tr": "Merdivenin şekli nasıl?",
            "es": "¿Qué forma tiene la escalera?"},
        "Welche Seiten sollen lackiert werden?": {
            "en": "Which sides should be lacquered?",
            "tr": "Hangi yüzler lakelensin?",
            "es": "¿Qué caras hay que lacar?"},
        "Welche Tür ist es?": {
            "en": "Which door is it?",
            "tr": "Hangi kapı?",
            "es": "¿Qué puerta es?"},
        "Wer besorgt Farbe und Material?": {
            "en": "Who gets the paint and materials?",
            "tr": "Boya ve malzemeyi kim alacak?",
            "es": "¿Quién trae la pintura y el material?"},
        "Wie groß ist die größte Stelle?": {
            "en": "How big is the largest spot?",
            "tr": "En büyük yer ne kadar?",
            "es": "¿Qué tamaño tiene la zona más grande?"},
        "Wie hoch ist die Arbeit?": {
            "en": "How high up is the work?",
            "tr": "İş ne kadar yüksekte?",
            "es": "¿A qué altura es el trabajo?"},
        "Wie ist das Holz jetzt behandelt?": {
            "en": "How is the wood finished now?",
            "tr": "Ahşap şu an nasıl işlenmiş?",
            "es": "¿Cómo está tratada ahora la madera?"},
        "Wie ist die Oberfläche jetzt?": {
            "en": "What is the surface like now?",
            "tr": "Yüzey şu an nasıl?",
            "es": "¿Cómo es ahora la superficie?"},
        "Wie sehen die Läden aus?": {
            "en": "What do the shutters look like?",
            "tr": "Kanatlar nasıl görünüyor?",
            "es": "¿Cómo son las contraventanas?"},
        "Wie soll es aussehen?": {
            "en": "What should it look like?",
            "tr": "Nasıl görünsün?",
            "es": "¿Qué aspecto debe tener?"},
        "Wie viele Flügel sind es? Bitte jeden einzeln zählen.": {
            "en": "How many leaves are there? Please count each one.",
            "tr": "Kaç kanat var? Lütfen her birini tek tek sayın.",
            "es": "¿Cuántas hojas son? Cuente cada una por separado."},
        "Wie viele Laufmeter Leisten sind es ungefähr?": {
            "en": "Roughly how many metres of moulding?",
            "tr": "Yaklaşık kaç metre çıta?",
            "es": "¿Cuántos metros de moldura son aproximadamente?"},
        "Wie viele Meter Geländer sollen mitlackiert werden?": {
            "en": "How many metres of banister should be lacquered too?",
            "tr": "Kaç metre korkuluk da lakelensin?",
            "es": "¿Cuántos metros de barandilla hay que lacar también?"},
        "Wie viele Quadratmeter Holz sind es ungefähr?": {
            "en": "Roughly how many square metres of wood?",
            "tr": "Yaklaşık kaç metrekare ahşap?",
            "es": "¿Cuántos metros cuadrados de madera son aproximadamente?"},
        "Wie viele Quadratmeter Türen und Schubladen sind es ungefähr?": {
            "en": "Roughly how many square metres of doors and drawers?",
            "tr": "Yaklaşık kaç metrekare kapak ve çekmece?",
            "es": "¿Cuántos metros cuadrados de puertas y cajones son aproximadamente?"},
        "Wie viele Stellen sind es?": {
            "en": "How many spots are there?",
            "tr": "Kaç yer var?",
            "es": "¿Cuántas zonas son?"},
        "Wie viele Stunden schätzen Sie?": {
            "en": "How many hours do you expect?",
            "tr": "Kaç saat tahmin ediyorsunuz?",
            "es": "¿Cuántas horas calcula?"},
    },
    "OPTIONS": {
        "25 mm": {
            "en": "25 mm",
            "tr": "25 mm",
            "es": "25 mm"},
        "30 mm": {
            "en": "30 mm",
            "tr": "30 mm",
            "es": "30 mm"},
        "50 mm": {
            "en": "50 mm",
            "tr": "50 mm",
            "es": "50 mm"},
        "2K-Fliesenlack": {
            "en": "Two-part tile lacquer",
            "tr": "İki bileşenli fayans boyası",
            "es": "Esmalte para azulejos de 2 componentes"},
        "Abgeplatzter Putz": {
            "en": "Plaster that has come off",
            "tr": "Dökülmüş sıva",
            "es": "Revoque desprendido"},
        "Alle fest": {
            "en": "All firm",
            "tr": "Hepsi sağlam",
            "es": "Todos firmes"},
        "Anschleifen und deckend lackieren": {
            "en": "Key and lacquer opaque",
            "tr": "Hafif zımpara ve örtücü lake",
            "es": "Lijar ligeramente y lacar opaco"},
        "Außen und innen": {
            "en": "Outside and inside",
            "tr": "Dış ve iç",
            "es": "Exterior e interior"},
        "Beide Seiten": {
            "en": "Both sides",
            "tr": "Her iki yüz",
            "es": "Ambas caras"},
        "Bis 0,1 m² (etwa ein Blatt Papier)": {
            "en": "Up to 0.1 m² (about a sheet of paper)",
            "tr": "0,1 m²'ye kadar (bir kâğıt kadar)",
            "es": "Hasta 0,1 m² (como una hoja de papel)"},
        "Bis 0,5 m²": {
            "en": "Up to 0.5 m²",
            "tr": "0,5 m²'ye kadar",
            "es": "Hasta 0,5 m²"},
        "Bis 1 m²": {
            "en": "Up to 1 m²",
            "tr": "1 m²'ye kadar",
            "es": "Hasta 1 m²"},
        "Blättert ab": {
            "en": "Flaking",
            "tr": "Kabarıyor",
            "es": "Se descascarilla"},
        "Blättert ab, muss herunter": {
            "en": "Flaking, has to come off",
            "tr": "Kabarıyor, sökülmeli",
            "es": "Se descascarilla, hay que quitarla"},
        "Bringt der Betrieb mit, nach Verbrauch": {
            "en": "Brought by the business, billed by use",
            "tr": "Firma getirir, kullanıma göre",
            "es": "Lo trae la empresa, según consumo"},
        "Decke": {
            "en": "Ceiling",
            "tr": "Tavan",
            "es": "Techo"},
        "Deckend lackiert": {
            "en": "Opaque lacquer",
            "tr": "Örtücü lake",
            "es": "Lacado opaco"},
        "Deckend, in Farbe": {
            "en": "Opaque, in colour",
            "tr": "Örtücü, renkli",
            "es": "Opaco, en color"},
        "Deckend, zum Beispiel weiß": {
            "en": "Opaque, for example white",
            "tr": "Örtücü, örneğin beyaz",
            "es": "Opaco, por ejemplo blanco"},
        "Der Betrieb": {
            "en": "The business",
            "tr": "Firma",
            "es": "La empresa"},
        "Dübellöcher": {
            "en": "Screw holes",
            "tr": "Dübel delikleri",
            "es": "Agujeros de tacos"},
        "Dübellöcher (bis etwa 10 Löcher je Stelle)": {
            "en": "Screw holes (up to about 10 per spot)",
            "tr": "Dübel delikleri (yer başına yaklaşık 10 deliğe kadar)",
            "es": "Agujeros de tacos (hasta unos 10 por zona)"},
        "Ein Facharbeiter": {
            "en": "One skilled worker",
            "tr": "Bir usta",
            "es": "Un oficial"},
        "Einige lose oder gerissen": {
            "en": "Some loose or cracked",
            "tr": "Bazıları gevşek veya çatlak",
            "es": "Algunos sueltos o agrietados"},
        "Facharbeiter mit Helfer": {
            "en": "Skilled worker with helper",
            "tr": "Usta ve yardımcı",
            "es": "Oficial con ayudante"},
        "Fest": {
            "en": "Firm",
            "tr": "Sağlam",
            "es": "Firme"},
        "Folie oder Kunststoff": {
            "en": "Foil or plastic",
            "tr": "Folyo veya plastik",
            "es": "Lámina o plástico"},
        "Für ein Fenster": {
            "en": "For a window",
            "tr": "Pencere için",
            "es": "Para una ventana"},
        "Für eine Balkon- oder Terrassentür": {
            "en": "For a balcony or terrace door",
            "tr": "Balkon veya teras kapısı için",
            "es": "Para una puerta de balcón o terraza"},
        "Ganz abschleifen und klar lackieren": {
            "en": "Sand fully and clear-lacquer",
            "tr": "Tam zımpara ve şeffaf vernik",
            "es": "Lijar por completo y barnizar"},
        "Gespritzt, in der Werkstatt": {
            "en": "Sprayed, in the workshop",
            "tr": "Püskürtme, atölyede",
            "es": "A pistola, en el taller"},
        "Gespritzt, vor Ort": {
            "en": "Sprayed, on site",
            "tr": "Püskürtme, yerinde",
            "es": "A pistola, en obra"},
        "Gewachst oder geölt": {
            "en": "Waxed or oiled",
            "tr": "Cilalı veya yağlı",
            "es": "Encerado o aceitado"},
        "Gips": {
            "en": "Plaster",
            "tr": "Alçı",
            "es": "Yeso"},
        "Glatt oder mit Brettern": {
            "en": "Plain or boarded",
            "tr": "Düz veya tahtalı",
            "es": "Lisa o de tablas"},
        "Hartschaum (PU)": {
            "en": "Rigid foam (PU)",
            "tr": "Sert köpük (PU)",
            "es": "Espuma rígida (PU)"},
        "Haustür im Freien": {
            "en": "Front door, outdoors",
            "tr": "Açık havadaki dış kapı",
            "es": "Puerta de entrada exterior"},
        "Holz mit geraden Stäben": {
            "en": "Wood with straight bars",
            "tr": "Düz çubuklu ahşap",
            "es": "Madera con barrotes rectos"},
        "Holz oder Furnier": {
            "en": "Wood or veneer",
            "tr": "Ahşap veya kaplama",
            "es": "Madera o chapa"},
        "Holz, gedrechselt oder verziert": {
            "en": "Wood, turned or ornate",
            "tr": "Torna işi veya süslü ahşap",
            "es": "Madera torneada o decorada"},
        "Ich selbst": {
            "en": "I do",
            "tr": "Ben",
            "es": "Yo mismo"},
        "In der Dusche": {
            "en": "In the shower",
            "tr": "Duşta",
            "es": "En la ducha"},
        "Kreidefarbe mit Versiegelung": {
            "en": "Chalk paint with sealer",
            "tr": "Koruyuculu tebeşir boyası",
            "es": "Pintura a la tiza con sellado"},
        "Lasiert oder lackiert": {
            "en": "Stained or lacquered",
            "tr": "Lazürlü veya lakeli",
            "es": "Con lasur o lacado"},
        "Lasiert, Maserung bleibt sichtbar": {
            "en": "Stained, grain stays visible",
            "tr": "Lazürlü, damar görünür",
            "es": "Con lasur, veta visible"},
        "Lasur, Maserung sichtbar": {
            "en": "Stain, grain visible",
            "tr": "Lazür, damar görünür",
            "es": "Lasur, veta visible"},
        "Loch oder Schlitz": {
            "en": "Hole or slot",
            "tr": "Delik veya kanal",
            "es": "Agujero o roza"},
        "Metall": {
            "en": "Metal",
            "tr": "Metal",
            "es": "Metal"},
        "Mit Lamellen": {
            "en": "With slats",
            "tr": "Panjur çıtalı",
            "es": "Con lamas"},
        "Mit Rolle und Pinsel vor Ort": {
            "en": "By roller and brush on site",
            "tr": "Yerinde rulo ve fırçayla",
            "es": "Con rodillo y brocha en obra"},
        "Mit Silikatfarbe gestrichen": {
            "en": "Painted with silicate paint",
            "tr": "Silikat boyayla boyanmış",
            "es": "Pintado con pintura al silicato"},
        "Muss ganz herunter": {
            "en": "Has to come off completely",
            "tr": "Tamamen sökülmeli",
            "es": "Hay que quitarla del todo"},
        "Nur Trittstufen": {
            "en": "Treads only",
            "tr": "Yalnızca basamak üstleri",
            "es": "Solo huellas"},
        "Nur gespachtelt": {
            "en": "Skimmed only",
            "tr": "Yalnızca macunlu",
            "es": "Solo emplastecido"},
        "Putz, fest": {
            "en": "Plaster, sound",
            "tr": "Sağlam sıva",
            "es": "Revoque firme"},
        "Roh": {
            "en": "Bare",
            "tr": "Ham",
            "es": "Sin tratar"},
        "Stellt der Auftraggeber": {
            "en": "Supplied by the customer",
            "tr": "Müşteri sağlar",
            "es": "Lo aporta el cliente"},
        "Styropor": {
            "en": "Polystyrene",
            "tr": "Strafor",
            "es": "Poliestireno"},
        "Tapete oder Dispersionsfarbe": {
            "en": "Wallpaper or emulsion paint",
            "tr": "Duvar kâğıdı veya plastik boya",
            "es": "Papel pintado o pintura plástica"},
        "Tritt- und Setzstufen": {
            "en": "Treads and risers",
            "tr": "Basamak ve rıhtlar",
            "es": "Huellas y contrahuellas"},
        "Wand im Bad": {
            "en": "Bathroom wall",
            "tr": "Banyo duvarı",
            "es": "Pared del baño"},
        "Wand in der Küche": {
            "en": "Kitchen wall",
            "tr": "Mutfak duvarı",
            "es": "Pared de la cocina"},
        "Wasserfleck": {
            "en": "Water stain",
            "tr": "Su lekesi",
            "es": "Mancha de agua"},
        "Wohnungstür innen im Haus": {
            "en": "Flat door inside the building",
            "tr": "Bina içindeki daire kapısı",
            "es": "Puerta del piso, dentro del edificio"},
    },
    "QUOTE_LINES": {
        "Abdecken und abkleben": {
            "en": "Covering and masking",
            "tr": "Örtme ve bantlama",
            "es": "Cubrir y encintar"},
        "Alten Anstrich abschleifen": {
            "en": "Sanding off the old coating",
            "tr": "Eski boyayı zımparalama",
            "es": "Lijar la pintura antigua"},
        "Alten Anstrich entfernen": {
            "en": "Removing the old coating",
            "tr": "Eski boyayı sökme",
            "es": "Quitar la pintura antigua"},
        "Anzeichnen und Untergrund reinigen": {
            "en": "Marking out and cleaning the surface",
            "tr": "İşaretleme ve yüzey temizliği",
            "es": "Marcar y limpiar la base"},
        "Beschläge abnehmen und wieder montieren": {
            "en": "Removing and refitting the fittings",
            "tr": "Aksamı sökme ve geri takma",
            "es": "Desmontar y volver a montar los herrajes"},
        "Boden und Umgebung abdecken": {
            "en": "Covering floor and surroundings",
            "tr": "Zemin ve çevreyi örtme",
            "es": "Cubrir suelo y alrededores"},
        "Dickschichtlasur oder deckende Holzfarbe": {
            "en": "Thick-film stain or opaque wood paint",
            "tr": "Kalın katman lazür veya örtücü ahşap boyası",
            "es": "Lasur de capa gruesa o pintura opaca para madera"},
        "Dritter Anstrich": {
            "en": "Third coat",
            "tr": "Üçüncü kat boya",
            "es": "Tercera mano"},
        "Ecke auf Gehrung schneiden": {
            "en": "Mitring a corner",
            "tr": "Köşeyi gönyeli kesme",
            "es": "Cortar la esquina a inglete"},
        "Einmal Hartöl auftragen": {
            "en": "Applying one coat of hard oil",
            "tr": "Tek kat sert yağ uygulama",
            "es": "Aplicar una mano de aceite duro"},
        "Einmal streichen": {
            "en": "Painting one coat",
            "tr": "Tek kat boyama",
            "es": "Pintar una mano"},
        "Entfetten und anschleifen": {
            "en": "Degreasing and keying",
            "tr": "Yağdan arındırma ve zımpara",
            "es": "Desengrasar y lijar"},
        "Facharbeiter, Arbeitszeit": {
            "en": "Skilled worker, working time",
            "tr": "Usta, çalışma süresi",
            "es": "Oficial, tiempo de trabajo"},
        "Feuchtigkeitssperre (Epoxidgrund, zusätzlicher Auftrag)": {
            "en": "Damp barrier (epoxy primer, extra coat)",
            "tr": "Nem bariyeri (epoksi astar, ek kat)",
            "es": "Barrera de humedad (imprimación epoxi, mano adicional)"},
        "Fensterladen aushängen und wieder einhängen": {
            "en": "Taking the shutter off and hanging it back",
            "tr": "Kanadı sökme ve geri takma",
            "es": "Descolgar y volver a colgar la contraventana"},
        "Fronten aushängen und wieder einhängen": {
            "en": "Taking fronts off and hanging them back",
            "tr": "Kapakları sökme ve geri takma",
            "es": "Descolgar y volver a colgar los frentes"},
        "Fronten in die Werkstatt und zurück bringen": {
            "en": "Taking fronts to the workshop and back",
            "tr": "Kapakları atölyeye götürüp getirme",
            "es": "Llevar los frentes al taller y traerlos"},
        "Ganze Fläche zweimal streichen": {
            "en": "Painting the whole surface twice",
            "tr": "Tüm yüzeyi iki kat boyama",
            "es": "Pintar toda la superficie dos manos"},
        "Geländer schleifen und zweimal lackieren": {
            "en": "Sanding the banister and lacquering twice",
            "tr": "Korkuluğu zımparalama ve iki kat lakeleme",
            "es": "Lijar la barandilla y lacar dos manos"},
        "Gerüstmiete 6 Wochen": {
            "en": "Scaffold hire, 6 weeks",
            "tr": "İskele kirası, 6 hafta",
            "es": "Alquiler de andamio, 6 semanas"},
        "Gerüstmiete 8 Wochen": {
            "en": "Scaffold hire, 8 weeks",
            "tr": "İskele kirası, 8 hafta",
            "es": "Alquiler de andamio, 8 semanas"},
        "Gerüstmiete 12 Wochen": {
            "en": "Scaffold hire, 12 weeks",
            "tr": "İskele kirası, 12 hafta",
            "es": "Alquiler de andamio, 12 semanas"},
        "Gipsleiste und Ansetzgips": {
            "en": "Plaster moulding and bonding plaster",
            "tr": "Alçı çıta ve yapıştırma alçısı",
            "es": "Moldura de yeso y yeso de agarre"},
        "Glasfasertapete ansetzen und tapezieren": {
            "en": "Hanging glass-fibre wallcovering",
            "tr": "Cam elyaf duvar kaplaması uygulama",
            "es": "Colocar revestimiento de fibra de vidrio"},
        "Glasfasertapete, Kleber und Farbe": {
            "en": "Glass-fibre wallcovering, adhesive and paint",
            "tr": "Cam elyaf kaplama, yapıştırıcı ve boya",
            "es": "Revestimiento de fibra de vidrio, cola y pintura"},
        "Graffiti-Entferner auftragen und einwirken lassen": {
            "en": "Applying graffiti remover and letting it work",
            "tr": "Grafiti sökücü sürme ve bekletme",
            "es": "Aplicar quitagrafitis y dejar actuar"},
        "Griff montieren": {
            "en": "Fitting a handle",
            "tr": "Kulp takma",
            "es": "Montar tirador"},
        "Grundierung, Lack und Verbrauchsmaterial": {
            "en": "Primer, lacquer and consumables",
            "tr": "Astar, lake ve sarf malzemesi",
            "es": "Imprimación, esmalte y consumibles"},
        "Haftgrund auftragen": {
            "en": "Applying bonding primer",
            "tr": "Yapışma astarı sürme",
            "es": "Aplicar imprimación de adherencia"},
        "Haftgrund und 2K-Fliesenlack": {
            "en": "Bonding primer and two-part tile lacquer",
            "tr": "Yapışma astarı ve iki bileşenli fayans boyası",
            "es": "Imprimación de adherencia y esmalte de 2 componentes"},
        "Haftgrund und Möbellack": {
            "en": "Bonding primer and furniture lacquer",
            "tr": "Yapışma astarı ve mobilya lakesi",
            "es": "Imprimación de adherencia y laca para muebles"},
        "Haftgrund, Kreidefarbe und Versiegelung": {
            "en": "Bonding primer, chalk paint and sealer",
            "tr": "Yapışma astarı, tebeşir boyası ve koruyucu",
            "es": "Imprimación, pintura a la tiza y sellado"},
        "Heizkörperlack und Verbrauchsmaterial": {
            "en": "Radiator lacquer and consumables",
            "tr": "Radyatör lakesi ve sarf malzemesi",
            "es": "Esmalte para radiadores y consumibles"},
        "Helfer, Arbeitszeit": {
            "en": "Helper, working time",
            "tr": "Yardımcı, çalışma süresi",
            "es": "Ayudante, tiempo de trabajo"},
        "Holzgrund und Lasur": {
            "en": "Wood primer and stain",
            "tr": "Ahşap astarı ve lazür",
            "es": "Fondo para madera y lasur"},
        "Isoliergrund auftragen": {
            "en": "Applying stain-blocking primer",
            "tr": "İzolasyon astarı sürme",
            "es": "Aplicar imprimación aislante"},
        "Isoliergrund gegen Flecken auftragen": {
            "en": "Applying primer that blocks stains",
            "tr": "Lekeye karşı izolasyon astarı sürme",
            "es": "Aplicar imprimación tapamanchas"},
        "Kalkspachtel mit Gewebe auftragen": {
            "en": "Applying lime filler with mesh",
            "tr": "Fileli kireç macunu uygulama",
            "es": "Aplicar enlucido de cal con malla"},
        "Kalziumsilikatplatte, Kleber und Spachtel": {
            "en": "Calcium silicate board, adhesive and filler",
            "tr": "Kalsiyum silikat plaka, yapıştırıcı ve macun",
            "es": "Placa de silicato cálcico, adhesivo y enlucido"},
        "Kleber und Acryl": {
            "en": "Adhesive and acrylic sealant",
            "tr": "Yapıştırıcı ve akrilik",
            "es": "Adhesivo y acrílico"},
        "Kreidefarbe und Versiegelung auftragen": {
            "en": "Applying chalk paint and sealer",
            "tr": "Tebeşir boyası ve koruyucu uygulama",
            "es": "Aplicar pintura a la tiza y sellado"},
        "Lack und Verbrauchsmaterial": {
            "en": "Lacquer and consumables",
            "tr": "Lake ve sarf malzemesi",
            "es": "Esmalte y consumibles"},
        "Lack, Dichtstoff und Verbrauchsmaterial": {
            "en": "Lacquer, sealant and consumables",
            "tr": "Lake, dolgu ve sarf malzemesi",
            "es": "Esmalte, sellador y consumibles"},
        "Laibungsplatte zuschneiden und kleben": {
            "en": "Cutting and fixing the reveal board",
            "tr": "Pencere yanı plakasını kesme ve yapıştırma",
            "es": "Cortar y pegar la placa del derrame"},
        "Leisten zweimal streichen": {
            "en": "Painting the mouldings twice",
            "tr": "Çıtaları iki kat boyama",
            "es": "Pintar las molduras dos manos"},
        "Lose Teile entfernen": {
            "en": "Removing loose parts",
            "tr": "Gevşek kısımları alma",
            "es": "Retirar partes sueltas"},
        "Losen Altanstrich entfernen": {
            "en": "Removing loose old paint",
            "tr": "Kabaran eski boyayı sökme",
            "es": "Quitar la pintura antigua suelta"},
        "Losen Altlack und Rost abstoßen": {
            "en": "Scraping off loose old lacquer and rust",
            "tr": "Gevşek eski lake ve pası kazıma",
            "es": "Rascar esmalte suelto y óxido"},
        "PU-Leiste und Kleber": {
            "en": "PU moulding and adhesive",
            "tr": "PU çıta ve yapıştırıcı",
            "es": "Moldura de PU y adhesivo"},
        "Platten zuschneiden und vollflächig kleben": {
            "en": "Cutting boards and bonding them over the full surface",
            "tr": "Plakaları kesme ve tam yüzey yapıştırma",
            "es": "Cortar placas y pegarlas en toda la superficie"},
        "Profil mit Lichtkanal, Aufpreis": {
            "en": "Profile with light channel, surcharge",
            "tr": "Işık kanallı profil, fiyat farkı",
            "es": "Perfil con canal de luz, suplemento"},
        "Raufaser-Vlies ansetzen und tapezieren": {
            "en": "Hanging non-woven woodchip wallpaper",
            "tr": "Elyaf tabanlı rauhfaser duvar kâğıdı uygulama",
            "es": "Colocar papel rugoso no tejido"},
        "Raufaser-Vlies, Kleister und Farbe": {
            "en": "Non-woven woodchip wallpaper, paste and paint",
            "tr": "Elyaf tabanlı rauhfaser, tutkal ve boya",
            "es": "Papel rugoso no tejido, cola y pintura"},
        "Reinigen und schleifen": {
            "en": "Cleaning and sanding",
            "tr": "Temizleme ve zımparalama",
            "es": "Limpiar y lijar"},
        "Reinigen, Heißwasser oder Dampf": {
            "en": "Cleaning, hot water or steam",
            "tr": "Temizlik, sıcak su veya buhar",
            "es": "Limpieza con agua caliente o vapor"},
        "Reinigen, Hochdruck": {
            "en": "Cleaning, high pressure",
            "tr": "Temizlik, yüksek basınç",
            "es": "Limpieza a alta presión"},
        "Reiniger": {
            "en": "Cleaner",
            "tr": "Temizleyici",
            "es": "Limpiador"},
        "Reiniger und Graffiti-Entferner": {
            "en": "Cleaner and graffiti remover",
            "tr": "Temizleyici ve grafiti sökücü",
            "es": "Limpiador y quitagrafitis"},
        "Rosette liefern und montieren": {
            "en": "Supplying and fitting a ceiling rose",
            "tr": "Tavan göbeği temini ve montajı",
            "es": "Suministrar y montar rosetón"},
        "Rutschhemmenden Zusatz einarbeiten": {
            "en": "Working in an anti-slip additive",
            "tr": "Kaymaz katkı ekleme",
            "es": "Incorporar aditivo antideslizante"},
        "Silikonfuge entfernen und neu ziehen": {
            "en": "Removing and renewing the silicone joint",
            "tr": "Silikon derzi sökme ve yenileme",
            "es": "Retirar y renovar la junta de silicona"},
        "Spachtel, Grund und Farbe": {
            "en": "Filler, primer and paint",
            "tr": "Macun, astar ve boya",
            "es": "Masilla, imprimación y pintura"},
        "Spritzbereich einrichten und abdichten": {
            "en": "Setting up and sealing the spray area",
            "tr": "Püskürtme alanını hazırlama ve kapatma",
            "es": "Preparar y sellar la zona de pistola"},
        "Stelle zweimal streichen": {
            "en": "Painting the spot twice",
            "tr": "Yeri iki kat boyama",
            "es": "Pintar la zona dos manos"},
        "Stufe reinigen und anschleifen": {
            "en": "Cleaning and keying the step",
            "tr": "Basamağı temizleme ve hafif zımpara",
            "es": "Limpiar y lijar ligeramente el peldaño"},
        "Styroporleiste und Kleber": {
            "en": "Polystyrene moulding and adhesive",
            "tr": "Strafor çıta ve yapıştırıcı",
            "es": "Moldura de poliestireno y adhesivo"},
        "Stöße und Fugen füllen": {
            "en": "Filling butt joints and gaps",
            "tr": "Ek yerleri ve derzleri doldurma",
            "es": "Rellenar uniones y juntas"},
        "Tapete oder Farbe entfernen": {
            "en": "Removing wallpaper or paint",
            "tr": "Duvar kâğıdı veya boyayı sökme",
            "es": "Quitar papel o pintura"},
        "Untergrund reinigen und ausgleichen": {
            "en": "Cleaning and levelling the surface",
            "tr": "Yüzeyi temizleme ve düzeltme",
            "es": "Limpiar y nivelar la base"},
        "Zuschneiden und ansetzen": {
            "en": "Cutting and bonding in plaster",
            "tr": "Kesme ve alçıyla yerleştirme",
            "es": "Cortar y fijar con yeso"},
        "Zuschneiden und kleben": {
            "en": "Cutting and gluing",
            "tr": "Kesme ve yapıştırma",
            "es": "Cortar y pegar"},
        "Zweimal deckend lackieren": {
            "en": "Two coats of opaque lacquer",
            "tr": "İki kat örtücü lake",
            "es": "Lacar opaco dos manos"},
        "Zweimal lackieren, gespritzt": {
            "en": "Two coats of lacquer, sprayed",
            "tr": "İki kat lake, püskürtme",
            "es": "Lacar dos manos a pistola"},
        "Zweimal mit Silikatfarbe streichen": {
            "en": "Two coats of silicate paint",
            "tr": "İki kat silikat boya",
            "es": "Pintar dos manos con pintura al silicato"},
        "Zweimal mit Treppenlack lackieren": {
            "en": "Two coats of stair lacquer",
            "tr": "İki kat merdiven verniği",
            "es": "Barnizar dos manos con barniz para escaleras"},
        "Putz ergänzen": {
            "en": "Making good the plaster",
            "tr": "Sıvayı tamamlama",
            "es": "Reponer el revoque"},
        "Zweimal spachteln und schleifen": {
            "en": "Filling and sanding twice",
            "tr": "İki kez macun ve zımpara",
            "es": "Emplastecer y lijar dos veces"},
        "Zweimal streichen": {
            "en": "Painting two coats",
            "tr": "İki kat boyama",
            "es": "Pintar dos manos"},
    },
    "NOTES": {
        "Angebot gilt für einen trockenen, festen Boden. Große Ausbrüche und breite Risse werden gesondert angeboten.": {
            "en": "The quote is for a dry, sound floor. Large breakouts and wide cracks are quoted separately.",
            "tr": "Teklif kuru ve sağlam zemin için geçerlidir. Büyük kopmalar ve geniş çatlaklar ayrıca teklif edilir.",
            "es": "La oferta vale para un suelo seco y firme. Los desconchones grandes y las grietas anchas se ofertan aparte."},
        "Anstriche auf Holz im Freien müssen regelmäßig erneuert werden: Dünnschichtlasur etwa alle 2 bis 4 Jahre, Dickschichtlasur etwa alle 4 bis 6 Jahre, je nach Ausrichtung.": {
            "en": "Coatings on outdoor wood need regular renewal: thin-film stain about every 2 to 4 years, thick-film stain about every 4 to 6 years, depending on exposure.",
            "tr": "Açık havadaki ahşabın boyası düzenli yenilenmelidir: ince katman lazür yaklaşık 2-4 yılda bir, kalın katman lazür yaklaşık 4-6 yılda bir, cepheye göre.",
            "es": "La madera exterior debe repintarse con regularidad: lasur de capa fina cada 2 a 4 años, de capa gruesa cada 4 a 6 años, según la orientación."},
        "Auf Böden und in der Dusche nutzt sich lackierte Fliese schneller ab als glasierte. Kratzer und Ablösungen durch Nutzung oder stehendes Wasser sind dort auf Dauer nicht zu vermeiden.": {
            "en": "On floors and in the shower, lacquered tiles wear faster than glazed ones. Scratches and peeling from use or standing water cannot be avoided there in the long run.",
            "tr": "Zeminde ve duşta boyalı fayans, sırlı fayanstan daha çabuk aşınır. Kullanım veya duran su kaynaklı çizik ve soyulmalar orada uzun vadede önlenemez.",
            "es": "En suelos y en la ducha, el azulejo pintado se desgasta antes que el esmaltado. A la larga no se pueden evitar allí arañazos y desprendimientos por el uso o el agua estancada."},
        "Auf Klimaplatten gehört nur diffusionsoffene Farbe wie Silikat- oder Kalkfarbe. Dispersionsfarbe, Tapete und dicht gestellte Möbel heben die Wirkung auf.": {
            "en": "Only breathable paint such as silicate or lime paint belongs on climate boards. Emulsion paint, wallpaper and furniture pushed up close cancel the effect.",
            "tr": "Klima plakalarına yalnızca silikat veya kireç boyası gibi nefes alan boya sürülmelidir. Plastik boya, duvar kâğıdı ve bitişik mobilya etkisini yok eder.",
            "es": "Sobre las placas climáticas solo va pintura transpirable, como la de silicato o cal. La pintura plástica, el papel pintado y los muebles pegados anulan el efecto."},
        "Auf dieser Oberfläche haftet Lack nicht von selbst. Vor Beginn wird eine Probefläche angelegt; haftet sie nicht, wird die Ausführung neu besprochen.": {
            "en": "Lacquer does not simply hold on this surface. A test patch is made before starting; if it does not hold, the method is discussed again.",
            "tr": "Lake bu yüzeye kendiliğinden tutunmaz. Başlamadan önce deneme yapılır; tutmazsa uygulama yeniden konuşulur.",
            "es": "En esta superficie el esmalte no se adhiere por sí solo. Antes de empezar se hace una prueba; si no agarra, se replantea la ejecución."},
        "Beschläge, Glas und Dichtungen werden abgeklebt, nicht demontiert.": {
            "en": "Fittings, glass and seals are masked, not removed.",
            "tr": "Aksam, cam ve contalar sökülmez, bantlanır.",
            "es": "Herrajes, vidrio y juntas se protegen con cinta, no se desmontan."},
        "Das Fassadengerüst ist im Preis enthalten: An- und Abtransport, Auf- und Abbau und die Standzeit laut Position „Gerüstmiete“.": {
            "en": "The façade scaffold is included in the price: transport, erection and dismantling, and the hire period stated in the scaffold hire item.",
            "tr": "Cephe iskelesi fiyata dahildir: nakliye, kurulum ve söküm ile iskele kirası kaleminde yazan süre.",
            "es": "El andamio de fachada está incluido en el precio: transporte, montaje y desmontaje, y el plazo indicado en la partida de alquiler."},
        "Der Anstrich nach dem Spachteln ist nicht enthalten und wird gesondert angeboten.": {
            "en": "Painting after the filling is not included and is quoted separately.",
            "tr": "Macundan sonraki boya dahil değildir ve ayrıca teklif edilir.",
            "es": "La pintura tras el emplastecido no está incluida y se oferta aparte."},
        "Der Lack ist nach dem Trocknen benutzbar, aber erst nach einigen Wochen voll belastbar. Bis dahin nur feucht und ohne Scheuermittel reinigen.": {
            "en": "Once dry the lacquer can be used, but it reaches full strength only after some weeks. Until then clean with a damp cloth and no abrasives.",
            "tr": "Lake kuruyunca kullanılabilir, ancak tam dayanımına birkaç hafta sonra ulaşır. O zamana kadar yalnızca nemli bezle, aşındırıcı kullanmadan temizleyin.",
            "es": "Una vez seco, el lacado se puede usar, pero alcanza su resistencia total tras unas semanas. Hasta entonces, limpiar solo con paño húmedo y sin abrasivos."},
        "Der Nachweis des Wärme- und Feuchteschutzes für die Außenwand ist nicht enthalten.": {
            "en": "The thermal and moisture calculation for the outside wall is not included.",
            "tr": "Dış duvar için ısı ve nem koruma hesabı dahil değildir.",
            "es": "El cálculo térmico y de humedad de la pared exterior no está incluido."},
        "Der Schimmel muss entfernt sein, bevor Platten an die Wand kommen. Die Schimmelsanierung ist nicht enthalten und wird gesondert angeboten.": {
            "en": "The mould has to be removed before boards go on the wall. Mould remediation is not included and is quoted separately.",
            "tr": "Plakalar takılmadan önce küf temizlenmiş olmalıdır. Küf temizliği dahil değildir ve ayrıca teklif edilir.",
            "es": "El moho debe estar eliminado antes de colocar las placas. El saneamiento de moho no está incluido y se oferta aparte."},
        "Der vorhandene Farbton wird nach Augenmaß oder Messung nachgestellt. Eine leichte Abweichung ist möglich.": {
            "en": "The existing colour is matched by eye or by measurement. A slight difference is possible.",
            "tr": "Mevcut renk gözle veya ölçümle eşleştirilir. Hafif bir fark olabilir.",
            "es": "El tono existente se iguala a ojo o por medición. Es posible una ligera diferencia."},
        "Die Feuchtigkeitssperre ist enthalten. Sie hält Feuchte unter der Beschichtung zurück, beseitigt aber nicht die Ursache; diese ist gesondert zu klären.": {
            "en": "The damp barrier is included. It holds moisture back under the coating but does not remove the cause, which must be clarified separately.",
            "tr": "Nem bariyeri dahildir. Nemi kaplamanın altında tutar ama nedenini gidermez; neden ayrıca araştırılmalıdır.",
            "es": "La barrera de humedad está incluida. Retiene la humedad bajo el revestimiento, pero no elimina la causa, que debe aclararse aparte."},
        "Die Leisten stellt der Auftraggeber. Etwa 10 % Verschnitt sind einzuplanen; für Menge und Maßhaltigkeit wird nicht gehaftet.": {
            "en": "The customer supplies the mouldings. Allow about 10 % for offcuts; no liability for quantity and accuracy of size.",
            "tr": "Çıtaları müşteri sağlar. Yaklaşık %10 fire hesaba katılmalıdır; miktar ve ölçü doğruluğu için sorumluluk alınmaz.",
            "es": "Las molduras las aporta el cliente. Conviene prever un 10 % de merma; no se responde de la cantidad ni de la exactitud de medidas."},
        "Die Schadstellen werden vor Beginn und nach Abschluss fotografiert. Die Zusage der Versicherung holt der Auftraggeber vorher ein.": {
            "en": "The damaged spots are photographed before and after the work. The customer obtains the insurer's approval beforehand.",
            "tr": "Hasarlı yerler işten önce ve sonra fotoğraflanır. Sigortanın onayını müşteri önceden alır.",
            "es": "Las zonas dañadas se fotografían antes y después del trabajo. El cliente obtiene antes la conformidad del seguro."},
        "Die Treppe ist während Anstrich und Trocknung nicht begehbar. Auf Wunsch wird jede zweite Stufe lackiert; der Zusatzaufwand wird gesondert angeboten.": {
            "en": "The stairs cannot be used while being coated and drying. On request every second step is done at a time; the extra work is quoted separately.",
            "tr": "Merdiven, uygulama ve kuruma sırasında kullanılamaz. İstenirse her seferinde bir atlayarak yapılır; ek iş ayrıca teklif edilir.",
            "es": "La escalera no se puede usar durante el lacado y el secado. Si se desea, se hace un peldaño sí y otro no; el trabajo adicional se oferta aparte."},
        "Die Tür muss während Anstrich und Trocknung mehrere Stunden offen stehen. Der Auftraggeber sorgt für die Aufsicht.": {
            "en": "The door has to stay open for several hours while being coated and drying. The customer makes sure someone is there.",
            "tr": "Kapı, uygulama ve kuruma sırasında birkaç saat açık kalmalıdır. Başında birinin durmasını müşteri sağlar.",
            "es": "La puerta debe quedar abierta varias horas durante el lacado y el secado. El cliente se encarga de la vigilancia."},
        "Die Ursache eines durchgehenden Risses ist vor der Sanierung fachlich zu klären. Diese Klärung ist nicht enthalten; arbeitet der Bauteil weiter, kann der Riss wiederkommen.": {
            "en": "The cause of a crack that runs right through must be clarified by a specialist before the repair. This is not included; if the structure keeps moving, the crack can come back.",
            "tr": "Boydan boya giden bir çatlağın nedeni onarımdan önce uzmanca belirlenmelidir. Bu dahil değildir; yapı hareket etmeye devam ederse çatlak geri gelebilir.",
            "es": "La causa de una grieta pasante debe aclararla un especialista antes de la reparación. No está incluido; si el elemento sigue moviéndose, la grieta puede volver."},
        "Die Ursache eines durchgehenden Risses ist vor der Sanierung fachlich zu klären. Diese Klärung ist nicht enthalten; arbeitet das Bauteil weiter, kann der Riss wiederkommen.": {
            "en": "The cause of a crack that runs right through must be clarified by a specialist before the repair. This is not included; if the structure keeps moving, the crack can come back.",
            "tr": "Boydan boya giden bir çatlağın nedeni onarımdan önce uzmanca belirlenmelidir. Bu dahil değildir; yapı hareket etmeye devam ederse çatlak geri gelebilir.",
            "es": "La causa de una grieta pasante debe aclararla un especialista antes de la reparación. No está incluido; si el elemento sigue moviéndose, la grieta puede volver."},
        "Die Wasserursache muss vor Beginn behoben und die Stelle trocken sein. Leckortung und Trocknung sind nicht enthalten; sonst kommt der Fleck wieder.": {
            "en": "The source of the water must be fixed and the spot dry before work starts, or the stain will come back. Leak detection and drying are not included.",
            "tr": "Başlamadan önce suyun nedeni giderilmiş ve yer kurumuş olmalıdır, yoksa leke geri gelir. Kaçak tespiti ve kurutma dahil değildir.",
            "es": "Antes de empezar, la causa del agua debe estar resuelta y la zona seca; si no, la mancha vuelve. La localización de fugas y el secado no están incluidos."},
        "Dieses Angebot rechnet ohne Gerüst. Sind Flächen von der Leiter nicht sicher erreichbar, etwa ab dem dritten Geschoss, ist ein Gerüst nötig; es wird dann gesondert angeboten.": {
            "en": "This quote is calculated without scaffolding. If areas cannot be reached safely from a ladder, for example from the third storey up, a scaffold is needed and is then quoted separately.",
            "tr": "Bu teklif iskelesiz hesaplanmıştır. Üçüncü kattan itibaren olduğu gibi merdivenle güvenle ulaşılamayan yerler varsa iskele gerekir ve ayrıca teklif edilir.",
            "es": "Esta oferta se calcula sin andamio. Si hay zonas a las que no se llega con seguridad desde la escalera, por ejemplo a partir de la tercera planta, hace falta un andamio, que se oferta aparte."},
        "Eine Brandschutztür darf nur nach Angabe des Herstellers beschichtet werden. Die Angaben zur Tür (Typenschild) legt der Auftraggeber vor Beginn vor.": {
            "en": "A fire door may only be coated as its manufacturer specifies. The customer provides the door's details (type plate) before work starts.",
            "tr": "Yangın kapısı yalnızca üreticinin talimatına göre boyanabilir. Kapının bilgilerini (tip etiketi) müşteri işten önce sunar.",
            "es": "Una puerta cortafuegos solo puede pintarse según las indicaciones del fabricante. El cliente aporta los datos de la puerta (placa) antes de empezar."},
        "Farbe und Material stellt der Auftraggeber. Für Eignung und Menge beigestellter Ware wird nicht gehaftet.": {
            "en": "The customer supplies paint and materials. No liability for the suitability and quantity of goods supplied.",
            "tr": "Boya ve malzemeyi müşteri sağlar. Sağlanan ürünün uygunluğu ve miktarı için sorumluluk alınmaz.",
            "es": "La pintura y el material los aporta el cliente. No se responde de la idoneidad ni de la cantidad del material aportado."},
        "Farbe und Material werden nach tatsächlichem Verbrauch zusätzlich abgerechnet.": {
            "en": "Paint and materials are billed in addition, by actual use.",
            "tr": "Boya ve malzeme, gerçek kullanıma göre ayrıca faturalandırılır.",
            "es": "La pintura y el material se facturan aparte según el consumo real."},
        "Fensterläden, die hängen bleiben, werden nur an den zugänglichen Flächen gestrichen. Die Flächen hinter Bändern und Wandhaltern bleiben unbehandelt.": {
            "en": "Shutters left in place are painted only where they can be reached. The areas behind hinges and wall catches stay untreated.",
            "tr": "Yerinde kalan kanatlar yalnızca ulaşılabilen yüzeylerinden boyanır. Menteşe ve duvar tutucularının arkası işlenmez.",
            "es": "Las contraventanas que quedan colgadas se pintan solo en las caras accesibles. Las zonas tras bisagras y sujeciones quedan sin tratar."},
        "Fliesenlack härtet über mehrere Tage aus. Bis zur Freigabe laut Herstellerangabe bleiben die Flächen trocken und unbelastet.": {
            "en": "Tile lacquer cures over several days. Until the manufacturer's stated time has passed, the surfaces stay dry and unused.",
            "tr": "Fayans boyası birkaç günde sertleşir. Üreticinin belirttiği süre dolana kadar yüzeyler kuru kalmalı ve kullanılmamalıdır.",
            "es": "El esmalte para azulejos endurece durante varios días. Hasta el plazo indicado por el fabricante, las superficies deben quedar secas y sin uso."},
        "Geölte Terrassendielen im Freien brauchen etwa alle 1 bis 2 Jahre eine neue Ölschicht.": {
            "en": "Oiled outdoor decking needs a fresh coat of oil about every 1 to 2 years.",
            "tr": "Açık havadaki yağlı teras tahtaları yaklaşık 1-2 yılda bir yeniden yağlanmalıdır.",
            "es": "Las tarimas exteriores aceitadas necesitan una nueva capa de aceite cada 1 o 2 años."},
        "Gipsleisten sind schwer und werden angesetzt oder gedübelt. Der Preis gilt vorbehaltlich einer Besichtigung der Decke.": {
            "en": "Plaster mouldings are heavy and are bonded or screwed on. The price is subject to an inspection of the ceiling.",
            "tr": "Alçı çıtalar ağırdır, alçıyla veya dübelle sabitlenir. Fiyat, tavanın yerinde incelenmesine bağlıdır.",
            "es": "Las molduras de yeso pesan y se fijan con yeso o tacos. El precio queda sujeto a una visita para ver el techo."},
        "Gipsputz ist für den mineralischen Kleber nicht immer geeignet. Ob er grundiert oder entfernt werden muss, zeigt die Besichtigung; die Mehrarbeit wird gesondert angeboten.": {
            "en": "Gypsum plaster does not always suit the mineral adhesive. The site visit shows whether it has to be primed or removed; the extra work is quoted separately.",
            "tr": "Alçı sıva mineral yapıştırıcıya her zaman uygun değildir. Astarlanması mı sökülmesi mi gerektiğini yerinde inceleme gösterir; ek iş ayrıca teklif edilir.",
            "es": "El enlucido de yeso no siempre es apto para el adhesivo mineral. La visita muestra si hay que imprimarlo o quitarlo; el trabajo adicional se oferta aparte."},
        "Holz kann Harz und Farbstoffe abgeben. Der Isoliergrund hält sie zurück; an Ästen kann trotzdem eine leichte Verfärbung durchkommen.": {
            "en": "Wood can release resin and colourants. The stain-blocking primer holds them back; a slight discolouration can still show at knots.",
            "tr": "Ahşap reçine ve renk maddesi salabilir. İzolasyon astarı bunları tutar; budaklarda yine de hafif renk değişimi görülebilir.",
            "es": "La madera puede soltar resina y colorantes. La imprimación aislante los retiene; aun así puede aparecer una ligera mancha en los nudos."},
        "In einer Mietwohnung holt der Auftraggeber die Zustimmung des Vermieters vor Beginn ein.": {
            "en": "In a rented flat the customer obtains the landlord's consent before work starts.",
            "tr": "Kiralık dairede ev sahibinin onayını işten önce müşteri alır.",
            "es": "En una vivienda de alquiler, el cliente obtiene el consentimiento del propietario antes de empezar."},
        "Klimaplatten helfen gegen Kondenswasser, nicht gegen Wasser aus Leitungen, Dach oder Erdreich. Die Ursache der Feuchte ist vor Beginn zu klären; die Klärung ist nicht enthalten.": {
            "en": "Climate boards help against condensation, not against water from pipes, the roof or the ground. The cause of the damp must be clarified before work starts; that is not included.",
            "tr": "Klima plakaları yoğuşmaya karşı yardımcı olur; boru, çatı veya zeminden gelen suya karşı değil. Nemin nedeni işten önce belirlenmelidir; bu dahil değildir.",
            "es": "Las placas climáticas ayudan contra la condensación, no contra el agua de tuberías, tejado o terreno. La causa de la humedad debe aclararse antes de empezar; no está incluido."},
        "LED-Bänder, Netzteil und Anschluss sind nicht enthalten. Den Anschluss macht eine Elektrofachkraft.": {
            "en": "LED strips, power supply and connection are not included. An electrician makes the connection.",
            "tr": "LED şeritler, güç kaynağı ve bağlantı dahil değildir. Bağlantıyı elektrikçi yapar.",
            "es": "Las tiras LED, la fuente y la conexión no están incluidas. La conexión la hace un electricista."},
        "Lose oder gerissene Fliesen müssen vor dem Lackieren befestigt oder ersetzt werden. Das ist nicht enthalten und wird gesondert angeboten.": {
            "en": "Loose or cracked tiles have to be fixed or replaced before lacquering. This is not included and is quoted separately.",
            "tr": "Gevşek veya çatlak fayanslar boyamadan önce sabitlenmeli veya değiştirilmelidir. Bu dahil değildir ve ayrıca teklif edilir.",
            "es": "Los azulejos sueltos o agrietados deben fijarse o sustituirse antes de pintar. No está incluido y se oferta aparte."},
        "Loser Altlack und loser Rost werden entfernt. Eine Entrostung bis auf das blanke Metall, etwa durch Strahlen, ist nicht enthalten und wird nach Besichtigung angeboten.": {
            "en": "Loose old lacquer and loose rust are removed. Derusting to bare metal, for example by blasting, is not included and is quoted after a site visit.",
            "tr": "Gevşek eski lake ve gevşek pas temizlenir. Kumlama gibi yöntemlerle çıplak metale kadar pas sökme dahil değildir ve yerinde inceleme sonrası teklif edilir.",
            "es": "Se retiran el esmalte suelto y el óxido suelto. El desoxidado hasta el metal desnudo, por ejemplo con chorro, no está incluido y se oferta tras una visita."},
        "Morsche Teile werden nicht ersetzt; ihr Austausch wird gesondert angeboten.": {
            "en": "Rotten parts are not replaced; replacing them is quoted separately.",
            "tr": "Çürük parçalar değiştirilmez; değişimi ayrıca teklif edilir.",
            "es": "Las partes podridas no se sustituyen; su cambio se oferta aparte."},
        "Reinigen und Anschleifen des vergrauten Holzes ist enthalten. Morsche Teile werden nicht ersetzt; ihr Austausch wird gesondert angeboten.": {
            "en": "Cleaning and sanding the greyed wood is included. Rotten parts are not replaced; replacing them is quoted separately.",
            "tr": "Grileşmiş ahşabın temizlenmesi ve zımparası dahildir. Çürük parçalar değiştirilmez; değişimi ayrıca teklif edilir.",
            "es": "La limpieza y el lijado de la madera agrisada están incluidos. Las partes podridas no se sustituyen; su cambio se oferta aparte."},
        "Verrücken und Abdecken der Möbel im Raum ist im Preis berücksichtigt. Kleinteile und Wertsachen räumt der Auftraggeber vorher weg.": {
            "en": "Moving and covering the furniture in the room is covered by the price. The customer clears away small items and valuables beforehand.",
            "tr": "Odadaki mobilyanın çekilmesi ve örtülmesi fiyata dahildir. Küçük eşya ve değerli eşyaları müşteri önceden kaldırır.",
            "es": "Mover y cubrir los muebles de la habitación está incluido en el precio. El cliente retira antes los objetos pequeños y de valor."},
        "Wird nur die Stelle gestrichen, kann sie sich je nach Alter der Farbe und Lichteinfall leicht abzeichnen. Ein gleichmäßiges Bild gibt nur der Anstrich der ganzen Fläche.": {
            "en": "If only the spot is painted, it may show slightly depending on the age of the paint and the light. Only painting the whole surface gives an even look.",
            "tr": "Yalnızca hasarlı yer boyanırsa, boyanın yaşına ve ışığa göre hafifçe belli olabilir. Eşit görünüm ancak tüm yüzey boyanınca elde edilir.",
            "es": "Si solo se pinta la zona, puede notarse un poco según la antigüedad de la pintura y la luz. Solo pintar toda la superficie da un aspecto uniforme."},
        "Das Streichen nach dem Spachteln ist nicht im Preis.": {
            "en": "Painting after the filling is not in the price.",
            "tr": "Macundan sonraki boya fiyata dahil değildir.",
            "es": "Pintar tras el emplastecido no está en el precio."},
        "Möbel verrücken und abdecken ist im Preis. Kleinteile und Wertsachen räumen Sie bitte vorher weg.": {
            "en": "Moving and covering furniture is in the price. Please clear away small items and valuables beforehand.",
            "tr": "Mobilyayı çekmek ve örtmek fiyata dahildir. Lütfen küçük eşya ve değerli eşyaları önceden kaldırın.",
            "es": "Mover y cubrir los muebles está en el precio. Retire antes los objetos pequeños y de valor, por favor."},
    },
    "ESTIMATE_STRINGS": {
        "Den Fliesenspiegel in der Küche gleich mit lackieren.": {
            "en": "Have the kitchen splashback tiles lacquered at the same time.",
            "tr": "Mutfak tezgâh arası fayanslarını da aynı anda boyatın.",
            "es": "Pintar a la vez los azulejos de la cocina."},
        "Die Decke nach der Montage streichen.": {
            "en": "Paint the ceiling after the fitting.",
            "tr": "Montajdan sonra tavanı boyama.",
            "es": "Pintar el techo tras el montaje."},
        "Die Wände an der Treppe gleich mit streichen.": {
            "en": "Have the staircase walls painted at the same time.",
            "tr": "Merdiven duvarlarını da aynı anda boyatın.",
            "es": "Pintar a la vez las paredes de la escalera."},
        "Klimaplatten an der kalten Außenwand gegen neuen Schimmel.": {
            "en": "Climate boards on the cold outside wall against new mould.",
            "tr": "Soğuk dış duvara yeni küfe karşı klima plakası.",
            "es": "Placas climáticas en la pared exterior fría contra nuevo moho."},
    },
}
for _name, _rows in _AUDIT_MALER.items():
    _table = globals()[_name]
    assert not set(_rows) & set(_table), "Maler audit row duplicates an existing row"
    _table.update(_rows)
# ── end Maler audit ──


# Every table in this module, in the order a lookup should try them. Split by
# what they describe rather than merged, so a translator can be handed one
# section at a time and so the coverage test can report which part is short.


TABLES: tuple[dict, ...] = (ESTIMATE_STRINGS, NOTES, QUOTE_LINES, OPTIONS, QUESTIONS, AXES, JOB_TITLES)


def translate(text: str, lang: str = "de") -> str:
    """The string in `lang`, or the German it was given.

    Falling back to German is deliberate. A missing translation shows the
    tradesperson a word in the language the product is written in, which is
    recoverable; showing a key, a blank or an English guess is not.
    """
    if not text or lang == "de" or lang not in LANGS:
        return text
    for table in TABLES:
        row = table.get(text)
        if row and row.get(lang):
            return row[lang]
    return text


def translated_keys() -> set[str]:
    """Every German string this module can translate. Used by the audit."""
    return {k for table in TABLES for k in table}
