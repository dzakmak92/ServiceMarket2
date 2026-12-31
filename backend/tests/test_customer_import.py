"""Customer CSV import and export, the pure part (services/customer_import.py):
encodings, separators, header names, rows, duplicates, merge, limits and
formula injection."""
from __future__ import annotations

import csv
import io
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services import customer_import as ci  # noqa: E402


def classify(text_or_bytes, existing=(), on_duplicate="skip", row_actions=None, mapping=None):
    raw = text_or_bytes if isinstance(text_or_bytes, bytes) else text_or_bytes.encode("utf-8")
    p = ci.parse(raw)
    m = mapping or ci.suggest_mapping(p["headers"])
    return p, ci.classify(p["rows"], m, "AT", [dict(e) for e in existing], on_duplicate, row_actions)


# ── reading ────────────────────────────────────────────────────────────

GERMAN = "Name;E-Mail;Telefon;Straße;PLZ;Ort\nJürgen Größ;jg@example.com;0664 1234567;Hauptstraße 1;1010;Wien\n"


@pytest.mark.parametrize("encoding,expect", [
    ("utf-8", "utf-8"), ("utf-8-sig", "utf-8"), ("cp1252", "windows-1252")])
def test_encodings(encoding, expect):
    p = ci.parse(GERMAN.encode(encoding))
    assert p["encoding"] == expect
    assert p["headers"][0] == "Name"            # no BOM left in the first header
    assert p["rows"][0][0] == "Jürgen Größ"
    assert p["rows"][0][3] == "Hauptstraße 1"


def test_cp1252_specials_and_utf16():
    raw = "Name;Notizen\nMüller;„Stammkunde“ – 50 €\n".encode("cp1252")
    p = ci.parse(raw)
    assert p["rows"][0][1] == "„Stammkunde“ – 50 €"
    p = ci.parse("Name;Ort\nÖzlem;Linz\n".encode("utf-16"))
    assert p["rows"][0] == ["Özlem", "Linz"]


@pytest.mark.parametrize("sep", [";", ",", "\t"])
def test_separators(sep):
    text = sep.join(["Name", "Firma", "Ort"]) + "\n" + sep.join(['"Huber, Anna"', "", "Graz"]) + "\n"
    p = ci.parse(text.encode())
    assert p["separator"] == sep
    assert p["rows"][0][0] == "Huber, Anna"


def test_semicolon_wins_when_commas_are_inside_values():
    p = ci.parse("Name;Notizen\nHuber;rot, grün, blau\nMaier;a, b\n".encode())
    assert p["separator"] == ";"
    assert p["rows"][1] == ["Maier", "a, b"]


def test_crlf_and_blank_lines_and_short_rows():
    p = ci.parse(b"Name;Ort;PLZ\r\nA;Wien\r\n\r\nB;Graz;8010\r\n")
    assert p["rows"] == [["A", "Wien", ""], ["B", "Graz", "8010"]]


@pytest.mark.parametrize("raw,msg", [
    (b"", "leer"), (b"   \n ", "leer"), (b"Name;Ort\n", "keine Kundenzeilen"),
    (b"PK\x03\x04\x00\x00binary", "keine CSV"),
])
def test_unreadable_files(raw, msg):
    with pytest.raises(ci.ImportError_) as e:
        ci.parse(raw)
    assert msg in str(e.value)


def test_limits():
    big = b"Name\n" + b"x" * (ci.MAX_BYTES + 10)
    with pytest.raises(ci.ImportError_, match="größer"):
        ci.parse(big)
    many = "Name\n" + "\n".join(f"K{i}" for i in range(ci.MAX_ROWS + 1))
    with pytest.raises(ci.ImportError_, match="höchstens"):
        ci.parse(many.encode())
    ok = "Name\n" + "\n".join(f"K{i}" for i in range(ci.MAX_ROWS))
    assert len(ci.parse(ok.encode())["rows"]) == ci.MAX_ROWS


# ── headers ────────────────────────────────────────────────────────────

def test_german_and_english_headers():
    de = ci.suggest_mapping(["Vorname", "Nachname", "Firma", "E-Mail-Adresse", "Tel.", "Straße",
                             "Postleitzahl", "Ort", "Land", "UID-Nummer", "Bemerkung", "Gruppe",
                             "Kundentyp", "Ansprechpartner", "Irgendwas"])
    assert de == ["first_name", "last_name", "company_name", "email", "phone", "address",
                  "postal_code", "city", "country", "vat_id", "notes", "tags", "type",
                  "contact_person", None]
    en = ci.suggest_mapping(["First Name", "Last Name", "Company", "Email", "Phone Number",
                             "Street Address", "ZIP Code", "City", "Country", "VAT ID", "Notes"])
    assert en == ["first_name", "last_name", "company_name", "email", "phone", "address",
                  "postal_code", "city", "country", "vat_id", "notes"]
    assert ci.suggest_mapping(["\ufeffNAME ", "e_mail", "Strasse"]) == ["name", "email", "address"]


def test_same_field_twice_maps_first_only():
    assert ci.suggest_mapping(["Telefon", "Mobil"]) == ["phone", None]


def test_check_mapping():
    assert ci.check_mapping(["name", None, "ignore"], 3) == ["name", None, None]
    for bad, msg in ((["name"], "passt nicht"), (["name", "name"], "zwei Spalten"),
                     (["name", "password"], "Unbekanntes"), (["email", None], "Name")):
        with pytest.raises(ci.ImportError_, match=msg):
            ci.check_mapping(bad, 2)


# ── rows ───────────────────────────────────────────────────────────────

def test_record_from_first_last_and_company():
    rec, err, _ = ci.build_record(["Anna", "Huber", "Huber Bau GmbH"],
                                  ["first_name", "last_name", "company_name"], "AT")
    assert not err
    assert rec["name"] == "Anna Huber" and rec["company_name"] == "Huber Bau GmbH"
    assert rec["type"] == "business" and rec["country"] == "AT"
    rec, err, _ = ci.build_record(["", "", "Nur Firma KG"], ["first_name", "last_name", "company_name"], "DE")
    assert rec["name"] == "Nur Firma KG" and rec["country"] == "DE"


def test_record_problems():
    m = ["name", "email", "country", "vat_id"]
    _, err, _ = ci.build_record(["", "", "", ""], m, "AT")
    assert err == ["Kein Name"]
    _, err, _ = ci.build_record(["X", "kein-at-zeichen", "", ""], m, "AT")
    assert any("E-Mail" in e for e in err)
    _, err, _ = ci.build_record(["X", "", "Atlantis", ""], m, "AT")
    assert any("Land" in e for e in err)
    _, err, _ = ci.build_record(["X", "", "Deutschland", "ATU12345678"], m, "AT")
    assert any("UID" in e for e in err)
    rec, err, _ = ci.build_record(["X", "A@B.AT", "Österreich", "atu 1234 5678"], m, "DE")
    assert not err and rec["email"] == "a@b.at" and rec["country"] == "AT" and rec["vat_id"] == "ATU12345678"
    _, err, _ = ci.build_record(["x" * 201, "", "", ""], m, "AT")
    assert any("länger" in e for e in err)


def test_type_and_tags_and_warnings():
    m = ["name", "type", "tags", "phone"]
    rec, err, warn = ci.build_record(["A", "Gewerblich", "Garten; VIP, Garten", "12"], m, "AT")
    assert rec["type"] == "business" and rec["tags"] == ["Garten", "VIP"]
    assert any("Telefon" in w for w in warn) and not err
    rec, _, warn = ci.build_record(["A", "Stammkunde", "", ""], m, "AT")
    assert rec["type"] == "private" and any("Typ" in w for w in warn)


# ── duplicates and merge ───────────────────────────────────────────────

EXISTING = [
    {"id": "c1", "name": "Anna Huber", "email": "anna@example.com", "phone": "+43 664 1111111",
     "postal_code": "1010", "country": "AT", "city": "Wien", "address": None, "notes": None,
     "tags": ["alt"], "company_name": None, "contact_person": None, "vat_id": None},
    {"id": "c2", "name": "Bernd Maier", "email": None, "phone": "0664 2222222",
     "postal_code": "8010", "country": "AT", "city": "Graz", "address": "Alte Gasse 1",
     "notes": None, "tags": [], "company_name": None, "contact_person": None, "vat_id": None},
    {"id": "c3", "name": "Clara Berg", "email": None, "phone": None, "postal_code": "4020",
     "country": "AT", "city": "Linz", "address": None, "notes": None, "tags": [],
     "company_name": None, "contact_person": None, "vat_id": None},
]

DUP_FILE = ("Name;E-Mail;Telefon;Straße;PLZ;Ort;Tags\n"
            "Anna Huber;ANNA@example.com;;Ringstraße 5;1010;Wien;neu\n"   # e-mail
            "B. Maier;;+43 664 2222222;Neue Gasse 9;8020;Graz;\n"        # phone, other format
            "clara  berg;;;;4020;Linz;\n"                                # name + postcode
            "Clara Berg;;;;5020;Salzburg;\n"                             # same name, other PLZ
            "Neu Kunde;neu@example.com;;;1100;Wien;\n"
            "Neu Kunde zwei;neu@example.com;;;1100;Wien;\n"              # same e-mail as above
            "Kaputt;nicht-gültig;;;;;\n")


def test_duplicates_skip():
    _, items = classify(DUP_FILE, EXISTING)
    by = {it["row"]: it for it in items}
    assert by[2]["action"] == "skip" and by[2]["match"]["id"] == "c1"
    assert by[2]["reasons"] == ["email", "name_postcode"] and by[2]["strict"]
    assert by[3]["action"] == "skip" and by[3]["match"]["id"] == "c2" and by[3]["reasons"] == ["phone"]
    assert by[3]["strict"] is False and by[3]["needs_choice"] and by[3]["name_differs"]
    assert by[4]["action"] == "skip" and by[4]["reasons"] == ["name_postcode"] and by[4]["strict"]
    assert by[5]["action"] == "create" and by[5]["match"] is None
    assert by[6]["action"] == "create"
    assert by[7]["action"] == "skip" and by[7]["file_duplicate_of"] == 6 and by[7]["match"] is None
    assert by[8]["action"] == "invalid"
    s = ci.summary(items)
    assert s == {"rows": 7, "create": 2, "merge": 0, "skip": 4, "invalid": 1,
                 "duplicates": 3, "file_duplicates": 1, "needs_choice": 1}


def test_duplicates_merge_fills_blanks_only():
    _, items = classify(DUP_FILE, EXISTING, on_duplicate="merge")
    by = {it["row"]: it for it in items}
    a = by[2]
    assert a["action"] == "merge"
    assert a["patch"] == {"address": "Ringstraße 5", "tags": ["alt", "neu"]}
    assert "name" not in a["patch"] and "email" not in a["patch"]
    assert by[4]["action"] == "merge"                       # same name and postcode
    # Maier matches on the phone alone, under another name: not merged
    # until the pro says so for the row.
    assert by[3]["action"] == "skip" and by[3]["needs_choice"] and by[3]["patch"] == {}
    _, items = classify(DUP_FILE, EXISTING, on_duplicate="merge", row_actions={3: "merge"})
    b = {it["row"]: it for it in items}[3]
    # Chosen: Maier already has an address and a postcode: kept, reported.
    # The phone, written differently, is the same number and no conflict.
    assert b["action"] == "merge" and not b["needs_choice"]
    assert "address" not in b["patch"] and set(b["conflicts"]) == {"address", "postal_code"}


def test_shared_phone_of_another_person_is_not_merged():
    existing = [{"id": "hv", "name": "Hausverwaltung Müller GmbH", "phone": "+43 1 5551234",
                 "country": "AT", "email": None, "address": None, "postal_code": None,
                 "city": None, "tags": []}]
    text = ("Name;E-Mail;Telefon;Straße;PLZ;Ort\n"
            "Peter Huber;peter@example.com;01 5551234;Gasse 2;1030;Wien\n")
    _, items = classify(text, existing, on_duplicate="merge")
    it = items[0]
    assert it["reasons"] == ["phone"] and it["action"] == "skip"
    assert it["needs_choice"] and it["name_differs"] and it["patch"] == {}
    assert existing[0]["email"] is None
    _, items = classify(text, existing, on_duplicate="merge", row_actions={2: "create"})
    assert items[0]["action"] == "create"


def test_same_name_and_postcode_with_another_email_is_not_merged():
    existing = [{"id": "m1", "name": "Maria Huber", "email": "maria.alt@example.com",
                 "phone": None, "postal_code": "1100", "country": "AT", "city": "Wien",
                 "address": None, "tags": []}]
    text = "Name;E-Mail;Telefon;PLZ;Ort\nMaria Huber;maria.neu@example.com;0664 9999999;1100;Wien\n"
    _, items = classify(text, existing, on_duplicate="merge")
    it = items[0]
    assert it["reasons"] == ["name_postcode"] and it["action"] == "skip"
    assert it["needs_choice"] and it["identity_conflicts"] == ["email"] and not it["name_differs"]


def test_same_phone_and_same_name_merges():
    existing = [{"id": "p", "name": "Bernd Maier", "phone": "0664 2222222", "country": "AT",
                 "email": None, "address": None, "postal_code": None, "city": None, "tags": []}]
    text = "Name;Telefon;E-Mail\nbernd maier;+43 664 2222222;bm@example.com\n"
    _, items = classify(text, existing, on_duplicate="merge")
    assert items[0]["action"] == "merge" and items[0]["strict"]
    assert items[0]["patch"] == {"email": "bm@example.com"} and items[0]["conflicts"] == []


def test_row_actions_override():
    _, items = classify(DUP_FILE, EXISTING, on_duplicate="skip",
                        row_actions={"2": "merge", 3: "create", 7: "create", 5: "skip"})
    by = {it["row"]: it for it in items}
    assert by[2]["action"] == "merge" and by[3]["action"] == "create"
    assert by[7]["action"] == "create" and by[5]["action"] == "skip"
    assert by[4]["action"] == "skip"


def test_two_rows_merging_into_one_customer():
    text = ("Name;E-Mail;Straße;Ort\nAnna Huber;anna@example.com;Weg 1;\n"
            "Anna Huber;anna@example.com;Weg 2;Wien-Neu\n")
    _, items = classify(text, EXISTING, on_duplicate="merge")
    assert items[0]["patch"] == {"address": "Weg 1"}
    # the second sees the first's address as stored, and Wien as the city:
    # it contradicts the record, so it waits for the pro's choice
    assert items[1]["action"] == "skip" and items[1]["needs_choice"]
    assert set(items[1]["identity_conflicts"]) == {"address", "city"}
    _, items = classify(text, EXISTING, on_duplicate="merge", row_actions={3: "merge"})
    assert items[1]["patch"] == {} and set(items[1]["conflicts"]) == {"address", "city"}


def test_phone_compared_as_international_number():
    text = "Name;Telefon;Land\nZ;+49 151 2345678;DE\nY;0151 2345678;Deutschland\nX;0151 2345678;AT\n"
    _, items = classify(text, [])
    assert [it["action"] for it in items] == ["create", "skip", "create"]


# ── injection and export ───────────────────────────────────────────────

def test_formula_cells_are_stored_as_text_and_escaped_on_export():
    text = 'Name;Notizen\n=HYPERLINK("http://x");@SUM(A1)\n"+43 1 234";-1+2\n'
    _, items = classify(text, [])
    recs = [it["record"] for it in items]
    assert recs[0]["name"] == '=HYPERLINK("http://x")' and recs[0]["notes"] == "@SUM(A1)"
    out = ci.export_rows([{**r, "created_at": datetime(2026, 1, 2)} for r in recs])
    assert out[1][0] == '\'=HYPERLINK("http://x")' and out[1][11] == "'@SUM(A1)"
    assert out[2][0] == "'+43 1 234" and out[2][11] == "'-1+2"


def test_export_reimports_to_the_same_values():
    customers = [{"name": "=cmd|' /C calc'!A0", "company_name": "Ilić & Söhne; GmbH",
                  "contact_person": None, "type": "business", "email": "a@b.at",
                  "phone": "+43 664 1234567", "address": "Weg 1", "postal_code": "1010",
                  "city": "Wien", "country": "AT", "vat_id": "ATU12345678",
                  "notes": "Zeile 1\nZeile 2", "tags": ["A", "B"],
                  "created_at": datetime(2026, 3, 4, 10, 0)}]
    body = ci.to_csv(ci.export_rows(customers))
    assert body.startswith("\ufeff".encode("utf-8"))
    assert b"\r\n" in body
    rows = list(csv.reader(io.StringIO(body.decode("utf-8-sig")), delimiter=";"))
    assert rows[0][:4] == ["Name", "Firma", "Ansprechpartner", "Typ"]
    assert rows[1][-1] == "04.03.2026" and rows[1][3] == "Firma"
    p, items = classify(body, [])
    assert p["separator"] == ";" and p["encoding"] == "utf-8"
    rec = items[0]["record"]
    c = customers[0]
    for f in ("name", "company_name", "email", "phone", "address", "postal_code", "city",
              "country", "vat_id", "notes", "tags", "type"):
        assert rec.get(f) == c[f], f


def test_export_of_nothing_has_the_header():
    rows = ci.export_rows([])
    assert len(rows) == 1 and rows[0][0] == "Name"


# ── review fixes: broken bytes, Excel-safe numbers ─────────────────────

def test_utf8_bom_with_a_windows_byte_is_read_as_windows_1252():
    raw = b"\xef\xbb\xbfName;Ort\nJ\xfcrgen;Wien\n"       # BOM, then cp1252 "ü"
    p = ci.parse(raw)
    assert p["encoding"] == "windows-1252"
    assert p["headers"] == ["Name", "Ort"] and p["rows"][0][0] == "Jürgen"


def test_broken_utf16_is_a_readable_error():
    raw = "Name;Ort\nJürgen;Wien\n".encode("utf-16")[:-1]  # cut in half a character
    with pytest.raises(ci.ImportError_) as exc:
        ci.parse(raw)
    assert "UTF-16" in str(exc.value)


def test_export_keeps_phone_postcode_and_uid_as_text():
    customers = [{"name": "Dresden Kunde", "phone": "+436641234567", "postal_code": "01067",
                  "vat_id": None, "country": "DE", "type": "private", "tags": [],
                  "created_at": datetime(2026, 1, 2)},
                 {"name": "Wien Kunde", "phone": "+43 664 7654321", "postal_code": "1010",
                  "country": "AT", "type": "private", "tags": [], "created_at": None}]
    rows = ci.export_rows(customers)
    assert rows[1][5] == "'+436641234567" and rows[1][7] == "'01067"
    assert rows[2][5] == "'+43 664 7654321"          # formula-like: escaped as before
    assert rows[2][7] == "1010"                      # nothing Excel would change
    body = ci.to_csv(rows)
    # Round trip: the import takes the apostrophes off and finds both again.
    p, items = classify(body, [dict(c, id=f"x{i}") for i, c in enumerate(customers)])
    rec = items[0]["record"]
    assert rec["phone"] == "+436641234567" and rec["postal_code"] == "01067"
    assert items[0]["match"]["id"] == "x0" and set(items[0]["reasons"]) == {"phone", "name_postcode"}
    assert items[1]["match"]["id"] == "x1"


def test_apostrophe_is_only_taken_off_number_fields():
    m = ["name", "phone", "notes"]
    rec, errors, _ = ci.build_record(["'90er Band", "'0664 1234567", "'1 Stück"], m, "AT")
    assert rec["name"] == "'90er Band" and rec["notes"] == "'1 Stück"
    assert rec["phone"] == "0664 1234567" and not errors


def test_a_chosen_row_stays_in_the_preview_of_a_large_file():
    existing = [{"id": f"e{i}", "name": f"Kunde {i}", "postal_code": "1010", "country": "AT",
                 "tags": []} for i in range(1200)]
    text = "Name;PLZ\n" + "".join(f"Kunde {i};1010\n" for i in range(3000))
    p = ci.parse(text.encode())
    m = ci.suggest_mapping(p["headers"])
    # Row 2502 is "Kunde 2500", not a duplicate; row 1002 ("Kunde 1000") is one,
    # chosen as a new customer.
    items = ci.classify(p["rows"], m, "AT", [dict(e) for e in existing], "skip", {1002: "create"})
    by = {it["row"]: it for it in items}
    assert by[1002]["action"] == "create" and by[1002]["match"]
    order = ci.preview_order(items, {1002, 2502})
    shown = [it["row"] for it in order[:ci.DETAIL_ROWS]]
    # 1,200 duplicates need a look: more than DETAIL_ROWS. The chosen rows
    # come first, so both are shown, whatever their action now.
    assert shown[:2] == [1002, 2502]
    rest = [it["row"] for it in order[2:] if it["match"]]
    assert rest == sorted(rest) and len(rest) == 1199
    assert order.index(by[2502]) < order.index(by[1203])
    assert all(not it["match"] for it in order[1201:])     # plain new rows last
