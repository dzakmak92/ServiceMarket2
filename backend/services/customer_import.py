"""Customer CSV import and export: the pure part (no database).

Import, step by step, as the routes use it:

1. `parse(raw)`: decode (UTF-8, with or without BOM; else Windows-1252),
   find the separator (; , or tab), split into a header row and data rows.
2. `suggest_mapping(headers)`: which column is which field, from German
   and English header names ("PLZ", "Postleitzahl", "Zip code" ...).
3. `build_record(...)`: one row as a customer dict, with the problems
   that make it unusable (errors) and the things worth knowing (warnings).
4. `classify(...)`: every row against the business's existing customers
   (same e-mail, same phone number, or same name and postcode) and against
   the rows above it in the file. Each row gets an action: create, merge,
   skip, or invalid. "Fill in empty fields" (on_duplicate=merge) is applied
   on its own only to a strict match: the same e-mail, the same name and
   postcode, or the same phone number and the same name, with nothing in
   the row contradicting the stored record (repositories/customers
   ._conflicts, the rule lead intake uses). Anything weaker (one shared
   switchboard number, a different name behind the same e-mail) is
   skipped unless the pro chooses for that row: a wrong merge writes one
   person's e-mail into another's record, and quotes follow it.
5. `merge_patch(existing, record)`: what a merge writes: empty fields of
   the existing record are filled, nothing already stored is overwritten
   (a differing value is reported as a conflict; phone numbers are compared
   as full international numbers), tags are added.

Export: `export_rows(customers)` with headers the import recognises, every
cell through services/csv_safe (a leading = + - @ becomes text), written by
`to_csv` with a BOM and ";" so Excel opens it with umlauts and columns.
Phone numbers, postcodes and UIDs that Excel would change when it reads
them as numbers (a leading 0 or +, more than 11 digits, a dot or comma)
get a leading apostrophe, so they stay as written; the import takes it off.
"""
from __future__ import annotations

import csv
import io
import re
import unicodedata
from datetime import datetime
from typing import Any, Optional

from repositories import customers as customers_repo
from services import csv_safe, eu_vat
from services import phone as phone_mod

MAX_BYTES = 2 * 1024 * 1024      # 2 MB: tens of thousands of customer rows
MAX_ROWS = 5000
SAMPLE_ROWS = 10
DETAIL_ROWS = 1000               # rows described one by one in a preview

FIELDS = ("name", "first_name", "last_name", "company_name", "contact_person", "type",
          "email", "phone", "address", "postal_code", "city", "country", "vat_id",
          "notes", "tags")

# Longest value accepted per field (the API's own limits where it has them).
MAX_LEN = {"name": 200, "company_name": 200, "contact_person": 200, "email": 254,
           "phone": 50, "address": 300, "postal_code": 20, "city": 120, "vat_id": 30,
           "notes": 5000, "tags": 500}

# Header names, normalised by _norm_header (lower case, letters and digits
# only, umlauts folded): German first, then English.
SYNONYMS: dict[str, tuple[str, ...]] = {
    "name": ("name", "kunde", "kundenname", "vollername", "namevollstandig", "anzeigename",
             "customer", "customername", "fullname", "displayname", "contactname"),
    "first_name": ("vorname", "firstname", "givenname", "forename"),
    "last_name": ("nachname", "familienname", "zuname", "lastname", "surname", "familyname"),
    "company_name": ("firma", "firmenname", "unternehmen", "unternehmensname", "betrieb",
                     "company", "companyname", "organisation", "organization", "business"),
    "contact_person": ("ansprechpartner", "ansprechperson", "kontaktperson", "contactperson",
                       "contact"),
    "type": ("typ", "kundentyp", "kundenart", "art", "type", "customertype"),
    "email": ("email", "emailadresse", "mail", "mailadresse", "emailaddress", "e"),
    "phone": ("telefon", "tel", "telefonnummer", "telnr", "mobil", "mobiltelefon", "handy",
              "handynummer", "phone", "phonenumber", "mobile", "mobilephone", "telephone"),
    "address": ("adresse", "strasse", "strassehausnummer", "strasseundhausnummer", "anschrift",
                "street", "streetaddress", "address", "address1", "addressline1"),
    "postal_code": ("plz", "postleitzahl", "zip", "zipcode", "postalcode", "postcode"),
    "city": ("ort", "stadt", "wohnort", "gemeinde", "city", "town", "locality"),
    "country": ("land", "staat", "country", "countrycode"),
    "vat_id": ("uid", "uidnummer", "uidnr", "ustid", "ustidnr", "umsatzsteuerid",
               "umsatzsteueridentifikationsnummer", "vat", "vatid", "vatnumber"),
    "notes": ("notiz", "notizen", "bemerkung", "bemerkungen", "anmerkung", "anmerkungen",
              "kommentar", "notes", "note", "comment", "comments"),
    "tags": ("tags", "tag", "schlagworte", "schlagwort", "stichworte", "gruppe", "gruppen",
             "kategorie", "labels", "groups"),
}
_HEADER_INDEX = {syn: field for field, syns in SYNONYMS.items() for syn in syns}

COUNTRY_WORDS = {
    "a": "AT", "at": "AT", "aut": "AT", "osterreich": "AT", "oesterreich": "AT", "austria": "AT",
    "d": "DE", "de": "DE", "deu": "DE", "deutschland": "DE", "germany": "DE",
    "ch": "CH", "schweiz": "CH", "switzerland": "CH",
    "it": "IT", "italien": "IT", "italy": "IT", "li": "LI", "liechtenstein": "LI",
    "si": "SI", "slowenien": "SI", "slovenia": "SI", "hu": "HU", "ungarn": "HU", "hungary": "HU",
    "cz": "CZ", "tschechien": "CZ", "czechia": "CZ", "sk": "SK", "slowakei": "SK", "slovakia": "SK",
}
TYPE_WORDS = {
    "private": "private", "privat": "private", "privatkunde": "private", "privatperson": "private",
    "p": "private", "person": "private", "consumer": "private",
    "business": "business", "firma": "business", "firmenkunde": "business", "gewerblich": "business",
    "geschaftlich": "business", "unternehmen": "business", "gewerbe": "business", "b": "business",
    "company": "business", "b2b": "business",
}
EMAIL_RE = re.compile(r"^[^@\s;,<>]+@[^@\s;,<>]+\.[^@\s;,<>]{2,}$")


class ImportError_(ValueError):
    """A file that cannot be read at all (German message for the pro)."""


def _fold(s: str) -> str:
    s = s.replace("ß", "ss")
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def _norm_header(h: str) -> str:
    return re.sub(r"[^a-z0-9]", "", _fold((h or "").strip().lstrip("\ufeff").lower()))


def norm_name(v: Optional[str]) -> str:
    return " ".join((v or "").split()).casefold()


def norm_postcode(v: Optional[str]) -> str:
    return re.sub(r"\s", "", str(v or "")).upper()


# ── reading the file ───────────────────────────────────────────────────

def decode(raw: bytes) -> tuple[str, str]:
    """(text, encoding). UTF-8 when the bytes are valid UTF-8 (a BOM is
    dropped), otherwise Windows-1252, which is what Excel on Windows saves
    as "CSV (Trennzeichen-getrennt)". Windows-1252 accepts nearly any byte,
    so it is tried last."""
    if raw.startswith(b"\xef\xbb\xbf"):
        try:
            return raw[3:].decode("utf-8", errors="strict"), "utf-8"
        except UnicodeDecodeError:
            # A BOM, then bytes that are not UTF-8: a file edited in a
            # program that kept the BOM but saved in the Windows set.
            raw = raw[3:]
    elif raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            return raw.decode("utf-16"), "utf-16"
        except UnicodeDecodeError as exc:
            raise ImportError_("Die Datei ist als UTF-16 gespeichert, aber beschädigt oder "
                               "unvollständig. Bitte in Excel erneut als „CSV UTF-8“ "
                               "speichern.") from exc
    try:
        return raw.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        pass
    try:
        return raw.decode("cp1252"), "windows-1252"
    except UnicodeDecodeError:
        # The five bytes cp1252 leaves undefined: read them as Latin-1.
        return raw.decode("latin-1"), "windows-1252"


def sniff_separator(text: str) -> str:
    """';', ',' or tab: the one that splits the first lines into the same,
    largest number of columns. Ties go to ';' (German Excel)."""
    lines = [ln for ln in text.splitlines() if ln.strip()][:20]
    if not lines:
        return ";"
    best, best_score = ";", (-1, -1)
    for sep in (";", ",", "\t"):
        try:
            rows = list(csv.reader(io.StringIO("\n".join(lines)), delimiter=sep))
        except csv.Error:
            continue
        widths = [len(r) for r in rows if r]
        if not widths:
            continue
        first = widths[0]
        consistent = sum(1 for w in widths if w == first)
        score = (consistent if first > 1 else 0, first)
        if score > best_score:
            best, best_score = sep, score
    return best


def parse(raw: bytes) -> dict:
    """{encoding, separator, headers, rows}. Raises ImportError_ for an
    empty file, a file over the limits, or one without data rows."""
    if not raw or not raw.strip():
        raise ImportError_("Die Datei ist leer.")
    if len(raw) > MAX_BYTES:
        raise ImportError_(f"Die Datei ist größer als {MAX_BYTES // (1024 * 1024)} MB.")
    if b"\x00" in raw[:4096] and not raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        raise ImportError_("Das ist keine CSV-Datei (z. B. eine Excel-Datei). Bitte in Excel "
                           "„Speichern unter“ → „CSV (Trennzeichen-getrennt)“ wählen.")
    text, encoding = decode(raw)
    sep = sniff_separator(text)
    try:
        rows = [r for r in csv.reader(io.StringIO(text, newline=""), delimiter=sep)
                if any((c or "").strip() for c in r)]
    except csv.Error as exc:
        raise ImportError_(f"Die Datei lässt sich nicht als CSV lesen ({exc}).") from exc
    if len(rows) < 2:
        raise ImportError_("Die Datei hat eine Kopfzeile, aber keine Kundenzeilen.")
    headers = [h.strip().lstrip("\ufeff") for h in rows[0]]
    data = rows[1:]
    if len(data) > MAX_ROWS:
        raise ImportError_(f"Die Datei hat {len(data)} Zeilen; höchstens {MAX_ROWS} auf einmal. "
                           "Bitte in mehrere Dateien teilen.")
    width = len(headers)
    data = [(r + [""] * width)[:max(width, len(r))] for r in data]
    return {"encoding": encoding, "separator": sep, "headers": headers, "rows": data}


def suggest_mapping(headers: list[str]) -> list[Optional[str]]:
    """The field of each column, or None. A field is given to the first
    column that names it; later columns with the same name stay unmapped."""
    out: list[Optional[str]] = []
    used: set[str] = set()
    for h in headers:
        field = _HEADER_INDEX.get(_norm_header(h))
        if field and field not in used:
            used.add(field)
            out.append(field)
        else:
            out.append(None)
    return out


def check_mapping(mapping: list[Optional[str]], width: int) -> list[Optional[str]]:
    """The mapping as sent by the screen, validated: one entry per column,
    known fields only, no field twice, and something that gives a name."""
    if not isinstance(mapping, list) or len(mapping) != width:
        raise ImportError_("Die Zuordnung passt nicht zu den Spalten der Datei.")
    seen: set[str] = set()
    out: list[Optional[str]] = []
    for m in mapping:
        if m in (None, "", "ignore"):
            out.append(None)
            continue
        if m not in FIELDS:
            raise ImportError_(f"Unbekanntes Feld in der Zuordnung: {m}")
        if m in seen:
            raise ImportError_(f"Das Feld „{m}“ ist zwei Spalten zugeordnet.")
        seen.add(m)
        out.append(m)
    if not ({"name", "company_name", "last_name", "first_name"} & seen):
        raise ImportError_("Bitte eine Spalte als Name, Nachname oder Firma zuordnen.")
    return out


# ── one row ────────────────────────────────────────────────────────────

def _cell(v: Optional[str]) -> str:
    # Postgres text cannot hold NUL; nothing a customer record needs does.
    s = (v or "").replace("\x00", "").strip()
    # Our own export writes '=... for a cell that would run as a formula;
    # reading it back takes the apostrophe off again.
    if len(s) > 1 and s[0] == "'" and s[1] in "=+-@":
        s = s[1:]
    return s


# Fields the export writes as text with a leading apostrophe when Excel
# would read them as a number; the import takes it off again.
TEXT_FIELDS = ("phone", "postal_code", "vat_id")
_EXCEL_NUMBER = re.compile(r"^[+-]?\d[\d.,]*([eE][+-]?\d+)?$")


def _uncell_text(v: str) -> str:
    if len(v) > 1 and v[0] == "'" and (v[1].isdigit() or v[1] in "+-"):
        return v[1:]
    return v


def _country(v: str) -> Optional[str]:
    key = _fold(v).lower().replace(".", "").strip()
    if key in COUNTRY_WORDS:
        return COUNTRY_WORDS[key]
    if re.fullmatch(r"[a-z]{2}", key):
        return key.upper()
    return None


def build_record(row: list[str], mapping: list[Optional[str]],
                 default_country: str) -> tuple[dict, list[str], list[str]]:
    """(record, errors, warnings) for one data row."""
    raw: dict[str, str] = {}
    for i, field in enumerate(mapping):
        if field and i < len(row):
            raw[field] = _cell(row[i])
            if field in TEXT_FIELDS:
                raw[field] = _uncell_text(raw[field])
    errors: list[str] = []
    warnings: list[str] = []
    rec: dict[str, Any] = {}

    company = raw.get("company_name", "")
    person = " ".join(x for x in (raw.get("first_name", ""), raw.get("last_name", "")) if x)
    name = raw.get("name", "") or person or company
    if not name:
        errors.append("Kein Name")
    rec["name"] = name
    if company:
        rec["company_name"] = company
    if raw.get("contact_person"):
        rec["contact_person"] = raw["contact_person"]
    elif company and person and person != name:
        rec["contact_person"] = person

    t = raw.get("type", "")
    if t:
        kind = TYPE_WORDS.get(_fold(t).lower().strip())
        if kind:
            rec["type"] = kind
        else:
            warnings.append(f"Typ „{t}“ unbekannt, als Privatkunde angelegt"
                            if not company else f"Typ „{t}“ unbekannt, als Firmenkunde angelegt")
    if "type" not in rec:
        rec["type"] = "business" if company else "private"

    country = default_country
    if raw.get("country"):
        c = _country(raw["country"])
        if c:
            country = c
        else:
            errors.append(f"Land „{raw['country']}“ unbekannt")
    rec["country"] = country

    email = raw.get("email", "")
    if email:
        if EMAIL_RE.match(email):
            rec["email"] = email.lower()
        else:
            errors.append(f"E-Mail „{email}“ ungültig")
    for f in ("phone", "address", "postal_code", "city", "notes"):
        if raw.get(f):
            rec[f] = raw[f]
    if rec.get("phone") and not phone_mod.e164_digits(rec["phone"], country):
        warnings.append("Telefonnummer zu kurz, wird nicht für den Dublettenvergleich verwendet")
    if raw.get("vat_id"):
        vat = eu_vat.normalise(raw["vat_id"])
        msg = eu_vat.problem(vat, country)
        if msg:
            errors.append(msg)
        else:
            rec["vat_id"] = vat
    if raw.get("tags"):
        tags = [t.strip() for t in re.split(r"[,;|]", raw["tags"]) if t.strip()]
        rec["tags"] = list(dict.fromkeys(tags))[:20]

    for f, n in MAX_LEN.items():
        v = rec.get(f)
        if f == "tags":
            v = ", ".join(rec.get("tags") or [])
        if v and len(v) > n:
            errors.append(f"{f}: länger als {n} Zeichen")
    return rec, errors, warnings


# ── duplicates ─────────────────────────────────────────────────────────

def keys(rec: dict) -> dict[str, str]:
    """The comparable identity of a record: e-mail, full phone number,
    name + postcode. Empty parts are left out."""
    out = {}
    if rec.get("email"):
        out["email"] = str(rec["email"]).strip().lower()
    p = phone_mod.e164_digits(rec.get("phone"), rec.get("country") or "AT")
    if p:
        out["phone"] = p
    n, z = norm_name(rec.get("name")), norm_postcode(rec.get("postal_code"))
    if n and z:
        out["name_postcode"] = f"{n}|{z}"
    return out


REASON_ORDER = ("email", "phone", "name_postcode")


class Index:
    """Lookup of existing customers by each identity key."""

    def __init__(self, customers: list[dict]):
        self.by: dict[str, dict[str, dict]] = {k: {} for k in REASON_ORDER}
        for c in customers:
            for k, v in keys(c).items():
                self.by[k].setdefault(v, c)

    def match(self, rec: dict) -> tuple[Optional[dict], list[str]]:
        """The strongest existing match and every reason that points at it."""
        ks = keys(rec)
        hit = None
        for k in REASON_ORDER:
            if k in ks and ks[k] in self.by[k]:
                hit = self.by[k][ks[k]]
                break
        if hit is None:
            return None, []
        reasons = [k for k in REASON_ORDER if k in ks and self.by[k].get(ks[k]) is hit]
        return hit, reasons


MERGE_FIELDS = ("company_name", "contact_person", "email", "phone", "address", "postal_code",
                "city", "vat_id", "notes")


def _same(a: Any, b: Any) -> bool:
    return " ".join(str(a).split()).casefold() == " ".join(str(b).split()).casefold()


def _same_phone(new: Any, old: Any, rec: dict, existing: dict) -> bool:
    a = phone_mod.e164_digits(new, rec.get("country") or existing.get("country") or "AT")
    b = phone_mod.e164_digits(old, existing.get("country") or "AT")
    return (a == b) if (a and b) else _same(new, old)


def merge_patch(existing: dict, rec: dict) -> tuple[dict, list[str]]:
    """(patch, conflicts): blanks of `existing` filled from `rec`; fields
    where both hold different values are conflicts and are left alone.
    Phone numbers are the same when their international form is."""
    patch: dict[str, Any] = {}
    conflicts: list[str] = []
    for f in MERGE_FIELDS:
        new, old = rec.get(f), existing.get(f)
        if not new:
            continue
        if not old:
            patch[f] = new
        elif f == "phone":
            if not _same_phone(new, old, rec, existing):
                conflicts.append(f)
        elif not _same(new, old):
            conflicts.append(f)
    tags_old = list(existing.get("tags") or [])
    tags_new = [t for t in (rec.get("tags") or []) if t not in tags_old]
    if tags_new:
        patch["tags"] = tags_old + tags_new
    return patch, conflicts


ACTIONS = ("create", "merge", "skip")


def match_strength(hit: dict, rec: dict, reasons: list[str]) -> tuple[bool, list[str]]:
    """(strict, identity conflicts) of a match. Strict: the same e-mail, the
    same name and postcode, or the same phone number and the same name,
    and no identity field of the row contradicting the stored record (the
    rule of repositories/customers.get_or_create)."""
    same_name = norm_name(hit.get("name")) == norm_name(rec.get("name"))
    strong = ("email" in reasons or "name_postcode" in reasons
              or ("phone" in reasons and same_name))
    conflicts = customers_repo._conflicts(hit, rec)
    return strong and not conflicts, conflicts


def classify(rows: list[list[str]], mapping: list[Optional[str]], default_country: str,
             existing: list[dict], on_duplicate: str = "skip",
             row_actions: Optional[dict] = None) -> list[dict]:
    """One entry per data row: {row (1-based, header = 1), action, record,
    errors, warnings, match, reasons, conflicts, patch}.

    action: create | merge | skip | invalid. A duplicate of an existing
    customer follows `on_duplicate` (skip or merge) unless `row_actions`
    names the row ("skip", "merge" or "create": the pro says it is someone
    else). A merge by `on_duplicate` alone needs a strict match
    (`match_strength`); a weaker one is skipped and marked `needs_choice`,
    with `name_differs` when the names differ, until the pro chooses for
    the row. A row repeating an earlier row of the same file is skipped (it
    would create the same person twice), unless the pro says create."""
    if on_duplicate not in ("skip", "merge"):
        on_duplicate = "skip"
    row_actions = {int(k): v for k, v in (row_actions or {}).items() if v in ACTIONS}
    index = Index(existing)
    seen = Index([])
    out = []
    for i, row in enumerate(rows):
        line = i + 2
        rec, errors, warnings = build_record(row, mapping, default_country)
        item: dict[str, Any] = {"row": line, "record": rec, "errors": errors,
                                "warnings": warnings, "match": None, "reasons": [],
                                "conflicts": [], "patch": {}, "file_duplicate_of": None,
                                "strict": None, "needs_choice": False, "name_differs": False,
                                "identity_conflicts": []}
        if errors:
            item["action"] = "invalid"
            out.append(item)
            continue
        hit, reasons = index.match(rec)
        want = row_actions.get(line)
        if hit is not None:
            item["match"] = {"id": str(hit["id"]), "name": hit.get("name"),
                             "company_name": hit.get("company_name"),
                             "email": hit.get("email"), "phone": hit.get("phone"),
                             "postal_code": hit.get("postal_code"), "city": hit.get("city")}
            item["reasons"] = reasons
            strict, identity = match_strength(hit, rec, reasons)
            item["strict"] = strict
            item["identity_conflicts"] = identity
            item["name_differs"] = norm_name(hit.get("name")) != norm_name(rec.get("name"))
            action = want or on_duplicate
            if not want and not strict:
                # Not sure it is the same person: nothing is written to the
                # stored record until the pro says so for this row.
                item["needs_choice"] = True
                action = "skip"
            if action == "merge":
                patch, conflicts = merge_patch(hit, rec)
                item["patch"], item["conflicts"] = patch, conflicts
                # A second row merging into the same customer sees the first's
                # values, so it does not report them as its own gaps.
                hit.update(patch)
            item["action"] = action
        else:
            earlier, _ = seen.match(rec)
            if earlier is not None and want != "create":
                item["action"] = "skip"
                item["file_duplicate_of"] = earlier["_row"]
            else:
                item["action"] = "skip" if want == "skip" else "create"
        if item["action"] == "create":
            seen_rec = {**rec, "_row": line, "id": f"row-{line}"}
            for k, v in keys(rec).items():
                seen.by[k].setdefault(v, seen_rec)
        out.append(item)
    return out


def summary(items: list[dict]) -> dict:
    s = {"rows": len(items), "create": 0, "merge": 0, "skip": 0, "invalid": 0,
         "duplicates": 0, "file_duplicates": 0, "needs_choice": 0}
    for it in items:
        s[it["action"]] += 1
        if it["match"]:
            s["duplicates"] += 1
        if it.get("needs_choice"):
            s["needs_choice"] += 1
        if it["file_duplicate_of"]:
            s["file_duplicates"] += 1
    return s


def preview_order(items: list[dict], chosen: set[int]) -> list[dict]:
    """Rows for the preview list, those that need a look first: refused,
    duplicates of existing customers, repeats within the file, warnings,
    and every row the pro chose for, whatever its action is now (a chosen
    row must stay visible, or its choice could neither be seen nor taken
    back, and a screen that only sends choices for listed rows would lose
    it). Chosen rows come first, so they are in the list even when more
    than DETAIL_ROWS rows need a look. Then the plain new rows, each group
    by row number."""
    def plain(it: dict) -> bool:
        return (it["action"] == "create" and not it["warnings"] and not it["match"]
                and not it["file_duplicate_of"] and it["row"] not in chosen)
    return sorted(items, key=lambda it: (plain(it), it["row"] not in chosen, it["row"]))


# ── export ─────────────────────────────────────────────────────────────

EXPORT_COLUMNS = (
    ("Name", "name"), ("Firma", "company_name"), ("Ansprechpartner", "contact_person"),
    ("Typ", "type"), ("E-Mail", "email"), ("Telefon", "phone"), ("Straße", "address"),
    ("PLZ", "postal_code"), ("Ort", "city"), ("Land", "country"), ("UID", "vat_id"),
    ("Notizen", "notes"), ("Tags", "tags"), ("Angelegt am", "created_at"),
)


def _export_value(field: str, v: Any) -> str:
    if v is None:
        return ""
    if field == "type":
        return "Firma" if str(v) == "business" else "Privat"
    if field == "tags":
        return ", ".join(v or [])
    if field == "created_at" and isinstance(v, datetime):
        return v.strftime("%d.%m.%Y")
    return str(v)


def _as_text(field: str, v: str) -> str:
    """A phone number, postcode or UID that Excel would turn into a number
    ("+436641234567" -> 4,36641E+11, "01067" -> 1067) is written with a
    leading apostrophe, so it stays text; the import takes it off."""
    if field in TEXT_FIELDS and _EXCEL_NUMBER.match(v) and (
            v[0] in "0+-" or len(re.sub(r"\D", "", v)) > 11 or any(ch in v for ch in ".,eE")):
        return "'" + v
    return csv_safe.cell(v)


def export_rows(customers: list[dict]) -> list[list[str]]:
    out = [[h for h, _ in EXPORT_COLUMNS]]
    for c in customers:
        out.append([_as_text(f, _export_value(f, c.get(f))) for _, f in EXPORT_COLUMNS])
    return out


def to_csv(rows: list[list[str]]) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n", quoting=csv.QUOTE_MINIMAL)
    w.writerows(rows)
    return ("\ufeff" + buf.getvalue()).encode("utf-8")
