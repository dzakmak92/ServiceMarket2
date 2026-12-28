-- 085 · Which catalogue job (and trade) each quote line was priced from
--
-- A multi-trade quote printed as one flat ARBEIT / MATERIAL list: painting,
-- tiling, WC and socket labour were positions 1-17, their materials 18-23 on
-- page 2 (catalogue finding eng-13 / jrn-03). A Meister writes an LV by
-- Titel (1 Malerarbeiten, 2 Fliesenarbeiten …) with a subtotal per Titel.
-- To print that, a line has to know which job and Gewerk it came from; until
-- now only `rate_key` hinted at it, and not for the trade-wide keys
-- (`{trade}.stundensatz`, `.entsorgung`, `.mindesteinsatz`) or hand-typed
-- lines.
--
--   job_key  the catalogue job key (`maler.wand_streichen`), NULL for a line
--            not made by the estimator
--   trade    the catalogue trade (Gewerk) of that job, `maler`, `fliesen` …
--
-- Both nullable and informational: totals, VAT and learning do not read them.
-- The estimator stamps them from now on (routes/estimate_routes.py); the
-- quote editor carries them through edits and revisions.
--
-- Backfill, best effort, from the estimate snapshots (`job_estimates`, one
-- per position, pointing at the quote or a sibling in its group — tiers and
-- revisions share `group_id`, as in migration 083):
--   1. a line whose rate key starts with `{job_key}.` belongs to that job;
--   2. a trade-wide key (`{trade}.stundensatz|entsorgung|mindesteinsatz`)
--      gets the trade, and the job only when one job of that trade is on the
--      quote;
--   3. a quote whose group has exactly one job: every line still without one
--      gets it (a single-job quote renders as before either way).
-- Anything else stays NULL; the PDF then takes the Titel of the line above.
--
-- Idempotent: columns are added `if not exists` and every update only fills
-- NULLs. Size and locks: touches only estimator quote lines (a few thousand
-- rows at most; prospects are not involved), set-based, well under a second;
-- the `add column` without a default is a catalogue-only change.

alter table quote_lines add column if not exists job_key text;
alter table quote_lines add column if not exists trade text;

comment on column quote_lines.job_key is
  'Catalogue job the estimator priced this line from (migration 085). NULL for hand-written lines.';
comment on column quote_lines.trade is
  'Catalogue trade (Gewerk) of job_key; the quote PDF prints a Titel per trade on a multi-trade quote (migration 085).';

drop table if exists m085_qjob;

create temp table m085_qjob as
select distinct q.id as quote_id, e.job_key, e.trade
  from quotes q
  join quotes g on g.group_id = q.group_id
  join job_estimates e on e.quote_id = g.id
 where e.job_key is not null and e.trade is not null;
create index on m085_qjob (quote_id);

-- 1. job-scoped rate keys
update quote_lines l
   set job_key = j.job_key, trade = j.trade
  from m085_qjob j
 where l.quote_id = j.quote_id
   and l.job_key is null
   and l.rate_key like j.job_key || '.%';

-- 2. trade-wide keys: the trade always, the job when it is the only one
update quote_lines l
   set trade = t.trade,
       job_key = case when t.n = 1 then t.job_key end
  from (select quote_id, trade, count(distinct job_key) as n, min(job_key) as job_key
          from m085_qjob group by quote_id, trade) t
 where l.quote_id = t.quote_id
   and l.trade is null
   and l.rate_key ~ '^[a-z_]+\.(stundensatz|entsorgung|mindesteinsatz)$'
   and split_part(l.rate_key, '.', 1) = t.trade;

-- 3. single-job quotes: the rest of their lines
update quote_lines l
   set job_key = coalesce(l.job_key, s.job_key), trade = coalesce(l.trade, s.trade)
  from (select quote_id, min(job_key) as job_key, min(trade) as trade
          from m085_qjob group by quote_id
        having count(distinct job_key) = 1) s
 where l.quote_id = s.quote_id
   and (l.job_key is null or l.trade is null);

drop table if exists m085_qjob;
