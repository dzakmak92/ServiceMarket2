"""Wave E P04 (heizung-06): dated subsidy programmes, for "Eigenanteil nach
Förderung" shown beside the price, never inside it.

Each entry is a programme as its official page states it on the date
opened. `estimator.subsidy()` turns an estimate's gross total into an
indicative range: the lower end is what every applicant gets, the upper end
what the best-placed applicant can get, unless the applicant's facts are
given. The range is computed for the *expected application date*, because
the KfW rates step down every half-year and the rate today is not the rate
on the day the customer applies.

Germany and Austria apply in opposite orders, and the flow says so
(`apply_before_start`): KfW 458 must be applied for before the contract
takes effect, the Austrian Kesseltausch is registered first and applied for
after the work is finished and invoiced.

Sources, all opened 24.12.2026:

  KfW 458, "Heizungsförderung für Privatpersonen – Wohngebäude (458)",
  https://www.kfw.de/inlandsfoerderung/Privatpersonen/Bestehende-Immobilie/
  Förderprodukte/Heizungsförderung-für-Privatpersonen-Wohngebäude-(458)/
  (no Stand on the page; conditions dated 21.07.2026):
    · Grundförderung 30 %.
    · Klimageschwindigkeitsbonus 16 % for an owner-occupied main residence
      replacing a working oil, coal, gas-storey or night-storage heater, or a
      gas or biomass heater at least 20 years old; "Er sinkt erstmalig zum
      01.02.2027 und danach halbjährlich zum 01.02. und 01.08. eines jeden
      Jahres um 4 %." "Für Antragstellungen ab dem 01.08.2028 wird kein
      Klimageschwindigkeitsbonus mehr gewährt."
    · Einkommensbonus (owner-occupiers only): 40 % up to a zu versteuerndes
      Haushaltsjahreseinkommen of 30,000 EUR, 30 % up to 40,000, 10 % up to
      50,000; with a kindergeldberechtigtes Kind under 18 each limit rises
      "pauschal und einmalig um 10.000 Euro" (40/40/30/10 up to 60,000).
    · "sonst besteht grundsätzlich eine Obergrenze von maximal 70 % der
      förderfähigen Gesamtkosten"; 80 % at zVE up to 30,000 EUR (40,000
      with a child).
    · Förderfähige Kosten at most "28 000 Euro für die erste Wohneinheit",
      "jeweils 15 000 Euro für die zweite bis sechste Wohneinheit", 8,000
      from the seventh. The first-unit cap "sinkt erstmalig am 01.02.2027
      und danach halbjährlich zum 01.02. und 01.08. eines jeden Jahres um
      750 Euro".
    · "Eine Förderung ist ausschließlich möglich, wenn mit dem Vorhaben noch
      nicht begonnen wurde." Landlords get the Grundförderung only.

  BAFA BEG EM Gebäudehülle,
  https://www.bafa.de/DE/Energie/Effiziente_Gebaeude/Sanierung_Wohngebaeude/
  Gebaeudehuelle/gebaeudehuelle_node.html (Merkblatt "Oktober 2026"):
    · "Der Grundfördersatz beträgt 15 % der förderfähigen Ausgaben."
    · iSFP-Bonus 5 %, "wird erst ab einem förderfähigen
      Mindestinvestitionsvolumen von 30.000 € bei Gebäuden mit einer
      Wohneinheit gewährt" and only on the amount above it.
    · Höchstgrenze 30,000 EUR for the first unit (60,000 with iSFP), 15,000
      (30,000) for units 2-6, 8,000 (15,000) from unit 7.
    · Mindestinvestition 300 EUR brutto; Energieeffizienz-Experte required.

  § 35c EStG, https://www.gesetze-im-internet.de/estg/__35c.html: 7 % in the
  year of completion and the next (at most 14,000 EUR each), 6 % in the
  third (at most 12,000), at most 40,000 EUR per object; building older than
  ten years, used only for own housing, Fachunternehmen certificate; not
  together with § 35a or with zinsverbilligte Darlehen or steuerfreie
  Zuschüsse for the same measure. Measures (Abs. 1 Satz 3): Wärmedämmung
  von Wänden, Dachflächen, Geschossdecken, Erneuerung der Fenster oder
  Außentüren, Lüftungsanlage, Heizungsanlage, digitale Systeme, Optimierung
  bestehender Heizungsanlagen älter als zwei Jahre. The time window in § 52
  was not read: "bitte prüfen".

  AT Kesseltausch: BMLUK press release 29.10.2026
  (https://www.bmluk.gv.at/service/presse/klima-umwelt/2026/
  kesseltausch-startet-neu-foerderung.html): registration first, then the
  heating is installed, then the application, "abgeschlossen und
  abgerechnet"; at most nine months after registration; from 04.01.2027 for
  2027. Amounts are NOT shown: the press release names flat amounts, but
  umweltfoerderung.at (the funding agency's page "Kesseltausch Ein-/
  Zweifamilienhaus und Reihenhaus 2026", opened the same day) states only
  that "Eine neue Registrierung bzw. Antragstellung ist daher derzeit nicht
  möglich" and gives no amounts, so they could not be confirmed there
  (COMMON.json critic correction). The entry carries the flow and the link.

  Re-read 24.12.2026 (Wave E P04, resumed): the KfW page states "von 30 %
  bis zu 80 % der förderfähigen Kosten", 80 % only at zVE up to 30,000 EUR
  (40,000 with a child), the MFH caps 28,000 / 15,000 / 8,000 and both
  half-yearly steps from 01.02.2027, as above. umweltfoerderung.at
  ("Kesseltausch Ein-Zweifamilienhaus und Reihenhaus 2026") now says "Die zur
  Verfügung stehenden Förderungsmittel wurden ausgeschöpft" and still gives
  no amount, so the AT entry stays flow-only.
"""

SRC_KFW_458 = {
    "url": "https://www.kfw.de/inlandsfoerderung/Privatpersonen/Bestehende-Immobilie/F%C3%B6rderprodukte/Heizungsf%C3%B6rderung-f%C3%BCr-Privatpersonen-Wohngeb%C3%A4ude-(458)/",
    "figure": "30 % Grundförderung, KGB 16 % (−4 Punkte je Halbjahr ab 01.02.2027), "
              "Einkommensbonus 40/30/10 %, max. 70 % (80 %), 28.000 € erste WE (−750 € je Halbjahr)",
    "unit": "% der förderfähigen Kosten", "as_of": "2026-12-24", "vat": "gross", "country": "DE"}
SRC_BAFA_HUELLE = {
    "url": "https://www.bafa.de/DE/Energie/Effiziente_Gebaeude/Sanierung_Wohngebaeude/Gebaeudehuelle/gebaeudehuelle_node.html",
    "figure": "15 %, iSFP +5 % über 30.000 €, max. 30.000 € (60.000 € mit iSFP) erste WE, min. 300 € brutto",
    "unit": "% der förderfähigen Ausgaben", "as_of": "2026-10", "vat": "gross", "country": "DE"}
SRC_35C = {
    "url": "https://www.gesetze-im-internet.de/estg/__35c.html",
    "figure": "7 % + 7 % + 6 % der Aufwendungen, max. 40.000 € je Objekt",
    "unit": "% der Aufwendungen", "as_of": "2026-12-24", "vat": "gross", "country": "DE"}
SRC_KESSELTAUSCH = {
    "url": "https://www.bmluk.gv.at/service/presse/klima-umwelt/2026/kesseltausch-startet-neu-foerderung.html",
    "figure": "Registrierung vor Umsetzung, Antrag nach Abschluss und Abrechnung, max. 9 Monate; "
              "2027 ab 04.01.2027 (Beträge auf umweltfoerderung.at nicht bestätigt)",
    "unit": "Ablauf", "as_of": "2026-10-29", "vat": "unknown", "country": "AT"}

SUBSIDIES = {
    "kfw_458": {
        "country": "DE", "kind": "grant", "model": "kfw_458",
        "label_de": "KfW-Heizungsförderung (Zuschuss 458)",
        "jobs": ["heizung.waermepumpe"],
        "base_pct": 30,
        "kgb": {"pct": 16, "step_pct": 4, "first_step": "2027-02-01",
                "none_from": "2028-08-01"},
        "income_bonus": [[30000, 40], [40000, 30], [50000, 10]],
        "child_extra_zve": 10000,
        "max_pct": 70, "max_pct_low_income": 80, "low_income_zve": 30000,
        "cap_first_we": 28000, "cap_step": 750, "cap_first_step": "2027-02-01",
        "cap_we_2_6": 15000, "cap_we_7": 8000,
        "steps": ["02-01", "08-01"],
        "apply_before_start": True,
        "flow_de": "Antrag bei der KfW vor Beginn des Vorhabens; der Liefer- und "
                   "Leistungsvertrag braucht eine Bedingung, die an die Förderzusage geknüpft ist.",
        "requirements_de": "Boni nur für die selbst bewohnte Wohnung; Vermieter erhalten die "
                           "Grundförderung. Die Anlage muss auf der BAFA-Liste förderfähiger "
                           "Wärmeerzeuger stehen.",
        "source": SRC_KFW_458},
    "beg_em_huelle": {
        "country": "DE", "kind": "grant", "model": "beg_em_huelle",
        "label_de": "BAFA-Förderung Gebäudehülle (BEG EM)",
        "jobs": ["fenster.tausch", "haustuer.tausch", "dachfenster.einbau", "maler.wdvs"],
        "base_pct": 15, "isfp_pct": 5,
        "caps": [30000, 15000, 8000], "caps_isfp": [60000, 30000, 15000],
        "min_gross": 300,
        "apply_before_start": None,
        "flow_de": "Antrag beim BAFA mit einem Energieeffizienz-Experten (EEE); "
                   "der iSFP-Bonus setzt einen individuellen Sanierungsfahrplan voraus.",
        "requirements_de": "Die technischen Mindestanforderungen der BEG müssen erfüllt sein; "
                           "der iSFP-Bonus gilt bei einer Wohneinheit erst für Kosten über 30.000 €.",
        "source": SRC_BAFA_HUELLE},
    "estg_35c": {
        "country": "DE", "kind": "tax", "model": "estg_35c",
        "label_de": "Steuerermäßigung für energetische Sanierung (§ 35c EStG)",
        "jobs": ["fenster.tausch", "haustuer.tausch", "dachfenster.einbau", "maler.wdvs",
                 "heizung.waermepumpe", "heizung.hydraulischer_abgleich"],
        "pct_years": [7, 7, 6], "year_caps": [14000, 14000, 12000], "cap_total": 40000,
        "apply_before_start": False,
        "flow_de": "Über die Einkommensteuererklärung, verteilt auf drei Jahre; "
                   "Bescheinigung des Fachunternehmens nach amtlichem Muster.",
        "requirements_de": "Gebäude älter als zehn Jahre und selbst bewohnt. Nicht zusammen "
                           "mit § 35a oder einem Zuschuss bzw. zinsverbilligten Kredit für "
                           "dieselbe Maßnahme. Zeitlicher Anwendungsbereich (§ 52 EStG): bitte prüfen.",
        "alternative_to": ["kfw_458", "beg_em_huelle"],
        "source": SRC_35C},
    "at_kesseltausch": {
        "country": "AT", "kind": "grant", "model": "flow_only",
        "label_de": "Kesseltausch (Bundesförderung, Ein-/Zweifamilienhaus und Reihenhaus)",
        "jobs": ["heizung.waermepumpe"],
        "apply_before_start": False,
        "register_first": True,
        "next_round_from": "2027-01-04",
        "flow_de": "Zuerst registrieren, dann den Heizungstausch umsetzen; der Antrag folgt nach "
                   "Abschluss und Abrechnung, spätestens neun Monate nach der Registrierung. "
                   "Anträge für 2027 ab 04.01.2027.",
        "requirements_de": "Für Privatpersonen beim Umstieg von einer fossilen Heizung. "
                           "Die Förderhöhe bitte auf umweltfoerderung.at prüfen.",
        "amount_note_de": "Förderhöhe bitte auf umweltfoerderung.at prüfen.",
        "source": SRC_KESSELTAUSCH},
}

MODELS = {"kfw_458", "beg_em_huelle", "estg_35c", "flow_only"}


def table(jobs) -> dict:
    """The programmes for the catalogue file; fails on a job that is not one
    or a programme without a source."""
    keys = {j.key for j in jobs}
    problems = []
    for key, sub in SUBSIDIES.items():
        if sub["country"] not in ("AT", "DE") or sub["model"] not in MODELS:
            problems.append(f"{key}: country/model")
        if not (sub.get("source") or {}).get("url", "").startswith("https://"):
            problems.append(f"{key}: no source")
        missing = sorted(set(sub["jobs"]) - keys)
        if missing:
            problems.append(f"{key}: not jobs {missing}")
    assert not problems, "subsidies.py:\n  " + "\n  ".join(problems)
    return {k: dict(v) for k, v in SUBSIDIES.items()}
