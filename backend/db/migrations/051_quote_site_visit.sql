-- Quotes built from a template that needs a site visit ("Besichtigung") went
-- out as plain priced offers with no validity date. To a consumer a
-- Kostenvoranschlag is binding unless the opposite is stated expressly
-- (AT: § 5 Abs. 2 KSchG), so the pro was bound to a figure the catalogue
-- itself says cannot be known before seeing the site.
--
-- The flag is set by the estimator from the catalogue and printed on the PDF
-- and the customer's page as "unverbindlich, vorbehaltlich Besichtigung". It
-- is a column rather than a line in the assumptions so that both places can
-- say it in their own language and the pro can switch it on a draft.
--
-- Idempotent: safe to run more than once. Existing quotes keep false — they
-- went out without the statement, and a flag added now would claim it was
-- made.

alter table quotes add column if not exists subject_to_site_visit boolean not null default false;
