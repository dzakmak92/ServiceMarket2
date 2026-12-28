-- 082 · Learned rates are base rates: the uplift is taken out before learning
--
-- The estimator prices condition, access and substrate answers into each
-- line's unit price (an occupied Altbau up a narrow stair is about 1.5x the
-- labour of an empty flat). Accepting a quote then learned that unit price,
-- uplift included, as the business's own rate, and the estimator used an own
-- rate as-is. Two failures followed from the first accepted quote on:
--
--   * learned from an easy job, the answers stopped moving the price: Altbau
--     + enge Treppe + Leimfarbe + Nikotin quoted 622.63 instead of 1,073.57;
--   * learned from a hard job, every easy job was quoted at hard-job prices
--     (an empty flat 557.53 -> 760.28).
--
-- The code now stores the factor on each quote line (`quote_lines.uplift`),
-- copies it into the sample (`pro_rate_samples.uplift`), learns the median of
-- `amount / uplift`, and applies the current answers' uplift on top of the
-- own rate.
--
-- Existing data. The uplift of an existing line cannot be recovered in SQL:
-- it depends on the catalogue's coefficients for the answers given, and on
-- whether the old estimator applied an own rate to that line (it then carried
-- no condition uplift at all). Two kinds of line are exact by construction,
-- in every version of the estimator, and are backfilled with 1:
--   * `<trade>.stundensatz` — the setup line, priced at the hourly rate; its
--     extra hours and the calibration go into the quantity, never the price;
--   * `<trade>.entsorgung`  — the disposal lump sum, priced from the tonnage.
-- Every other existing line and sample keeps `uplift` NULL ("unknown"). Such a
-- sample stays in pro_rate_samples as evidence but no longer votes, and a
-- learned (non-manual) rate left with no voting sample is deleted, so the
-- estimator falls back to the catalogue until the next accepted quote
-- relearns it correctly. Rates the pro typed (`is_manual`) are untouched, and
-- rates that were never learned from a quote (no samples at all) are left
-- alone.
--
-- Idempotent: the columns are added if missing, the backfill only touches
-- NULLs, the recompute writes the value it would write again, and the delete
-- only matches rows that have samples but none with a known uplift.
--
-- Size and locks: adding nullable columns without a default is a catalogue-
-- only change. The backfill touches the setup and disposal lines of quotes
-- built by the estimator (one or two per quote; a few thousand rows at most)
-- and pro_rate_samples, which holds one row per accepted line. Each statement
-- is set-based; the whole migration should finish in well under a second and
-- holds row locks only on the rows it changes.

alter table quote_lines add column if not exists uplift numeric(8,4);
comment on column quote_lines.uplift is
  'Factor the estimator multiplied onto the base rate for this line (condition, '
  'access, substrate, measured speed). Learning divides it out. NULL = unknown.';

alter table pro_rate_samples add column if not exists uplift numeric(8,4);
comment on column pro_rate_samples.uplift is
  'The quote line''s uplift. pro_rates.amount is the median of amount / uplift '
  'over samples where it is known; NULL samples are kept as evidence only.';

update quote_lines
   set uplift = 1
 where uplift is null
   and rate_key is not null
   and (rate_key like '%.stundensatz' or rate_key like '%.entsorgung');

update pro_rate_samples
   set uplift = 1
 where uplift is null
   and (key like '%.stundensatz' or key like '%.entsorgung');

-- Recompute every learned rate that has voting samples. percentile_cont(0.5)
-- is the same median repositories/rates.py takes (mean of the two middle
-- values for an even count).
with base as (
  select pro_id, key,
         round(percentile_cont(0.5) within group
               (order by (amount / uplift)::float8)::numeric, 2) as median,
         count(*) as n
    from pro_rate_samples
   where uplift > 0 and amount > 0
   group by pro_id, key
)
update pro_rates r
   set amount = b.median,
       times_used = b.n,
       updated_at = now()
  from base b
 where r.pro_id = b.pro_id
   and r.key = b.key
   and not r.is_manual
   and (r.amount is distinct from b.median or r.times_used is distinct from b.n);

-- Learned from quotes, but from none whose uplift is known: the figure is an
-- uplift-inflated (or deflated) price, so it goes, and the next accepted quote
-- relearns it.
delete from pro_rates r
 where not r.is_manual
   and exists (select 1 from pro_rate_samples s
                where s.pro_id = r.pro_id and s.key = r.key)
   and not exists (select 1 from pro_rate_samples s
                    where s.pro_id = r.pro_id and s.key = r.key
                      and s.uplift > 0 and s.amount > 0);
