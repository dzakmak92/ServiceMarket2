-- ═══════════════════════════════════════════════════════════════════════
-- 035 · What a Schlussrechnung deducted, Abschlag by Abschlag
--
-- A Schlussrechnung states the whole Entgelt and the whole tax, and then
-- deducts the Abschläge already invoiced — each with its net and its tax
-- (§ 14 Abs. 5 UStG DE, UStR Rz 1525 AT). Until now only one gross figure was
-- kept (prior_payments_gross), so the PDF could print "bisherige
-- Abschlagszahlungen" as a single lump with no VAT and no invoice numbers.
--
-- One jsonb column, frozen at issue like the snapshots beside it:
--   [{ "invoice_id", "invoice_number", "issue_date",
--      "net", "vat", "gross",
--      "rates": [{ "vat_rate", "net", "vat" }] }, …]
-- Set while the row is still a draft, so the immutability trigger has nothing
-- to say about it; an issued invoice keeps whatever it was issued with.
-- ═══════════════════════════════════════════════════════════════════════

alter table invoices add column if not exists prior_abschlaege jsonb;

comment on column invoices.prior_abschlaege is
  'Schlussrechnung only: the Abschlagsrechnungen deducted at issue, each with its per-rate net and VAT.';
