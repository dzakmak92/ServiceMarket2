-- ═══════════════════════════════════════════════════════════════════════
-- 055 · DATEV export settings per pro
--
-- The EXTF Buchungsstapel header carries the Berater- and Mandantennummer
-- and the chart of accounts (SKR03/SKR04), and Austrian revenue accounts
-- differ by firm. All of it is the pro's accountant's choice, kept here as
-- one jsonb object: {skr, berater, mandant, debitor, accounts{class: acct}}.
-- Null means "defaults" (SKR03, debtor 10000), so existing rows need nothing.
-- ═══════════════════════════════════════════════════════════════════════

alter table pro_profiles add column if not exists datev_settings jsonb;
