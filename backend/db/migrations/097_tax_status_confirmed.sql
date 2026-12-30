-- 097 · When the business last confirmed its tax status
--
-- `pro_profiles.is_kleinunternehmer` defaults to false (migration 001), and
-- onboarding never asked. So a Kleinunternehmer who never opened Settings
-- issued quotes and invoices with VAT on them, and nothing could tell "said
-- no" from "was never asked".
--
-- `tax_status_confirmed_at` records the moment the business answered the
-- question: in onboarding (the tax-status step), or in Settings when it
-- changes or confirms the Kleinunternehmer switch. NULL means never
-- answered; the "Bereit zum Rechnungen schreiben" checklist on Heute
-- (GET /api/profile/pro/readiness) lists it until it is answered.
--
-- Existing profiles stay NULL on purpose: a false that was only ever the
-- column default is not an answer.
--
-- Idempotent (`if not exists`). Size: pro_profiles is small, and adding a
-- nullable column without a default does not rewrite the table.

alter table pro_profiles
  add column if not exists tax_status_confirmed_at timestamptz;

comment on column pro_profiles.tax_status_confirmed_at is
  'When the business last answered the Kleinunternehmer question (onboarding or Settings). NULL: never answered; is_kleinunternehmer is then only the default.';
