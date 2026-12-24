-- 080 · Kostenvoranschlag: verbindlich or unverbindlich, stated per quote
--
-- In Austria the accuracy of a Kostenvoranschlag the contract rests on is
-- deemed guaranteed unless the opposite is stated expressly (§ 5 Abs. 2 KSchG,
-- RIS, read Dec 2026). Calculator quotes stated nothing except on site-visit
-- templates (migration 051), so every other estimator quote went out binding
-- although it is priced from a few answers given at a distance. Germany has no
-- such presumption, but § 649 BGB attaches its own consequences to a
-- Kostenanschlag given without a guarantee (notice of a substantial overrun).
--
-- The pro now chooses per quote; the calculator defaults to unverbindlich and
-- the quote PDF and the customer's page print the clause for the pro's country
-- (backend/services/kva_terms.py).
--
-- NULL = nothing stated, which is what every existing quote is: they went out
-- without a clause, and backfilling one would claim a statement nobody made.
--
-- Nullable, no default: a metadata-only change on PostgreSQL, no table rewrite
-- and no backfill, so it completes in milliseconds on a live database.
-- Idempotent.

alter table quotes add column if not exists kva_binding boolean;

comment on column quotes.kva_binding is
  'Kostenvoranschlag verbindlich (true) / unverbindlich (false) / not stated (null). '
  'Clause per country: services/kva_terms.py';
