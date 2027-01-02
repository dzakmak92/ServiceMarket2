"""Tax toolkit endpoints (Postgres).

USt-VA, EÜR, DATEV, expenses — and, added when an audit found them 404ing in
production, the Fahrtenbuch, the SVS and Einkommensteuer estimates, the CSV
exports, the year-end PDF and the accountant share link.

Two things this is careful about.

**Receipts and expenses are the same table.** The UI has always called
/api/tax/receipts and the Postgres API served /api/tax/expenses, so the whole
receipt screen 404'd. Aliased rather than renamed, for the same reason as the
upload path: a browser holding the old bundle should not break.

**Every estimate says it is one.** SVS reconciles years later and income tax
depends on allowances this does not know about. A figure presented as final is
one a tradesperson budgets against and is then short of.
"""
from __future__ import annotations

from datetime import date, timedelta
from secrets import token_urlsafe
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field

from auth import get_current_user
from db import pg
from repositories import fibu_at as fibu
from repositories import tax as repo
from services import plan_guard
from routes._pro import require_pro_id
from services import tax_at, tax_rules, uva_deadlines

router = APIRouter(prefix="/tax", tags=["tax"])


class ExpenseIn(BaseModel):
    expense_date: Optional[date] = None
    vendor: Optional[str] = None
    category: str = "Sonstige"
    description: Optional[str] = None
    net_amount: Optional[float] = None
    gross_amount: Optional[float] = None
    # None = the standard rate of the pro's country (19 % DE, 20 % AT),
    # decided server-side; a rate the country does not have is refused.
    vat_rate: Optional[float] = None
    payment_method: Optional[str] = Field(
        default=None, pattern="^(transfer|card|sepa|sofort|cash|other)$")
    # Input VAT is only reclaimable against a valid supplier invoice.
    vat_deductible: bool = True
    job_id: Optional[str] = None
    storage_ref: Optional[str] = None
    filename: Optional[str] = None
    ocr_confidence: Optional[float] = None


class ExpensePatch(ExpenseIn):
    """All optional, because a PATCH sends what changed.

    Reusing `ExpenseIn` was worse here than merely rejecting a partial update:
    its defaults are real values, `exclude_none` does not drop them, and
    patching only `net_amount` silently rewrote `category` to "Sonstige",
    `vat_rate` to 20 and `vat_deductible` to true — quietly corrupting the
    EÜR category totals and the input-VAT sum on the USt-VA.
    """
    category: Optional[str] = None
    vat_rate: Optional[float] = None
    vat_deductible: Optional[bool] = None


@router.get("/dashboard")
async def dashboard(year: int = Query(default=None), user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    return await repo.dashboard(pro_id, year or date.today().year)


@router.get("/ust-va")
async def ust_va(year: int, month: Optional[int] = Query(default=None, ge=1, le=12),
                 quarter: Optional[int] = Query(default=None, ge=1, le=4),
                 user: dict = Depends(get_current_user)):
    """Umsatzsteuer-Voranmeldung, computed from invoice LINES.

    The Mongo build inferred one rate per invoice; here a mixed invoice
    reports each band correctly and §13b turnover gets its own figure
    instead of being folded into the standard band.
    """
    pro_id = await require_pro_id(user)
    return await repo.ust_va(pro_id, year, month=month, quarter=quarter)


@router.get("/kleinunternehmer")
async def kleinunternehmer(year: int = Query(default=None, ge=2000, le=2100),
                           user: dict = Depends(get_current_user)):
    """Turnover against the Kleinunternehmer limits. Information only."""
    pro_id = await require_pro_id(user)
    return await repo.kleinunternehmer_watch(pro_id, year or date.today().year)


@router.get("/deadlines")
async def deadlines(year: int = Query(default=None), user: dict = Depends(get_current_user)):
    """The year's UVA/UStVA due dates for the pro's country, quarterly and
    monthly — computed, so the screen no longer prints fixed strings."""
    pro_id = await require_pro_id(user)
    return uva_deadlines.schedule(await repo.pro_country(pro_id),
                                  year or date.today().year)


@router.get("/eur")
async def eur(year: int = Query(default=None), user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    return await repo.eur(pro_id, year or date.today().year)


async def _datev_response(pro_id: str, year: int, quarter: Optional[int]) -> Response:
    """The EXTF Buchungsstapel: Windows-1252, no BOM, named the way DATEV's
    import dialog lists it. A missing revenue account is a 422 naming it."""
    from services.datev import MissingAccounts
    try:
        body = await repo.datev_extf(pro_id, year, quarter)
    except MissingAccounts as exc:
        raise HTTPException(422, str(exc)) from exc
    period = f"{year}" + (f"-Q{quarter}" if quarter else "")
    return Response(
        content=body, media_type="text/csv; charset=windows-1252",
        headers={"Content-Disposition":
                 f'attachment; filename="EXTF_Buchungsstapel_{period}.csv"'})


@router.get("/exports/datev.csv")
async def datev(year: int = Query(default=None),
                quarter: Optional[int] = Query(default=None, ge=1, le=4),
                user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    return await _datev_response(pro_id, year or date.today().year, quarter)


class DatevSettingsIn(BaseModel):
    skr: str = Field(default="03", pattern="^(03|04)$")
    berater: Optional[int] = Field(default=None, ge=1001, le=9999999)
    mandant: Optional[int] = Field(default=None, ge=1, le=99999)
    # Personal accounts are one digit longer than the 4-digit Sachkonten.
    debitor: str = Field(default="10000", pattern=r"^\d{5,9}$")
    accounts: dict[str, str] = {}


@router.get("/datev-settings")
async def get_datev_settings(year: Optional[int] = None,
                             user: dict = Depends(get_current_user)):
    """The settings, and the tax classes the year actually books to, each
    with the account it would use — so the form asks only for what a given
    pro needs, and says which defaults apply."""
    from services import datev as dv
    pro_id = await require_pro_id(user)
    s = await repo.datev_settings(pro_id)
    needed = await repo.datev_needed_classes(pro_id, year or date.today().year)
    return {"settings": s, "classes": [
        {"key": c, "label": dv.CLASS_LABELS.get(c, c),
         "default": dv.account_for(c, {**s, "accounts": {}}),
         "account": dv.account_for(c, s)} for c in needed]}


@router.put("/datev-settings")
async def put_datev_settings(body: DatevSettingsIn, user: dict = Depends(get_current_user)):
    from services import datev as dv
    bad = [v for v in body.accounts.values() if v and not v.strip().isdigit()]
    if bad or any(len(v.strip()) > 8 for v in body.accounts.values()):
        raise HTTPException(400, "Konten bestehen nur aus Ziffern (höchstens 8).")
    unknown = [k for k in body.accounts if k not in dv.CLASS_LABELS]
    if unknown:
        raise HTTPException(400, f"Unbekannte Steuerklasse: {', '.join(unknown)}")
    # A revenue account longer than the Sachkontenlänge is read by DATEV as a
    # personal account; the length is the debtor's minus one.
    width = dv.account_length({"debitor": body.debitor})
    if any(v.strip() and len(v.strip()) != width for v in body.accounts.values()):
        raise HTTPException(
            400, f"Erlöskonten haben bei einem {len(body.debitor)}-stelligen Debitorenkonto "
                 f"genau {width} Stellen (Debitorenkonten sind eine Stelle länger "
                 "als Sachkonten).")
    return {"settings": await repo.save_datev_settings(
        await require_pro_id(user), body.model_dump())}


# ── BMD and RZL (Austria) ───────────────────────────────────────────────
class FibuSettingsIn(BaseModel):
    """Checked in services/fibu_at.problems, which names the entry."""
    system: str = Field(default="bmd", pattern="^(bmd|rzl)$")
    layout: str = Field(default="ntcs", pattern="^(ntcs|pr08)$")
    customer_start: str = Field(default="20000", max_length=9)
    collective: str = Field(default="", max_length=9)
    bank: str = Field(default="", max_length=9)
    cash: str = Field(default="", max_length=9)
    revenue: dict[str, str] = Field(default={}, max_length=20)
    expense: dict[str, str] = Field(default={}, max_length=200)
    bmd_codes: dict[str, str] = Field(default={}, max_length=20)
    rzl_keys: dict[str, str] = Field(default={}, max_length=20)
    rzl_special: dict[str, str] = Field(default={}, max_length=20)
    symbols: dict[str, str] = Field(default={}, max_length=3)
    # Give every customer a new number from customer_start on. Only sensible
    # before the adviser imported anything.
    renumber: bool = False


async def _require_fibu(pro_id: str) -> None:
    if await repo.pro_country(pro_id) != "AT":
        raise HTTPException(409, fibu.AT_ONLY)
    if not await fibu.ready():
        raise HTTPException(503, fibu.NOT_READY)


async def _fibu_response(pro_id: str, kind: str, year: int, quarter: Optional[int]) -> Response:
    """One import file, Windows-1252. What is missing comes back as a 422
    naming it, as in the DATEV export."""
    from services import fibu_at
    if kind not in fibu_at.KINDS:
        raise HTTPException(404, "Unknown export")
    await _require_fibu(pro_id)
    s, _ = await fibu.settings(pro_id)
    start, end = repo._period(year, quarter=quarter)
    try:
        body = await fibu.build(pro_id, kind, start, end, s=s)
    except (fibu_at.SettingsMissing, fibu_at.NotExportable, fibu.RangeFull) as exc:
        raise HTTPException(422, str(exc)) from exc
    name = fibu_at.file_name(s, kind, f"{year}" + (f"-Q{quarter}" if quarter else ""))
    return Response(content=body, media_type="text/csv; charset=windows-1252",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/fibu-settings")
async def get_fibu_settings(year: int = Query(default=None, ge=2000, le=2100),
                            user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    await _require_fibu(pro_id)
    return await fibu.form(pro_id, year or date.today().year)


@router.put("/fibu-settings")
async def put_fibu_settings(body: FibuSettingsIn, user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    await _require_fibu(pro_id)
    data = body.model_dump()
    renumber = data.pop("renumber")
    try:
        return {"settings": await fibu.save_settings(pro_id, data, renumber=renumber)}
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/exports/fibu/{kind}.csv")
async def export_fibu(kind: str, year: int = Query(default=None, ge=2000, le=2100),
                      quarter: Optional[int] = Query(default=None, ge=1, le=4),
                      user: dict = Depends(get_current_user)):
    """BMD or RZL import file: customers, invoices, payments or expenses."""
    pro_id = await require_pro_id(user)
    return await _fibu_response(pro_id, kind, year or date.today().year, quarter)


@router.get("/expenses")
async def list_expenses(year: Optional[int] = None, category: Optional[str] = None,
                        needs_review: Optional[bool] = None,
                        limit: int = Query(default=100, le=500), offset: int = 0,
                        user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    return await repo.list_expenses(pro_id, year=year, category=category,
                                    needs_review=needs_review, limit=limit, offset=offset)


@router.get("/expense-categories")
async def categories():
    return {"categories": repo.EXPENSE_CATEGORIES}


@router.get("/receipt-vat-rates")
async def receipt_vat_rates(user: dict = Depends(get_current_user)):
    """The VAT rates the receipt form offers, from the pro's tax country —
    the same `invoice_country` the invoices are taxed by."""
    country = await repo.pro_country(await require_pro_id(user))
    return {"country": country, "rates": tax_rules.receipt_rates(country),
            "default": tax_rules.standard_rate(country)}


async def _expense_rate(pro_id: str, data: dict, *, default: bool) -> dict:
    """Fill in the country's standard rate, or refuse one it does not have.

    A German receipt stored at 20 % claimed Vorsteuer at a rate that does not
    exist in Germany; Austrian rates stay as they were for Austrian pros.
    """
    country = await repo.pro_country(pro_id)
    rate = data.get("vat_rate")
    if rate is None:
        if default:
            data["vat_rate"] = tax_rules.standard_rate(country)
        return data
    if float(rate) not in tax_rules.valid_rates(country):
        allowed = ", ".join(f"{r:g} %" for r in tax_rules.receipt_rates(country))
        raise HTTPException(
            400, f"USt-Satz {float(rate):g} % gibt es in {country} nicht. "
                 f"Möglich: {allowed}. Ausländische USt bitte mit 0 % erfassen. "
                 f"(VAT rate {float(rate):g} % does not exist in {country}.)")
    data["vat_rate"] = float(rate)
    return data


@router.post("/expenses", status_code=201)
async def create_expense(body: ExpenseIn, user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    if not (body.net_amount or body.gross_amount):
        raise HTTPException(400, "Provide net_amount or gross_amount")
    data = await _expense_rate(pro_id, body.model_dump(exclude_none=True), default=True)
    async with plan_guard.creating(user, pro_id, "ausgaben"):
        return await repo.create_expense(pro_id, data, user_id=user.get("id"))


@router.patch("/expenses/{expense_id}")
async def update_expense(expense_id: str, body: ExpensePatch,
                         user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    data = await _expense_rate(pro_id, body.model_dump(exclude_none=True), default=False)
    row = await repo.update_expense(pro_id, expense_id, data, user_id=user.get("id"))
    if not row:
        raise HTTPException(404, "Expense not found")
    return row


@router.delete("/expenses/{expense_id}")
async def delete_expense(expense_id: str, user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    if not await repo.delete_expense(pro_id, expense_id, user_id=user.get("id")):
        raise HTTPException(404, "Expense not found")
    return {"deleted": True}


# ── Belege: the same table under the name the UI uses ──────────────────
router.add_api_route("/receipts", list_expenses, methods=["GET"])
router.add_api_route("/receipts", create_expense, methods=["POST"], status_code=201)
router.add_api_route("/receipts/{expense_id}", update_expense, methods=["PATCH"])
router.add_api_route("/receipts/{expense_id}", delete_expense, methods=["DELETE"])


# ── Fahrtenbuch ────────────────────────────────────────────────────────
@router.get("/mileage")
async def mileage(year: int = Query(default=None), user: dict = Depends(get_current_user)):
    """Travel billed on work finished this year.

    Derived from the Anfahrt positions on accepted quotes rather than from a
    separate log, because a separate log is a thing nobody fills in.
    """
    pro_id = await require_pro_id(user)
    return await repo.mileage(pro_id, year or date.today().year)


# ── SVS and Einkommensteuer ────────────────────────────────────────────
AT_ONLY = ("Die SVS- und Einkommensteuer-Schätzung rechnet nach österreichischem "
           "Recht und ist für Unternehmen in Deutschland nicht verfügbar.")


async def _require_at(pro_id: str) -> None:
    """SVS exists only in Austria, and the income-tax tariff here is the
    Austrian one. A German pro was shown an SVS bill of 1.590 EUR at zero
    profit; better no estimate than one from the wrong country."""
    if await repo.pro_country(pro_id) != "AT":
        raise HTTPException(409, AT_ONLY)


@router.get("/svs")
async def svs(year: int = Query(default=None),
              profit_eur: Optional[float] = Query(default=None),
              user: dict = Depends(get_current_user)):
    """What SVS will provisionally ask for.

    `profit_eur` overrides the computed figure, because a pro often knows
    something the books do not yet — a big January invoice, a quiet autumn —
    and being able to ask "what if" is the point of showing this at all.
    """
    pro_id = await require_pro_id(user)
    await _require_at(pro_id)
    y = year or date.today().year
    excluded = 0.0
    if profit_eur is None:
        eur = await repo.eur(pro_id, y)
        # SVS booked as an expense is not taken off twice.
        excluded = eur["svs_paid_net"]
        profit_eur = eur["profit"] + excluded
    return {**tax_at.svs_contribution(profit_eur, y), "svs_expenses_excluded_eur": excluded}


@router.get("/income-tax")
async def income_tax(year: int = Query(default=None),
                     taxable_profit_eur: Optional[float] = Query(default=None),
                     user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    await _require_at(pro_id)
    y = year or date.today().year
    if taxable_profit_eur is None:
        eur = await repo.eur(pro_id, y)
        # SVS is deductible from the income-tax base, so it comes off first.
        # Running both against the same profit — the obvious thing to do —
        # overstates income tax by about a quarter of the SVS bill: 6.130 EUR
        # on a 60.000 EUR profit. SVS already booked as an expense is added
        # back first, so it is not deducted twice.
        profit = eur["profit"] + eur["svs_paid_net"]
        svs_due = tax_at.svs_contribution(profit, y)["total_eur"]
        taxable_profit_eur = max(profit - svs_due, 0)
    return tax_at.income_tax(taxable_profit_eur, y)


@router.get("/liability")
async def liability(year: int = Query(default=None),
                    user: dict = Depends(get_current_user)):
    """Both, in the order they apply, plus what to set aside per euro earned.

    The last figure is the useful one. A tradesperson who knows 35 % of every
    euro is spoken for prices differently from one who finds out in February.
    """
    pro_id = await require_pro_id(user)
    await _require_at(pro_id)
    y = year or date.today().year
    eur = await repo.eur(pro_id, y)
    return tax_at.liability(eur["income_net"], eur["expenses_net"], y,
                            svs_paid_net=eur["svs_paid_net"])


# ── Exports ────────────────────────────────────────────────────────────
def _csv_response(body: str, filename: str) -> Response:
    return Response(
        content=body.encode("utf-8"),
        # charset in the type as well as the BOM: some Excel builds honour one
        # and some the other, and a mangled umlaut reads as a broken export.
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.get("/exports/revenue.csv")
async def export_revenue(year: int = Query(default=None),
                         user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    y = year or date.today().year
    return _csv_response(await repo.revenue_csv(pro_id, y), f"Erloese-{y}.csv")


@router.get("/exports/expenses.csv")
async def export_expenses(year: int = Query(default=None),
                          user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    y = year or date.today().year
    return _csv_response(await repo.expenses_csv(pro_id, y), f"Ausgaben-{y}.csv")


@router.get("/exports/datev-full.csv")
async def export_datev_full(year: int = Query(default=None),
                            quarter: Optional[int] = Query(default=None, ge=1, le=4),
                            user: dict = Depends(get_current_user)):
    """The name the screen's button has always used; same file as datev.csv."""
    pro_id = await require_pro_id(user)
    return await _datev_response(pro_id, year or date.today().year, quarter)


@router.get("/year-end.pdf")
async def year_end_pdf(year: int = Query(default=None),
                       user: dict = Depends(get_current_user)):
    """The dossier the accountant actually wants, in one file."""
    pro_id = await require_pro_id(user)
    y = year or date.today().year
    from services.tax_pdf import render_tax_year_pdf

    # Every dict goes to the renderer exactly as its producer returned it.
    # The reshaping this used to do invented five keys the renderer then read
    # and the producers never had, so the endpoint raised KeyError on every
    # request. `dashboard` is `eur` plus the receivables the PDF needs, so it
    # replaces the separate `eur` call rather than adding a query.
    data = await repo.dashboard(pro_id, y)
    pro = await pg.fetchrow(
        "select * from pro_profiles where id = $1", pro_id) or {}
    pdf = render_tax_year_pdf(
        year=y,
        pro_snapshot={
            "name": pro.get("business_name") or "",
            "business_name": pro.get("business_name") or "",
            "address": pro.get("business_address") or "",
            "city": pro.get("business_city") or "",
            # The renderer's key for the UID; the column is `vat_id`.
            "invoice_tax_id": pro.get("vat_id") or "",
            "tax_number": pro.get("tax_number") or "",
            "is_kleinunternehmer": bool(pro.get("is_kleinunternehmer")),
        },
        eur=data,
        outstanding=data["outstanding"],
        ust_by_quarter={f"Q{q}": await repo.ust_va(pro_id, y, quarter=q)
                        for q in (1, 2, 3, 4)},
        mileage=await repo.mileage(pro_id, y),
        # Austrian SVS/ESt only; a German year report leaves that section out.
        liability=(tax_at.liability(data["income_net"], data["expenses_net"], y,
                                    svs_paid_net=data["svs_paid_net"])
                   if data.get("country", "AT") == "AT" else None),
        country=data.get("country", "AT"))
    return Response(content=pdf, media_type="application/pdf",
                    headers={"Content-Disposition":
                             f'attachment; filename="Steuer-{y}.pdf"'})


# ── Accountant share link ──────────────────────────────────────────────
#
# A read-only window for the Steuerberater, without giving them an account.
# The plan calls a clean export a strong retention feature: an accountant who
# can pull the year themselves stops asking the tradesperson for it, and a
# tool the accountant likes is a tool that does not get switched.
#
# Scoped by construction. The link resolves to summaries and CSVs for one
# business and one year — no customer contact details, no job diaries, no
# ability to change anything. A token that leaks costs the pro a disclosure of
# their own turnover, which is bad; a token that could edit would be worse.

# Long enough that guessing is not a strategy, short enough to read down a
# phone. Expiry is a year by default because that is the unit the work comes
# in, and an accountant asked to re-request a link every month will ask for
# the password instead.
SHARE_TTL_DAYS = 365


@router.get("/accountant-share")
async def get_share(user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    row = await pg.fetchrow(
        "select token, label, year, expires_at, last_seen_at, created_at "
        "from accountant_shares where pro_id = $1 and revoked_at is null "
        "and (expires_at is null or expires_at > now()) "
        "order by created_at desc limit 1", pro_id)
    return {"accountant_token": row["token"] if row else None,
            "share": dict(row) if row else None}


@router.post("/accountant-share", status_code=201)
async def create_share(year: int = Query(default=None),
                       label: Optional[str] = Query(default=None),
                       user: dict = Depends(get_current_user)):
    """Mint a link, revoking any earlier one.

    Rotating rather than accumulating: the reason to issue a new link is
    usually that the old one went somewhere it should not have, and leaving it
    live would make the new one pointless.
    """
    pro_id = await require_pro_id(user)
    token = token_urlsafe(24)
    async with pg.transaction() as con:
        await con.execute(
            "update accountant_shares set revoked_at = now() "
            "where pro_id = $1 and revoked_at is null", pro_id)
        row = await con.fetchrow(
            "insert into accountant_shares (pro_id, token, label, year, expires_at) "
            "values ($1, $2, $3, $4, now() + ($5 || ' days')::interval) returning *",
            pro_id, token, label, year or date.today().year, str(SHARE_TTL_DAYS))
    return {"accountant_token": row["token"], "share": dict(row)}


@router.delete("/accountant-share")
async def revoke_share(user: dict = Depends(get_current_user)):
    pro_id = await require_pro_id(user)
    n = await pg.fetchval(
        "with r as (update accountant_shares set revoked_at = now() "
        "where pro_id = $1 and revoked_at is null returning 1) "
        "select count(*) from r", pro_id)
    return {"revoked": int(n or 0)}


# ── What the accountant sees ───────────────────────────────────────────
public_router = APIRouter(prefix="/tax/public", tags=["tax"])


async def _share(token: str) -> dict:
    row = await pg.fetchrow(
        "select * from accountant_shares where token = $1 and revoked_at is null "
        "and (expires_at is null or expires_at > now())", token)
    if not row:
        # One message for revoked, expired and invented alike. Distinguishing
        # them would confirm which tokens once existed.
        raise HTTPException(404, "Dieser Link ist nicht mehr gültig.")
    await pg.execute(
        "update accountant_shares set last_seen_at = now() where id = $1", row["id"])
    return row


def _share_year(share: dict, year: Optional[int]) -> int:
    """The one year this link was minted for.

    The link said "one business and one year", but `?year=` read any year the
    business had. A link handed over for 2025 is now refused for 2024; links
    without a stored year are held to the year they were created in.
    """
    fixed = share["year"] or share["created_at"].year
    if year is not None and year != fixed:
        raise HTTPException(404, f"Dieser Link gilt nur für das Jahr {fixed}.")
    return fixed


async def _share_fibu(token: str, pro_id: str, country: str) -> list[dict]:
    """The BMD or RZL files, once an Austrian business has set them up. They
    are import files: `test_first` makes the page say that a trial comes
    before the first real import."""
    if country.upper() != "AT" or not await fibu.ready():
        return []
    s, saved = await fibu.settings(pro_id)
    if not saved:
        return []
    from services import fibu_at
    return [{"label": f"{fibu_at.SYSTEM_NAMES[s['system']]} {fibu_at.FILE_NAMES[k]}",
             "href": f"/api/tax/public/accountant/{token}/fibu-{k}.csv", "test_first": True}
            for k in fibu_at.KINDS]


@public_router.get("/accountant/{token}")
async def accountant_view(token: str, year: Optional[int] = None):
    """The year, as an accountant needs it: EÜR, four USt-VA buckets, mileage.

    No auth, and deliberately no customer names — an accountant needs the
    numbers and the paperwork, not the client list. The booking files behind
    the downloads do name the customers of the year's bookings: they are what
    the adviser's system posts to.
    """
    share = await _share(token)
    pro_id = str(share["pro_id"])
    y = _share_year(share, year)
    pro = await pg.fetchrow(
        "select business_name, business_address, business_postal_code, "
        "business_city, vat_id, tax_number, invoice_country, is_kleinunternehmer "
        "from pro_profiles where id = $1", pro_id) or {}
    eur = await repo.eur(pro_id, y)
    # The open credits name the customer for the pro's own screen; this view
    # carries no customer names.
    eur["open_credits"] = [{k: v for k, v in oc.items() if k != "customer"}
                           for oc in eur.get("open_credits") or []]
    counts = await repo.invoice_counts(pro_id, y)
    return {
        "business": dict(pro),
        "year": y,
        "eur": eur,
        "ust_va": {f"Q{q}": {**await repo.ust_va(pro_id, y, quarter=q),
                             "invoice_count": counts[q]} for q in (1, 2, 3, 4)},
        "mileage": await repo.mileage(pro_id, y),
        "liability": (tax_at.liability(eur["income_net"], eur["expenses_net"], y,
                                       svs_paid_net=eur["svs_paid_net"])
                      if (pro.get("invoice_country") or "AT") == "AT" else None),
        "downloads": [
            {"label": "DATEV", "href": f"/api/tax/public/accountant/{token}/datev.csv"},
            {"label": "Erlöse", "href": f"/api/tax/public/accountant/{token}/revenue.csv"},
            {"label": "Ausgaben", "href": f"/api/tax/public/accountant/{token}/expenses.csv"},
            *await _share_fibu(token, pro_id, pro.get("invoice_country") or "AT"),
        ],
    }


@public_router.get("/accountant/{token}/{kind}.csv")
async def accountant_csv(token: str, kind: str, year: Optional[int] = None):
    share = await _share(token)
    pro_id = str(share["pro_id"])
    y = _share_year(share, year)
    if kind == "datev":
        return await _datev_response(pro_id, y, None)
    if kind.startswith("fibu-"):
        return await _fibu_response(pro_id, kind.removeprefix("fibu-"), y, None)
    builder = {"revenue": repo.revenue_csv,
               "expenses": repo.expenses_csv}.get(kind)
    if not builder:
        raise HTTPException(404, "Unknown export")
    return _csv_response(await builder(pro_id, y), f"{kind}-{y}.csv")
