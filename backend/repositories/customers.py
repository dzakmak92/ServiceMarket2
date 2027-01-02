"""Customer CRM.

The marketplace had no such thing: a customer was either a platform account
(`users` with role homeowner) or an unstructured blob embedded on a PM
project. Neither survives the pivot — customers never log in here, and the
pro owns the record.

Every read is scoped by `pro_id`. There is no unscoped accessor on purpose:
one tradesperson must never be able to reach another's customer list, and
the cheapest way to guarantee that is to make it impossible to ask.
"""
from __future__ import annotations

from typing import Any, Optional

from db import pg
from services import phone as phone_mod

# Columns a caller may set. Anything else in the payload is ignored rather
# than trusted — this is the write boundary for user input.
WRITABLE = {
    "type", "name", "company_name", "contact_person", "email", "phone",
    "address", "postal_code", "city", "country", "lat", "lng",
    "vat_id", "is_bauleister", "notes", "tags",
}


# A customer with no name is not a record, and `type` decides VAT treatment.
# Everything else may legitimately be blanked — a phone number that was typed
# wrong, an address the customer moved out of, a UID that turned out not to
# be theirs.
NOT_NULLABLE = {"name", "type"}


def _clean(data: dict, *, allow_null: bool = False) -> dict:
    """Filter to writable columns.

    `allow_null` lets an explicit null through so a field can be cleared. Off
    by default because create must not insert nulls over column defaults, and
    because a PATCH that merely omits a field must leave it alone — the route
    distinguishes the two by dumping with exclude_unset rather than
    exclude_none.
    """
    out = {k: v for k, v in data.items() if k in WRITABLE
           and (v is not None or (allow_null and k not in NOT_NULLABLE))}
    if out.get("name"):
        out["name"] = out["name"].strip()
    if out.get("email"):
        out["email"] = out["email"].strip().lower()
    return out


async def create(pro_id: str, data: dict) -> dict:
    payload = _clean(data)
    if not payload.get("name"):
        raise ValueError("Customer name is required")
    payload["pro_id"] = pro_id
    sql, args = pg.build_insert("customers", payload)
    return await pg.fetchrow(sql, *args)


async def create_many(pro_id: str, records: list[dict]) -> int:
    """Insert many customers of one business (the CSV import). Rows with
    the same columns go in one `executemany`, which sends them in one
    round trip instead of one query each. Run it inside a transaction
    (pg.bound_transaction) when all or none must be written."""
    groups: dict[tuple, list[list]] = {}
    for data in records:
        payload = _clean(data)
        if not payload.get("name"):
            raise ValueError("Customer name is required")
        payload["pro_id"] = pro_id
        cols = tuple(payload.keys())
        groups.setdefault(cols, []).append(list(payload.values()))
    n = 0
    async with pg.connection() as con:
        for cols, rows in groups.items():
            sql = (f"insert into customers ({', '.join(cols)}) "
                   f"values ({pg.placeholders(len(cols))})")
            await con.executemany(sql, rows)
            n += len(rows)
    return n


async def get(pro_id: str, customer_id: str) -> Optional[dict]:
    return await pg.fetchrow(
        "select * from customers where id = $1 and pro_id = $2 and deleted_at is null",
        customer_id, pro_id,
    )


async def update(pro_id: str, customer_id: str, data: dict) -> Optional[dict]:
    payload = _clean(data, allow_null=True)
    if not payload:
        return await get(pro_id, customer_id)
    sql, args = pg.build_update(
        "customers", payload,
        "id = $1 and pro_id = $2 and deleted_at is null", [customer_id, pro_id],
    )
    return await pg.fetchrow(sql, *args)


async def soft_delete(pro_id: str, customer_id: str) -> bool:
    """Soft delete. A customer with invoices must survive: those invoices are
    legally retained for 7 years (DE: up to 10) and carry a foreign key."""
    row = await pg.fetchrow(
        "update customers set deleted_at = now() "
        "where id = $1 and pro_id = $2 and deleted_at is null returning id",
        customer_id, pro_id,
    )
    return row is not None


async def search(pro_id: str, *, q: str = "", limit: int = 50, offset: int = 0,
                 customer_type: Optional[str] = None) -> dict:
    """Trigram search over name, plus exact-ish matching on email/phone/city/postcode.

    Tradespeople search by half-remembered fragments ("that Gruber job in
    Floridsdorf"), so partial matching matters more than precision here.
    """
    where = ["pro_id = $1", "deleted_at is null"]
    args: list[Any] = [pro_id]

    if q:
        args.append(f"%{q.strip()}%")
        i = len(args)
        digits = ""
        pattern = phone_mod.search_pattern(q)
        if pattern:
            args.append(pattern)
            digits = f" or regexp_replace(coalesce(phone, ''), '\\D', '', 'g') ~ ${len(args)}"
        where.append(
            f"(name ilike ${i} or company_name ilike ${i} "
            f"or email ilike ${i} or phone ilike ${i} or city ilike ${i} "
            f"or postal_code ilike ${i}{digits})"
        )
    if customer_type:
        args.append(customer_type)
        where.append(f"type = ${len(args)}::customer_type")

    clause = " and ".join(where)
    total = await pg.fetchval(f"select count(*) from customers where {clause}", *args)

    args.extend([limit, offset])
    rows = await pg.fetch(
        f"select * from customers where {clause} "
        f"order by last_job_at desc nulls last, name asc "
        f"limit ${len(args)-1} offset ${len(args)}",
        *args,
    )
    return {"customers": rows, "total": total}


def _norm_name(v: Optional[str]) -> str:
    return " ".join((v or "").split()).casefold()


async def pro_country(pro_id: str) -> str:
    return (await pg.fetchval(
        "select coalesce(nullif(invoice_country, ''), 'AT') from pro_profiles where id = $1",
        pro_id)) or "AT"


async def find_candidates(pro_id: str, data: dict) -> list[dict]:
    """Existing records that may be the person being entered, strongest first.

    This used to return the first row matching the same email, *or the same
    last seven phone digits*, or the same name — and the caller then used that
    row instead of the one typed. A Graz customer was merged into a Munich one
    that way, and the external invoice went to the wrong person. Now it only
    finds; deciding is the pro's (or, for lead intake, `get_or_create`'s strict
    rule below). Phones are compared as full international numbers, read with
    each record's own country.
    """
    country = data.get("country") or await pro_country(pro_id)
    email = (data.get("email") or "").strip()
    phone = phone_mod.e164_digits(data.get("phone"), country)
    name = _norm_name(data.get("name"))
    if not (email or phone or name):
        return []

    rows = await pg.fetch(
        "select * from customers where pro_id = $1 and deleted_at is null and ("
        " ($2 <> '' and lower(email::text) = lower($2))"
        " or ($3 <> '' and right(regexp_replace(coalesce(phone,''), '\\D', '', 'g'), 6) = $3)"
        " or ($4 <> '' and lower(regexp_replace(btrim(name), '\\s+', ' ', 'g')) = $4))"
        " order by created_at limit 20",
        pro_id, email, (phone or "")[-6:], name)

    out = []
    for r in rows:
        why = []
        if email and (r.get("email") or "").lower() == email.lower():
            why.append("email")
        if phone and phone_mod.e164_digits(r.get("phone"), r.get("country")) == phone:
            why.append("phone")
        if name and _norm_name(r.get("name")) == name:
            why.append("name")
        if why:
            out.append({**r, "match": why})
    out.sort(key=lambda r: (-("email" in r["match"]) - ("phone" in r["match"]), -len(r["match"])))
    return out


# What may differ between two records before they stop being the same person.
_IDENTITY = ("name", "email", "phone", "address", "postal_code", "city")


def _conflicts(existing: dict, data: dict) -> list[str]:
    """Fields typed now that contradict what is stored. A blank on either side
    is not a contradiction: a lead often carries only a name and a phone."""
    out = []
    for k in _IDENTITY:
        new, old = data.get(k), existing.get(k)
        if not new or not old:
            continue
        if k == "phone":
            same = phone_mod.e164_digits(new, data.get("country") or existing.get("country")) \
                == phone_mod.e164_digits(old, existing.get("country"))
        elif k == "name":
            same = _norm_name(new) == _norm_name(old)
        else:
            same = " ".join(str(new).split()).casefold() == " ".join(str(old).split()).casefold()
        if not same:
            out.append(k)
    return out


async def get_or_create(pro_id: str, data: dict) -> tuple[dict, bool, Optional[dict]]:
    """Returns (customer, created, possible_duplicate). Used by lead intake.

    Reuses a record only on a strict match — the same email, or the same full
    phone number *and* the same name — and only when nothing typed contradicts
    it. Anything weaker creates a new record and reports the near miss, so the
    pro can swap it on the job; a wrong merge is the one mistake that cannot be
    seen afterwards.
    """
    candidates = await find_candidates(pro_id, data)
    for c in candidates:
        strict = "email" in c["match"] or {"phone", "name"} <= set(c["match"])
        if strict and not _conflicts(c, data):
            c = {k: v for k, v in c.items() if k != "match"}
            # The street typed now and missing on the record would otherwise
            # be lost, and the invoice stops over it at the end of the job.
            blank = {k: data[k] for k in _IDENTITY if data.get(k) and not c.get(k)}
            if blank:
                c = await update(pro_id, str(c["id"]), blank) or c
            return c, False, None
    near = None
    if candidates:
        first = candidates[0]
        near = {"id": str(first["id"]), "name": first.get("company_name") or first.get("name"),
                "match": first["match"]}
    return await create(pro_id, data), True, near


async def refresh_rollups(customer_id: str) -> None:
    """Recompute jobs_count / lifetime_value / last_job_at.

    Lifetime value counts only issued, non-cancelled invoices — a draft is
    not revenue, and a stornoed invoice nets itself out via its negative
    mirror.
    """
    await pg.execute(
        """
        update customers c set
          jobs_count = (
            select count(*) from jobs j
             where j.customer_id = c.id and j.deleted_at is null),
          last_job_at = (
            select max(coalesce(j.completed_at, j.created_at)) from jobs j
             where j.customer_id = c.id and j.deleted_at is null),
          -- Cancelled invoices are counted, not excluded. A Storno is a real
          -- document with a negative total, and it is already in this sum;
          -- dropping the original it cancels subtracts the amount a second
          -- time, so a cancelled 300 EUR invoice took 300 EUR off lifetime
          -- value instead of leaving it unchanged. Keeping both lets the
          -- pair net to zero, which is what actually happened.
          -- A Schlussrechnung counts without the Abschläge it deducts: they
          -- are invoices of their own in this sum.
          lifetime_value = coalesce((
            select sum(i.gross_total - i.prior_payments_gross) from invoices i
             where i.customer_id = c.id
               and i.status <> 'draft'), 0)
        where c.id = $1
        """,
        customer_id,
    )
