"""Structured market sources for every job (catalogue Wave D, E17).

Until Wave C a job's `sources` was a list of free-text strings: a domain, a
date in brackets and, sometimes, the figures. Nothing could check them, so a
job could claim "high" on three links that serve no figure (fl-14, mon-17), a
dead page could stay cited for months (int-07), and nobody could tell whether
a band was read off gross or net prices (rates-07).

Each source is now a dict with exactly six keys:

    url      the page, as opened ("https://...")
    figure   the part of the page that prices THIS job, as written there;
             "" when the page gives no figure for it (it is still cited, but
             earns nothing)
    unit     what the figure is per: "m²", "lfm", "Stk", "h", "psch", ...
    as_of    the page's date: "YYYY-MM-DD", "YYYY-MM" or "YYYY"
    vat      "net", "gross" or "unknown" (the page does not say)
    country  "AT", "DE" or "AT+DE"

The figures come from the generator comments and the review files of Waves
A-C (catalogue/*/jobs.md); a page was opened again only to recover a missing
URL. A source whose URL could not be recovered (a search snippet, an
unnamed forum thread) is not carried over; the commit report lists them.

`derived_confidence` is what a job's sources earn per country: "high" for
two or more pages with a figure for that country, "medium" for one, "low" for
none. A job may declare less, never more (export.py fails the build).
`band_meta` says which country's sources back each band, what VAT they quote
and how recent they are (int-08, E18).
"""
import re

VATS = ("net", "gross", "unknown")
COUNTRIES = ("AT", "DE", "AT+DE")
KEYS = ("url", "figure", "unit", "as_of", "vat", "country")
_DATE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")
RANK = {"low": 0, "medium": 1, "high": 2}

# ── Pages ────────────────────────────────────────────────────────────────
# id: (url, as_of, vat, country). The VAT is what the page states for the
# figures cited; "unknown" where it does not say.
PAGES = {
    # Maler (review catalogue/maler/jobs.md S1-S22)
    "daibau_maler": ("https://www.daibau.at/baukostenrechner/maler", "2026-06-08", "unknown", "AT"),
    "profirechner_maler": ("https://profirechner.de/malerarbeiten-kosten-rechner/", "", "unknown", "DE"),
    "ah_maler": ("https://www.aroundhome.de/maler/preise-kosten/", "2026-07-30", "unknown", "DE"),
    "ah_innenanstrich": ("https://www.aroundhome.de/maler/innenanstrich/kosten/", "2026-09", "unknown", "DE"),
    "ah_tapezieren": ("https://www.aroundhome.de/maler/tapezierarbeiten/preise-kosten", "2026-11-09", "unknown", "DE"),
    "ci_hw_tabelle": ("https://www.clean-invoice.com/wissen/allgemein/handwerker-kosten-tabelle", "2026", "net", "DE"),
    "hj_spachteln": ("https://www.hausjournal.net/waende-spachteln-kosten", "2022", "unknown", "DE"),
    "hj_holzfenster": ("https://www.hausjournal.net/holzfenster-streichen-kosten", "2024-07-14", "unknown", "DE"),
    "ah_schimmel": ("https://www.aroundhome.de/maler/was-kostet-eine-schimmelsanierung", "2026-12-04", "unknown", "DE"),
    "rs_schimmel": ("https://www.regionalsuche.at/schimmelbeseitigung-schimmelentfernung-at", "2026", "unknown", "AT"),
    "ah_fassade": ("https://www.aroundhome.de/fassadenanstrich/preise-kosten/", "2026-08-04", "unknown", "DE"),
    "ci_haus_aussen": ("https://www.clean-invoice.com/wissen/allgemein/haus-streichen-aussen-kosten", "2026-03", "unknown", "DE"),
    "hbm_maler": ("https://www.hausbau-magazin.at/malerkosten-oesterreich/", "2026-03-21", "unknown", "AT"),
    "vz_wdvs": ("https://www.verbraucherzentrale.de/wissen/energie/energetische-sanierung/tipps-so-packen-sie-die-waermedaemmung-fuers-eigenheim-richtig-an-40001", "2026-09-28", "unknown", "DE"),
    "ci_bodenbeschichtung": ("https://www.clean-invoice.com/bodenbeschichtung/kosten-und-kalkulation-bodenbeschichtung", "2026-02-11", "unknown", "DE"),
    "tl_innenputz": ("https://trustlocal.de/kosten/stuckateur-kosten/innenputz-kosten", "2026-12-11", "unknown", "DE"),
    "ci_verputzen": ("https://www.clean-invoice.com/wissen/allgemein/wand-verputzen-kosten", "2026-03", "gross", "DE"),
    # Fliesen (review catalogue/fliesen/jobs.md S1-S14)
    "fixbuddy_fl": ("https://www.fixbuddy.at/ratgeber/was-kostet-fliesen-verlegen", "2026-12", "unknown", "AT"),
    "skyline": ("https://skylinebau.com/fliesen-verlegen-wien", "2026-10", "net", "AT"),
    "ci_fliesen": ("https://www.clean-invoice.com/wissen/allgemein/fliesen-verlegen-kosten", "2026-02", "unknown", "DE"),
    "tl_fliesen": ("https://trustlocal.de/kosten/fliesenleger-kosten/", "2026-11", "unknown", "DE"),
    "hj_fliesen_entfernen": ("https://www.hausjournal.net/fliesen-entfernen-kosten", "2022-02", "unknown", "DE"),
    "toom_wandfliesen": ("https://toom.de/service/handwerksservice/baeder/wandfliesen-verlegen/", "2026", "gross", "DE"),
    "hj_treppe_fliesen": ("https://www.hausjournal.net/treppe-fliesen-kosten", "2021-12", "unknown", "DE"),
    "mj_verfugen": ("https://meister-job.de/was-kosten-fliesen-verfugen/", "2026-09-02", "unknown", "DE"),
    "mj_silikon": ("https://meister-job.de/was-kosten-silikonfugen-erneuern/", "2026-09", "gross", "DE"),
    "herold_fliesen": ("https://www.herold.at/blog/fliesenleger-wien/", "2021-06", "unknown", "AT"),
    # Boden (review catalogue/innenausbau/jobs.md S1-S10)
    "hj_teppich_entfernen": ("https://www.hausjournal.net/teppichboden-entfernen-kosten", "2022", "unknown", "DE"),
    "ah_boden": ("https://www.aroundhome.de/bodenverlegung/preise-kosten/", "2026-09-29", "unknown", "DE"),
    "daibau_vinyl": ("https://www.daibau.at/baukostenrechner/vinylbodenbelaege", "2026", "unknown", "AT"),
    "daibau_laminat": ("https://www.daibau.at/baukostenrechner/laminatboden", "2026", "unknown", "AT"),
    "ah_laminat": ("https://www.aroundhome.de/bodenverlegung/laminat-verlegen-kosten/", "2026-12-04", "unknown", "DE"),
    "daibau_parkettverlegung": ("https://www.daibau.at/baukostenrechner/parkettverlegung", "2026", "unknown", "AT"),
    "daibau_parkett": ("https://www.daibau.at/baukostenrechner/parkett", "2026", "unknown", "AT"),
    "ah_parkett": ("https://www.aroundhome.de/bodenverlegung/parkett-verlegen-kosten/", "2026-12-04", "unknown", "DE"),
    "daibau_teppich": ("https://www.daibau.at/baukostenrechner/teppichboden", "2026", "unknown", "AT"),
    # Garten (review catalogue/garten/jobs.md S1-S20)
    "daibau_gartnerei": ("https://www.daibau.at/baukostenrechner/gartnerei", "2026-05-29", "unknown", "AT"),
    "daibau_pflasterung": ("https://www.daibau.at/baukostenrechner/pflasterung", "2026-06-29", "unknown", "AT"),
    "daibau_winterdienst": ("https://www.daibau.at/baukostenrechner/winterdienst", "2026", "unknown", "AT"),
    "daibau_hochbau": ("https://www.daibau.at/baukostenrechner/hochbau", "2026", "unknown", "AT"),
    "daibau_pool": ("https://www.daibau.at/baukostenrechner/schwimmbecken", "2026", "unknown", "AT"),
    "daibau_holzterrasse": ("https://www.daibau.at/baukostenrechner/holzterrassen", "2026", "unknown", "AT"),
    "daibau_zaun": ("https://www.daibau.at/baukostenrechner/panel_zaune", "2026", "unknown", "AT"),
    "daibau_bewaesserung": ("https://www.daibau.at/baukostenrechner/bewasserungssysteme", "2026", "unknown", "AT"),
    "daibau_gabionen": ("https://www.daibau.at/baukostenrechner/gabionen", "2026", "unknown", "AT"),
    "daibau_landschaftsbau": ("https://www.daibau.at/baukostenrechner/landschaftsbau", "2026", "unknown", "AT"),
    "lokali_garten": ("https://lokali.at/at/ratgeber/gartenpflege-kosten-oesterreich", "2026-12-07", "net", "AT"),
    "ci_garten": ("https://www.clean-invoice.com/wissen/gewerke/gartenpflege-kosten", "2026", "unknown", "DE"),
    "am_galabau": ("https://angebots-meister.de/blog/galabau-preise-2026", "2026-12-21", "net", "DE"),
    "kalb_preise": ("https://garten-kalb.de/unsere-preise", "2027", "net", "DE"),
    "ah_pool": ("https://www.aroundhome.de/gartenbau-landschaftsbau/pool-bauen-lassen-kosten", "2026-02-20", "unknown", "DE"),
    "ah_zaun": ("https://www.aroundhome.de/zaun/preise-kosten", "2026-01-12", "unknown", "DE"),
    "ah_galabau": ("https://www.aroundhome.de/gartenbau-landschaftsbau/kosten-preise", "2025-10-10", "unknown", "DE"),
    "bp_blockstufe": ("https://www.bauprofessor.de/blockstufe", "2026-12", "net", "DE"),
    "mj_winterdienst": ("https://meister-job.de/was-kosten-winterdienst/", "2026-09-02", "unknown", "DE"),
    "mj_drainage": ("https://meister-job.de/was-kosten-drainage-verlegen/", "2026-09-02", "unknown", "DE"),
    "hj_winterdienst": ("https://www.hausjournal.net/winterdienst-kosten", "2023-03-16", "unknown", "DE"),
    # Sanitär (review catalogue/sanitaer/jobs.md S1-S24)
    "werkflow_inst": ("https://werkflow.at/installateur-kosten", "2026", "net", "AT"),
    "daibau_klempner": ("https://www.daibau.at/baukostenrechner/klempner", "2026-03-26", "unknown", "AT"),
    "gecheckt_inst": ("https://www.gecheckt.at/preise/wasserinstallateure", "2026", "unknown", "AT"),
    "ah_bad": ("https://www.aroundhome.de/badezimmer/preise-kosten/", "2026-02-18", "gross", "DE"),
    "infina_bad": ("https://www.infina.at/ratgeber/badsanierung/", "2026-04-27", "unknown", "AT"),
    "tl_rohrreinigung": ("https://trustlocal.de/rohrreinigung-kosten/", "2026-12-11", "unknown", "DE"),
    "vz_abwasser": ("https://www.verbraucherzentrale.nrw/ich-muss-meine-abwasserleitung-pruefen-was-ist-nun-zu-tun-13672", "2026-03-16", "unknown", "DE"),
    "ci_wasserleitung": ("https://www.clean-invoice.com/wissen/allgemein/wasserleitung-verlegen-kosten", "2026-02", "unknown", "DE"),
    "mj_duschkabine": ("https://meister-job.de/was-kosten-duschkabine-einbauen/", "2026-09", "gross", "DE"),
    "mj_boiler": ("https://meister-job.de/was-kosten-boiler-installieren/", "2026-09-02", "gross", "DE"),
    "ci_gaeste_wc": ("https://www.clean-invoice.com/wissen/allgemein/gaeste-wc-renovieren-kosten", "2026-04", "unknown", "DE"),
    "mj_toilette": ("https://meister-job.de/was-kosten-toilette-einbauen/", "2026-09", "gross", "DE"),
    "reduco_therme": ("https://reduco.ai/blog/heizung/gastherme-austauschen-kosten-2026", "2026-12-16", "unknown", "DE"),
    "bosch_at_therme": ("https://www.bosch-homecomfort.com/at/de/wohngebaeude/wissen/heizungsratgeber/gastherme/gastherme-kosten/", "2026", "unknown", "AT"),
    "broetje_wartung": ("https://edge.sitecorecloud.io/bdrthermea1-platform-production-864a/media/Project/Broetje/Broetje/PDF/Service/Wartung/Preisuebersicht-Wartung-04-26.pdf", "2026-04", "gross", "DE"),
    # Elektrik (the SOURCES table of elektrik_deep.py, review catalogue/elektrik)
    "elektroklar": ("https://elektroklar.at/kosten", "2026", "gross", "AT"),
    "ak_wien_hw": ("https://wien.arbeiterkammer.at/beratung/konsumentenschutz/konsumundeinkauf/preiseundprodukte/Handwerkerkosten_2026.pdf", "2026-10", "gross", "AT"),
    "elektro_zentrum": ("https://elektro-zentrum.at/e-befunde", "2026", "gross", "AT"),
    "werkflow_elektro": ("https://werkflow.at/elektriker-kosten", "2026", "net", "AT"),
    "adac_wallbox": ("https://www.adac.de/rund-ums-fahrzeug/elektromobilitaet/laden/wallbox-kosten/", "2026-11-18", "unknown", "DE"),
    "elektrikshop_nym": ("https://elektrikshop.de/nym-j-5x6.html", "2026", "gross", "DE"),
    "enbw_elektrik": ("https://www.enbw.com/blog/wohnen/modernisieren-und-bauen/elektrik-im-haus-erneuern-kosten-planung-smart-home-tipps/", "2026-02-11", "unknown", "DE"),
    "ci_elektro": ("https://www.clean-invoice.com/wissen/allgemein/elektroinstallation-kosten", "2026", "unknown", "DE"),
    "ci_elektropruefung": ("https://www.clean-invoice.com/elektropruefung/kosten-und-kalkulation-elektropruefung", "2026-02-11", "unknown", "DE"),
    "auftragsglueck": ("https://auftragsglueck.de/ratgeber/elektriker-kosten", "2026-12", "gross", "DE"),
    "alboush": ("https://alboush-elektro.de/preise", "2026", "unknown", "DE"),
    "lpz_ev44": ("https://files.l.de/lde-typo3/Leipziger/Stadtwerke/Dokumente/UmweltPlus/Stadtwerke-UmweltPlus-2026-EV44-E-Check-Formular.pdf", "2026", "gross", "DE"),
    "hj_tuersprech": ("https://www.hausjournal.net/tuersprechanlage-preise", "2022-11-09", "unknown", "DE"),
    "hj_steckdosen": ("https://www.hausjournal.net/steckdosen-verlegen-kosten", "2022-02-22", "unknown", "DE"),
    # Innenausbau, Abbruch, Maurer
    "daibau_trockenbau": ("https://www.daibau.at/baukostenrechner/trockenbau", "2026-06-18", "unknown", "AT"),
    "ci_trockenbau": ("https://www.clean-invoice.com/wissen/allgemein/trockenbau-kosten-pro-qm", "2026-03-22", "gross", "DE"),
    "sanier_estrich": ("https://www.sanier.de/bodenbelag/estrich/estrich-entfernen-und-entsorgen", "2025-07-21", "unknown", "DE"),
    "ci_estrichleger": ("https://www.clean-invoice.com/gewerke/estrichleger", "2025", "unknown", "DE"),
    "sh_wanddurchbruch": ("https://www.schwaebisch-hall.de/ratgeber/sanieren-und-modernisieren/waende-decken-boeden/wanddurchbruch.html", "2026-02", "unknown", "DE"),
    "sanier_wanddurchbruch": ("https://www.sanier.de/ratgeber/wanddurchbruch-kosten", "2025-10-27", "net", "DE"),
    "ci_metallbau": ("https://www.clean-invoice.com/metallbau/kosten-und-kalkulation-metallbau", "2026-02-11", "unknown", "DE"),
    # Bau audit, opened 1.1.2027.
    "ab_db_maurer": ("https://www.daibau.at/baukostenrechner/maurerarbeit", "2027-01", "unknown", "AT"),
    "ab_ci_wanddb": ("https://www.clean-invoice.com/lexikon/wanddurchbruch", "2027-01", "unknown", "DE"),
    "ab_sanier_wd": ("https://www.sanier.de/ratgeber/wanddurchbruch-kosten", "2027-01", "net", "DE"),
    # Holz audit
    "ah2_ci_roll": ("https://www.clean-invoice.com/wissen/allgemein/rolllaeden-nachruesten-kosten", "2026-02", "gross", "DE"),
    "ah2_ci_glaser": ("https://www.clean-invoice.com/glaser/kosten-und-kalkulation-glaser", "2026-02-11", "unknown", "DE"),
    "ah2_ci_schrank": ("https://www.clean-invoice.com/lexikon/einbauschrank", "2026-02-11", "unknown", "DE"),
    "ah2_ci_polst": ("https://www.clean-invoice.com/polsterer/kosten-und-kalkulation-polsterer", "2026-02-11", "unknown", "DE"),
    "ab_ci_maurer": ("https://www.clean-invoice.com/maurer/kosten-und-kalkulation-maurer", "2026-12-30", "unknown", "DE"),
    "ab_sanier_kern": ("https://www.sanier.de/ratgeber/wie-viel-kostet-eine-kernbohrung", "2027-01", "unknown", "DE"),
    # Dach audit, opened 1.1.2027; ad_db_dach was read by the market study.
    "ad_ci_geruest": ("https://www.clean-invoice.com/lexikon/geruestkosten", "2026-12-25", "unknown", "DE"),
    "ad_ci_rinne": ("https://www.clean-invoice.com/klempner-spengler/kosten-und-kalkulation-klempner-spengler", "2026-02-11", "unknown", "DE"),
    "ad_greenox": ("https://greenox-group.de/flachdach-abdichten/", "2026-12-29", "unknown", "DE"),
    "ad_bp_schalung": ("https://www.bauprofessor.de/dachschalung/", "2027-01", "net", "DE"),
    "ad_db_dach": ("https://www.daibau.at/baukostenrechner/dachdecker", "2026-03-12", "unknown", "AT"),
    "mj_geruest": ("https://meister-job.de/was-kosten-baugeruest-mieten/", "2026-09-02", "net", "DE"),
    "ez_geruest_at": ("https://expert-zoom.com/at/nachrichten/gerüst-mieten-kosten-sicherheit-österreich-2026", "2026", "unknown", "AT"),
    "mj_fensterbank": ("https://meister-job.de/was-kosten-fensterbank-austauschen/", "2026-09-02", "gross", "DE"),
    # Tischler, Küche, Montage (review catalogue/montage/jobs.md)
    "ci_tuer": ("https://www.clean-invoice.com/wissen/allgemein/tuer-einbauen-kosten", "2026-02", "gross", "DE"),
    "ci_einbauschrank": ("https://www.clean-invoice.com/lexikon/einbauschrank", "2026-02-11", "unknown", "DE"),
    "ci_moebelmontage": ("https://www.clean-invoice.com/moebelmontage/kosten-und-kalkulation-moebelmontage", "2026-02-11", "net", "DE"),
    "ci_stundenlohn": ("https://www.clean-invoice.com/wissen/allgemein/handwerker-stundenlohn-kosten-2026", "2026-12-23", "gross", "DE"),
    "ci_kueche": ("https://www.clean-invoice.com/wissen/allgemein/kueche-montieren-kosten", "2026-03", "gross", "DE"),
    "ikea_at_kueche": ("https://www.ikea.com/at/de/customer-service/services/kitchen-installation/", "2026", "gross", "AT"),
    "mj_moebelmontage": ("https://meister-job.de/was-kosten-moebelmontage/", "2026-09", "gross", "DE"),
    "am_greenox": ("https://greenox-group.de/fliegengitter-fenster/", "2026-12-29", "unknown", "DE"),
    "hj_fliegengitter": ("https://hausjournal.net/fliegengitter-einbauen-lassen-kosten", "2022-02-16", "unknown", "DE"),
    "toom_innentuer": ("https://toom.de/service/handwerksservice/wohnraeume/innentuer-einbauen/", "2026", "gross", "DE"),
    "toom_markise": ("https://toom.de/service/handwerksservice/garten-und-aussenbereich/gelenkarm-markise-montieren/", "2026", "gross", "DE"),
    "mj_markise": ("https://meister-job.de/was-kosten-markise-anbringen/", "2026-09", "gross", "DE"),
    "mj_rollladen": ("https://meister-job.de/was-kosten-rollladen-reparieren/", "2026-09", "gross", "DE"),
    "adac_tuerschloss": ("https://www.adac.de/der-adac/ueber-uns-se/zuhause/tuerschloss-haustuer-wechseln-kosten/", "2026-10-28", "gross", "DE"),
    "mediamarkt_at": ("https://www.mediamarkt.at/de/service/lieferung-montage", "2026", "gross", "AT"),
    # Fenster, Glas, Dach
    "daibau_fenster": ("https://www.daibau.at/baukostenrechner/fenster", "2026", "unknown", "AT"),
    "ci_fenster": ("https://www.clean-invoice.com/wissen/allgemein/fenster-austauschen-kosten", "2026-12-23", "unknown", "DE"),
    "ah_fenster": ("https://www.aroundhome.de/fenster/austausch-einbau-kosten/", "2025-09-29", "unknown", "DE"),
    "ah_aufsatzrollladen": ("https://www.aroundhome.de/rollladen/typen-modelle/aufsatzrollladen/", "2025-05-16", "unknown", "DE"),
    "tl_glaser": ("https://trustlocal.de/kosten/glaser-kosten/", "2026-09-02", "net", "DE"),
    "sh_dach": ("https://www.schwaebisch-hall.de/ratgeber/sanieren-und-modernisieren/dach/dachsanierung-kosten.html", "2026-09", "gross", "DE"),
    "infina_dach": ("https://www.infina.at/ratgeber/dachsanierung-kosten/", "2026-08-06", "unknown", "AT"),
    "kehrtarif_wien": ("https://www.wko.at/wien/gewerbe-handwerk/lgbla-wi-20251209-66-kehrtarif-2026.pdf", "2026", "gross", "AT"),
    "42watt_schornstein": ("https://42watt.de/magazin/schornsteinfeger-kosten", "2026-12-22", "gross", "DE"),
    # Heizung, Solar
    "ci_heizkoerper": ("https://www.clean-invoice.com/wissen/allgemein/heizkoerper-tauschen-kosten", "2026-04", "gross", "DE"),
    "co2online_fbh": ("https://www.co2online.de/modernisieren-und-bauen/heizung/fussbodenheizung/fussbodenheizung-kosten/", "2026-06-17", "unknown", "DE"),
    "test_wp": ("https://www.test.de/Einbau-von-Waermepumpen-Lueckenhafte-Angebote-riesige-Kostenspanne-6228678-0/", "2025-06-25", "gross", "DE"),
    "daibau_wp": ("https://www.daibau.at/baukostenrechner/waermepumpen", "2025-12-19", "gross", "AT"),
    "biallo_kaminofen": ("https://www.biallo.de/bauen/ratgeber/kaminofen-kosten-einbau-und-austauschm-ueberblick/", "2024-10-07", "unknown", "DE"),
    "42watt_pv": ("https://42watt.de/magazin/photovoltaik-kosten", "2026-11-03", "net", "DE"),
    "infina_pv": ("https://www.infina.at/ratgeber/photovoltaik-kosten-foerderung/", "2026-02-19", "unknown", "AT"),
    "solarserver_pvx": ("https://www.solarserver.de/2026/07/21/preise-fuer-solarmodule-stabilisieren-sich/", "2026-07", "net", "AT+DE"),
    # Umzug, Reinigung, Polster (review catalogue/service/jobs.md S1-S24)
    "mj_umzug": ("https://meister-job.de/was-kostet-umzugsunternehmen/", "2026-09-02", "unknown", "DE"),
    "rs_umzug": ("https://www.regionalsuche.at/wie-viel-kostet-eine-umzugsfirma-in-oesterreich/", "2025-07-22", "unknown", "AT"),
    "herold_umzug": ("https://www.herold.at/blog/umzug-wien-gute-umzugsfirma/", "2025-10-20", "unknown", "AT"),
    "herold_entruempelung": ("https://www.herold.at/blog/entruempelung-wien-kosten-anbieter", "2026-09-18", "unknown", "AT"),
    "mj_entruempeln": ("https://meister-job.de/was-kostet-wohnung-entruempeln/", "2026-09-02", "unknown", "DE"),
    "tl_reinigung": ("https://trustlocal.de/kosten/reinigungsfirma-kosten/", "2026-12-11", "unknown", "DE"),
    "mj_fensterreinigung": ("https://meister-job.de/was-kosten-fensterreinigung/", "2026-09-02", "unknown", "DE"),
    "oenorm_d2050": ("https://www.parlament.gv.at/dokument/XXVII/AB/1970/imfname_811518.pdf", "2017", "unknown", "AT"),
    "hj_treppenhaus": ("https://www.hausjournal.net/treppenhausreinigung-kosten", "2023-03-16", "unknown", "DE"),
    "adac_kammerjaeger": ("https://www.adac.de/der-adac/ueber-uns-se/zuhause/wann-kammerjaeger-rufen/", "2026-07-14", "unknown", "DE"),
    "hj_kammerjaeger": ("https://www.hausjournal.net/kammerjaeger-kosten", "2023-03-13", "unknown", "DE"),
    "mj_baureinigung": ("https://meister-job.de/was-kostet-baureinigung/", "2026-09-02", "net", "DE"),
    "ci_fassadenreinigung": ("https://www.clean-invoice.com/lexikon/fassadenreinigung", "2026-01-28", "unknown", "DE"),
    "wko_tirol_sonder": ("https://www.wko.at/tirol/gewerbe-handwerk/chemische-gewerbe/denkmal-fassade-gebaeude/sonderreinigungsarbeiten-quadratmeterleistung-kosten.pdf", "2026", "net", "AT"),
    "hj_polster": ("https://www.hausjournal.net/polsterreinigung-sofa-kosten", "2023-03-16", "unknown", "DE"),
    "mj_bueroreinigung": ("https://meister-job.de/was-kosten-bueroreinigung/", "2026-09-02", "net", "DE"),
    "hj_sofa": ("https://hausjournal.net/sofa-neu-beziehen-lassen-kosten", "2022-01-14", "unknown", "DE"),
    "mj_polstern": ("https://meister-job.de/was-kosten-sitzmoebel-polstern/", "2026-09-02", "unknown", "DE"),
    # Gutachter, Kfz, Fahrrad
    "mj_sachverstaendiger": ("https://meister-job.de/was-kosten-bausachverstaendigen-beauftragen/", "2026-09-02", "gross", "DE"),
    "jveg_anlage1": ("https://www.gesetze-im-internet.de/jveg/anlage_1.html", "2025-06-01", "net", "DE"),
    "ak_ooe_werkstatt": ("https://ooe.arbeiterkammer.at/service/presse/Werkstaetten-Preise-um-4-Prozent-gestiegen.html", "2026-09-23", "unknown", "AT"),
    "adac_radwechsel": ("https://www.adac.de/rund-ums-fahrzeug/ausstattung-technik-zubehoer/reifen/kosten-radwechsel/", "2026-10-30", "unknown", "DE"),
    "stz_fahrrad": ("https://www.stuttgarter-zeitung.de/lokales/stuttgart/preisvergleich-so-viel-kostet-die-fahrradinspektion-in-stuttgart-79232064.html", "2026-04", "gross", "DE"),
    "bike_mag": ("https://www.bike-magazin.de/werkstatt/werkzeug/leitfaden-zur-fahrrad-reparatur-was-darf-ein-service-kosten/", "2025-10-31", "unknown", "DE"),
    # Heizung und Klima (Wave D newheat, heizung_klima.py; pages opened 24.12.2026, figures as that module quotes them)
    'hk_daibau_klima': ('https://www.daibau.at/baukostenrechner/klimaanlagen', '2025-11-21', 'unknown', 'AT'),
    'hk_viessmann_klima_lb': ('https://a.storyblok.com/f/279935/x/f7656a7969/leistungsbeschreibung_klima_montagen.pdf', '2026-06', 'gross', 'AT'),
    'hk_ah_klima': ('https://www.aroundhome.de/klimaanlage/preise-kosten/', '2026-10-05', 'unknown', 'DE'),
    'hk_ci_klima': ('https://www.clean-invoice.com/kaelte-klima/kosten-und-kalkulation-kaelte-klima', '2026-02-11', 'unknown', 'DE'),
    'hk_adac_klima': ('https://www.adac.de/rund-ums-haus/wohnen/haushalt/klimaanlage-mit-einbau-kosten/', '2026-06-30', 'unknown', 'DE'),
    'hk_akwien_handwerker_2026': ('https://wien.arbeiterkammer.at/beratung/konsumentenschutz/konsumundeinkauf/preiseundprodukte/Handwerkerkosten_2026.pdf', '2026-11', 'gross', 'AT'),
    'hk_adac_notdienst': ('https://www.adac.de/der-adac/ueber-uns-se/zuhause/heizung-notdienst-kosten/', '2026-10', 'unknown', 'DE'),
    'hk_ci_heizungswartung': ('https://www.clean-invoice.com/wissen/allgemein/heizungswartung-kosten', '2026-02-13', 'unknown', 'DE'),
    'hk_reduco_reparatur': ('https://reduco.ai/blog/heizung/heizung-kaputt-reparieren-oder-tauschen', '2026-09-07', 'unknown', 'DE'),
    'hk_ista_check': ('https://www.ista.com/de/blog/vermieten-verwalten/heizungscheck-pflichten-fristen-und-tipps-fuer-eigentuemer-und-vermieter/', '2025-10-02', 'unknown', 'DE'),
    'hk_ci_heizkoerper': ('https://www.clean-invoice.com/wissen/allgemein/heizkoerper-tauschen-kosten', '2026-07-21', 'gross', 'DE'),
    'hk_vz_abgleich': ('https://www.verbraucherzentrale.de/wissen/energie/heizen-und-warmwasser/hydraulischer-abgleich-macht-ihre-heizung-effizienter-30110', '2025-11-10', 'unknown', 'DE'),
    'hk_enpal_thermostat': ('https://www.enpal.de/waermepumpe/thermostat-wechseln', '2026-02-02', 'unknown', 'DE'),
    'hk_co2online_abgleich': ('https://www.co2online.de/energie-sparen/heizenergie-sparen/hydraulischer-abgleich/hydraulischer-abgleich-kosten-amortisationszeit/', '2026-03-03', 'unknown', 'DE'),
    'hk_beg_em_2026': ('https://www.energiewechsel.de/KAENEF/Redaktion/DE/PDF-Anlagen/BEG/beg-richtlinien-juli-2026/20260720-beg-einzelmassnahmen.pdf', '2026-07-21', 'gross', 'DE'),
    'hk_hj_boiler': ('https://www.hausjournal.net/warmwasserspeicher-entkalken-kosten', '2021-11-26', 'unknown', 'DE'),
    # Wave D newbuild (newbuild.py; pages opened 24.12.2026, figures as that module quotes them)
    'nb_daibau_dachfenster': ('https://www.daibau.at/baukostenrechner/dachfenster', '2026', 'unknown', 'AT'),
    'nb_ci_dachfenster': ('https://www.clean-invoice.com/wissen/allgemein/dachfenster-einbauen-kosten', '2026-12-23', 'unknown', 'DE'),
    'nb_ah_haustuer': ('https://www.aroundhome.de/haustuer/preise-kosten/', '2026-08-14', 'unknown', 'DE'),
    'nb_ci_garagentor': ('https://www.clean-invoice.com/wissen/allgemein/garagentor-einbauen-lassen', '2026-08-17', 'unknown', 'DE'),
    'nb_ci_trockenbau_kalk': ('https://www.clean-invoice.com/trockenbau/kosten-und-kalkulation-trockenbau', '2026-02-11', 'unknown', 'DE'),
    'nb_ci_zaehlerschrank': ('https://www.clean-invoice.com/lexikon/zaehlerschrank', '2026-02-11', 'unknown', 'DE'),
    'nb_ci_entruempelung': ('https://www.clean-invoice.com/entruempelung/kosten-und-kalkulation-entruempelung', '2026-02-11', 'unknown', 'DE'),
    'nb_mj_porenbeton': ('https://meister-job.de/was-kosten-wand-aus-porenbeton/', '2026-09-02', 'unknown', 'DE'),
}


def cite(page, figure="", unit=""):
    """One source dict for a job: the page's metadata plus the figure that
    prices this job. An unknown page id is a KeyError at import time."""
    url, as_of, vat, country = PAGES[page]
    return {"url": url, "figure": figure, "unit": unit, "as_of": as_of,
            "vat": vat, "country": country}


c = cite

# ── Per job ──────────────────────────────────────────────────────────────
# Figures as the page gives them (EUR unless the figure says otherwise).
JOB_SOURCES = {
    # Maler
    "maler.innenanstrich": [
        c("daibau_maler", "Wände weiß 2x inkl. Material 5,20-8, mit Grundierung 6-13", "m²"),
        c("hbm_maler", "Wände ausmalen 8-16", "m²"),
        c("ah_maler", "Wände 8-15 inkl. Material", "m²"),
        c("ah_innenanstrich", "Wände 2 Anstriche 10-15", "m²"),
        c("ci_hw_tabelle", "Wände 10-18", "m²"),
        c("profirechner_maler")],
    "maler.decke": [
        c("daibau_maler", "Wände und Decken inkl. Abdecken 7-14", "m²"),
        c("hbm_maler", "Decke 10-20", "m²"),
        c("ah_innenanstrich", "Decken 10-20", "m²"),
        c("profirechner_maler")],
    "maler.wohnung_komplett": [
        # Two readings of one page: 17-25 is walls only, per m² of floor; this
        # job paints walls and ceilings, about 3.2 m² per m² of floor, so
        # 7-14 per painted m² is 22-45 per m² of floor.
        c("daibau_maler", "Wohnung ausmalen (Wände 2x) 17-25 je m² Wohnfläche", "m²"),
        c("daibau_maler", "Wände und Decken 7-14 je m² gestrichener Fläche", "m²"),
        c("ah_innenanstrich", "Wohnung 70 m² (Wände und Decken) 1.750-2.800", "psch"),
        c("profirechner_maler")],
    "maler.spachteln_q3": [
        c("daibau_maler", "Spachteln (Risse, Putz, 2 Gänge) 15-32", "m²"),
        c("hbm_maler", "Spachteln 10-20", "m²"),
        c("ah_maler", "Spachteln Q2-Q3 12-25", "m²"),
        c("hj_spachteln", "Q3 20-35 (Arbeit)", "m²"),
        c("profirechner_maler")],
    "maler.spachteln_q4": [
        c("hj_spachteln", "Q4 35-50 (Arbeit)", "m²"),
        c("daibau_maler"), c("profirechner_maler")],
    "maler.tapete_entfernen": [
        c("daibau_maler", "Tapete entfernen 6-12", "m²"),
        c("ah_maler", "Tapete entfernen 5-20", "m²"),
        c("profirechner_maler")],
    "maler.tapezieren": [
        c("ah_maler", "Raufaser tapezieren und streichen 15-20", "m²"),
        c("ah_tapezieren", "Raufaser 10-18 (Arbeit), mit Streichen 15-20", "m²"),
        c("ci_hw_tabelle", "Raufaser 15-25", "m²"),
        c("hbm_maler", "Tapezieren 10-25", "m²"),
        c("daibau_maler"), c("profirechner_maler")],
    "maler.designtapete": [
        c("ah_maler", "Vlies-/Mustertapete 22-50", "m²"),
        c("ah_tapezieren", "Vlies-/Mustertapete 22-50", "m²"),
        c("daibau_maler"), c("profirechner_maler")],
    "maler.tuer_lackieren": [
        c("daibau_maler", "Holzfenster/-türen Acryl 21-35", "m²"),
        c("ah_maler", "Innentür inkl. Zarge 170-250", "Stk"),
        c("ah_innenanstrich", "Türen 100-320", "Stk"),
        c("ci_hw_tabelle", "Türen lackieren 120-180", "Stk"),
        c("profirechner_maler")],
    "maler.heizkoerper_lackieren": [
        c("daibau_maler", "Heizkörper 54-105", "Stk"),
        c("ah_maler", "Flachheizkörper 40-85, Guss/Rippen 70-180", "Stk"),
        c("profirechner_maler")],
    "maler.holzfenster_streichen": [
        c("daibau_maler", "Holzfenster/-türen Acryl 21-35", "m²"),
        c("ah_maler", "Fenster innen 60-100", "Stk"),
        c("ah_innenanstrich", "Fenster 60-160", "Stk"),
        c("hj_holzfenster", "60-150 je Fenster", "Stk"),
        c("profirechner_maler")],
    "maler.schimmelsanierung": [
        c("ah_schimmel", "Entfernung durch Fachbetrieb 120-160", "m²"),
        c("rs_schimmel", "120-160 im Schnitt", "m²")],
    "maler.schimmel_putz": [
        c("ah_schimmel", "Entfernung 120-160 (neuer Putz nicht zwingend dabei); Putz entfernen 80-100", "m²"),
        c("rs_schimmel", "120-160 im Schnitt", "m²")],
    "maler.strukturputz": [
        c("tl_innenputz", "Reibeputz 10-25, Dekorputz 25-50", "m²"),
        c("daibau_maler"), c("profirechner_maler")],
    "maler.risse_sanieren": [
        c("daibau_maler", "Spachteln (Risse, Putz, 2 Gänge) 15-32", "m²"),
        c("ci_verputzen", "Haarrisse 5-10, breite Risse 15-30", "m²"),
        c("profirechner_maler")],
    "maler.fassade": [
        c("daibau_maler", "Fassade 2x Acryl ohne Gerüst 11,30-25 (mit Gerüst 18-44)", "m²"),
        c("ah_fassade", "Fassade inkl. Gerüst 31-72, Gerüst 8-16", "m²"),
        c("ci_haus_aussen", "Fassade 30-55 inkl. Gerüst, Gerüst 6-15", "m²"),
        c("hbm_maler", "Fassade 25-40", "m²")],
    "maler.fassade_reinigen": [
        c("ah_fassade", "Reinigung als eigener Auftrag 8-25, Imprägnierung +5-20", "m²")],
    "maler.wdvs": [
        c("vz_wdvs", "WDVS 150-200 inkl. Gerüst, Putz und Arbeit", "m²")],
    "maler.holzschutz": [
        c("daibau_maler", "Holzfassade Lasur 15-30", "m²")],
    "maler.bodenbeschichtung": [
        c("ci_bodenbeschichtung", "Garage Epoxid 20-35, Kugelstrahlen 8-15", "m²"),
        c("daibau_maler"), c("profirechner_maler")],
    # Fliesen
    "fliesen.entfernen_duennbett": [
        c("fixbuddy_fl", "Altfliesen entfernen 25-42", "m²"),
        c("skyline", "Altfliesen entfernen inkl. Entsorgung 22-48 (andere Tabelle 18-32)", "m²"),
        c("ci_fliesen", "Altfliesen inkl. Entsorgung 15-30", "m²"),
        c("tl_fliesen", "Altfliesen inkl. Entsorgung 15-30", "m²"),
        c("hj_fliesen_entfernen", "15 m² geklebt 37 inkl. Anfahrt und Entsorgung", "m²")],
    "fliesen.entfernen_dickbett": [
        c("hj_fliesen_entfernen", "15 m² Mörtelbett 64 inkl. Anfahrt und Entsorgung", "m²"),
        c("skyline", "Altfliesen entfernen inkl. Entsorgung 22-48", "m²"),
        c("fixbuddy_fl", "Altfliesen entfernen 25-42", "m²")],
    "fliesen.verlegen_boden": [
        c("fixbuddy_fl", "bis 50x50 30-55; 60x60 bis 80x80 40-70", "m²"),
        c("ci_fliesen", "30x30 inkl. Kleber, Grundierung, Fuge 35-50; 60x60 40-60", "m²"),
        c("tl_fliesen", "einfache Verlegung 50-60", "m²"),
        c("skyline", "Boden bis 60x60 65-110 (Arbeit)", "m²")],
    "fliesen.verlegen_wand": [
        c("fixbuddy_fl", "bis 50x50 30-55; 60x60 bis 80x80 40-70", "m²"),
        c("toom_wandfliesen", "Wandfliesen ab 63 brutto (52,94 netto), Dünnbett bis 30x30, ab 10 m²", "m²"),
        c("skyline", "Wand bis 30x60 55-95 (Arbeit)", "m²"),
        c("ci_fliesen", "30x30 inkl. Kleber, Grundierung, Fuge 35-50", "m²")],
    "fliesen.grossformat": [
        c("skyline", "Großformat ab 60x120 85-150", "m²"),
        c("ci_fliesen", "XXL 80x80/120x60 55-80", "m²"),
        c("tl_fliesen", "anspruchsvolle Verlegung/Großformat 70-80", "m²"),
        c("fixbuddy_fl", "bis 100x100 50-85; Großformat 65-120", "m²")],
    "fliesen.mosaik": [
        c("fixbuddy_fl", "Mosaik 60-120", "m²"),
        c("skyline", "Mosaik 95-180", "m²"),
        c("ci_fliesen", "Mosaik 60-100", "m²"),
        c("tl_fliesen", "Mosaik 80-120", "m²")],
    "fliesen.treppe": [
        c("tl_fliesen", "Treppe 90-150", "m²"),
        c("hj_treppe_fliesen", "gerade Treppe 15 Stufen Arbeit 550 (ca. 37 je Stufe)", "Stufe")],
    "fliesen.terrasse": [
        c("skyline", "Terrasse/Balkon auf Stelzlager 85-150", "m²"),
        c("fixbuddy_fl", "Terrasse oder Balkon ohne Fliesen 40-130, ohne Abdichtung", "m²")],
    "fliesen.abdichtung": [
        c("skyline", "Verbundabdichtung ÖNORM B 3407 38-55 (andere Tabelle 22-38)", "m²"),
        c("tl_fliesen", "Abdichtung 20-40", "m²"),
        c("ci_fliesen", "Abdichtung DIN 18534 15-25", "m²"),
        c("fixbuddy_fl", "Abdichtung 16-38", "m²")],
    "fliesen.fugen_sanieren": [
        c("skyline", "Fugensanierung 25-55", "m²"),
        c("mj_verfugen", "Entfernen und Neuverfugen 30-116, 10 m² Bad ca. 768", "m²")],
    "fliesen.silikonfugen": [
        c("skyline", "Silikon 8-18", "lfm"),
        c("mj_silikon", "12-18 komplett, Mindestpauschale 120-250, Anfahrt 30-60", "lfm"),
        c("ci_fliesen", "Silikon 5-17", "lfm")],
    "fliesen.einzelne_ersetzen": [
        c("herold_fliesen", "einzelne Fliesen 100-200 gesamt", "psch"),
        c("mj_verfugen", "Mindestpauschale ab 150", "psch")],
    "fliesen.sockelleisten": [
        c("fixbuddy_fl", "Sockel 8-15", "lfm"),
        c("skyline", "Fliesensockel 14-32", "lfm"),
        c("ci_fliesen", "Sockel 4-7", "lfm"),
        c("tl_fliesen", "Sockel 10-20", "lfm")],
    # Boden
    "boden.belag_entfernen": [
        c("hj_teppich_entfernen", "lose 2-5, geklebt 10-15, Kleberreste abschleifen 5-15, Entsorgung 3-9", "m²"),
        c("ah_boden", "Altbelag 5-25", "m²")],
    "boden.ausgleich": [
        c("daibau_vinyl", "Spachtelmasse 3 mm 10-20, 5-10 mm 20-36 inkl. Material", "m²"),
        c("ah_boden", "Untergrund 15-35, Ausgleichsmasse Material 10-15", "m²")],
    "boden.laminat": [
        c("daibau_laminat", "Laminat verlegen 20-40", "m²"),
        c("ah_laminat", "Verlegen 15-35", "m²")],
    "boden.vinyl": [
        c("daibau_vinyl", "Verlegung 10-30, Wien 10,80-18", "m²"),
        c("ah_boden", "Klick-Vinyl 12-25", "m²")],
    "boden.parkett": [
        c("daibau_parkettverlegung", "30-45 inkl. Sockelleisten", "m²"),
        c("daibau_parkett", "AT-Projekte 27-52,5", "m²"),
        c("ah_boden", "Parkett schwimmend 18-35, verklebt 25-50", "m²")],
    "boden.parkett_schleifen": [
        c("daibau_parkett", "Schleifen und 3x lackieren 25-35, 4x wasserbasiert 28-38", "m²"),
        c("ah_parkett", "Schleifen und Lack 25-55", "m²")],
    "boden.teppich": [
        c("daibau_teppich", "Teppich verlegen 20-35", "m²"),
        c("ah_boden", "Teppich verklebt 10-20", "m²")],
    # Garten
    "garten.rasenmaehen": [
        c("daibau_gartnerei", "Rasenmähen 0,20-0,40 (500-600 m² 162-270)", "m²"),
        c("lokali_garten", "400 m², 14 Einsätze à 1,5 h ≈ 630 im Jahr; Rasenpflege Wien 30/h", "psch"),
        c("ci_garten", "Rasenmähen 0,10-0,25; 300 m² 30-55, 500 m² 50-90", "m²")],
    "garten.vertikutieren": [
        c("daibau_gartnerei", "Vertikutieren 1-3", "m²"),
        c("ci_garten", "Vertikutieren 0,30-0,80", "m²")],
    "garten.laub": [
        c("ci_garten", "Laub 0,15-0,40", "m²")],
    "garten.hecke_schnitt": [
        c("daibau_gartnerei", "Hecke schneiden 5-15", "lfm"),
        c("ci_garten", "Hecke 1-2 m 5-8, 2-3 m 8-12", "lfm")],
    "garten.baumschnitt": [
        c("daibau_gartnerei", "Baum schneiden 5-10 m 250-700 (bis 5 m 80-250, 10-20 m 700-2.000)", "Stk"),
        c("daibau_hochbau", "Höhenarbeit 40-60", "h"),
        c("ci_garten", "großer Baum 250-800, Obstbaum 80-250", "Stk"),
        c("kalb_preise", "68/h Arbeitskraft + 36/h Nebenkosten, Hubarbeitsbühne 430/Tag", "h")],
    "garten.baumfaellung": [
        c("daibau_hochbau", "Fällung ab 12 m 250-600 je Baum ohne Wurzel und Entsorgung; Abfuhr Grünschnitt 80-200; 2 Bäume 540-900, 3 Bäume mit Abfuhr 900-1.500", "Stk"),
        c("am_galabau", "Baumfällung ab 12 m 400-1.100", "Stk"),
        c("kalb_preise", "68/h Arbeitskraft + 36/h Nebenkosten, Hubarbeitsbühne 430/Tag", "h")],
    "garten.winterdienst": [
        c("daibau_winterdienst", "Saison Salzburg 30 m² 445,50-742,50, Pottenstein 50 m² 1.350-2.250, Graz 500 m² 2.250-3.750, Wien 50 m² 225-375", "psch"),
        c("mj_winterdienst", "30 m² Gehweg: 15 Einsätze 890 je Saison; Saisonpauschale 250-850", "psch"),
        c("hj_winterdienst", "je Einsatz 2-6", "m²")],
    "garten.rasen_neu": [
        c("daibau_gartnerei", "Rasen säen 4-8", "m²"),
        c("am_galabau", "Rasenansaat 8-20", "m²")],
    "garten.rollrasen": [
        c("daibau_gartnerei", "Rollrasen 100-300 m² 16-24 (bis 100 m² 18-30, über 300 m² 14-18)", "m²"),
        c("am_galabau", "Rollrasen 15-47", "m²")],
    "garten.beet_anlegen": [
        c("daibau_gartnerei", "Beete anlegen 40-80", "m²"),
        c("ah_galabau", "Beet bepflanzen inkl. Pflanzen 60-95", "m²")],
    "garten.hecke_pflanzen": [
        c("daibau_gartnerei", "Hecke pflanzen inkl. Pflanzen: Hainbuche 25-75, Zypresse 40-100, Kirschlorbeer 45-125, Eibe 50-140", "lfm"),
        c("ah_galabau", "Heckenpflanzen nur Pflanzen 10-40", "lfm")],
    "garten.bewaesserung": [
        c("daibau_bewaesserung", "Ebenthal 200 m² 2.700-4.500, Wien 350 m² 2.700-4.500, Wien 100 m² 1.350-2.250", "psch")],
    "garten.pflaster": [
        c("daibau_pflasterung", "Projekte inkl. Unterbau: Pressbaum 50 m² 117-195, Kindberg 100 m² 90-150, Graz 180 m² 108-180", "m²"),
        c("am_galabau", "Betonpflaster inkl. Unterbau 70-160", "m²"),
        c("kalb_preise", "68/h Arbeitskraft + 36/h Nebenkosten, Microbagger 160/Tag", "h")],
    "garten.terrasse_holz": [
        c("daibau_holzterrasse", "komplett inkl. Unterkonstruktion 90-190", "m²"),
        c("am_galabau", "WPC/Holzterrasse 90-180", "m²")],
    "garten.zaun": [
        c("daibau_zaun", "Paneelzaun komplett inkl. Montage 25-65; Mauerbach DSM 100 m 3.600-6.000", "lfm"),
        c("am_galabau", "Doppelstabmattenzaun 75-150", "lfm"),
        c("ah_zaun", "Einstab/Doppelstab inkl. Montage 25-85", "lfm")],
    "garten.sichtschutz": [
        c("ah_zaun", "WPC-Sichtschutz 115-255", "lfm")],
    "garten.mauer_gabione": [
        c("daibau_gabionen", "Wien 9 x 1,3 m 3.600-6.000 (≈308-513/m²); 6,5 x 1,8 m inkl. Montage 2.340-3.900", "psch"),
        c("ah_zaun", "Gabionenzaun 120-340", "lfm")],
    "garten.drainage": [
        c("mj_drainage", "Drainage Fachbetrieb 50-150; Schacht 110 je Stück", "lfm")],
    "garten.treppe_aussen": [
        c("daibau_landschaftsbau", "Gartenstiege 5-6 Stufen Hörgas 1.350-2.250", "psch"),
        c("bp_blockstufe", "8 Beton-Blockstufen 80 cm inkl. Fundament 1.495,58-1.648,86, 13,02 h", "psch")],
    "garten.pool": [
        c("daibau_pool", "GFK inkl. Technik, Aushub, Einbau 300-600 je m² Wasserfläche; 3x6 Graz 8.100-13.500", "m²"),
        c("am_galabau", "Pool 300-500 je m²", "m²"),
        c("ah_pool", "GFK inkl. Einbau 6x3 15.000-35.000, 8x4 20.000-50.000; Betonplatte 2.400, Hinterfüllung 1.500, Kran 800", "Stk")],
    # Sanitär
    "sanitaer.notdienst_anfahrt": [
        c("werkflow_inst", "Notdienst-Einsatz (Anfahrt + 1 h) 190-320", "psch")],
    "sanitaer.rohrreinigung_waschbecken": [
        c("daibau_klempner", "Rohrreinigung 80-240", "psch"),
        c("tl_rohrreinigung", "Waschbecken/Dusche 80-200", "psch"),
        c("gecheckt_inst", "Abflussverstopfung 50-100", "psch")],
    "sanitaer.rohrreinigung_wc": [
        c("tl_rohrreinigung", "WC 80-250", "psch"),
        c("daibau_klempner", "Rohrreinigung 80-240", "psch")],
    "sanitaer.kamerabefahrung": [
        c("tl_rohrreinigung", "Kamera 150-300", "psch"),
        c("daibau_klempner", "Kanal-TV 120-250", "h"),
        c("vz_abwasser", "optische Inspektion EFH 300-600", "psch")],
    "sanitaer.armatur": [
        c("werkflow_inst", "Wasserhahn tauschen 90-220", "Stk"),
        c("daibau_klempner", "Armatur tauschen 100-500", "Stk"),
        c("ah_bad", "Waschtischarmatur 250-600 inkl. Montage", "Stk"),
        c("gecheckt_inst", "Armatur wechseln 50-100", "Stk")],
    "sanitaer.spuelkasten": [
        c("daibau_klempner", "Spülkasten-Reparatur 80-240", "psch")],
    "sanitaer.badewanne_tausch": [
        c("infina_bad", "Badewanne 900-3.300 inkl. Montage", "Stk"),
        c("ah_bad", "Wannentausch 2.000-4.500", "Stk")],
    "sanitaer.wanne_zu_dusche": [
        c("ah_bad", "Wanne zu bodengleicher Dusche 4.000-7.000; Walk-in 4.500-8.500", "psch"),
        c("infina_bad", "Dusche mit Verbau 1.600-5.100", "psch")],
    "sanitaer.duschkabine": [
        c("mj_duschkabine", "Montage 289-405, mit Ausbau der alten Kabine 458-590, Standardkabine 219-600", "Stk")],
    "sanitaer.boiler": [
        c("mj_boiler", "80-l-Tausch 2,5 h zu 122,46, Gerät 600, Sicherheitsgruppe und Kleinteile 100, gesamt ≈ 1.056", "psch"),
        c("daibau_klempner", "Boiler-Montage 80-120 l 210-400 (Arbeit)", "psch")],
    "sanitaer.steigleitung": [
        c("ci_wasserleitung", "Unterputz 70-120, Stemmen 20-50, Dämmung 5-15", "lfm"),
        c("daibau_klempner", "Wasserleitung 60-120", "lfm")],
    "sanitaer.waschmaschinenanschluss": [
        c("ci_wasserleitung", "Waschbecken-Anschluss 250-500; Unterputz 70-120/m, Stemmen 20-50/m", "psch")],
    "sanitaer.therme_wartung": [
        c("werkflow_inst", "Gastherme-Wartung 170-280", "psch"),
        c("broetje_wartung", "Gas-Heiztherme 310 im Wartungsvertrag, 365 einmalig", "psch")],
    "sanitaer.dichtheitspruefung": [],
    "sanitaer.bad_basis": [
        c("werkflow_inst", "Sanitärerneuerung 3.500-7.000", "psch")],
    "sanitaer.bad_komplett": [
        c("infina_bad", "Komplettbad 800-3.000 je m²; 10 m² 15.000-25.000", "m²"),
        c("werkflow_inst", "Komplettumbau 9.000-16.000", "psch"),
        c("ah_bad", "Komplettbad 5 m² 6.000-17.500, 8 m² 9.600-28.000", "psch")],
    "sanitaer.wc_tauschen": [
        c("infina_bad", "WC 600-2.700 inkl. Montage (mit Vorwand)", "Stk"),
        c("mj_toilette", "Montage 70-150, Demontage und Entsorgung 40-50, Wand-WC 100-800", "Stk"),
        c("ah_bad", "Hänge-WC 800-1.800 inkl. Montage", "Stk"),
        c("ci_gaeste_wc", "WC austauschen 200-400; Vorwandelement Material 200-400 + Einbau 300-600", "Stk")],
    "sanitaer.waschtisch": [
        c("daibau_klempner", "Waschbecken-Montage 150-1.050", "Stk"),
        c("ci_gaeste_wc", "Waschbecken und Armatur 400-800", "Stk"),
        c("ah_bad", "Waschtisch mit Unterschrank 1.200-3.500", "Stk")],
    "sanitaer.therme_tausch": [
        c("reduco_therme", "Gasetagenheizung 1:1 3.500-5.000, Abgasanlage 600-2.500", "psch"),
        c("bosch_at_therme", "Kombitherme 3.500-6.000, Einbau 500-2.500, Abgas 800-2.500", "psch")],
    "sanitaer.rohrbruch": [
        c("daibau_klempner", "Rohrbruch 250-2.150", "psch")],
    # Elektrik
    "elektrik.steckdose": [
        c("elektroklar", "Steckdose 89 (weitere 59), Anfahrt 69", "Stk"),
        c("auftragsglueck", "Steckdose 50-80, mit Leitung 100-150", "Stk"),
        c("ci_elektro", "Steckdose UP 80-150", "Stk")],
    "elektrik.leitung_verlegen": [
        c("hj_steckdosen", "UP 48,20 je lfm inkl. Anfahrt und Dose über 3,5 m; AP 27,38 je lfm über 4 m", "lfm"),
        c("elektroklar")],
    "elektrik.verteiler": [
        c("elektroklar", "Sicherungskasten Wohnung komplett 1.290-2.490", "psch"),
        c("auftragsglueck", "Sicherungskasten 800-2.000", "psch"),
        c("ci_elektro", "UV 12 TE inkl. Montage 500-900, 24 TE 1.000-1.800", "psch"),
        c("werkflow_elektro")],
    "elektrik.stoerungssuche": [
        c("ak_wien_hw", "Elektriker Facharbeiter Ø 121,76 je h; Anfahrt eigener Bezirk Ø 78,37", "h"),
        c("elektroklar", "Stunde 118, Anfahrt 69", "h"),
        c("alboush")],
    "elektrik.e_befund": [
        c("elektro_zentrum", "E-Befund 269 bis 4 Endstromkreise, +19,90 je weiterem", "psch"),
        c("elektroklar", "E-Befund 249/329/429 (EFH 590-890)", "psch"),
        c("werkflow_elektro", "E-Check/Überprüfung 150-300 pauschal", "psch"),
        c("lpz_ev44", "E-Check bis 3 Räume 80, bis 6 Räume/EFH 150", "psch")],
    "elektrik.geraetepruefung": [
        c("ci_elektropruefung", "10 Geräte 6-8, 100 Geräte 3-5, ab 500 Geräte 2-4 je Gerät", "Stk"),
        c("lpz_ev44", "20 ortsveränderliche Geräte 65", "psch")],
    "elektrik.schalter_tauschen": [
        c("elektroklar", "Dimmer/Bewegungsmelder 99", "Stk"),
        c("auftragsglueck", "Schalter 40-70", "Stk")],
    "elektrik.leuchte_montieren": [
        c("elektroklar", "Leuchte 69 (weitere 49)", "Stk"),
        c("auftragsglueck", "Deckenlampe 60-120", "Stk")],
    "elektrik.einbauspots": [
        c("elektroklar", "LED-Spot 39", "Stk"),
        c("auftragsglueck", "Einbauleuchte 100-200", "Stk")],
    "elektrik.rauchmelder": [
        c("lpz_ev44", "Montage Rauchmelder 65", "psch"),
        c("alboush", "Rauchmelder ab 209", "psch")],
    "elektrik.aussensteckdose": [
        c("elektroklar", "Steckdose 89 (weitere 59), Anfahrt 69", "Stk"),
        c("hj_steckdosen", "UP 48,20 je lfm inkl. Anfahrt und Dose; AP 27,38 je lfm", "lfm")],
    "elektrik.herdanschluss": [
        c("elektroklar", "Herd 129", "Stk"),
        c("auftragsglueck", "Herd 80-150", "Stk"),
        c("alboush", "Herd 169", "Stk")],
    "elektrik.datendose": [
        c("alboush", "LAN ab 119 je Dose", "Stk"),
        c("ci_elektro")],
    "elektrik.wallbox": [
        c("adac_wallbox", "Installation EFH 500-3.000; unter 5 m 500-800, 10-20 m 800-1.500", "psch"),
        c("elektroklar", "Wallbox 990-1.490", "psch"),
        c("elektrikshop_nym", "NYM-J 5x6 mm² 6,99 je m", "lfm")],
    "elektrik.verteiler_klein": [
        c("elektroklar", "Verteiler teilweise 490-890, FI nachrüsten 189", "psch"),
        c("auftragsglueck", "FI 150-300", "psch")],
    "elektrik.wohnung_neuinstallation": [
        c("elektroklar", "UP-Neuinstallation 120-180", "m²"),
        c("enbw_elektrik", "Altbau inkl. Rückbau 60-150, Neubau 50-100", "m²"),
        c("ci_elektro"), c("auftragsglueck")],
    "elektrik.smarthome": [
        c("auftragsglueck", "Smart Home 300-800", "psch"),
        c("alboush", "Smart Home ab 669", "psch")],
    "elektrik.gegensprechanlage": [
        c("hj_tuersprech", "EFH 300-1.000; MFH 4 WE ohne Kamera ab 500", "psch"),
        c("alboush", "Gegensprechanlage ab 339/399", "psch")],
    # Trockenbau, Abbruch, Maurer, Metall, Gerüst, Schlüssel, Steinmetz
    "trockenbau.staenderwand": [
        c("daibau_trockenbau", "Ständerwand 12,5 cm gedämmt 49-75, Doppelständer 63-104", "m²"),
        c("ci_trockenbau", "Wand mit Dämmung 65-95, doppelt +20-30 %, Q3 +8-12, Q4 +15-25", "m²"),
        # Wave D newbuild
        c('daibau_trockenbau', 'Abgehängte Decke 42–95 €/m² (Abhängehöhe bis 12,5 cm 42–76, bis 100 cm 60–95); Wandverkleidung Gipskarton einlagig 49,5–71,5, zweilagig 58,5–82,5, wasserfest einlagig 51–74 €/m²; Dämmung einbringen 6–10 €/m²; massive Wand 120–200 €/m²; Trockenbauer 45–85 €/h', 'm²'),
        c('ci_trockenbau', 'Abgehängte Decke Standard 50–70 €/m² (30–120) inkl. MwSt.; nur Arbeit 25–40 €/m²; Q3 +8–12, Q4 +15–25 €/m²; Dämmung +6–50 €/m²', 'm²')],
    "abriss.estrich": [
        c("sanier_estrich", "Estrich entfernen und entsorgen 40-80", "m²"),
        c("ci_estrichleger", "Estrichdemontage 15-30", "m²")],
    "abriss.nichttragende_wand": [
        c("sh_wanddurchbruch", "nichttragende Innenwand Mauerwerk abbrechen und entsorgen 58 (BKI)", "m²"),
        c("daibau_trockenbau", "Abbruch Trennwand 10-20", "m²")],
    "maurer.durchbruch": [
        c("sanier_wanddurchbruch", "Statiker ab 350, Stahlsturz ca. 200, Arbeit nichttragend ab 80, tragend ab 400 je m²", "psch")],
    "maurer.wand_mauern": [
        # Wave D newbuild
        c('nb_mj_porenbeton', 'Innenwand Porenbeton 55–75 €/m² Material und Arbeit, ohne Putz; Material 11,5 cm ca. 25,10 €/m², 24–25 cm 29,60–43,51 €/m²; Maurer 45–65 €/h', 'm²'),
        c('daibau_trockenbau', 'Abgehängte Decke 42–95 €/m² (Abhängehöhe bis 12,5 cm 42–76, bis 100 cm 60–95); Wandverkleidung Gipskarton einlagig 49,5–71,5, zweilagig 58,5–82,5, wasserfest einlagig 51–74 €/m²; Dämmung einbringen 6–10 €/m²; massive Wand 120–200 €/m²; Trockenbauer 45–85 €/h', 'm²'),
    ],
    "metallbau.gelaender": [
        c("ci_metallbau", "Geländer verzinkt 200-350, Edelstahl 350-600, Glasfüllung +100-200", "lfm")],
    "geruest.standard": [
        c("mj_geruest", "5-9 inkl. Auf-/Abbau und 4 Wochen, mit Netz 8-12, Mindestpreis ca. 1.200; "
          "Staubnetz ca. 4, Wetterplane ca. 6, weitere Woche 0,40-1,40 je m²; Dachfangnetz ca. 15, "
          "Konsolen 7-9 je m", "m²"),
        c("ad_ci_geruest", "7-16 inkl. 4 Wochen; weitere Woche 0,50-1,50", "m²")],
    "schluessel.tueroeffnung": [
        c("ak_wien_hw", "Aufsperrdienst Werktag zugefallen 60-200, Ø 133,22; verschlossen Ø 209,35", "psch")],
    "steinmetz.fensterbank": [
        c("mj_fensterbank", "Naturstein 17-50 Material, Montage 21-45, Demontage und Entsorgung 20-25 (brutto)", "lfm")],
    # Tischler, Küche
    "tischler.innentuer": [
        c("ci_tuer", "CPL komplett 250-450, furniert 400-700, gesamt 350-760; Tischler 50-70/h", "Stk")],
    "tischler.einbauschrank": [
        c("ci_einbauschrank", "Basic 500-1.000, Standard 1.000-1.800, Premium 1.800-3.000", "lfm")],
    "tischler.moebelmontage": [
        c("ci_moebelmontage", "Monteur 35-55", "h"),
        c("ci_stundenlohn", "Tischler 55-85", "h")],
    "kueche.montage": [
        c("ci_kueche", "freier Monteur 150-250, Küchenstudio 200-350; Wasseranschluss 80-200, Strom 60-150", "lfm"),
        c("ikea_at_kueche", "99 je METOD-Korpus inkl. Arbeitsplatte und IKEA-Geräte, +79 je Fremdgerät", "Stk")],
    "kueche.demontage": [
        c("ci_kueche", "Abbau und Entsorgung 120-150", "lfm")],
    # Fenster, Glas, Dach
    "fenster.tausch": [
        c("daibau_fenster", "Kunststoff 200-350 je m²; 1 Fenster 90x120 540-900, Kellerfenster 60x80 405-675", "Stk"),
        c("ci_fenster", "Kunststoff 3-fach 600-1.000 je Fenster inkl. Aus- und Einbau; Fensterbank innen und außen 40-100", "Stk"),
        c("ah_fenster", "Element 270-630, Einbau 100-200, Demontage 50-100, Entsorgung 20-30", "Stk")],
    "fenster.rolladen": [
        c("ah_aufsatzrollladen", "Nachrüstung 250-650 je einfachem Fenster inkl. Montage; elektrisch ab 350 (PVC) bzw. 630", "Stk"),
        c("ci_fenster", "Vorbaurollladen 200-500, Rollladenmotor 150-350", "Stk"),
        c("mj_rollladen", "Panzer PVC 20-50, Alu 40-80 je m²", "m²")],
    "fenster.markise": [
        c("mj_markise", "Montage 300-800 pauschal; Elektriker-Anschluss ca. 125; Gelenkarm Material 300-1.800, Kassette 700-4.500", "psch"),
        c("toom_markise", "Montage ab 349 bis 300x200, ohne Anfahrt und Motor", "psch")],
    "glaser.scheibe": [
        c("tl_glaser", "2-fach Isolierglas 95-140 je m², Standardfenster 80x120 175-360; Beispiel 1,2 m² 314", "Stk"),
        c("ak_wien_hw", "Glaser Facharbeiter Ø 106,09 je h (84-143,40)", "h")],
    "dach.ziegel_umdecken": [
        c("sh_dach", "BKI: Abbruch 57 + Lattung 26 + Unterspannbahn 14 + Falzziegel 58 = 155", "m²"),
        c("infina_dach", "Dach neu eindecken ca. 130", "m²")],
    "dach.rinne": [
        c("sh_dach", "BKI: Entwässerung horizontal 135, vertikal 125, Abbruch 17 je m", "lfm"),
        c("infina_dach", "Dachrinne 10 m inkl. Montage ab ca. 1.200", "psch")],
    "dach.flachdach": [
        c("infina_dach", "Flachdach-Abdichtung ca. 60, mit Dämmung ca. 120", "m²")],
    "dach.kaminkehren": [
        c("kehrtarif_wien", "Mindestjahrestarif 79,77; Meister 16,49, Geselle 12,91 je ¼ h", "psch"),
        c("42watt_schornstein", "Gas-Brennwert 30-70, Öl 100-180, Kaminofen 80-150 je Jahr", "psch")],
    # Heizung, Solar
    "heizung.heizkoerper": [
        c("ci_heizkoerper", "Typ 22 inkl. Montage 350-650; Montage allein 150-310 (1,5-2,5 h)", "Stk")],
    "heizung.fussbodenheizung": [
        c("co2online_fbh", "Nasssystem Neubau 45-100, Altbau 65-130 inkl. Estrich-Rückbau 20-30", "m²")],
    "heizung.waermepumpe": [
        c("test_wp", "160 Angebote VZ RLP 20.228-63.061, Ø 36.279", "psch"),
        c("daibau_wp", "Luft-Wasser-WP 6-12 kW Niedertemperatur 10.000-20.000, Hochtemperatur 12.000-32.000", "psch")],
    "heizung.kaminofen": [
        c("biallo_kaminofen", "Anschluss durch Fachbetrieb 200-500, Abnahme 200-500", "psch")],
    "solar.pv_dach": [
        c("42watt_pv", "4-6 kWp 2.090, 9-10 kWp 1.410, 10-12 kWp 1.290, über 16 kWp 1.010 je kWp (0 % USt)", "kWp"),
        c("infina_pv", "schlüsselfertig ohne Speicher 1.000-1.800 je kWp", "kWp"),
        c("solarserver_pvx", "Mainstream-Module 0,135 je Wp (Großhandel)", "Wp")],
    # Umzug, Reinigung, Polster
    "umzug.wohnung": [
        c("mj_umzug", "Ø 55 je m³, 40-80 je m³ ohne Verpacken; Halteverbot 60-120 je Standort", "m³"),
        c("rs_umzug", "Wien 2-Zi 600-900, 3-Zi 800-1.100, 4+ Zi 1.200-1.800; Stockwerk +50", "psch"),
        c("herold_umzug", "Halteverbotszone Wien 52,08", "psch")],
    "umzug.entruempelung": [
        c("herold_entruempelung", "Keller 100-500, kleine Wohnung 300-2.000, große Wohnung 800-3.000", "psch"),
        c("mj_entruempeln", "20-50 je m² Wohnfläche (Messie 38-55); 80 m² ≈ 2.000", "m²"),
        # Wave D newbuild
        c('nb_ci_entruempelung', 'leicht gefüllt 20, vollgestellt 40–50, Messie 60–100 €/m² Wohnfläche; +5–10 % je Stockwerk ohne Lift; Wertanrechnung −10–30 %; Endreinigung (Beispiel 75 m²) 200 €; Sperrmüll-Container 5 m³ 250–400 €; Stundensatz 30–50 € netto', 'm²')],
    "reinigung.grundreinigung": [
        c("tl_reinigung", "Grundreinigung 50-100 m² 280-450, Endreinigung 280-690", "psch")],
    "reinigung.fenster": [
        c("mj_fensterreinigung", "1-flügelig 2,50-6, 2-flügelig 4-10, Dachfenster 6-15; 4-6 Fenster je h; Mindestauftrag 40-80", "Stk"),
        c("tl_reinigung", "Fenster 5-25 je Fenster, typisch 9", "Stk")],
    "reinigung.hausbetreuung": [
        c("oenorm_d2050", "Stiegenhäuser in Wohnhäusern inkl. Gänge, Vollreinigung 65 m² je h", "h"),
        c("tl_reinigung", "Treppenhaus 3 Stockwerke wöchentlich 60-89 je Einsatz", "psch"),
        c("hj_treppenhaus", "8 Parteien, 14-täglich 88,50 je Monat", "psch")],
    "reinigung.schaedlinge": [
        c("adac_kammerjaeger", "Ameisen 170-530, Bettwanzen 250-700, Mäuse/Ratten 140-600, Kakerlaken 160-540", "psch"),
        c("hj_kammerjaeger", "Einzeleinsatz 150-250, Nachkontrolle 100-150", "psch")],
    "reinigung.bauendreinigung": [
        c("tl_reinigung", "Bauendreinigung 3,50-6,50", "m²"),
        c("mj_baureinigung", "Baufein-/Bauendreinigung 4-9", "m²")],
    "reinigung.graffiti": [
        c("ci_fassadenreinigung", "Graffiti-Entfernung 15-40", "m²")],
    "reinigung.polster": [
        c("oenorm_d2050", "Teppich Sprühextrahieren 25 m² je h (Tab. 2)", "h"),
        c("wko_tirol_sonder", "Teppich Sprühextrahieren Material 0,46, Selbstkosten 1,48", "m²"),
        c("tl_reinigung", "Teppichreinigung 3-8", "m²")],
    "reinigung.polstermoebel": [
        c("hj_polster", "50-80 je Sitzfläche, 3-Sitzer 150-240, Anfahrt 55 bzw. 62", "Stk")],
    "reinigung.tiefgarage": [
        c("tl_reinigung", "Tiefgarage 0,80-2,50", "m²")],
    "reinigung.unterhalt_buero": [
        c("mj_bueroreinigung", "Unterhaltsreinigung 1,50-3,50 je m² und Monat", "m²"),
        c("oenorm_d2050", "Büros 180 (Voll) bzw. 250 (Teil) m² je h, Nassräume 60 m² je h", "h")],
    "polster.sofa": [
        c("hj_sofa", "3-Sitzer 950 Stoff + 1.200 Arbeit + 120 Transport = 2.270", "psch"),
        c("mj_polstern", "Sofa neu beziehen 600-2.500; 50-70 je h", "psch")],
    # Montage
    "montage.stunde": [
        c("ci_moebelmontage", "Monteur 35-55", "h"),
        c("mj_moebelmontage", "Monteur 45-75, Anfahrt 18-90", "h")],
    "montage.kueche": [
        c("ci_kueche", "freier Monteur 150-250, Küchenstudio 200-350, Abbau und Entsorgung 120-150", "lfm"),
        c("ikea_at_kueche", "99 je METOD-Korpus", "Stk")],
    "montage.fliegengitter": [
        c("hj_fliegengitter", "Spannrahmen 100x100 120-250 je Fenster; 4 Fenster mit Montage 880", "Stk"),
        c("am_greenox", "Spannrahmen 80-150, Rollosystem 150-300, ohne Montage", "Stk")],
    "montage.innentuer": [
        c("ci_tuer", "nur Montage 120-200 je Tür, mit Demontage und Entsorgung 150-280", "Stk"),
        c("toom_innentuer", "ab 139 je Tür, ab 4 Türen, ohne Anfahrt und Demontage", "Stk")],
    "montage.markise": [
        c("mj_markise", "Montage 300-800 pauschal; Elektriker-Anschluss ca. 125", "psch"),
        c("toom_markise", "ab 349 bis 300x200, ohne Anfahrt und Motor", "psch")],
    "montage.moebel": [
        c("ci_moebelmontage", "PAX 2 m 80-150, Kommode 30-70, Regal 25-60, Wandmontage 30-80", "Stk"),
        c("mj_moebelmontage", "PAX 80-200, Kommode 30-60", "Stk")],
    "montage.regal": [
        c("ci_moebelmontage", "Regal 25-60, Wandmontage (Hängeschrank, TV) 30-80", "Stk")],
    "montage.rollladen": [
        c("mj_rollladen", "Gurt Arbeit 40-80 + Gurt 8-20, Anfahrt 20-30; Standardreparatur 150-210; Motor 100-160", "psch")],
    "montage.schliesszylinder": [
        c("adac_tuerschloss", "einfacher Profilzylinder inkl. Einbau 60-120, höhere Sicherheit 130-250, Arbeit 30-80", "Stk")],
    "montage.tv_wandhalterung": [
        c("mediamarkt_at", "TV Deluxe mit Wandmontage 179 = 59 Lieferung + 120 Service, ohne Halterung", "psch"),
        c("ci_moebelmontage", "Wandmontage (Hängeschrank, TV) 30-80", "Stk")],
    # Gutachter, Kfz, Fahrrad
    "gutachter.bauschaden": [
        c("mj_sachverstaendiger", "90-180 je h; Bauschadengutachten einfacher Fall 800-2.500", "psch"),
        c("jveg_anlage1", "Honorargruppe Nr. 4.3: 114 je h", "h")],
    "kfz.service_klein": [
        c("ak_ooe_werkstatt", "Mechaniker-Stundensatz Ø 139 (50-225,90)", "h")],
    "kfz.reifenwechsel": [
        c("adac_radwechsel", "Räderwechsel in der Werkstatt ca. 100 und mehr; RDKS anlernen 20-50", "psch")],
    "fahrrad.service": [
        c("stz_fahrrad", "Standardinspektion Ø 82,35 (49,30-114,30), ohne Material", "psch"),
        c("bike_mag", "Ø 85 je h, max. ca. 120", "h")],
    # Heizung und Klima (Wave D newheat, heizung_klima.py; pages opened 24.12.2026, figures as that module quotes them)
    "klima.split_montage": [
        c('hk_daibau_klima', 'Split mit Montage 1.550–4.500 €; Montage 1.200–2.500 € (bis 5 m Leitungen, 1 Wanddurchbruch); Gerät 350–1.800 €; jeder weitere Meter 80–120 €/m; Wartung 200–500 €/kpl', 'Stk'),
        c('hk_viessmann_klima_lb', 'Viessmann Ges.m.b.H Leistungsbeschreibung Split-Klimaanlagen: Single-Split pauschal 2.960 € (Leitungen bis 5 m, 1 Wandbohrung bis 40 cm); Kältemittelleitung je weiterem Meter 110 €; Kondensatpumpe 289 €; zusätzliche Wandbohrung 148 €; Wandkonsole 240 €', 'Stk'),
        c('hk_ah_klima', 'Single-Split inkl. Montage 2.100–3.500 €; Einbau ca. 1.500 €; Wartung ca. 200–400 € alle zwei Jahre', 'Stk'),
        c('hk_ci_klima', 'Beispiel 3,5 kW: Gerät 1.200 €, Montage + Leitungen (5 m) 800 €, Kernbohrung 120 €, Elektrik + Inbetriebnahme 300 €; Kältemittelleitung 15–25 €/lfm; Wanddurchbruch 80–150 €; Wartung 120–250 € jährlich', 'Stk'),
        c('hk_adac_klima', 'Monosplit inkl. Montage 2.000–5.000 €; Wartung 100–200 € je Termin, einmal im Jahr', 'Stk'),
    ],
    "klima.wartung": [
        c('hk_daibau_klima', 'Split mit Montage 1.550–4.500 €; Montage 1.200–2.500 € (bis 5 m Leitungen, 1 Wanddurchbruch); Gerät 350–1.800 €; jeder weitere Meter 80–120 €/m; Wartung 200–500 €/kpl', 'Stk'),
        c('hk_adac_klima', 'Monosplit inkl. Montage 2.000–5.000 €; Wartung 100–200 € je Termin, einmal im Jahr', 'Stk'),
        c('hk_ci_klima', 'Beispiel 3,5 kW: Gerät 1.200 €, Montage + Leitungen (5 m) 800 €, Kernbohrung 120 €, Elektrik + Inbetriebnahme 300 €; Kältemittelleitung 15–25 €/lfm; Wanddurchbruch 80–150 €; Wartung 120–250 € jährlich', 'Stk'),
        c('hk_ah_klima', 'Single-Split inkl. Montage 2.100–3.500 €; Einbau ca. 1.500 €; Wartung ca. 200–400 € alle zwei Jahre', 'Stk'),
    ],
    "heizung.notdienst_ausfall": [
        c('hk_akwien_handwerker_2026', 'Installateure Gas-Wasser (Stand 8/2026), Werktag: Monteur 93,60–173,69, Ø 123,56 €/h, Anfahrt eigener Bezirk Ø 42,15 €; 20:00 Uhr: Monteur Ø 243,89 €/h, Anfahrt Ø 101,60 €; Thermen-Werkskundendienst (Stand 10/2026) Werktag: Techniker Ø 175,85 €/h, Anfahrt Ø 140,78 €', 'h'),
        c('hk_adac_notdienst', 'Heizungsmonteur Basisstundensatz 60–100 €/h; Abend bis +50 %, Nacht, Samstagabend, Sonn- und Feiertag bis +100 %', 'h'),
        c('hk_ci_heizungswartung', 'Notdienst am Wochenende ohne Vertrag schnell 300–500 €', 'psch'),
        c('hk_reduco_reparatur', 'Zünd-/Ionisationselektrode 150–300 €; Umwälzpumpe 300–500 €; Ausdehnungsgefäß 200–400 € (Reparatur inkl. Anfahrt und Arbeit)', 'Stk'),
    ],
    "heizung.entlueften_check": [
        c('hk_akwien_handwerker_2026', 'Installateure Gas-Wasser (Stand 8/2026), Werktag: Monteur 93,60–173,69, Ø 123,56 €/h, Anfahrt eigener Bezirk Ø 42,15 €; 20:00 Uhr: Monteur Ø 243,89 €/h, Anfahrt Ø 101,60 €; Thermen-Werkskundendienst (Stand 10/2026) Werktag: Techniker Ø 175,85 €/h, Anfahrt Ø 140,78 €', 'h'),
        c('hk_ista_check', 'Heizungscheck zwischen 100 und 180 €', 'psch'),
        c('hk_ci_heizkoerper', 'Thermostatventil je Stk: manuell 8–20, voreinstellbar 15–35, programmierbar 20–45, Smart 40–80 €; Thermostatventil montieren 15–40 €, 10–15 Min.; Entlüften + Dichtheitsprüfung 20–40 €, 10–20 Min.', 'Stk'),
    ],
    "heizung.thermostatventile": [
        c('hk_vz_abgleich', 'EFH mit 10 Heizkörpern: Grundpaket 750–1.200 € (Heizlast Verfahren A 300–450, Berechnung 250–400, Ventileinstellung je 20–35); Verfahren B zzgl. 400–600; Ventiltausch zzgl. 50–100 € pro Heizkörper; Hocheffizienzpumpe zzgl. 350–550', 'Stk'),
        c('hk_enpal_thermostat', 'Ventilwechsel 80–150 € pro Heizkörper (Material + Arbeit)', 'Stk'),
        c('hk_ci_heizkoerper', 'Thermostatventil je Stk: manuell 8–20, voreinstellbar 15–35, programmierbar 20–45, Smart 40–80 €; Thermostatventil montieren 15–40 €, 10–15 Min.; Entlüften + Dichtheitsprüfung 20–40 €, 10–20 Min.', 'Stk'),
    ],
    "heizung.hydraulischer_abgleich": [
        c('hk_vz_abgleich', 'EFH mit 10 Heizkörpern: Grundpaket 750–1.200 € (Heizlast Verfahren A 300–450, Berechnung 250–400, Ventileinstellung je 20–35); Verfahren B zzgl. 400–600; Ventiltausch zzgl. 50–100 € pro Heizkörper; Hocheffizienzpumpe zzgl. 350–550', 'Stk'),
        c('hk_co2online_abgleich', 'EFH etwa 925 € (650–1.250) inkl. Thermostatventile; Pumpe im Schnitt 400 € brutto', 'psch'),
        c('hk_beg_em_2026', 'BEG EM vom 17.07.2026, in Kraft 21.07.2026: Heizungsoptimierung 15 % (+5 % iSFP), höchstens 5 Wohneinheiten, Mindestinvestition 300 € brutto, Verfahren B', '%'),
    ],
    "boiler.entkalken": [
        c('hk_akwien_handwerker_2026', 'Installateure Gas-Wasser (Stand 8/2026), Werktag: Monteur 93,60–173,69, Ø 123,56 €/h, Anfahrt eigener Bezirk Ø 42,15 €; 20:00 Uhr: Monteur Ø 243,89 €/h, Anfahrt Ø 101,60 €; Thermen-Werkskundendienst (Stand 10/2026) Werktag: Techniker Ø 175,85 €/h, Anfahrt Ø 140,78 €', 'h'),
        c('hk_hj_boiler', 'Entkalken Speicher unter 100 l 100–250 €, über 100 l 150–400 €; Opferanode 70–150 €; Beispiel 80 l: Anfahrt 45 + Entkalken 180 = 225 €', 'Stk'),
        c('mj_boiler', '80-l-Tausch: Sicherheitsgruppe und Kleinteile 100 €', 'Stk'),
    ],
    # Wave D newbuild (newbuild.py; pages opened 24.12.2026, figures as that module quotes them)
    "dachfenster.einbau": [
        c('nb_daibau_dachfenster', 'Austausch 1 Fenster 900–1.500 € (Projektbeispiele); Eindeckrahmen 90–250 €/Stk (78x118 110–210); Kunststoff 55x78 170–500, 78x118 250–650, 114x140 610–950 €/Stk; elektrischer Antrieb 350–900 €/Stk', 'Stk'),
        c('nb_ci_dachfenster', '1:1-Austausch 800–1.500 € je Fenster, gesamt inkl. Einbau 1.000–2.700; Fenster 300–1.500, Eindeckrahmen 50–150, Einbau Dachdecker 300–600, Dämmung und Dampfbremse 150–250, Innenverkleidung 200–400; neue Öffnung: Sparren auswechseln 300–800, Statik 200–500 €', 'Stk'),
    ],
    "haustuer.tausch": [
        c('nb_ah_haustuer', 'Tür ohne Montage: Kunststoff 1.300–3.500, Aluminium 2.000–6.500, Holz 2.500–6.000 €; Montage 300–700; Ausbau und Entsorgung 100–400; Seitenteil/Oberlicht 800–2.000; elektronisches Schloss/Türöffner 150–800; Fingerprint/Motorschloss 900–1.500 €', 'Stk'),
    ],
    "garagentor.tausch": [
        c('nb_ci_garagentor', 'Sektionaltor Standard: Tor 800–1.500, Montage 500–800, 3–5 Std.; Schwingtor: Tor 500–1.000, Montage 300–500, 2–3 Std.; Rolltor: Tor 1.000–2.000, Montage 400–700, 3–4 Std.; Antrieb nachrüsten inkl. Montage 200–400 netto; Demontage altes Tor 100–250, Entsorgung 50–150 netto', 'Stk'),
    ],
    "trockenbau.decke_abhaengen": [
        c('daibau_trockenbau', 'Abgehängte Decke 42–95 €/m² (Abhängehöhe bis 12,5 cm 42–76, bis 100 cm 60–95); Wandverkleidung Gipskarton einlagig 49,5–71,5, zweilagig 58,5–82,5, wasserfest einlagig 51–74 €/m²; Dämmung einbringen 6–10 €/m²; massive Wand 120–200 €/m²; Trockenbauer 45–85 €/h', 'm²'),
        c('nb_ci_trockenbau_kalk', 'Vorsatzschale (Dämmung) 40–70 €/m²; Decke abhängen (Gipskarton) 50–90 €/m²; Stundensatz 40–60 € netto', 'm²'),
        c('ci_trockenbau', 'Abgehängte Decke Standard 50–70 €/m² (30–120) inkl. MwSt.; nur Arbeit 25–40 €/m²; Q3 +8–12, Q4 +15–25 €/m²; Dämmung +6–50 €/m²', 'm²'),
    ],
    "trockenbau.vorsatzschale": [
        c('daibau_trockenbau', 'Abgehängte Decke 42–95 €/m² (Abhängehöhe bis 12,5 cm 42–76, bis 100 cm 60–95); Wandverkleidung Gipskarton einlagig 49,5–71,5, zweilagig 58,5–82,5, wasserfest einlagig 51–74 €/m²; Dämmung einbringen 6–10 €/m²; massive Wand 120–200 €/m²; Trockenbauer 45–85 €/h', 'm²'),
        c('nb_ci_trockenbau_kalk', 'Vorsatzschale (Dämmung) 40–70 €/m²; Decke abhängen (Gipskarton) 50–90 €/m²; Stundensatz 40–60 € netto', 'm²'),
    ],
    "elektrik.zaehlerschrank": [
        c('nb_ci_zaehlerschrank', 'EFH (1 Zähler): Material 400–800, Montage/Arbeitszeit 800–1.500, gesamt 1.500–2.500 €; MFH (4 Zähler): Material 1.000–2.000, Arbeitszeit 1.500–3.000 €', 'Stk'),
    ],
}

# Wave E P03 (handwerker_klein-02/-20): the Austrian Regiestunde. hilfy.at
# (Wien, page undated, opened 24.12.2026 by the finding's verifier): "Alle
# Preise sind Nettopreise plus 20% USt." The page is AT-only, so it earns the
# AT band its first source; the DE sources above are unchanged.
PAGES["hilfy"] = ("https://hilfy.at/", "2026-12", "net", "AT")
JOB_SOURCES["montage.stunde"] = JOB_SOURCES["montage.stunde"] + [
    c("hilfy", "Allrounder erste Stunde 49 €, jede weitere angefangene 15 Min 12 €; "
               "Anfahrt 39 € innerhalb Wien", "h")]

# Wave E P06-data-maler-geruest: the pages opened for the Maler & Gerüst
# package (24.12.2026; figures as written there, VAT as the page states it;
# maler_gold.py has the arithmetic).
PAGES.update({
    "ci_treppenhaus": ("https://www.clean-invoice.com/wissen/allgemein/treppenhaus-renovieren-kosten",
                       "2026-03-17", "unknown", "DE"),
    "herold_maler": ("https://www.herold.at/blog/maler-kosten-preise", "2023-01-16", "unknown", "AT"),
    "hj_garagentor": ("https://www.hausjournal.net/garagentor-streichen-kosten", "2022-02-16",
                      "unknown", "DE"),
    "ci_mikrozement": ("https://www.clean-invoice.com/lexikon/mikrozement", "2026-02-16",
                       "unknown", "DE"),
    "ci_holz_oberflaeche": ("https://www.clean-invoice.com/lexikon/oberflaechenbehandlung-holz",
                            "2026-02-16", "unknown", "DE"),
    "ci_wohnung_streichen": ("https://www.clean-invoice.com/wissen/allgemein/wohnung-streichen-kosten",
                             "2026-03", "unknown", "DE"),
})
JOB_SOURCES.update({
    "maler.treppenhaus": [
        c("ci_treppenhaus", "Wände 5-20 je m² Wandfläche, Decke 10-18; Handlauf aufarbeiten "
                            "35 je lfm (Rechenbeispiel netto)", "m²"),
        c("herold_maler", "Maler 8-16 je m² Fläche, Farbe nicht inbegriffen (allgemein, "
                          "nicht Stiegenhaus)", "m²")],
    "maler.metall_lackieren": [
        c("daibau_maler", "Lackieren von Metallelementen, Acryl inkl. Grundierung 26,30-45; "
                          "Metallzaun 19,50-35", "m²"),
        c("hj_garagentor", "Garagentor Metall 50-90; Material bis 12, Grundierung 3-5", "m²")],
    "maler.dachuntersicht": [
        c("daibau_maler", "Hölzerner Dachvorsprung Lasur 2x 21,80-38; Dachvorsprung "
                          "Fassadenfarbe ohne Maurergerüst 18,70-33", "m²")],
    "maler.mikrozement": [
        c("ci_mikrozement", "Material 30-60, Verarbeitung 80-150, gesamt 110-210", "m²")],
})
JOB_SOURCES["maler.fassade"] = JOB_SOURCES["maler.fassade"] + [
    c("mj_geruest", "Fassadengerüst 5-9 inkl. Auf-/Abbau und 4 Wochen, mit Netz 8-12; "
                    "Verlängerung 0,40-1,40 je Woche", "m²"),
    c("ah_fassade", "Fassadenfarbe Material Dispersion 3-8, Silikonharz 8-15, Silikat 10-18; "
                    "Risse spachteln 3-8 (Zusatz), Putzabplatzungen 15-30", "m²")]
JOB_SOURCES["maler.wdvs"] = JOB_SOURCES["maler.wdvs"] + [
    c("mj_geruest", "Fassadengerüst 5-9 inkl. Auf-/Abbau und 4 Wochen", "m²")]
JOB_SOURCES["maler.holzschutz"] = JOB_SOURCES["maler.holzschutz"] + [
    c("ci_holz_oberflaeche", "Material Lasur Dünnschicht 2-5, Dickschicht 3-6, Hartöl 3-8; "
                             "Schleifen maschinell 10-20; Öl außen alle 1-2 Jahre", "m²")]
JOB_SOURCES["maler.wohnung_komplett"] = JOB_SOURCES["maler.wohnung_komplett"] + [
    c("ci_wohnung_streichen", "80 m² komplett (+ Türen) 2.800-4.800; Tür + Zarge 130-250, "
                              "Fensterrahmen 25-80, Heizkörper 60-120 je Stk", "psch")]
JOB_SOURCES["maler.bodenbeschichtung"] = JOB_SOURCES["maler.bodenbeschichtung"] + [
    c("daibau_maler", "Betonflächen streichen, Dispersion 2 Anstriche 9-20", "m²")]

# Wave E P08-data-sanitaer: the new Sanitär jobs carry their structured
# sources on the job itself (sanitaer_gold_a.py, sanitaer_gold_b.py, pages
# opened 24.12.2026); the entry here only says "nothing to add".
import sanitaer_gold_a as _p08a  # noqa: E402
import sanitaer_gold_b as _p08b  # noqa: E402
for _j in _p08a.JOBS + _p08b.JOBS:
    assert _j.key not in JOB_SOURCES, _j.key
    JOB_SOURCES[_j.key] = []

# Wave E P09b (solar_gold.py, heizung_klima.py klima.*): pages opened
# 24.12.2026, figures as the page states them. 42watt states that no USt is
# charged on the supply and installation of a PV battery (§ 12 Abs. 3 UStG),
# so its battery figures are net; its Anlagencheck figure is not a supply and
# is read as VAT unknown (a second id for the same page).
PAGES.update({
    "p9_adac_speicher": ("https://www.adac.de/rund-ums-haus/energie/versorgung/pv-stromspeicher", "2026-12-03", "unknown", "DE"),
    "p9_42w_speicher": ("https://42watt.de/magazin/pv-speicher-nachruesten", "2026-12-23", "net", "DE"),
    "p9_42w_check": ("https://42watt.de/magazin/pv-speicher-nachruesten", "2026-12-23", "unknown", "DE"),
    "p9_42w_reinigen": ("https://42watt.de/magazin/pv-reinigen", "2026-12-23", "unknown", "DE"),
    "p9_priwatt_tauben": ("https://priwatt.de/blog/taubenschutz-pv-anlage/", "2026-11-19", "unknown", "DE"),
    "p9_gruenes_wartung": ("https://gruenes.haus/wartung-pv-anlage/", "2026", "unknown", "DE"),
    "p9_adac_solarthermie": ("https://www.adac.de/rund-ums-haus/energie/versorgung/solarthermie-kosten-foerderung/", "2026-07-22", "unknown", "DE"),
    "p9_sh_solarthermie": ("https://www.schwaebisch-hall.de/kosten-bauen-sanieren/kosten-haustechnik/kosten-solarthermie.html", "2026-08-17", "unknown", "DE"),
    "p9_herold_solarthermie": ("https://www.herold.at/blog/solarthermie-solaranlage-preise/", "2021-08-03", "unknown", "AT"),
    "p9_co2online_kwl": ("https://www.co2online.de/energie-sparen/heizenergie-sparen/lueften-lueftungsanlagen-fenster/wohnraumlueftung/", "2026-07-23", "unknown", "DE"),
    "p9_sh_lueftung": ("https://schwaebisch-hall.de/kosten-bauen-sanieren/kosten-haustechnik/kosten-lueftungsanlage.html", "2026", "net", "DE"),
})
JOB_SOURCES.update({
    "solar.speicher_nachruesten": [
        c("p9_adac_speicher", "Komplettpaket mit Wechselrichter und Elektriker 400–650 €/kWh; "
                              "Hardware 300–420 €/kWh; 5–10 kWh inkl. Montage 2.500–6.500 €; "
                              "10 kWh nur Gerät 3.100–4.200, inkl. Wechselrichter 4.000–5.200 €; "
                              "Montage und Installation EFH ca. 1.000–3.000 €", "kWh"),
        c("p9_42w_speicher", "Speicher ab 5 kWh rund 300–700 €/kWh (Verbraucherzentrale, Stand "
                             "02.07.2026); Montage EFH 1.000–3.000 € (ADAC); Umbau auf "
                             "Eigenverbrauch ab 200 €, mit neuem Zählerschrank bis etwa 2.000 €; "
                             "keine Umsatzsteuer auf Lieferung und Installation", "kWh"),
        c("infina_pv", "Speicher zu einer 5-kWp-Anlage ca. 5.000–10.000 € zusätzlich; seit "
                       "01.04.2025 wieder 20 % USt auf PV-Anlagen", "psch"),
    ],
    "solar.pv_reinigung": [
        c("p9_42w_reinigen", "10–30 € je kWp; 10-kWp-Anlage komplett 100–300 € (Mittel 150); "
                             "Mindestauftragswert häufig 200–500 €; Thermografie-/Drohnencheck "
                             "50–150 € extra; Schrägdach alle 3–6 Jahre, Flachdach alle 1–3 Jahre", "kWp"),
        c("p9_priwatt_tauben", "Basis-Gittersystem EFH: Material 400–600, Montage 300–500, "
                               "gesamt 700–1.100 €", "psch"),
    ],
    "elektrik.pv_check": [
        c("p9_42w_check", "Anlagencheck (Verbraucherzentrale): Sicherheits- und Leistungsprüfung "
                          "rund 250–300 €", "Stk"),
        c("p9_gruenes_wartung", "Wartung 100–300 € pro Jahr, etwa 20–25 € je kWp, ohne Reinigung; "
                                "Prüfung nach DIN EN 62446-1 alle zwei bis vier Jahre", "Stk"),
    ],
    "heizung.solarthermie": [
        c("p9_adac_solarthermie", "Warmwasser 3.000–6.000 €, Heizungsunterstützung 7.000–10.000 €, "
                                  "Warmwasser und Heizung 7.000–17.000 €; Flachkollektor 250–600, "
                                  "Röhrenkollektor 350–800 €/m²; 1,5 m² (Heizung 3 m²) je Person", "Stk"),
        c("p9_sh_solarthermie", "Warmwasser 4.000–6.000 €, Heizungsunterstützung 8.000–12.000 € "
                                "inklusive Einbau; Flachkollektor 250–600, Röhrenkollektor 350–800 €/m²", "Stk"),
        c("p9_herold_solarthermie", "Warmwasser EFH 5.000–7.000 €, Heizungsunterstützung "
                                    "9.000–12.000 €; Flachkollektor ab ca. 250–300 €/m²", "Stk"),
    ],
    "lueftung.dezentral": [
        c("p9_co2online_kwl", "Dezentrale Anlage EFH 2.500–6.800 € inkl. Einbau (Tabelle), "
                              "ca. 2.500–7.000 € (Text); Wartung 150–350 € pro Jahr", "psch"),
        c("p9_sh_lueftung", "BKI: dezentrales Abluftgerät Altbau ca. 495 €, Gerät mit "
                            "Wärmerückgewinnung Altbau ca. 4.300 € je Stück (netto)", "Stk"),
    ],
})
JOB_SOURCES["solar.pv_dach"] = JOB_SOURCES["solar.pv_dach"] + [
    c("p9_adac_speicher", "Speicher-Hardware 300–420 €/kWh", "kWh")]
JOB_SOURCES["klima.split_montage"] = JOB_SOURCES["klima.split_montage"] + [
    c("hk_daibau_klima", "Multisplit-Klimaanlage 1.500–5.500 € (2–4 Innengeräte), Montage "
                         "1.200–2.500 €, gesamt 2.700–8.000 €; je zusätzliches Innengerät "
                         "300–500 €", "Stk"),
    c("hk_adac_klima", "Multisplit (2–4 Innengeräte) circa 4.000–8.000 €", "Stk")]
JOB_SOURCES["klima.wartung"] = JOB_SOURCES["klima.wartung"] + [
    c("hk_daibau_klima", "Kältemittel nachfüllen (Split 3,5 kW) 100–200 €", "Stk")]
# ── end Wave E P09b ──

# Wave E P10-data-elektrik ────────────────────────────────────────────────
# Pages opened on 24.12.2026 by the package's finding verifier, or by this
# package (elektroklar.at, Verbraucherzentrale Niedersachsen, trustlocal.de
# re-opened); figures as the page gives them. Bands and lines built from
# them are explained beside each job in elektrik_gold.py.
PAGES.update({
    "mj_blitzableiter": ("https://meister-job.de/blitzableiter-kosten/", "2026-09-02", "unknown", "DE"),
    "infina_blitz": ("https://www.infina.at/ratgeber/blitzableiter-und-brandschutz-nachruesten/", "2026-08-18", "unknown", "AT"),
    "vde_blitz": ("https://www.vde.com/de/blitzschutz/infos/gebaeude", "2021-01-28", "unknown", "DE"),
    "trustlocal_sicherheit": ("https://trustlocal.de/kosten/sicherheitstechnik-kosten/", "2026-11-23", "unknown", "DE"),
    "daibau_alarm": ("https://www.daibau.at/baukostenrechner/alarmanlagen", "2026", "unknown", "AT"),
    "mj_sat": ("https://meister-job.de/was-kosten-sat-anlage-installieren/", "2026-09-02", "net", "DE"),
    "mj_nachtspeicher": ("https://meister-job.de/was-kostet-nachtspeicherofen-entsorgen/", "2026-08", "net", "DE"),
    "daibau_infrarot": ("https://www.daibau.at/baukostenrechner/infrarotheizung", "2026", "unknown", "AT"),
    "adac_infrarot": ("https://www.adac.de/rund-ums-haus/energie/versorgung/infrarotheizung/", "2026-11-02", "unknown", "DE"),
    "elektrikshop_uess": ("https://www.elektrikshop.de/installation/verteilereinbau/ueberspannungsschutz-kombiableiter/", "2026-12", "gross", "DE"),
    "smartzone_rauchmelder": ("https://www.smartzone.de/rauchmelderpflicht-2026-wer-einbaut-wer-wartet-wer-zahlt/", "2026-10-19", "unknown", "DE"),
    "vz_rauchmelder": ("https://www.verbraucherzentrale.de/wissen/umwelt-haushalt/rauchmelder-austauschen-wann-es-noetig-ist-und-worauf-sie-achten-sollten-116728", "2026-03-30", "unknown", "DE"),
    "vzn_balkonkraftwerk": ("https://www.verbraucherzentrale-niedersachsen.de/wissen/energie/erneuerbare-energien/lohnt-sich-ein-balkonkraftwerk-120164", "2026-08-24", "unknown", "DE"),
    "solar_red_zs": ("https://solar.red/zaehlerschrank-waermepumpe/", "2026-07", "unknown", "DE"),
})
_P10_SOURCES = {
    # No page prices the job as a whole, so it has no band; elektroklar
    # prices its two ends (the lines are other jobs' coefficients).
    "elektrik.geraete_zuleitung": [
        c("elektroklar", "Steckdose neu setzen inkl. neuer Leitung (Unterputz) 140 bis 220; "
                         "Herd anschließen 129; FI nachrüsten 189", "Stk")],
    "elektrik.raum_neu_verkabeln": [
        c("elektroklar", "Einzelner Raum neu verkabeln 690 bis 1.490", "psch")],
    "elektrik.blitzschutz": [
        c("mj_blitzableiter", "Neubau 2.000–3.000; Nachrüstung 4.200–5.700 (äußerer Blitzschutz "
                              "2.000–2.500, Erdungsanlage 1.200–1.700, innerer 600–1.600; Typ 2 "
                              "199–409, Typ 3 40–109 je Steckdose)", "psch"),
        c("infina_blitz", "Nachrüstung meist zwischen 3.000 und 6.000", "psch")],
    "elektrik.blitzschutz_pruefung": [
        c("vde_blitz", "Prüfung EFH 100–250; Schutzklasse III detaillierte Prüfung alle 4 Jahre, "
                       "Sichtprüfung alle 2 Jahre", "psch")],
    "elektrik.videoueberwachung": [
        c("trustlocal_sicherheit", "150–500 pro Kamera inklusive Installation (Innen 150–300, "
                                   "Außen 250–500, IP 200–400)", "Stk"),
        c("alboush", "Überwachungskamera Installation ab 609", "Stk"),
        c("daibau_alarm", "Überwachungskamera 550–750 €/Stk; IP-Kamera 80–120", "Stk")],
    "elektrik.alarmanlage": [
        c("daibau_alarm", "verkabelt inkl. Planung, Dokumentation, Anfahrt, Montage 2.500–5.000 "
                          "€/Stk; Set 1.500–5.000; Bewegungsmelder außen 15–80, Innensirene "
                          "40–100, Tür-/Fensterkontakt 20–300", "Stk"),
        c("trustlocal_sicherheit", "Alarmanlage mit 8 Meldern 600; Installation Funk 200–500, "
                                   "Kabel 400–800", "psch"),
        c("alboush", "Alarmanlage Installation ab 1.750", "psch")],
    "elektrik.sat_anlage": [
        c("mj_sat", "4 TV Dach: Material 250 (Schüssel mit Quad-LNB 80, Dachsparrenhalter 100, "
                    "Koax 50 m 30, Erdung 40), Arbeit 4 h × 85, Anfahrt 40: 630 netto; "
                    "Multischalter 39–112, Halter 47–129", "psch"),
        c("alboush", "SAT-Anlage installieren 399", "psch")],
    "elektrik.neubau_haus": [
        c("enbw_elektrik", "Neubau 50–100", "m²"),
        c("alboush", "Neubau ab 109 €/m², ab 10.800", "m²")],
    "elektrik.nachtspeicher_demontage": [
        c("mj_nachtspeicher", "schadstofffrei 100–300 je Gerät, asbesthaltig 300–500+; Abklemmen "
                              "50–100; Beispiel 80 + 3 × 150 + 60 + 150 = 740 netto", "Stk")],
    "elektrik.infrarotheizung": [
        c("daibau_infrarot", "Infrarotheizkörper 350 W 140–1.000 €/Stk; Decke 350–600; Spiegel "
                             "370–500; 36 m² Wohnung inkl. Thermostat 900–1.500", "Stk"),
        c("adac_infrarot", "Paneele zwischen rund 65 und 650 (Gerät)", "Stk")],
    "elektrik.ueberspannungsschutz": [
        # Retail device prices, not an installed job: an upper check only.
        c("elektrikshop_uess", "Kombiableiter Typ 1+2 TT/TN-S 194,00–359,99 (Endkundenpreis "
                               "Onlinehandel)", "Stk"),
        c("mj_blitzableiter", "Typ 2 im Zählerschrank 199–409 (Material)", "Stk")],
    "elektrik.rauchmelder_wartung": [
        c("vz_rauchmelder")],
    "elektrik.balkonkraftwerk": [
        # The requirement, no price; the band is `aussensteckdose`'s.
        c("vzn_balkonkraftwerk"),
        c("elektroklar", "Steckdose neu setzen inkl. neuer Leitung (Unterputz) 140 bis 220, "
                         "Anfahrt 69", "Stk")],
}
assert not set(_P10_SOURCES) & set(JOB_SOURCES)
JOB_SOURCES.update(_P10_SOURCES)
JOB_SOURCES["elektrik.zaehlerschrank"] = JOB_SOURCES["elektrik.zaehlerschrank"] + [
    c("solar_red_zs", "VZ RLP: 34 Angebote 09/2025–04/2026, Zählerschrank-Umbau 350–7.765 €, "
                      "Median 2.966, Mittelwert 2.806", "psch")]
JOB_SOURCES["elektrik.rauchmelder"] = JOB_SOURCES["elektrik.rauchmelder"] + [
    c("smartzone_rauchmelder", "Rauchmelder ab etwa 10 €; Ei650 20, Hekatron 25 (Gerät)", "Stk")]
JOB_SOURCES["elektrik.wallbox"] = JOB_SOURCES["elektrik.wallbox"] + [
    c("adac_wallbox", "Standfüße oder Montagestelen 400–1.000 zusätzlich; MFH Tiefgarage "
                      "1.045–5.200 (Stichprobe 2022)", "Stk"),
    c("elektroklar", "Wallbox-Check vor Ort 69, bei Auftrag gutgeschrieben", "psch")]
JOB_SOURCES["elektrik.gegensprechanlage"] = JOB_SOURCES["elektrik.gegensprechanlage"] + [
    c("elektroklar", "Klingel oder Gegensprechanlage reparieren 89 bis 189, Anfahrt 69", "psch")]
JOB_SOURCES["elektrik.herdanschluss"] = JOB_SOURCES["elektrik.herdanschluss"] + [
    c("elektroklar", "Waschmaschine oder Geschirrspüler elektrisch anschließen 89", "Stk")]
JOB_SOURCES["elektrik.leuchte_montieren"] = JOB_SOURCES["elektrik.leuchte_montieren"] + [
    c("elektroklar", "Dimmer oder Bewegungsmelder einbauen 99", "Stk")]
# ── end Wave E P10-data-elektrik ──

# Wave E P11-data-fenster-montage: the new jobs carry their structured
# sources on the job (`fenster_gold.py`, `montage_gold.py`); their entries
# here are empty on purpose.
for _k in ("fenster.raffstore", "fenster.hebeschiebetuer", "fenster.wartung",
           "fenster.rollladen_motorisieren", "garagentor.service",
           "fenster.sicherheitstuer", "fenster.markise_bespannen",
           "barrierefrei.treppenlift", "barrierefrei.haltegriffe", "barrierefrei.rampe",
           "barrierefrei.tuerverbreiterung", "montage.einbruchschutz",
           "montage.arbeitsplatte_tauschen", "montage.kuechenfronten_tauschen",
           "montage.gardinen_sonnenschutz", "montage.katzennetz"):
    assert _k not in JOB_SOURCES, _k
    JOB_SOURCES[_k] = []

# Wave E P13-data-garten: the new garden jobs carry their structured
# sources on the job (`garten_gold.py`); their entries here are empty on
# purpose.
for _k in ("garten.stubbenfraesen", "garten.hecke_roden", "garten.maehroboter_installation",
           "garten.zisterne", "garten.stuetzmauer", "garten.teich",
           "garten.pflaster_reinigung", "garten.erdarbeiten_regie",
           "garten.gruenschnitt_abholung", "garten.garten_roden", "garten.kiesweg",
           "garten.gartenhaus", "garten.baum_pflanzen", "garten.strauchschnitt",
           "garten.kunstrasen", "garten.beetpflege"):
    assert _k not in JOB_SOURCES, _k
    JOB_SOURCES[_k] = []

# ── Wave E P14-data-service ─────────────────────────────────────────────
# Pages opened by the package's finding verifiers (catalogue/cat-e search,
# 24.12.2026); figures as the page prints them. The jobs are in
# service_gold.py, the changes to existing jobs in wide3.py.
PAGES.update({
    "p14_ci_hausmeister": ("https://www.clean-invoice.com/hausmeisterservice/kosten-und-kalkulation-hausmeisterservice", "2026-02-11", "unknown", "DE"),
    "p14_adac_wespen": ("https://www.adac.de/der-adac/ueber-uns-se/zuhause/wann-kammerjaeger-fuer-wespennest/", "2026-06", "unknown", "DE"),
    "p14_rs_wespen": ("https://www.regionalsuche.at/wespennest-entfernen-in-wien-firmen-kosten/", "2025-04-01", "unknown", "AT"),
    "p14_mj_lift": ("https://meister-job.de/was-kostet-umzugslift-mieten/", "2026-09-02", "gross", "DE"),
    "p14_tl_umzug": ("https://trustlocal.de/kosten/umzugsunternehmen-kosten/", "2026-12-11", "unknown", "DE"),
    "p14_mj_klavier": ("https://meister-job.de/was-kostet-klavier-transportieren/", "2026-09-02", "unknown", "DE"),
    "p14_herold_klavier": ("https://www.herold.at/blog/?p=176747", "2022-05-31", "unknown", "AT"),
    "p14_rp_entruempelung": ("https://rechner-portal.de/haushalt-wohnen/kosten-gebuehren/entruempelung-kosten-rechner", "2026-11-04", "unknown", "DE"),
    "p14_hj_teppich": ("https://www.hausjournal.net/teppichreinigung-kosten", "2023-03-16", "unknown", "DE"),
    "p14_hj_matratze": ("https://www.hausjournal.net/matratzenreinigung-kosten", "2023-03-14", "unknown", "DE"),
    "p14_hj_einlagern": ("https://www.hausjournal.net/moebel-einlagern-kosten", "2023-03-22", "unknown", "DE"),
    "p14_ganzwien_reinigung": ("https://www.ganz-wien.at/immobilien-wohnen/reinigungsfirma-gebaeudereinigung.html", "2026", "unknown", "AT"),
    # Opened 24.12.2026; "Last Updated on: 12th Februar 2019", list "inkl. Mwst".
    "p14_herold_teppich": ("https://www.herold.at/blog/teppichreinigung", "2019-02-12", "gross", "AT"),
})
JOB_SOURCES.update({
    "hausmeister.pauschale_we": [
        c("p14_ci_hausmeister", "6 WE 40–60, 20 WE 25–40, ab 50 WE 20–30 € je WE und Monat; "
                                "Pauschalvertrag WEG 25–60; Stundensatz 30–50 € netto", "Stk")],
    "reinigung.haushalt_regelmaessig": [
        c("tl_reinigung", "Unterhaltsreinigung 22–40 € je Stunde netto; regelmäßige "
                          "Wohnungsreinigung 60–190 € pro Einsatz", "h"),
        c("p14_ganzwien_reinigung", "Haushaltsreinigung ab ca. 24 € je Stunde", "h")],
    "schaedlinge.wespennest": [
        c("p14_adac_wespen", "frei hängend 50–100, Rollladenkasten/Fassade 100–180, "
                             "Dachziegel/Dachboden 150–250, mit Gerüst ab 250 €", "Stk"),
        c("p14_rs_wespen", "Mo–Sa 119 € ohne MwSt, So/Feiertag/nach 20 Uhr 145 € ohne MwSt; "
                           "kleines Nest 80–120, großes 150–250 €", "Stk")],
    "umzug.klavier": [
        c("p14_mj_klavier", "Pianino ebenerdig innerstädtisch 120–180, Stutzflügel 280–450, "
                            "Konzertflügel 400–700 €; Etagenzuschlag 25–100 € je Etage; "
                            "Stimmen 80–120; Höherversicherung 50–150", "Stk"),
        c("p14_herold_klavier", "Klavier 120 € Erdgeschoss zu Erdgeschoss, +25 € je Stockwerk", "Stk")],
    "umzug.einlagerung": [
        c("p14_hj_einlagern", "20–50 € je m² Lagerfläche und Monat; Lagerfläche etwa 20 % "
                              "der Wohnfläche", "m²"),
        c("p14_tl_umzug", "Einlagerung 30–50 € je m³ und Monat", "m³")],
    "umzug.helfer_kleintransport": [
        c("mj_umzug", "Möbelpacker 25–45 € je Stunde und Person; 3 Personen mit 7,5-t-Lkw "
                      "90–180 € je Stunde; Privathelfer 13–20 €", "h")],
    "reinigung.teppichwaesche": [
        c("p14_hj_teppich", "Maschinenwäsche 15–20, Handwäsche 20–35, Seide/Viskose 35–55 € je m²; "
                            "Spannen/Latexieren +20–30", "m²"),
        c("p14_herold_teppich", "Maschinenteppiche 8–13, Woll- und Hochflor 12–18, Orientteppich "
                                "(handgeknüpft) 14–18, Seide 17–30 € je m² inkl. MwSt. (Wien)", "m²")],
    "reinigung.hartboden_grund": [
        c("wko_tirol_sonder", "PVC nass mit Einpflege 18 m²/h, Linoleum 12, Stein nass mit "
                              "Einpflege 12, Fliesen nass 45, Parkett nachölen 35 m²/h "
                              "(Selbstkosten, ohne Gewinn)", "m²")],
    # No page with a price was opened for these: hidden, no band.
    "reinigung.sonderreinigung": [],
    "schaedlinge.taubenabwehr": [],
    "gastro.fettabscheider_wartung": [],
    "brandschutz.feuerloescher_wartung": [],
})
# The new lines on existing jobs (wide3.py). Each job's declared confidence
# caps what these earn, so no confidence or band moves with them.
JOB_SOURCES["umzug.wohnung"] = JOB_SOURCES["umzug.wohnung"] + [
    c("p14_mj_lift", "Möbellift mit Bediener: 1 h ca. 150 (Anfahrt bis 25 km), 2 h ca. 170, "
                     "3 h ca. 295 € inkl. MwSt", "psch"),
    c("p14_tl_umzug", "Möbelab- und -aufbau 50–150 € je Möbelstück; Klaviertransport 200–500 €", "Stk"),
    c("mj_umzug", "Packmaterial-Pauschale rund 150 € (60 m²); zusätzliche Transportversicherung "
                  "etwa 50 €", "psch"),
    c("p14_herold_klavier", "Klavier 120 € Erdgeschoss zu Erdgeschoss", "psch")]
JOB_SOURCES["umzug.entruempelung"] = JOB_SOURCES["umzug.entruempelung"] + [
    c("p14_rp_entruempelung", "normal 0,3 m³ je m² Wohnfläche, Messie 0,8, Spanne 0,2–0,8; "
                              "Keller +15 %", "m³/m²")]
JOB_SOURCES["reinigung.polstermoebel"] = JOB_SOURCES["reinigung.polstermoebel"] + [
    c("p14_hj_matratze", "70–120 € je Matratze; ab 160 cm Breite 90–140", "Stk")]
JOB_SOURCES["reinigung.grundreinigung"] = JOB_SOURCES["reinigung.grundreinigung"] + [
    c("tl_reinigung", "Grundreinigung inkl. Desinfektion 350–750", "psch")]
# ganz-wien.at prices the Wintergarten line (2–4 € je m² Glasfläche), not the
# per-sash band, so it is cited without a figure and earns the band nothing.
JOB_SOURCES["reinigung.fenster"] = JOB_SOURCES["reinigung.fenster"] + [
    c("p14_ganzwien_reinigung")]
# ── end Wave E P14-data-service ──

# Where a band was converted from gross figures to net when it was set, the
# sources alone say "gross"; the generator comment beside the band says what
# was done, and this records it (E18). job -> {country: vat}.
_NET = {"AT": "net", "DE": "net"}
BAND_VAT_DECLARED = {
    # Converted: the comment beside the band shows the gross figure divided
    # by 1.2 (AT) or 1.19 (DE), or the review's net figure for it.
    "maler.wdvs": _NET,                       # 110-170 net is the review's figure
    "sanitaer.armatur": _NET,                 # 250-600 gross = 210-504 net
    "sanitaer.badewanne_tausch": _NET,        # 2,000-4,500 gross = 1,681-3,782 net
    "sanitaer.wanne_zu_dusche": _NET,         # 4,000-7,000 gross = 3,361-5,882 net
    "sanitaer.duschkabine": _NET,             # 677-1,190 gross = 569-1,000 net
    "sanitaer.boiler": _NET,                  # ≈1,056 gross = 887 net
    "sanitaer.bad_komplett": _NET,            # 1,200-3,500 gross = 1,008-2,941 net
    "tischler.innentuer": _NET,               # 350-760 gross = 294-639 net
    "kueche.montage": _NET,                   # 200-350 gross = 168-294 net
    "dach.ziegel_umdecken": _NET,             # BKI 155 gross = 130 net
    "dach.rinne": _NET,                       # BKI 135 gross = 113 net
    "heizung.heizkoerper": _NET,              # DE 350-650 gross / 1.19
    "heizung.waermepumpe": _NET,              # AT 12-32k gross / 1.2; DE review net
    "montage.kueche": _NET,                   # 126-210 net (clean-invoice / 1.19)
    "montage.innentuer": _NET,                # converted in Wave D (wide3.py)
    "montage.markise": _NET,                  # review: 300-800 gross = 252-672 net
    "montage.rollladen": _NET,                # 68-210 gross = 57-175 net
    "montage.schliesszylinder": _NET,         # review: ADAC 60-250 gross = 50-210 net
    "schluessel.tueroeffnung": _NET,          # AK Wien Ø 133 gross = 111 net
    "steinmetz.fensterbank": _NET,            # two banks 320 gross ≈ 90 net per lfm
    "tischler.einbauschrank": _NET,           # review: 500-1,800 gross = 420-1,510 net
    "kueche.demontage": _NET,                 # review: 120-150 gross = 100-126 net
    # AT: Kehrtarif 79.77 gross = 66.48 net (schema.py). DE: band 50-130
    # inside 42watt's 30-180 gross yearly costs; net by convention.
    "dach.kaminkehren": _NET,
    # Elektrik and Fenster: the module states that every gross source is
    # converted at 20 % / 19 % (elektrik_deep.py docstring; wide2.py
    # "Fenster & Türen").
    **{k: _NET for k in (
        "elektrik.steckdose", "elektrik.verteiler", "elektrik.stoerungssuche",
        "elektrik.e_befund", "elektrik.schalter_tauschen", "elektrik.leuchte_montieren",
        "elektrik.einbauspots", "elektrik.aussensteckdose", "elektrik.herdanschluss",
        "elektrik.wallbox", "elektrik.verteiler_klein", "elektrik.wohnung_neuinstallation",
        "fenster.markise", "glaser.scheibe")},
    # Wave E P10-data-elektrik: elektroklar 690-1,490 gross / 1.2 = 575-1,242
    # (DE takes the AT band); the Balkonkraftwerk takes aussensteckdose's.
    "elektrik.raum_neu_verkabeln": _NET, "elektrik.balkonkraftwerk": _NET,
    # No band: the gross elektroklar figures are cited, the lines are net.
    "elektrik.geraete_zuleitung": _NET,
    # The AT figure on the Gegensprechanlage is elektroklar's repair price,
    # converted for the repair's band (elektrik_deep.py); the tausch band is
    # the review's net figure.
    "elektrik.gegensprechanlage": {"AT": "net"},
    # Net by the catalogue's convention ("EUR net", schema.py): the band was
    # not read off the gross page cited beside it, which only corroborates
    # it, and it is not that page's gross figure.
    "maler.risse_sanieren": {"DE": "net"},    # band 9-30/lfm; page 5-30 per m² gross
    "trockenbau.staenderwand": {"DE": "net"}, # band 45-90; page 65-95 gross ≈ 55-80 net
    "sanitaer.therme_wartung": {"DE": "net"}, # band 175-300; Brötje 310/365 gross = 260/307 net
    "montage.tv_wandhalterung": {"AT": "net"},  # band 90-240; MediaMarkt 120 gross = 100 net
    # Heizung und Klima (Wave D newheat, heizung_klima.py): the AT bands are
    # the AK Wien 2026 gross hourly and Anfahrt averages divided by 1.2, as
    # the comment beside each band shows.
    "heizung.notdienst_ausfall": {"AT": "net"},  # (123.56 + 42.15) / 1.2 = 138 to 337
    "heizung.entlueften_check": {"AT": "net"},   # 123.56 / 1.2 = 103 to (173.69 + 104.40) / 1.2
    "boiler.entkalken": {"AT": "net"},           # 138 to (2 x 123.56 + 42.15) / 1.2 + ≤ 30
}

# Wave E P07-data-boden-fliesen: the new floor jobs carry their pages
# (boden_gold.py, opened 24.12.2026); the Balkon band is clean-invoice's
# gross 150-350 divided by 1.19 = 126-294 net; it has no Austrian band.
from boden_gold import P07_JOB_SOURCES as _P07_SOURCES  # noqa: E402
assert not set(_P07_SOURCES) & set(JOB_SOURCES), "P07 job already has sources"
JOB_SOURCES.update(_P07_SOURCES)
BAND_VAT_DECLARED["fliesen.balkon_sanierung"] = _NET

# Wave E P09a (heizung_gold.py, heizung.waermepumpe options): pages opened
# 24.12.2026, figures as the page states them. The energie-noe guide is
# undated on the page; its date is the PDF's creation date (25.08.2020).
PAGES.update({
    "p09a_co2online_wartung": ("https://www.co2online.de/energie-sparen/heizenergie-sparen/heizkosten-sparen/heizungswartung/", "2026-05-05", "unknown", "DE"),
    "p09a_daikin_wp": ("https://www.daikin.de/content/dam/Internet-DAG/local_content/formulare/2026/wartungsauftrag/03_Wartungsauftrag%20WP_mit%20Preisen_2026_v1.pdf", "2026-04", "gross", "DE"),
    "p09a_daibau_heizungsrep": ("https://www.daibau.at/baukostenrechner/heizungsreparatur", "2026", "unknown", "AT"),
    "p09a_mitterhuemer_wp": ("https://www.mitterhuemer.at/wp-content/uploads/2026/03/Wartungsvertrag-Abo_Waermepumpe_2026-latest.pdf", "2026-03-10", "gross", "AT"),
    "p09a_energie_noe_oeltank": ("https://www.energie-noe.at/download/Ratgeber-Oeltankentsorgung.pdf", "2020-08", "unknown", "AT"),
    "p09a_42watt_oeltank": ("https://42watt.de/magazin/oeltank-entsorgen", "2026-10-16", "unknown", "DE"),
    "p09a_ah_pellet": ("https://www.aroundhome.de/heizung/pelletheizung/", "2026-08-12", "unknown", "DE"),
    "p09a_sh_heizung": ("https://www.schwaebisch-hall.de/wohnen-und-leben/energie-sparen/heizung/neue-heizung-kosten.html", "2026-11-06", "net", "DE"),
    "p09a_daibau_kamin": ("https://www.daibau.at/baukostenrechner/kaminsanierung", "2026", "unknown", "AT"),
    "p09a_ci_schornstein": ("https://www.clean-invoice.com/wissen/allgemein/schornstein-sanieren-kosten", "2026-02", "unknown", "DE"),
    "p09a_co2online_fraesen": ("https://www.co2online.de/modernisieren-und-bauen/heizung/fussbodenheizung/fussbodenheizung-fraesen/", "2026-05-08", "unknown", "DE"),
    "p09a_enbw_check": ("https://www.enbw.com/blog/wohnen/modernisieren-und-bauen/heizungscheck-so-funktioniert-das-pruefverfahren-fuer-heizungen/", "2026-01-22", "unknown", "DE"),
    "p09a_enpal_wp": ("https://www.enpal.de/waermepumpe/kosten", "2026-12-14", "unknown", "DE"),
})
JOB_SOURCES.update({
    "heizung.wartung": [
        c("p09a_co2online_wartung", "EFH 130 m²: Gas 80-220, Öl 120-260, Pellet 110-370, "
                                    "Wärmepumpe 110-220 € je Wartung", "psch"),
        c("p09a_daikin_wp", "Wartung WP bis 8 kW 215,39 €, bis 20 kW 242,76 €, "
                            "Auftragspauschale 172,55 € (inkl. 19 % MwSt.)", "psch"),
        c("p09a_daibau_heizungsrep", "Wärmepumpe Wartung 144-240 €; Technikerstunde 70-90 €",
          "psch"),
        c("p09a_mitterhuemer_wp", "Einzelwartung ab 320 €, im Wartungsvertrag "
                                  "(Sammelwartung) ab 285 € (inkl. MWSt.)", "psch")],
    "heizung.oeltank_entsorgen": [
        c("p09a_energie_noe_oeltank", "Kunststofftank 300-1.700, Stahltank 400-2.000, "
                                      "Erdtank 600-4.000 €", "Stk"),
        c("p09a_42watt_oeltank", "Kunststoff 1.000 l 350-700, 5.000-6.000 l 450-950; Stahl "
                                 "1.000 l 700-1.000; Erdtank 950-2.500, Stilllegung 1.800-4.000; "
                                 "Restöl 150-500 je angefangene 1.000 l", "Stk")],
    "heizung.pelletheizung": [
        c("p09a_ah_pellet", "18.000-32.000 € mit Einbau (Kessel 9.000-15.000, Lager "
                            "1.000-3.000, Fördersystem 1.000-2.000, Puffer 1.500-3.000, "
                            "Montage 4.000-6.000, Schornstein 1.500-3.000)", "psch"),
        c("p09a_sh_heizung", "BKI Q3/2026 netto: Pellet bis 15 kW Neubau 27.500, Altbau "
                             "29.000; bis 25 kW 31.000 / 33.000", "psch")],
    "heizung.kamin_sanieren": [
        c("p09a_daibau_kamin", "Edelstahlspule Ø 180 mm 100-140 €/lm; Rauchfangsanierung "
                               "ca. 5-10 m 1.080-1.800 €", "lfm"),
        c("p09a_ci_schornstein", "Edelstahlrohr einziehen 100-240 €/m, Kunststoff (PPs) "
                                 "60-120 €/m; 8 m gesamt 1.310-2.830 €", "lfm")],
    "heizung.fbh_fraesen": [
        c("p09a_co2online_fraesen", "fräsen und Rohre verlegen 20-60 €/m², verfüllen 5-10, "
                                    "Belag entfernen 5-20; insgesamt 30-90 €/m² + "
                                    "Heizungsanschluss 300-1.500 €", "m²")],
    "heizung.heizungspruefung": [
        c("p09a_enbw_check", "Heizungscheck nach § 60b GEG, reine Prüfung 100-180 €", "psch")],
})
JOB_SOURCES["heizung.waermepumpe"] = JOB_SOURCES["heizung.waermepumpe"] + [
    c("p09a_enpal_wp", "Zählerschrank/Zählerplatz 500-2.500, Elektrische Anpassungen "
                       "300-1.200, Anpassung Heizkreis (Puffer) 1.000-3.000, Erdbohrung "
                       "50-80 €/m; Erdwärme 35.000-57.000, Wasser-Wasser 42.000-68.000", "psch"),
    c("daibau_wp", "Sole-Wasser 18.000-49.000, Tiefenbohrung 50-120 €/m, Flächenkollektor "
                   "200 m² 6.700-12.000, zwei Brunnen 6.000-14.000", "psch")]


# Wave E P12-data-dach-bau: the new jobs carry their sources inline
# (`dach_gold.py`, `bau_gold.py`), each opened by the package or by the
# finding's verifier; the entries here say so. Bands read from gross pages are
# converted to net on the job (`dach_gold.G`) and declared "net" here; the
# Asbest-Bodensanierung has no band, and its one figured page is gross.
JOB_SOURCES.update({k: [] for k in (
    "dach.rinne_reinigen", "dach.reparatur", "dach.wartung", "dach.reinigung",
    "dach.schneefang", "dach.begruenung", "ueberdachung.terrassendach",
    "ueberdachung.carport", "ueberdachung.lamellenpergola",
    "montage.ueberdachung_bausatz", "vordach.montage", "dach.gaube",
    "daemmung.oberste_geschossdecke", "daemmung.kellerdecke", "daemmung.kerndaemmung",
    "daemmung.zwischensparren", "maurer.horizontalsperre",
    "maurer.kellerabdichtung_innen", "maurer.kellerabdichtung_aussen", "putz.innenputz",
    "putz.fassade_verputzen", "beton.kernbohrung", "beton.bodenplatte",
    "abriss.entkernung", "abriss.gebaeude", "asbest.probe_analyse",
    "asbest.sanierung_boden", "steinmetz.grabmal_neu", "steinmetz.nachbeschriftung",
    "steinmetz.grabmal_abbau", "gutachter.energieberatung_isfp")})
BAND_VAT_DECLARED.update({
    "ueberdachung.carport": {"DE": "net"},      # clean-invoice inkl. MwSt.
    "daemmung.kerndaemmung": {"AT": "net", "DE": "net"},     # meister-job 28-30 brutto
    "putz.innenputz": {"DE": "net"},            # clean-invoice 15-26 brutto
    "putz.fassade_verputzen": {"DE": "net"},    # clean-invoice 35-60 brutto
    "gutachter.energieberatung_isfp": {"AT": "net", "DE": "net"},  # 42watt inkl. MwSt.
    "asbest.sanierung_boden": {"AT": "net", "DE": "net"},    # no band; rechner-portal brutto, converted
})
# end Wave E P12-data-dach-bau


# ── Checks and derivations ───────────────────────────────────────────────
# Maler audit: the new jobs carry their own pages (audit_maler.py).
JOB_SOURCES.update({k: [] for k in (
    "maler.regie", "maler.kleinreparatur", "maler.fliesen_lackieren", "maler.kuechenfronten",
    "maler.holzdecke", "maler.haustuer_lackieren", "maler.treppe_lackieren",
    "maler.stuckleisten", "maler.klimaplatten", "maler.fensterlaeden")})
# Gross in the survey and on the page, divided by 1.2 and 1.19 for the band.
BAND_VAT_DECLARED.update({"maler.regie": _NET, "maler.haustuer_lackieren": _NET})

# Elektrik audit: the new jobs carry their own pages (audit_elektrik.py); the
# pages below back what was corrected on the existing ones (all opened on
# 1 January 2027).
JOB_SOURCES.update({k: [] for k in (
    "elektrik.regie", "elektrik.erdung", "elektrik.erdkabel", "elektrik.badluefter",
    "elektrik.baustrom", "elektrik.gartenbeleuchtung", "elektrik.notstrom",
    "elektrik.wechselrichter", "elektrik.pv_anschluss", "elektrik.notlicht_pruefung",
    "elektrik.wlan", "elektrik.treppenhauslicht")})
# AK Wien and the firm's hour are gross, divided by 1.2 for the AT band.
BAND_VAT_DECLARED["elektrik.regie"] = _NET
PAGES.update({
    "ci_erdkabel": ("https://www.clean-invoice.com/lexikon/erdkabelverlegung", "2026-03-30", "unknown", "DE"),
    "ci_elektro_kosten": ("https://www.clean-invoice.com/wissen/allgemein/elektroinstallation-kosten", "2026-03", "unknown", "DE"),
    "mj_elektriker": ("https://meister-job.de/elektriker-job/", "2026-09-02", "unknown", "DE"),
    "daibau_elektro": ("https://www.daibau.at/baukostenrechner/elektroinstallationen", "2026-02-04", "unknown", "AT"),
    "tirol_balkon": ("https://www.tirol.gv.at/fileadmin/themen/umwelt/wasser_wasserrecht/Downloads/Balkonanlagen_Informationsblatt.pdf", "2024-03-19", "unknown", "AT"),
    "dehn_ds273": ("https://www.dehn.de/sites/default/files/media/files/FAQ-DIN-VDE-0100-443-534-DS273-DE_1.pdf", "2021-11", "unknown", "DE"),
    "hj_tuersprech_2022": ("https://www.hausjournal.net/tuersprechanlage-preise", "2022-11-09", "unknown", "DE"),
    "elektrikshop_nyy": ("https://www.elektrikshop.de/nyy-j-5x2-5-erdkabel.html", "2026-12", "gross", "DE"),
})
for _k, _rows in {
    "elektrik.wallbox": [c("ci_erdkabel", "NYY-J 5×6 mm² 8–15 €/m, PE-Schutzrohr 2–4 €/m", "lfm")],
    "elektrik.neubau_haus": [
        c("werkflow_elektro", "Elektroinstallation Neubau 90–130 €/m²", "m²"),
        c("ci_elektro_kosten", "Neubau Mindestausstattung 70–100, Standard 100–130 €/m²", "m²"),
        c("mj_elektriker", "Elektroinstallation Neubau 119–149 €/m²", "m²")],
    "elektrik.steckdose": [
        c("elektroklar", "Steckdose neu setzen inkl. neuer Leitung (Unterputz) 140 bis 220; "
                         "Anfahrt 69", "Stk")],
    "elektrik.herdanschluss": [
        c("daibau_elektro", "Backofen anschließen 60–110", "Stk"),
        c("elektrikshop_nyy", "NYY-J 5×2,5 mm² 3,30 €/m", "lfm")],
    "elektrik.gegensprechanlage": [
        c("hj_tuersprech_2022", "Audio-Set 305 + Montage 180 = 485", "psch")],
    "elektrik.balkonkraftwerk": [
        # The rule, no price.
        c("tirol_balkon")],
    "elektrik.zaehlerschrank": [c("dehn_ds273")],
}.items():
    JOB_SOURCES[_k] = JOB_SOURCES[_k] + _rows
# ── end Elektrik audit ──


def shape_errors(src):
    """What is wrong with one source dict (empty list = fine)."""
    if not isinstance(src, dict):
        return [f"not a dict: {src!r:.60}"]
    errs = []
    if tuple(sorted(src)) != tuple(sorted(KEYS)):
        errs.append(f"keys {sorted(src)} != {sorted(KEYS)}")
        return errs
    if not str(src["url"]).startswith("https://"):
        errs.append(f"url not https: {src['url']!r}")
    if src["vat"] not in VATS:
        errs.append(f"vat {src['vat']!r}")
    if src["country"] not in COUNTRIES:
        errs.append(f"country {src['country']!r}")
    if src["figure"]:
        if not src["unit"]:
            errs.append("figure without unit")
        if not _DATE.match(src["as_of"]):
            errs.append(f"as_of {src['as_of']!r}")
    elif src["as_of"] and not _DATE.match(src["as_of"]):
        errs.append(f"as_of {src['as_of']!r}")
    return errs


def _for(sources, country):
    """The well-formed sources with a figure for `country`; a malformed one
    earns nothing (and fails the export on its own)."""
    return [s for s in sources if not shape_errors(s) and s["figure"]
            and s["country"] in (country, "AT+DE")]


def derived_confidence(sources, country):
    """high: two or more pages with a figure for the country; medium: one;
    low: none. Counted per distinct URL."""
    n = len({s["url"] for s in _for(sources, country)})
    return "high" if n >= 2 else "medium" if n == 1 else "low"


def confidence_by_country(job):
    """What the card shows per country: the declared confidence, capped by
    what that country's sources earn."""
    return {c_: min(job.confidence, derived_confidence(job.sources, c_), key=RANK.get)
            for c_ in ("AT", "DE")}


def max_derived(job):
    return max((derived_confidence(job.sources, c_) for c_ in ("AT", "DE")), key=RANK.get)


# Bands built to be net whatever the VAT reading of their sources, per
# country: `de_bands.py` turns a figure of unstated VAT into a band that holds
# under both readings (low end /1.19, high end as is), so its DE bands are net
# by construction even where no source says "netto". Filled by
# `de_bands.apply`; a declaration here, unlike BAND_VAT_DECLARED, also settles
# sources of unknown or mixed VAT, because the conversion rule is written
# down beside each band.
NET_BY_CONSTRUCTION = {}


def band_meta(job):
    """Per country: which country's figured sources back the band (its own,
    else the other one's, else "none" — int-08), what VAT they quote (all net
    → net, all gross → gross, else unknown; BAND_VAT_DECLARED settles the
    all-gross case), and the newest date among them."""
    out = {"band_source_country": {}, "band_vat": {}, "band_as_of": {}}
    for ctry in ("AT", "DE"):
        own = _for(job.sources, ctry)
        other = _for(job.sources, "DE" if ctry == "AT" else "AT")
        backing = own or other
        out["band_source_country"][ctry] = (
            ctry if own else ("DE" if ctry == "AT" else "AT") if other else "none")
        vats = {s["vat"] for s in backing}
        derived = ("net" if vats == {"net"} else "gross" if vats == {"gross"}
                   else "unknown")
        # A declaration settles a band whose sources are all gross (it was
        # converted: "net"; or it was not: "gross"). It does not turn sources
        # that never state their VAT into a net band.
        declared = (job.band_vat or {}).get(ctry)
        out["band_vat"][ctry] = (declared if declared == "gross"
                                 or (declared and derived == "gross") else derived)
        if ctry in NET_BY_CONSTRUCTION.get(job.key, ()):
            out["band_vat"][ctry] = "net"
        dates = sorted(s["as_of"] for s in backing if s["as_of"])
        out["band_as_of"][ctry] = dates[-1] if dates else ""
    return out


def apply(jobs):
    """Attach the structured sources and declared band VAT. Every job must
    have an entry (an empty list says "no source", on purpose), and every
    entry must name a job."""
    keys = {j.key for j in jobs}
    missing = sorted(keys - set(JOB_SOURCES))
    assert not missing, f"jobs with no JOB_SOURCES entry: {missing}"
    stray = sorted(set(JOB_SOURCES) - keys) + sorted(set(BAND_VAT_DECLARED) - keys)
    assert not stray, f"JOB_SOURCES / BAND_VAT_DECLARED for jobs that do not exist: {stray}"
    for j in jobs:
        have = list(j.sources)
        seen = {(s.get("url"), s.get("figure")) for s in have if isinstance(s, dict)}
        j.sources = have + [s for s in JOB_SOURCES[j.key]
                            if (s["url"], s["figure"]) not in seen]
        if j.key in BAND_VAT_DECLARED:
            j.band_vat = {**BAND_VAT_DECLARED[j.key], **(j.band_vat or {})}

# Garten audit: the new jobs carry their own pages (audit_garten.py).
import audit_garten as _audit_garten  # noqa: E402
JOB_SOURCES.update({j.key: [] for j in _audit_garten.JOBS})

# Sanitär audit: the same (audit_sanitaer.py). Austrian bands that were
# divided by 1.2 and German ones divided by 1.19 are declared net.
import audit_sanitaer as _audit_sanitaer  # noqa: E402
JOB_SOURCES.update({j.key: [] for j in _audit_sanitaer.JOBS})
BAND_VAT_DECLARED.update({"sanitaer.regie": {"AT": "net"},
                          "sanitaer.kanalreinigung": {"AT": "net", "DE": "net"}})

# Heizung audit: the new jobs carry their own pages (audit_heizung.py); the
# pages below back what changed on the existing ones (opened 1 January 2027).
# Bau audit: the same (audit_bau.py), and the pages behind what changed.
import audit_bau as _audit_bau  # noqa: E402
JOB_SOURCES.update({j.key: [] for j in _audit_bau.JOBS})
for _k, _rows in {
    "maurer.durchbruch": [
        c("ab_sanier_wd", "Entsorgung ab 100, Werkzeug ab 100 je m²; Betonwand ab +80 je m²", "m²"),
        c("ab_ci_wanddb", "nichttragend 2 m 800-1.800; tragend 2,5 m 3.100-5.000; HEB 200 mit etwa 3 m fertig 850-1.400", "psch")],
    "maurer.wand_mauern": [
        c("ab_db_maurer", "Mauern mit Ziegeln 150-220", "m²"),
        c("ab_ci_maurer", "Porenbeton 55-90, Kalksandstein 60-100, Poroton 70-120; Sturz +30-60 je lfm", "m²")],
    "beton.kernbohrung": [
        c("ab_sanier_kern", "je cm Tiefe: Ø 100 1,50-2,20, Ø 150 2,30-2,60, Ø 200 2,30-3,40; Einrichten 50-100, Anfahrt ab 25", "cm")],
}.items():
    JOB_SOURCES[_k] = JOB_SOURCES[_k] + _rows
BAND_VAT_DECLARED.update({
    # gross pages, converted; no band where None.
    "trockenbau.trockenestrich": {"DE": "net"}, "trockenbau.reparatur": {"AT": "net", "DE": "net"},
    "maurer.oeffnung_zumauern": {"AT": "net", "DE": "net"},
    "maurer.riss_sanieren": {"AT": "net", "DE": "net"}})

# Holz audit: the same (audit_holz.py), and the pages behind what changed.
import audit_holz as _audit_holz  # noqa: E402
JOB_SOURCES.update({j.key: [] for j in _audit_holz.JOBS})
for _k, _rows in {
    "fenster.rolladen": [
        c("ah2_ci_roll", "größere Fenster (Balkon- oder Terrassentür) +30-50 %", "Stk")],
    "glaser.scheibe": [
        c("ah2_ci_glaser", "Einfachverglasung 25-40 je m²; Isolierglas tauschen 150-400", "m²")],
    "tischler.einbauschrank": [
        c("ah2_ci_schrank", "Schublade Vollauszug 40-120, LED 50-200, Schiebetür +100-300 je Tür", "Stk")],
    "polster.sofa": [
        c("ah2_ci_polst", "Sofa 3-Sitzer 1.200-2.500; Möbelstoff 40-80, Leder 80-200 je m", "Stk")],
}.items():
    JOB_SOURCES[_k] = JOB_SOURCES[_k] + _rows
BAND_VAT_DECLARED.update({
    "fenster.rollladen_motorisieren": _NET,
    # pages without a word on VAT: lower end / 1.19, upper end as it stands
    **{k: _NET for k in (
        "fenster.sonnenschutz_reparatur", "glaser.notverglasung", "tischler.moebel_reparatur", "tischler.moebel_nach_mass", "tischler.kueche_nach_mass",
        "tischler.holztreppe_neu", "tischler.fensterbank_holz", "tischler.tuerblatt_tauschen",
        "tischler.schiebetuer_innen", "kueche.auffrischen", "kueche.arbeitsplatte_stein",
        "kueche.planung", "fenster.reparatur", "polster.stuhl", "polster.sessel",
        "polster.auffrischen")}})

# Fliesen/Boden audit: the same (audit_fliesenboden.py).
import audit_fliesenboden as _audit_fliesenboden  # noqa: E402
JOB_SOURCES.update({j.key: [] for j in _audit_fliesenboden.JOBS})
BAND_VAT_DECLARED.update({k: {"DE": "net"} for k in (
    "estrich.trocken", "estrich.sanieren", "boden.parkett_reparieren", "boden.tueren_kuerzen",
    "boden.kork", "boden.treppe_teppich")})
BAND_VAT_DECLARED["fliesen.stein_schleifen"] = {"AT": "net", "DE": "net"}
BAND_VAT_DECLARED["estrich.trocken"] = {"AT": "net", "DE": "net"}

# Service audit: the same (audit_service.py), and the pages behind what
# changed on the jobs that were there. All opened 1.1.2027.
import audit_service as _audit_service  # noqa: E402
JOB_SOURCES.update({j.key: [] for j in _audit_service.JOBS})
BAND_VAT_DECLARED.update({j.key: {"AT": "net", "DE": "net"} for j in _audit_service.JOBS})
PAGES.update({
    "sv_decathlon": ("https://www.decathlon.at/lp/i/werkstatt", "2027-01", "gross", "AT"),
    "sv_trek": ("https://www.trekbikes.com/at/de_AT/retail/bruck_an_der_mur/", "2027-01", "unknown", "AT"),
})
for _k, _rows in {
    "fahrrad.service": [
        c("sv_decathlon", "Kleines Service 69,99, großes Service 139,99 €, ohne Teile", "psch"),
        c("sv_trek", "Service 84,99, größeres Service 169,99 €", "psch")],
    "reinigung.tiefgarage": [
        c("oenorm_d2050", "Scheuersaugmaschine mit Fahrer zu Fuß 641-2.838, zum Aufsitzen "
                          "2.112-3.548 m² je h (Tab. 3 und 4)", "h")],
}.items():
    JOB_SOURCES[_k] = JOB_SOURCES[_k] + _rows
# ── end Service audit ──

# Montage audit: the same (audit_montage.py).
import audit_montage as _audit_montage  # noqa: E402
JOB_SOURCES.update({j.key: [] for j in _audit_montage.JOBS})
BAND_VAT_DECLARED.update({
    "umzug.team_stunde": {"AT": "unknown", "DE": "net"},
    "umzug.halteverbot": {"AT": "net", "DE": "net"},
    **{k: {"DE": "net"} for k in (
        "umzug.einzeltransport", "umzug.buero", "umzug.moebel_ab_aufbau",
        "montage.kueche_abbau")},
    **{k: {"AT": "net", "DE": "net"} for k in (
        "umzug.moebellift", "montage.gartenbausatz", "montage.bilder_spiegel",
        "montage.badmoebel", "montage.hausgeraet", "montage.garten_klein",
        "montage.balkonkraftwerk")}})

# Dach audit: the same (audit_dach.py), and the pages behind what changed on
# the existing roof jobs. daibau.at was read by the audit's market study.
import audit_dach as _audit_dach  # noqa: E402
JOB_SOURCES.update({j.key: [] for j in _audit_dach.JOBS})
for _k, _rows in {
    "dach.rinne": [
        c("ad_ci_rinne", "Rinne Zink 25-45, Kupfer 50-90, Fallrohr Zink 20-35; Kupfer +100-150 %, Alu +20 %", "lfm")],
    "dach.flachdach": [
        c("ad_greenox", "neue Abdichtung auf Bestand 25-80, mit Dämmung 80-200, mit Rückbau 120-240; Randprofile 8-20 je m", "m²")],
    "dach.ziegel_umdecken": [
        c("ad_bp_schalung", "Dachschalung 24 mm 37,65-41,66; 0,25 h/m²", "m²"),
        c("ad_db_dach", "Trapezblech 26,30-50, Faserzement 49-95, Dachziegel 40,50-78 (laut Marktstudie, Seite nicht geprüft)", "m²")],
}.items():
    JOB_SOURCES[_k] = JOB_SOURCES[_k] + _rows
BAND_VAT_DECLARED.update({
    "geruest.verlaengerung": {"DE": "net"}, "geruest.fahrgeruest": {"DE": "net"},
    "geruest.dachfang": {"DE": "net"}, "metallbau.vordach": {"DE": "unknown"}})
import audit_heizung as _audit_heizung  # noqa: E402
JOB_SOURCES.update({j.key: [] for j in _audit_heizung.JOBS})
for _k, _old in {"heizung.gaspruefung": "sanitaer.gaspruefung",
                 "solar.wechselrichter": "elektrik.wechselrichter",
                 "solar.notstrom": "elektrik.notstrom",
                 "solar.anlagencheck": "elektrik.pv_check"}.items():
    JOB_SOURCES[_k] = list(JOB_SOURCES.get(_old, []))
# Gross pages, converted to net. The tariff jobs show no band at all.
BAND_VAT_DECLARED.update({_k: {"AT": "net", "DE": "net"} for _k in (
    "heizung.heizkoerper_umbau", "heizung.abgasmessung", "rauchfangkehrer.kehrung_tarif",
    "rauchfangkehrer.abgasmessung", "rauchfangkehrer.ausschlagen", "rauchfangkehrer.kamera")})
PAGES.update({
    "ah_mj_sweep": ("https://meister-job.de/was-kosten-schornsteinfeger/", "2027-01", "unknown", "DE"),
    "ah_mj_kamin": ("https://meister-job.de/was-kosten-schornstein-sanieren/", "2027-01", "unknown", "DE"),
    "ah_42w_pv": ("https://42watt.de/magazin/photovoltaik-kosten", "2026-11-03", "net", "DE"),
    "ah_pi_notstrom": ("https://www.photovoltaik.info/aufpreis-notstrom-pv-anlage/", "2026-05-29", "unknown", "DE"),
    "ah_eh_bohrung": ("https://www.energiesparhaus.at/energie/wp-tiefenbohrung.htm", "2027-01", "unknown", "AT"),
    "ah_sh_wasser": ("https://www.schwaebisch-hall.de/kosten-und-kredit/kosten-haustechnik/neue-heizung-kosten.html", "2026-09", "net", "DE"),
    "ah_wien_tarif": ("https://www.wko.at/wien/gewerbe-handwerk/lgbla-wi-20251209-66-kehrtarif-2026.pdf", "2025-12-09", "gross", "AT"),
})
for _k, _rows in {
    "dach.kaminkehren": [
        c("ah_mj_sweep", "je Jahr: Gas 60-100, Öl 90-150, Holz/Pellets 150-250 €", "psch")],
    "heizung.kamin_sanieren": [
        c("ah_mj_kamin", "Abdeckung 20-180, Kaminkopf 500-1.500 Arbeit, versotteter Kamin "
                         "700-1.200 €", "psch")],
    "heizung.waermepumpe": [
        c("ah_eh_bohrung", "50-70 W je Bohrmeter; 10 kW knapp 150 m", "m"),
        c("ah_sh_wasser", "BKI Q3/2026: Wasser-Wärmepumpe bis 15 kW mit Brunnen 53.300 Neubau, "
                          "58.200 Altbau", "psch")],
    "solar.pv_dach": [
        c("ah_42w_pv", "Zählerschrank 1.500-5.000 €", "psch"),
        c("ah_pi_notstrom", "Umschaltbox 500-1.500 €, Installation 500-1.500 €", "psch")],
}.items():
    JOB_SOURCES[_k] = JOB_SOURCES[_k] + _rows
