"""Data-subject rights against the Postgres spine.

Three jobs: hand somebody everything held about them, record what they
consented to, and delete what can lawfully be deleted.

The third is the one with a real decision in it.

**Erasure and retention are both legal obligations and they contradict each
other.** A tradesperson's issued invoices must be kept seven years (§ 132 BAO
in AT, § 147 AO in DE) and the invoice copies ten (§ 14b UStG). Art. 17(3)(b)
exempts precisely that processing, so "delete my account" cannot mean "delete
the invoices".

There are three ways to implement that and two of them are wrong. Deleting
everything breaks the law the user is still subject to. Deleting nothing and
setting a flag — which is what the previous implementation did — tells the
user their data is gone while it sits there, and a user who believes that
stops watching. What is left is to delete what can go, keep what must stay,
and say exactly which is which. That is what `plan_deletion` returns and what
the user is shown.

**The pro is not the only data subject here.** This app is single-sided: the
account holder is the tradesperson. But their customers' names and addresses
are on every invoice, and for that data the tradesperson is the controller and
this app the processor. A pro's erasure request cannot erase their customers'
invoices, and the export must not pretend the customer rows are the pro's own
personal data to take away — they are business records that happen to contain
someone else's.
"""
from __future__ import annotations

import json
import logging
import re
import secrets
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

from db import pg
from repositories import customer_sites

logger = logging.getLogger(__name__)

# Bump when the policy text changes; users are then asked to accept again.
CURRENT_POLICY_VERSION = "1.0-2026-02-28"

# Long enough to undo a misclick at eleven at night, short enough that the
# right to erasure is not theoretical. Art. 12(3) allows a month to *act*; this
# is a grace period inside that, not an extension of it.
DELETE_GRACE_DAYS = 7

# What the law requires be kept, and for how long from the end of the year the
# record belongs to. Stated as data so the disclosure to the user and the
# behaviour of the deletion job cannot drift apart.
RETENTION = [
    {"what": "invoices", "table": "invoices", "years": 7,
     "basis_at": "§ 132 BAO", "basis_de": "§ 147 AO",
     "de": "Ausgestellte Rechnungen samt Positionen und Zahlungen "
           "(Aufbewahrungspflicht 7 Jahre)"},
    {"what": "invoice_copies", "table": "invoices", "years": 10,
     "basis_at": "§ 14b UStG", "basis_de": "§ 14b UStG",
     "de": "Rechnungsdoppel zur Umsatzsteuer (Aufbewahrungspflicht 10 Jahre)"},
    {"what": "expenses", "table": "expenses", "years": 7,
     "basis_at": "§ 132 BAO", "basis_de": "§ 147 AO",
     "de": "Belege und Ausgaben (Aufbewahrungspflicht 7 Jahre)"},
]


# ── Consent ────────────────────────────────────────────────────────────
async def record_consent(user_id: str, *, kind: str = "consent",
                         cookies_analytics: bool = False,
                         cookies_marketing: bool = False,
                         marketing_emails: bool = False,
                         policy_version: Optional[str] = None,
                         ip: Optional[str] = None,
                         user_agent: Optional[str] = None,
                         detail: Optional[dict] = None) -> dict:
    """Append one record. Never updates: the history is the evidence.

    The marketing flag is mirrored onto `users` so the send path does not have
    to reconstruct consent from a log every time it wants to know. The log
    stays authoritative — the mirror is a cache, and if they ever disagree the
    log is what a regulator reads.
    """
    async with pg.transaction() as con:
        row = await con.fetchrow(
            """
            insert into consent_records
                   (user_id, kind, cookies_analytics, cookies_marketing,
                    marketing_emails, policy_version, ip, user_agent, detail)
            values ($1, $2, $3, $4, $5, $6, $7::inet, $8, $9) returning *
            """,
            user_id, kind, cookies_analytics, cookies_marketing,
            marketing_emails, policy_version or CURRENT_POLICY_VERSION,
            ip or None, (user_agent or "")[:400], json.dumps(detail or {}))
        if kind in ("consent", "marketing_change"):
            await con.execute(
                "update users set notif_email_marketing = $2, "
                "policy_version_accepted = $3, policy_accepted_at = now(), "
                "updated_at = now() where id = $1",
                user_id, marketing_emails, policy_version or CURRENT_POLICY_VERSION)
    return dict(row)


async def latest_consent(user_id: str) -> Optional[dict]:
    return await pg.fetchrow(
        "select * from consent_records where user_id = $1 and kind = 'consent' "
        "order by recorded_at desc limit 1", user_id)


async def consent_history(user_id: str, limit: int = 200) -> list[dict]:
    return await pg.fetch(
        "select * from consent_records where user_id = $1 "
        "order by recorded_at desc limit $2", user_id, limit)


# ── Export ─────────────────────────────────────────────────────────────
# Every table holding something about this account, and how to reach it.
# Written out rather than discovered, so a table added later is absent from
# the export until somebody decides what it is — an export that silently
# misses a table is a failed Art. 15 response, and one that silently includes
# a new one may disclose something nobody reviewed.
EXPORT_BY_USER = [
    ("account", "select * from users where id = $1"),
    ("consent_history", "select * from consent_records where user_id = $1 "
                        "order by recorded_at desc"),
    ("notifications", "select * from notifications where user_id = $1 "
                      "order by created_at desc"),
    ("push_subscriptions", "select endpoint, created_at from push_subscriptions "
                           "where user_id = $1"),
    # Migration 102: an account opened through an invite. What the invite
    # pre-filled (business name, address, phone, website), what was done
    # with each field, and where it came from. Skipped before 102.
    ("account_handover", "select prospect_ref, campaign_code, invite_created_at, linked_at, "
                         "prefill, trades, result, confirmed_at, created_at "
                         "from account_handovers where user_id = $1"),
]

# Tables of EXPORT_BY_USER that a database may not have yet.
EXPORT_OPTIONAL = {"account_handover": "account_handovers"}

EXPORT_BY_PRO = [
    ("business_profile", "select * from pro_profiles where id = $1"),
    ("customers", "select * from customers where pro_id = $1"),
    ("jobs", "select * from jobs where pro_id = $1"),
    ("quotes", "select * from quotes where pro_id = $1"),
    ("quote_lines", "select l.* from quote_lines l join quotes q on q.id = l.quote_id "
                    "where q.pro_id = $1"),
    ("invoices", "select * from invoices where pro_id = $1"),
    ("invoice_lines", "select l.* from invoice_lines l join invoices i on i.id = l.invoice_id "
                      "where i.pro_id = $1"),
    ("invoice_payments", "select p.* from invoice_payments p join invoices i on i.id = p.invoice_id "
                         "where i.pro_id = $1"),
    ("invoice_reminders", "select * from invoice_reminders where pro_id = $1"),
    ("expenses", "select * from expenses where pro_id = $1"),
    ("job_tasks", "select t.* from job_tasks t join jobs j on j.id = t.job_id where j.pro_id = $1"),
    ("job_materials", "select m.* from job_materials m join jobs j on j.id = m.job_id where j.pro_id = $1"),
    ("job_diary", "select d.* from job_diary d join jobs j on j.id = d.job_id where j.pro_id = $1"),
    ("job_time_logs", "select l.* from job_time_logs l join jobs j on j.id = l.job_id where j.pro_id = $1"),
    ("job_documents", "select d.id, d.job_id, d.kind, d.filename, d.caption, d.created_at "
                      "from job_documents d join jobs j on j.id = d.job_id where j.pro_id = $1"),
    ("change_orders", "select c.* from change_orders c join jobs j on j.id = c.job_id where j.pro_id = $1"),
    # Migration 113: the employees with a login, their invitations (never the
    # link, only when), and who is on which job. Their hours are in
    # job_time_logs (staff_id).
    ("staff_members", "select id, user_id, display_name, email, phone, role, active, color, invited_at, "
                      "accepted_at, deactivated_at, to_jsonb(staff_members) ->> 'removed_at' as removed_at "
                      "from staff_members where pro_id = $1"),
    # Migration 119: links made and mailed in the last two days (no address:
    # the table holds only a keyed hash of it).
    ("staff_link_log", "select staff_id, created_at, address_hash is not null as mailed "
                       "from staff_link_log where pro_id = $1"),
    ("staff_invitations", "select i.id, i.staff_id, i.created_at, i.expires_at, i.used_at, i.revoked_at "
                          "from staff_invitations i join staff_members s on s.id = i.staff_id "
                          "where s.pro_id = $1"),
    ("job_assignments", "select id, job_id, task_id, staff_id, on_day, starts_at, ends_at, created_at "
                        "from job_assignments where pro_id = $1"),
    ("customer_decisions", "select d.* from customer_decisions d join jobs j on j.id = d.job_id "
                           "where j.pro_id = $1"),
    ("recurring_contracts", "select * from recurring_contracts where pro_id = $1"),
    # Migration 110. The Abo without ServiceMarket's own customer link; the
    # history of rhythm and price of the Abo and of the Wartungsverträge;
    # the periods this business billed.
    ("abo", """select id, starts_on, billing_from, min_term_months, notice_months, cancelled_on,
                      ends_on, created_at
                 from abo_subscriptions where pro_id = $1"""),
    ("billing_terms", """select t.id, t.recurring_contract_id, t.abo_id, t.valid_from, t.billing,
                                t.price_month, t.paused, t.plan, t.created_at
                           from billing_terms t
                           left join recurring_contracts c on c.id = t.recurring_contract_id
                           left join abo_subscriptions a on a.id = t.abo_id
                          where coalesce(c.pro_id, a.pro_id) = $1"""),
    ("billing_periods", """select id, recurring_contract_id, abo_id, period_start, period_end,
                                  service_start, service_end, amount_net, invoice_id, created_at
                             from billing_periods where pro_id = $1"""),
    ("quote_templates", "select * from quote_templates where pro_id = $1"),
    ("project_templates", "select * from project_templates where pro_id = $1"),
    ("rates", "select * from pro_rates where pro_id = $1"),
    ("rate_samples", "select * from pro_rate_samples where pro_id = $1"),
    ("estimates", "select * from job_estimates where pro_id = $1"),
    # Migration 099: who declined, reopened or marked an enquiry as spam.
    ("lead_events", "select id, job_id, action, by_user, note, created_at "
                    "from lead_events where pro_id = $1"),
    # Wave E P01 (migration 087): calculator drafts and saved packages.
    ("calc_drafts", "select id, kind, title, payload, created_at, updated_at "
                    "from calc_drafts where pro_id = $1"),
    ("calc_packages", "select * from calc_packages where pro_id = $1"),
    ("calibration", "select * from pro_calibration where pro_id = $1"),
    ("accountant_shares", "select id, label, year, created_at, revoked_at "
                          "from accountant_shares where pro_id = $1"),
    # Migration 101 (W2-DOCS): quotes, invoices and reminders the platform
    # mailed: to whom, with which subject and text, and what came of it.
    # Migration 107 (W3-DATA): the calendar subscription's settings. The
    # address itself is never stored (only its hash, left out here).
    ("calendar_feeds", "select pro_id, include_details, include_holidays, created_at, "
                       "rotated_at, last_fetched_at, token_hash is not null as active "
                       "from calendar_feeds where pro_id = $1"),
    # Migration 115 (B5-BMD): the BMD/RZL export's account numbers and tax
    # codes, and the person account each customer was given.
    ("fibu_settings", "select settings, updated_at from fibu_settings where pro_id = $1"),
    ("fibu_customer_accounts", "select customer_id, account, created_at "
                               "from fibu_customer_accounts where pro_id = $1 order by account"),
    ("fibu_receipt_numbers", "select expense_id, year, number, created_at "
                             "from fibu_receipt_numbers where pro_id = $1 order by year, number"),
    # Migration 116 (B5-DATANORM): the wholesalers' catalogues, the business's
    # own discounts and every import. The articles themselves are not here:
    # they are the supplier's goods, not data about the account, and the
    # business has the files they came from.
    ("article_catalogs", "select id, supplier, markup_pct, price_date, article_count, imported_at, "
                         "created_at, updated_at from article_catalogs where pro_id = $1"),
    ("catalog_discounts", "select catalog_id, code, label, file_factor, own_pct, updated_at "
                          "from catalog_discounts where pro_id = $1"),
    ("catalog_imports", "select id, catalog_id, mode, status, files, price_date, added, changed, removed, "
                        "not_found, report, started_at, finished_at from catalog_imports where pro_id = $1"),
    # job_id (visit and review mails) exists from migration 114 on: read off
    # the row as JSON, so the export works before it too.
    ("document_deliveries", "select id, doc_type, quote_id, invoice_id, "
                            "to_jsonb(d) ->> 'job_id' as job_id, reminder_level, "
                            "doc_number, recipient, reply_to, subject, body, attachment_name, "
                            "sent_by, status, error, provider, provider_message_id, message_id, "
                            "event_at, created_at, finished_at "
                            "from document_deliveries d where pro_id = $1 order by created_at"),
    # Migration 114: requests for a review, with the consent ticked for mail.
    ("review_requests", "select id, job_id, channel, is_repeat, consent_at, consent_by, "
                        "requested_by, delivery_id, failed, created_at "
                        "from review_requests where pro_id = $1 order by created_at"),
    # Migration 117: who agreed to the AI quote draft and when, and each
    # request (its text and photos are not stored).
    ("ai_quote_consents", "select id, user_id, version, agreed_at, withdrawn_at "
                          "from ai_quote_consents where pro_id = $1 order by agreed_at"),
    ("ai_quote_uses", "select id, user_id, created_at, finished_at, status, photos "
                      "from ai_quote_uses where pro_id = $1 order by created_at"),
]

# Never exported, whatever the table holds.
REDACT = {"password_hash", "token", "token_hash", "sub_token", "share_token"}


def _clean(rows: list) -> list[dict]:
    out = []
    for r in rows:
        d = {k: v for k, v in dict(r).items() if k not in REDACT}
        out.append(d)
    return out


# Rows fetched per round trip. The export used to load every table whole,
# turn the lot into one JSON string and zip that in memory, so a working
# business's export held its data three or four times over at once (W3
# performance). Now it is read through a cursor, a chunk at a time, and
# written into the ZIP as it comes (services/data_export.py).
EXPORT_CHUNK = 1000

# Prefix of the SQL cursor each section is read through (one per section,
# closed before the next). Its name carries the section and a token fresh
# for every export, so the text "fetch forward N from <cursor>" is never
# reused: with asyncpg's statement cache on (direct connection), a shared
# text would apply the first section's column layout to every other one, or
# an old layout after a migration added a column.
EXPORT_CURSOR = "sm_export_"

# Sections holding one row, shown as an object rather than a list of one: a
# person opening the file is looking for their own details, not a table.
EXPORT_SINGLE = ("account", "business_profile")


def export_meta(user: dict) -> dict:
    """The export's header: everything but the data."""
    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "exported_for": user.get("email"),
        "policy_version": CURRENT_POLICY_VERSION,
        "legal_basis": "DSGVO Art. 15 (Auskunft) und Art. 20 (Datenübertragbarkeit)",
        # Said plainly, because it is the part people misread. Customer rows
        # appear here because the business holds them, not because they are
        # the account holder's own personal data to take elsewhere.
        "note": ("Enthält auch Geschäftsdaten Ihres Betriebs, einschließlich "
                 "personenbezogener Daten Ihrer Kundinnen und Kunden. Für "
                 "diese sind Sie selbst Verantwortlicher im Sinne der DSGVO; "
                 "sie sind hier enthalten, weil Ihr Betrieb sie führt."),
    }


async def iter_export(user: dict, *, chunk: Optional[int] = None):
    """Everything held about this account, section by section, `chunk`
    rows at a time: yields `(section name, [rows])`. Every section present
    for this account yields at least once (an empty list for an empty
    table), in the order of EXPORT_BY_USER, then EXPORT_BY_PRO.

    One connection, one read-only REPEATABLE READ transaction: every section
    is read from the same snapshot, so a job created halfway through cannot
    appear in `jobs` but miss from `quotes`. Rows are read through a SQL
    cursor (DECLARE/FETCH), so no section is ever held whole.

    Art. 20 wants a "structured, commonly used and machine-readable format",
    which is JSON. Art. 15 wants completeness, which is why the table list is
    written out and reviewed rather than discovered at runtime.
    """
    size = max(1, int(chunk or EXPORT_CHUNK))
    user_id = str(user["id"])
    run = secrets.token_hex(4)
    async with pg.connection() as con:
        # Inside an enclosing transaction (pg.bound_transaction) its snapshot
        # is used: a savepoint cannot change the isolation level.
        tx = (con.transaction() if con.is_in_transaction()
              else con.transaction(isolation="repeatable_read", readonly=True))
        async with tx:

            async def section(name: str, sql: str, arg: str):
                # A cursor declared in SQL, not asyncpg's con.cursor(): that
                # one always prepares a NAMED statement, even with the
                # statement cache off, and behind the transaction pooler
                # the name can outlive the transaction on a backend another
                # instance then collides with ("prepared statement
                # __asyncpg_stmt_5__ already exists"). DECLARE and FETCH go
                # through unnamed statements, which leave nothing behind
                # (pg.py header; test_w3_perf_db checks pg_prepared_statements).
                # Closed on the normal path only: on an error or an abandoned
                # download the transaction (or savepoint) is rolled back and
                # takes the cursor with it, and a CLOSE there would only hide
                # the real error behind "transaction is aborted".
                cur = f"{EXPORT_CURSOR}{run}_{name}"
                await con.execute(f"declare {cur} no scroll cursor for {sql}", arg)
                first = True
                while True:
                    batch = await con.fetch(f"fetch forward {size} from {cur}")
                    if batch or first:
                        yield _clean(batch)
                    first = False
                    if len(batch) < size:
                        break
                await con.execute(f"close {cur}")

            async def exists(table: str) -> bool:
                return bool(await con.fetchval("select to_regclass($1) is not null", table))

            for name, sql in EXPORT_BY_USER:
                table = EXPORT_OPTIONAL.get(name)
                if table and not await exists(table):
                    continue
                async for rows in section(name, sql, user_id):
                    yield name, rows

            pro_id = await con.fetchval(
                "select id from pro_profiles where user_id = $1", user_id)
            if not pro_id:
                return
            # Migrations 045, 099, 101, 110 and 113 to 119 may not be applied yet; every
            # other table is.
            optional = {"customer_decisions": "customer_decisions",
                        "lead_events": "lead_events",
                        "document_deliveries": "document_deliveries",
                        "calendar_feeds": "calendar_feeds",
                        "review_requests": "review_requests",
                        "fibu_settings": "fibu_settings",
                        "fibu_customer_accounts": "fibu_customer_accounts",
                        "abo": "abo_subscriptions",
                        "billing_terms": "billing_terms",
                        "billing_periods": "billing_periods",
                        "staff_members": "staff_members",
                        "staff_invitations": "staff_invitations",
                        "staff_link_log": "staff_link_log",
                        "fibu_receipt_numbers": "fibu_receipt_numbers",
                        "job_assignments": "job_assignments",
                        "article_catalogs": "article_catalogs",
                        "catalog_discounts": "catalog_discounts",
                        "catalog_imports": "catalog_imports",
                        "ai_quote_consents": "ai_quote_consents",
                        "ai_quote_uses": "ai_quote_uses"}
            present = {name: await exists(t) for name, t in optional.items()}
            for name, sql in EXPORT_BY_PRO:
                if name in present and not present[name]:
                    continue
                async for rows in section(name, sql, str(pro_id)):
                    yield name, rows


async def export(user: dict) -> dict:
    """The whole export as one dict, for callers that want it in memory
    (tests, small accounts). The download streams instead:
    routes/privacy_pg_routes.export_my_data."""
    data: dict[str, Any] = {}
    async for name, rows in iter_export(user):
        data.setdefault(name, []).extend(rows)
    for name in EXPORT_SINGLE:
        if data.get(name):
            data[name] = data[name][0]
    return {**export_meta(user), "data": data}


# ── Erasure ────────────────────────────────────────────────────────────
async def plan_deletion(user_id: str) -> dict:
    """What would go, what must stay, and until when.

    Computed before anything is scheduled and shown to the user, because a
    retention they were not told about is one they find out about by accident.
    """
    pro_id = await pg.fetchval(
        "select id from pro_profiles where user_id = $1", user_id)

    retained = []
    if pro_id:
        country = await pg.fetchval(
            "select invoice_country from pro_profiles where id = $1", pro_id) or "AT"
        for rule in RETENTION:
            if rule["table"] == "invoices":
                row = await pg.fetchrow(
                    "select count(*) as n, max(issue_date) as newest from invoices "
                    "where pro_id = $1 and status <> 'draft'", pro_id)
            else:
                row = await pg.fetchrow(
                    "select count(*) as n, max(expense_date) as newest from expenses "
                    "where pro_id = $1", pro_id)
            if not row or not row["n"]:
                continue
            # The clock runs from the end of the calendar year the record
            # belongs to, not from its own date — which is why a January
            # invoice and a December one expire together.
            newest: date = row["newest"]
            until = date(newest.year + rule["years"], 12, 31)
            retained.append({
                "what": rule["what"],
                "count": int(row["n"]),
                "until": until.isoformat(),
                "basis": rule["basis_de"] if country == "DE" else rule["basis_at"],
                "de": rule["de"],
            })

    site = await _site_log_retained(pro_id, user_id)
    if site:
        retained.append(site)

    return {
        "grace_days": DELETE_GRACE_DAYS,
        # German prose *and* stable keys. The prose is the fallback and what
        # the audit record stores; the keys let the app show this disclosure
        # in the language the pro actually reads, which for an erasure notice
        # under Art. 17 is not a nicety.
        "delete_keys": [
            "credentials", "profile", "work", "team", "learned", "customers",
        ],
        "deletes": [
            "Zugangsdaten und Anmeldung",
            "Profil, Einstellungen und Benachrichtigungen",
            "Angebote, Aufträge, Fotos, Bautagebuch und Zeiterfassung",
            "Zugänge und Daten Ihrer Mitarbeiter",
            "Gelernte Sätze, Schätzungen und Kalibrierung",
            "Kundendaten ohne Rechnungsbezug",
        ],
        "retained": retained,
        "retained_note_key": "pv_retained_note" if retained else "pv_no_retention",
        # What "kept" means field by field, so nobody assumes a retained
        # customer record still carries its phone number or photos.
        "kept_fields_key": "pv_kept_fields" if retained else None,
        "kept_fields": (
            "Auf den aufbewahrten Unterlagen bleiben nur die Angaben, die eine "
            "Rechnung tragen muss: Name und Anschrift Ihres Betriebs und Ihrer "
            "Kundinnen und Kunden, Steuer- und UID-Nummer, Leistungen und "
            "Beträge sowie die Belege zu Ausgaben. Telefonnummern, "
            "E-Mail-Adressen, Notizen, Fotos, Unterschriften, Nachweise und "
            "Bankdaten im Profil werden gelöscht."
            if retained else None),
        "retained_note": (
            "Diese Unterlagen bleiben aufgrund gesetzlicher "
            "Aufbewahrungspflichten erhalten (DSGVO Art. 17 Abs. 3 lit. b). "
            "Sie werden nach Ablauf der Frist automatisch gelöscht und in der "
            "Zwischenzeit nicht mehr für den Betrieb der App verwendet."
            if retained else
            "Es bestehen keine gesetzlichen Aufbewahrungspflichten für Ihr "
            "Konto; es wird vollständig gelöscht."),
    }


async def _site_log_retained(pro_id, user_id) -> Optional[dict]:
    """The website minutes log (migration 103) behind a month ServiceMarket
    billed this business for. That log is the record behind an invoice
    ServiceMarket issued, so it is kept like an invoice (the "invoices"
    rule above, under ServiceMarket's own Austrian obligation) and stated
    here. Everything else about the business's websites is deleted. The
    sites are found as the erasure finds them: by the profile, or by the
    Prospector business linked to the account."""
    async with pg.connection() as con:
        ids = await customer_sites.site_ids_of_business(con, pro_id, user_id)
        if not ids:
            return None
        row = await con.fetchrow(
            "select count(e.id) as n, max(m.month) as newest from customer_site_months m "
            "left join customer_site_entries e on e.site_id = m.site_id "
            "and date_trunc('month', e.work_date)::date = m.month where m.site_id = any($1::uuid[])", ids)
    if not row or not row["newest"]:
        return None
    rule = next(r for r in RETENTION if r["what"] == "invoices")
    return {
        "what": "site_minutes",
        "label_key": "w2s_retain_site_minutes",
        "count": int(row["n"]),
        "until": date(row["newest"].year + rule["years"], 12, 31).isoformat(),
        "basis": rule["basis_at"],
        "de": "Änderungsprotokoll Ihrer Website zu bereits abgerechneten Monaten "
              "(Grundlage unserer Rechnungen an Sie)",
    }


async def request_deletion(user_id: str, *, ip: Optional[str] = None) -> dict:
    """Schedule erasure and disclose what will survive it.

    Deliberately does NOT set `deleted_at`. The first version did, on the
    reasoning that an immediate lock makes the restriction real — and it would
    have made the grace period unusable, because `auth.load_user` filters
    `deleted_at is null`. The user would have been logged out of the account
    they might want to keep, with no way back in to say so.

    A grace period exists to be undone. Locking the door on the way out
    defeats the only thing it is for. `deletion_scheduled_for` marks the
    account; `deleted_at` is set by `purge_due` when the period actually
    expires.
    """
    plan = await plan_deletion(user_id)
    scheduled = datetime.now(timezone.utc) + timedelta(days=DELETE_GRACE_DAYS)

    async with pg.transaction() as con:
        await con.execute(
            "update users set deletion_requested_at = now(), "
            "deletion_scheduled_for = $2, deletion_retained = $3, "
            "updated_at = now() where id = $1",
            user_id, scheduled, json.dumps(plan["retained"]))
        await con.execute(
            "insert into consent_records (user_id, kind, ip, detail) "
            "values ($1, 'deletion_requested', $2::inet, $3)",
            user_id, ip or None, json.dumps({"scheduled_for": scheduled.isoformat(),
                                             "retained": plan["retained"]}))
    return {"scheduled_for": scheduled.isoformat(), **plan}


async def cancel_deletion(user_id: str) -> bool:
    row = await pg.fetchrow(
        "update users set deletion_requested_at = null, "
        "deletion_scheduled_for = null, deletion_retained = null, "
        "updated_at = now() "
        "where id = $1 and deletion_scheduled_for is not null "
        "and deletion_scheduled_for > now() and deleted_at is null returning id",
        user_id)
    if row:
        await pg.execute(
            "insert into consent_records (user_id, kind) values ($1, 'deletion_cancelled')",
            user_id)
    return bool(row)


async def deletion_status(user_id: str) -> Optional[dict]:
    row = await pg.fetchrow(
        "select deletion_requested_at, deletion_scheduled_for, deletion_retained "
        "from users where id = $1", user_id)
    if not row or not row["deletion_scheduled_for"]:
        return None
    retained = row["deletion_retained"]
    if isinstance(retained, str):
        retained = json.loads(retained)
    return {"requested_at": row["deletion_requested_at"],
            "scheduled_for": row["deletion_scheduled_for"],
            "retained": retained or []}


# ── Requests from people without an account ────────────────────────────
async def log_request(**fields) -> dict:
    cols = [k for k, v in fields.items() if v is not None]
    vals = [fields[k] for k in cols]
    placeholders = ", ".join(
        f"${i + 1}::inet" if c == "ip" else f"${i + 1}" for i, c in enumerate(cols))
    try:
        return await pg.fetchrow(
            f"insert into data_rights_requests ({', '.join(cols)}) "
            f"values ({placeholders}) returning *", *vals)
    except Exception as exc:  # noqa: BLE001
        # Before migration 075 there is no ref_code/phone column. The request
        # must be recorded regardless (its deadline runs): keep them in the
        # details instead.
        extra = {k: fields.pop(k) for k in ("ref_code", "phone") if fields.get(k)}
        if not extra or "column" not in str(exc):
            raise
        fields["details"] = "\n".join(filter(None, [fields.get("details")] + [
            f"{'Kennnummer' if k == 'ref_code' else 'Telefon'}: {v}" for k, v in extra.items()]))
        return await log_request(**fields)


# Free-mail domains are shared by millions; an objection sent from one blocks
# that address, never the whole domain.
FREEMAIL = frozenset({
    "gmail.com", "googlemail.com", "gmx.at", "gmx.de", "gmx.net", "gmx.com",
    "web.de", "yahoo.com", "yahoo.de", "outlook.com", "outlook.de", "hotmail.com",
    "hotmail.de", "live.com", "live.at", "icloud.com", "me.com", "aon.at",
    "chello.at", "a1.net", "t-online.de", "freenet.de", "posteo.de", "proton.me",
    "protonmail.com", "mail.de", "kabelmail.de", "inode.at",
})


def normalise_ref_code(v: Optional[str]) -> Optional[str]:
    """The Prospector's number as printed on a letter, in its stored form:
    "43/wi/19", "43 WI 00019" and "43-WI-00019" are all 43/WI/00019."""
    m = re.match(r"^\s*(43|49)\s*[/\\.\-\s]?\s*([A-Za-z]{2})\s*[/\\.\-\s]?\s*([0-9]{1,7})\s*$", v or "")
    if not m:
        return None
    n = m.group(3).lstrip("0") or "0"
    return f"{m.group(1)}/{m.group(2).upper()}/{n.zfill(5)}"


async def suppress_objection(email: str, *, ref_code: Optional[str] = None,
                             phone: Optional[str] = None) -> list[str]:
    """Add an Art. 21 objection from /remove to the Prospector block list.
    Returns the numbers (ref_code) of the businesses it matched.

    Three ways to find the business, each blocked at once:

      * the number printed on our letter (ref_code): that business, with its
        duplicate rows, is blocked as if the owner had recorded the objection
        (its place, domain, phone and e-mail go on the block list);
      * the phone it gave, compared as E.164 ("01 555 0009" is +4315550009
        for an Austrian business): the number goes on the block list, which
        blocks every business listed with it;
      * the exact address. The form does not prove who sent it, so blocking
        a whole domain on it would let one request silence a business that
        never asked (or, for a mail provider, everyone on it). The domain
        follows only once the address confirms through `domain_confirmation`
        below, and never for a free-mail provider.

    The database (migrations 070 and 075) blocks every prospect carrying an
    entry. Nothing matched is not an error: the request is then marked as
    not matched for the owner to resolve by hand.
    """
    from services import prospect_guard as guard  # imports this module
    email = (email or "").strip().lower()
    ref = normalise_ref_code(ref_code)
    reason = "Widerspruch über /remove (DSGVO Art. 21)"
    async with pg.transaction() as con:
        by_ref = await con.fetch(
            "select id::text as id, country from prospects where ref_code = $1", ref) if ref else []
        # A phone written nationally needs the country: the business's, if
        # the number found it; otherwise both readings (AT and DE).
        countries = [r["country"] for r in by_ref] or ["AT", "DE"]
        phones = sorted({p for p in (guard.phone_e164(phone, c) for c in countries) if p}) if phone else []
        found: set[str] = {r["id"] for r in by_ref}
        if "@" in email:
            found |= {str(x) for x in await con.fetchval(
                "select coalesce(array_agg(t), '{}') from prospect_suppression_targets('email', $1) t", email)}
        for ph in phones:
            found |= {str(x) for x in await con.fetchval(
                "select coalesce(array_agg(t), '{}') from prospect_suppression_targets('phone', $1) t", ph)}
        refs = []
        if found:
            refs = [r["ref_code"] for r in await con.fetch(
                "select ref_code from prospects where id = any($1::uuid[]) order by ref_code", list(found))]
            # Flag and log first (the block-list rows below would otherwise
            # block them silently, without the objection in their history).
            await guard.record_objection(con, found, None, note="Widerspruch über /remove (DSGVO Art. 21)",
                                         reason=reason, block_identifiers=[r["id"] for r in by_ref])
        entries = ([("email", email)] if "@" in email else []) + [("phone", p) for p in phones]
        if entries:
            await con.execute(
                "insert into prospect_suppressions (kind, value, reason) "
                "select e.kind, e.value, $3 from unnest($1::text[], $2::text[]) e(kind, value) "
                "on conflict (kind, value) do nothing",
                [k for k, _ in entries], [v for _, v in entries], reason)
    return refs


async def record_match(request_id: str, refs: list[str]) -> None:
    """Note on a /remove request whether it found a business. "unmatched"
    is shown in the admin list as "nicht zugeordnet": the owner resolves it
    by hand before the next contact."""
    await pg.execute(
        "update data_rights_requests set prospect_match = $2, matched_refs = $3 where id = $1::uuid",
        request_id, "matched" if refs else "unmatched", list(refs) or None)


REMOVAL_CONFIRM_DAYS = 14


def objection_domain(email: str) -> Optional[str]:
    """The domain a confirmed objection may extend to, or None."""
    email = (email or "").strip().lower()
    if "@" not in email:
        return None
    domain = email.rsplit("@", 1)[1]
    return None if domain in FREEMAIL or "." not in domain else domain


async def domain_confirmation(email: str, request_id: str) -> Optional[str]:
    """A one-time token that, followed from the mailbox, extends the
    objection to the address's domain. Only its hash is stored (in
    platform_settings, like the other short-lived tokens)."""
    domain = objection_domain(email)
    if not domain:
        return None
    # The /remove form is open to anyone and mails the address it is given:
    # one open confirmation per address, so it cannot be used to flood a
    # mailbox from our domain.
    if await pg.fetchval(
            "select 1 from platform_settings where key like 'removal_confirm:%' "
            "and value->>'email' = $1 and (value->>'until')::timestamptz > now() limit 1",
            email.strip().lower()):
        return None
    import hashlib
    import secrets
    token = secrets.token_urlsafe(24)
    await pg.execute(
        "insert into platform_settings (key, value) values ($1, $2::jsonb) "
        "on conflict (key) do update set value = excluded.value, updated_at = now()",
        "removal_confirm:" + hashlib.sha256(token.encode()).hexdigest(),
        json.dumps({"email": email.strip().lower(), "domain": domain, "request_id": str(request_id),
                    "until": (datetime.now(timezone.utc) + timedelta(days=REMOVAL_CONFIRM_DAYS)).isoformat()}))
    return token


async def confirm_domain_objection(token: str) -> Optional[str]:
    """Apply a confirmed domain objection. Returns the domain, or None for an
    unknown or expired token. One use only."""
    import hashlib
    key = "removal_confirm:" + hashlib.sha256((token or "").encode()).hexdigest()
    row = await pg.fetchrow("delete from platform_settings where key = $1 returning value", key)
    if not row:
        return None
    v = row["value"] if isinstance(row["value"], dict) else json.loads(row["value"])
    if datetime.fromisoformat(v["until"]) < datetime.now(timezone.utc):
        return None
    await pg.execute(
        "insert into prospect_suppressions (kind, value, reason) values ('domain', $1, $2) "
        "on conflict (kind, value) do nothing",
        v["domain"], f"Widerspruch über /remove, Domain per E-Mail an {v['email']} bestätigt (DSGVO Art. 21)")
    return v["domain"]


REQUEST_STATUSES = ("open", "in_progress", "answered", "refused")


async def list_requests(*, status: Optional[str] = None) -> list[dict]:
    """Open ones first, by deadline; the clock is what an operator manages."""
    where = "where status in ('open', 'in_progress')" if status == "pending" else (
        "where status = $1" if status else "")
    args = [status] if status and status != "pending" else []
    rows = await pg.fetch(
        f"""
        select id, kind, request_type, name, email::text as email, business_name,
               details, status, submitted_at, due_at, answered_at, response_note,
               (status in ('open', 'in_progress') and due_at < now()) as overdue,
               -- Read through jsonb so the list keeps working before 075.
               to_jsonb(d) ->> 'ref_code' as ref_code, to_jsonb(d) ->> 'phone' as phone,
               to_jsonb(d) ->> 'prospect_match' as prospect_match,
               array(select jsonb_array_elements_text(
                       coalesce(nullif(to_jsonb(d) -> 'matched_refs', 'null'::jsonb), '[]'::jsonb)))
                 as matched_refs
          from data_rights_requests d {where}
         order by (status in ('open', 'in_progress')) desc, due_at asc
         limit 500
        """, *args)
    return [dict(r) for r in rows]


async def update_request(request_id: str, *, status: str,
                         response_note: Optional[str] = None) -> Optional[dict]:
    row = await pg.fetchrow(
        """
        update data_rights_requests
           set status = $2,
               response_note = coalesce($3, response_note),
               answered_at = case when $2 in ('answered', 'refused')
                                  then coalesce(answered_at, now()) else null end
         where id = $1
        returning id, status, answered_at, response_note, due_at
        """, request_id, status, response_note)
    return dict(row) if row else None


# ── Executing the deletion ─────────────────────────────────────────────
# Ordered so a foreign key never blocks the row in front of it, and so the
# things a person would most want gone go first: if this is interrupted
# halfway, what survives should be the paperwork, not the photographs.
PURGE_BY_PRO = [
    "delete from pro_rate_samples where pro_id = $1",
    "delete from pro_rates where pro_id = $1",
    "delete from pro_calibration where pro_id = $1",
    "delete from job_estimates where pro_id = $1",
    "delete from calc_drafts where pro_id = $1",       # Wave E P01
    "delete from calc_packages where pro_id = $1",     # Wave E P01
    "delete from accountant_shares where pro_id = $1",
    "delete from project_templates where pro_id = $1",
    "delete from quote_templates where pro_id = $1",
    "delete from job_documents d using jobs j where j.id = d.job_id and j.pro_id = $1",
    "delete from job_diary d using jobs j where j.id = d.job_id and j.pro_id = $1",
    "delete from job_time_logs l using jobs j where j.id = l.job_id and j.pro_id = $1",
    "delete from job_materials m using jobs j where j.id = m.job_id and j.pro_id = $1",
    "delete from job_tasks t using jobs j where j.id = t.job_id and j.pro_id = $1",
    """delete from change_orders c using jobs j
        where j.id = c.job_id and j.pro_id = $1
          and not exists (select 1 from invoice_lines l
                           where l.source_change_order_id = c.id)""",
    # Quotes only where no issued invoice line still points at one of their
    # positions. `invoice_lines.source_quote_line_id` is ON DELETE SET NULL,
    # which is an UPDATE on invoice_lines — and the immutability trigger
    # refuses that, aborting the whole purge with restrict_violation. The
    # account then never gets deleted and the cron retries the same failure
    # forever. Same reasoning as jobs and customers below: what an issued
    # invoice depends on is retained.
    """delete from quotes q where q.pro_id = $1
         and not exists (select 1 from invoice_lines l
                           join quote_lines ql on ql.id = l.source_quote_line_id
                          where ql.quote_id = q.id)""",
    "delete from recurring_contracts where pro_id = $1",
    # Jobs and customers only where no invoice depends on them. An invoice
    # without its customer is not a record anyone can defend to a tax office.
    """delete from jobs j where j.pro_id = $1
         and not exists (select 1 from invoices i where i.job_id = j.id)""",
    """delete from customers c where c.pro_id = $1
         and not exists (select 1 from invoices i where i.customer_id = c.id)""",
]


# Files that stay because the row they belong to stays: receipts behind the
# expenses, Belege behind payments, invoice PDFs, and the PDFs or signatures of
# quotes and Nachträge an issued invoice still points at. Everything else under
# the pro's prefix goes.
KEEP_REFS_SQL = """
    select storage_ref as ref from expenses where pro_id = $1 and storage_ref is not null
    union select p.beleg_ref from invoice_payments p join invoices i on i.id = p.invoice_id
     where i.pro_id = $1 and p.beleg_ref is not null
    union select pdf_ref from invoices where pro_id = $1 and pdf_ref is not null
    union select q.pdf_ref from quotes q where q.pro_id = $1 and q.pdf_ref is not null
       and exists (select 1 from invoice_lines l join quote_lines ql on ql.id = l.source_quote_line_id
                    where ql.quote_id = q.id)
    union select c.signature_ref from change_orders c join jobs j on j.id = c.job_id
     where j.pro_id = $1 and c.signature_ref is not null
       and exists (select 1 from invoice_lines l where l.source_change_order_id = c.id)
"""

# Every file a row of this pro points at. Deleted by ref first, because a ref
# is exact; the prefix sweep afterwards catches what no row points at any more.
ALL_REFS_SQL = """
    select d.storage_ref as ref from job_documents d join jobs j on j.id = d.job_id
     where j.pro_id = $1
    union select abnahme_signature_ref from jobs where pro_id = $1
       and abnahme_signature_ref is not null
    union select pdf_ref from quotes where pro_id = $1 and pdf_ref is not null
    union select c.signature_ref from change_orders c join jobs j on j.id = c.job_id
     where j.pro_id = $1 and c.signature_ref is not null
    union select unnest(array[logo_file_id, licence_file_id, insurance_file_id,
                              meister_file_id])
      from pro_profiles where id = $1
"""


def _split_ref(ref: str) -> Optional[tuple[str, str]]:
    if not ref or "/" not in ref:
        return None
    bucket, key = ref.split("/", 1)
    return bucket, key


async def _erase_files(pro_id: str) -> dict:
    """Remove the pro's stored files, keeping only what tax law requires.

    Runs before the rows go, because the rows are the only map of what to
    delete. Raises if the store cannot be reached or refuses: the caller then
    leaves the account for the next run instead of deleting the rows and
    orphaning the files for good.
    """
    from services import storage

    keep_rows = await pg.fetch(KEEP_REFS_SQL, pro_id)
    keep = {r["ref"] for r in keep_rows}
    refs = [r["ref"] for r in await pg.fetch(ALL_REFS_SQL, pro_id)
            if r["ref"] and r["ref"] not in keep]
    if not storage.is_configured():
        if refs:
            raise RuntimeError(
                f"{len(refs)} stored files cannot be erased: storage is not configured")
        return {"files_deleted": 0, "files_kept": len(keep)}

    by_bucket: dict[str, list[str]] = {}
    for ref in refs:
        parts = _split_ref(ref)
        if parts:
            by_bucket.setdefault(parts[0], []).append(parts[1])
    deleted = 0
    for bucket, keys in by_bucket.items():
        deleted += await storage.delete_keys(bucket, keys)

    keep_keys: dict[str, set] = {}
    for ref in keep:
        parts = _split_ref(ref)
        if parts:
            keep_keys.setdefault(parts[0], set()).add(parts[1])
    for bucket in storage.ALL_BUCKETS:
        deleted += await storage.delete_prefix(
            bucket, pro_id, keep=frozenset(keep_keys.get(bucket, set())))
    return {"files_deleted": deleted, "files_kept": len(keep)}


async def sweep_security_traces() -> dict:
    """Drop the IP addresses and user agents the sign-in paths leave behind.

    Reset tokens keep where they were requested from for the abuse trail, and
    a lockout counter keys on ip+email. Neither is needed once the token is
    spent or the lockout window long over, and keeping them indefinitely is
    exactly the storage limitation Art. 5(1)(e) forbids.
    """
    tokens = await pg.fetchval(
        "with d as (delete from password_reset_tokens "
        " where coalesce(used_at, expires_at) < now() - interval '7 days' returning 1) "
        "select count(*) from d")
    # `last` is an ISO timestamp; the lockout lasts minutes, a day is generous.
    attempts = await pg.fetchval(
        "with d as (delete from platform_settings where key like 'login_attempt:%' "
        " and coalesce((value->>'last')::timestamptz, updated_at) < now() - interval '1 day' "
        " returning 1) select count(*) from d")
    # Unconfirmed domain objections carry an e-mail address; they lapse.
    confirms = await pg.fetchval(
        "with d as (delete from platform_settings where key like 'removal_confirm:%' "
        " and (value->>'until')::timestamptz < now() returning 1) select count(*) from d")
    return {"reset_tokens_deleted": int(tokens or 0),
            "login_attempts_deleted": int(attempts or 0),
            "removal_confirmations_lapsed": int(confirms or 0)}


async def erase_login(con, user_id, email: str) -> None:
    """Anonymise an employee's login account. The row stays, since a kept
    record may name it as who did something; the address is free again."""
    for table in ("push_subscriptions", "notifications", "feedback", "password_reset_tokens",
                  "email_verification_tokens"):
        await con.execute(f"delete from {table} where user_id = $1", user_id)
    await con.execute("delete from platform_settings where key like 'login_attempt:%' "
                      "and right(key, length($1::text)) = $1::text", f":{email.lower()}")
    await con.execute("update consent_records set ip = null, user_agent = null where user_id = $1", user_id)
    await con.execute("update audit_log set ip = null where user_id = $1", user_id)
    await con.execute(
        """
        update users set
            email = 'geloescht+' || id::text || '@invalid',
            password_hash = '', name = 'Gelöschtes Konto',
            given_name = null, family_name = null, phone = null,
            address = null, postal_code = null, city = null,
            token_version = token_version + 1, deleted_at = now(), updated_at = now()
         where id = $1
        """, user_id)


async def _erase_staff(con, pro_id: str) -> None:
    """The employees of an account that is deleted (migration 113): they are
    personal data of the business, and their logins exist for it alone. The
    login accounts are anonymised like the owner's, since a kept record may
    name them as the person who did it; the list, the invitations and the
    assignments go. The hours went with PURGE_BY_PRO."""
    if not await con.fetchval("select to_regclass('job_assignments') is not null"):
        return
    people = await con.fetch(
        "select u.id, u.email::text as email from staff_members s join users u on u.id = s.user_id "
        "where s.pro_id = $1 and u.role::text = 'staff'", pro_id)
    for p in people:
        await erase_login(con, p["id"], p["email"])
    # Invitations and assignments go with the person (on delete cascade).
    await con.execute("delete from staff_members where pro_id = $1", pro_id)
    if await con.fetchval("select to_regclass('staff_link_log') is not null"):
        await con.execute("delete from staff_link_log where pro_id = $1", pro_id)


async def purge_due(*, limit: int = 50, progress: Optional[dict] = None) -> dict:
    """Carry out every deletion whose grace period has expired.

    Invoices, their lines and payments, the expenses behind them and the
    customers and jobs they reference are left alone: § 132 BAO / § 147 AO and
    § 14b UStG require them, and Art. 17(3)(b) is what makes keeping them
    lawful. On the customers and jobs kept for that reason only what an
    invoice needs stays (name and address); contact details, notes, access
    notes, coordinates, signatures and the portal link go. The account row is
    anonymised rather than removed, because deleting it would cascade into
    exactly those invoices.

    Stored files are erased first. If that fails the account is left for the
    next run and reported, never half-deleted.

    Idempotent. A cron that fires twice, or a retry after a timeout, finds
    nothing left to do on the second pass.

    Every account is its own transaction. `progress` (the nightly job's
    record, services/cron_jobs.progress) holds the counts so far after each
    one, so a run stopped at its time budget still says who was erased.
    """
    due = await pg.fetch(
        "select id, email from users "
        "where deletion_scheduled_for is not null and deletion_scheduled_for <= now() "
        "and deleted_at is null limit $1", limit)

    done, failed = [], []
    files = {"files_deleted": 0, "files_kept": 0}
    for u in due:
        user_id = str(u["id"])
        email = str(u["email"])
        pro_id = await pg.fetchval(
            "select id from pro_profiles where user_id = $1", user_id)
        if pro_id:
            try:
                f = await _erase_files(str(pro_id))
                files["files_deleted"] += f["files_deleted"]
                files["files_kept"] += f["files_kept"]
            except Exception as exc:  # noqa: BLE001 — retried on the next run
                logger.error("account %s: file erasure failed, deletion postponed: %s",
                             user_id, exc)
                failed.append({"user_id": user_id, "error": str(exc)[:200]})
                if progress is not None:
                    progress["postponed"] = list(failed)
                continue
        async with pg.transaction() as con:
            if pro_id:
                # Migration 114: who was asked for a review, and the consent.
                if await con.fetchval("select to_regclass('review_requests') is not null"):
                    await con.execute(
                        "delete from review_requests where pro_id = $1", str(pro_id))
                # Migration 101: the log of mailed documents holds customers'
                # addresses and the texts sent to them. Gone with the account
                # (the issued invoices themselves stay, below).
                if await con.fetchval("select to_regclass('document_deliveries') is not null"):
                    await con.execute(
                        "delete from document_deliveries where pro_id = $1", str(pro_id))
                # Migration 107: the secret calendar address would otherwise
                # keep serving the kept jobs (title, site address, customer
                # name) to whoever holds it.
                if await con.fetchval("select to_regclass('calendar_feeds') is not null"):
                    await con.execute(
                        "delete from calendar_feeds where pro_id = $1", str(pro_id))
                # Migration 115: the export settings are of no use without the
                # account. A customer's account number goes with the customer
                # (foreign key); where an invoice keeps the customer, the
                # number stays: it ties that invoice to the adviser's books.
                if await con.fetchval("select to_regclass('fibu_settings') is not null"):
                    await con.execute(
                        "delete from fibu_settings where pro_id = $1", str(pro_id))
                # Migration 116: the articles, discounts and imports go with
                # their catalogue (on delete cascade).
                if await con.fetchval("select to_regclass('article_catalogs') is not null"):
                    await con.execute(
                        "delete from article_catalogs where pro_id = $1", str(pro_id))
                # Migration 117: the consent goes; a use stays as a bare cost
                # without account or person, because the platform's monthly
                # budget still has to count it.
                if await con.fetchval("select to_regclass('ai_quote_uses') is not null"):
                    await con.execute("delete from ai_quote_consents where pro_id = $1", str(pro_id))
                    await con.execute("update ai_quote_uses set pro_id = null, user_id = null "
                                      "where pro_id = $1", str(pro_id))
                for sql in PURGE_BY_PRO:
                    await con.execute(sql, str(pro_id))
                await _erase_staff(con, str(pro_id))
                # The Abo ends with the account: no draft invoice for any day
                # after it (migration 110). The record itself (dates, price)
                # stays with the kept profile row as the basis of invoices
                # ServiceMarket already issued.
                if await con.fetchval("select to_regclass('abo_subscriptions') is not null"):
                    await con.execute(
                        "update abo_subscriptions set ends_on = greatest(least(coalesce(ends_on, "
                        "current_date), current_date), starts_on - 1), "
                        "cancelled_on = coalesce(cancelled_on, current_date), end_applied_at = now() "
                        "where pro_id = $1 and end_applied_at is null", str(pro_id))
                # The business profile keeps only what an invoice must show:
                # who issued it, from where, under which tax number.
                await con.execute(
                    """
                    update pro_profiles set
                        tagline = null, description = null, contact_person = null,
                        logo_file_id = null, logo_content_type = null,
                        licence_file_id = null, licence_status = 'missing',
                        insurance_file_id = null, insurance_status = 'missing',
                        meister_file_id = null, meister_status = 'missing',
                        service_categories = '{}', service_areas = '{}',
                        languages_spoken = '{}', bank_iban = null, bank_bic = null,
                        bank_account_holder = null, bank_name = null,
                        service_center_lat = null, service_center_lng = null,
                        stripe_customer_id = null, updated_at = now()
                     where id = $1
                    """, str(pro_id))
                # Migration 111: names of people. An issued invoice keeps the
                # copy in its own snapshot; the profile does not need them.
                if await con.fetchval(
                        "select exists (select 1 from information_schema.columns "
                        "where table_schema = 'public' and table_name = 'pro_profiles' "
                        "and column_name = 'managing_directors')"):
                    await con.execute(
                        "update pro_profiles set managing_directors = null where id = $1",
                        str(pro_id))
                # Migration 114: the link to the business's reviews.
                if await con.fetchval(
                        "select exists (select 1 from information_schema.columns "
                        "where table_schema = 'public' and table_name = 'pro_profiles' "
                        "and column_name = 'review_url')"):
                    await con.execute(
                        "update pro_profiles set review_url = null where id = $1", str(pro_id))
                # Kept for an invoice, so only the invoice's fields stay. The
                # invoice carries its own snapshot; these are what links it.
                await con.execute(
                    """
                    update customers set email = null, phone = null, notes = null,
                        tags = '{}', lat = null, lng = null, contact_person = null,
                        updated_at = now()
                     where pro_id = $1
                    """, str(pro_id))
                await con.execute(
                    """
                    update jobs set description = '', notes = null,
                        site_access_note = null, site_lat = null, site_lng = null,
                        abnahme_signature_ref = null, abnahme_note = null,
                        share_token = null, sub_token = null, updated_at = now()
                     where pro_id = $1
                    """, str(pro_id))
                # Anfragen-Rechner (migration 093): the widget goes with the
                # account, and a kept job keeps no copy of the enquiry's
                # contact data or answers.
                if await con.fetchval("select to_regclass('website_calculators') is not null"):
                    await con.execute(
                        "delete from website_calculators where pro_id = $1", str(pro_id))
                    from services import widget_cache
                    widget_cache.invalidate_pro(pro_id)
                    await con.execute(
                        "update jobs set lead_payload = null, lead_decline_reason = null "
                        "where pro_id = $1", str(pro_id))
                # Migration 099 keeps two more copies of a visitor's contact
                # (the spam sender's e-mail and phone) and the decline reason
                # in the enquiry history: they go the same way.
                if await con.fetchval("select to_regclass('lead_events') is not null"):
                    await con.execute(
                        "update jobs set lead_spam_email = null, lead_spam_phone = null "
                        "where pro_id = $1 and (lead_spam_email is not null "
                        "or lead_spam_phone is not null)", str(pro_id))
                    await con.execute(
                        "delete from lead_events where pro_id = $1", str(pro_id))
                # The decision trail of a kept job stays as evidence of what
                # was agreed; the address and browser it came from do not.
                if await con.fetchval("select to_regclass('customer_decisions') is not null"):
                    await con.execute(
                        "update customer_decisions d set ip = null, user_agent = null "
                        "from jobs j where j.id = d.job_id and j.pro_id = $1", str(pro_id))
            # Websites (migration 103): the owner's records about this
            # business's websites, found by its profile or by the Prospector
            # business linked to its account (a site registered before the
            # account existed). What was never billed goes; a billed month's
            # log stays as the record behind an invoice, without who asked
            # (repositories/customer_sites.erase_sites; disclosed in
            # plan_deletion).
            await customer_sites.erase_sites(
                con, await customer_sites.site_ids_of_business(con, pro_id, user_id))
            # Migration 102: the invite's pre-fill, the onboarding result and
            # the business's website. The users row is anonymised, not
            # deleted, so the cascade on account_handovers never fires.
            if await con.fetchval("select to_regclass('account_handovers') is not null"):
                await con.execute("delete from account_handovers where user_id = $1", user_id)
                if pro_id:
                    await con.execute("update pro_profiles set website = null where id = $1", str(pro_id))
            await con.execute("delete from push_subscriptions where user_id = $1", user_id)
            await con.execute("delete from notifications where user_id = $1", user_id)
            await con.execute("delete from feedback where user_id = $1", user_id)
            await con.execute("delete from password_reset_tokens where user_id = $1", user_id)
            if await con.fetchval("select to_regclass('email_verification_tokens') is not null"):
                await con.execute(
                    "delete from email_verification_tokens where user_id = $1", user_id)
            await con.execute(
                "delete from platform_settings where key like $1",
                f"login_attempt:%:{email.lower()}")
            # The consent trail stays as proof of what was agreed and when;
            # where it was agreed from does not need to outlive the account.
            await con.execute(
                "update consent_records set ip = null, user_agent = null where user_id = $1",
                user_id)
            await con.execute("update audit_log set ip = null where user_id = $1", user_id)
            # Anonymised, not deleted: the row is the anchor every retained
            # invoice hangs from. What is left cannot identify anybody.
            await con.execute(
                """
                update users set
                    email = 'geloescht+' || id::text || '@invalid',
                    password_hash = '', name = 'Gelöschtes Konto',
                    given_name = null, family_name = null, phone = null,
                    address = null, postal_code = null, city = null,
                    deleted_at = now(), updated_at = now()
                 where id = $1
                """, user_id)
        if pro_id:
            # Again once committed: a widget read between the delete above
            # and the commit could have cached the old settings.
            from services import widget_cache
            widget_cache.invalidate_pro(pro_id)
        done.append(user_id)
        logger.info("account %s deleted after its grace period", user_id)
        if progress is not None:
            progress.update(deleted=len(done), user_ids=list(done), **files)

    return {"deleted": len(done), "user_ids": done, "postponed": failed, **files}
