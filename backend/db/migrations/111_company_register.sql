-- 111: company-register details on the business profile (B4-TAX).
--
-- A business entered in the Firmenbuch (AT) or Handelsregister (DE) names its
-- legal form, seat, register court and register number on business letters
-- (§ 14 Abs. 1 UGB; § 35a GmbHG, which adds the Geschäftsführer). Many of our
-- businesses are not registered at all, so every column is nullable, nothing
-- is back-filled and nothing asks for them: quotes and invoices print the
-- ones that are filled in (services/company_register.py).
--
-- Issued invoices are not touched. issue() freezes the whole profile row in
-- invoices.pro_snapshot, so an invoice issued from now on keeps the values it
-- was issued with, and one issued before has none and prints none.
--
-- Additive and idempotent. pro_profiles keeps its row level security and
-- grants; new columns follow the table.

alter table pro_profiles
  add column if not exists legal_form          text,
  add column if not exists register_seat       text,
  add column if not exists register_court      text,
  add column if not exists register_number     text,
  add column if not exists managing_directors  text;

comment on column pro_profiles.legal_form is
  'Rechtsform as printed, e.g. GmbH, e.U. Optional (migration 111).';
comment on column pro_profiles.register_seat is
  'Sitz of the company. Optional (migration 111).';
comment on column pro_profiles.register_court is
  'AT: Firmenbuchgericht. DE: Registergericht. Optional (migration 111).';
comment on column pro_profiles.register_number is
  'AT: Firmenbuchnummer (FN). DE: HRB or HRA number. Optional (migration 111).';
comment on column pro_profiles.managing_directors is
  'DE: Geschäftsführer, names as printed. Personal data: cleared on erasure (migration 111).';
