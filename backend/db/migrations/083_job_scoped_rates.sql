-- 083 · Learned rates belong to one job, and a Notdienst price is not a base rate
--
-- 1. Job-scoped rate keys.
--
-- The estimator keyed every operation `{trade}.{op}`, and 69 of those keys
-- were shared by 104 of the 149 job types, with different units and a
-- different amount of work behind one unit. `sanitaer.montage` is a tap on one
-- job and a whole bathroom on another; `garten.aushub` is per m² on a patio
-- and per pool on a pool. Accepting one Badsanierung then quoted the next WC
-- swap at 3,791 instead of 426 EUR; accepting one pool made a patio eleven
-- times dearer. The code now writes `{job_key}.{op}` (services/estimator.py
-- rate_key) and only learns keys it writes, in the catalogue's unit.
-- `{trade}.stundensatz` (the setup line, at the hourly rate) and
-- `{trade}.entsorgung` (the disposal lump sum) stay trade-wide on purpose:
-- they are the same thing on every job of the trade.
--
-- Existing data. A quote knows its job: every estimator quote has a
-- `job_estimates` row (one per position on a multi-position quote) pointing
-- at it or at a sibling in its group (tiers and revisions share `group_id`),
-- and that row's `lines` list the rate keys it produced. An old key is moved
-- to `{job_key}.{op}` when exactly one job of the quote's group produced it
-- (or, failing a line match, exactly one job of that trade is in the group).
-- What cannot be attributed — a quote with no estimate left, two jobs of the
-- same trade sharing the operation — is dropped: the sample is deleted, the
-- quote line loses its rate key (it keeps its price and text), and the rate
-- relearns from the next accepted quote. Learned (non-manual) rates under old
-- keys are deleted and the job-scoped ones recomputed from the moved samples.
-- A rate the pro typed (`is_manual`) is moved to its job-scoped key when all
-- of its samples point to one job; otherwise it is left where it is, visible
-- and editable, and no longer applied by the estimator.
--
-- Telling an old key from a new one: an old key has two parts
-- (`sanitaer.montage`) or three ending in `.material`; a new key has the job
-- key in front, so three parts not ending in `.material` or four. A three-part
-- `.material` key is new when it starts with a job key of its quote's group.
--
-- 2. Notdienst lines learned as base rates.
--
-- A night or Sunday call-out was priced at the Notdienst hourly rate with an
-- uplift of 1 on the setup line, so accepting one taught 142.50 EUR/h as the
-- business's weekday Sanitär rate (+58 % on every later quote) and as the
-- Montage rate behind the Türöffnung (x3.06). The code now carries the
-- Notdienst factor in each labour line's uplift. Lines written before that
-- cannot be corrected in SQL (the factor depends on the catalogue's rates for
-- the country and trade), so the labour lines and samples of a quote whose
-- estimate was answered as Notdienst get `uplift = NULL`: kept as evidence,
-- no longer voting (see migration 082). A quote priced by the new code is
-- recognised by its setup line, whose uplift is then above 1, and left alone.
--
-- Idempotent: keys already job-scoped are not touched, the uplift reset only
-- matches setup lines at uplift 1, and the recompute writes the value it
-- would write again.
--
-- Size and locks: everything here is keyed by quote and touches only
-- estimator quote lines with a rate key and pro_rate_samples (one row per
-- accepted line). Prospects are not involved. Set-based statements over a few
-- thousand rows at most; the whole migration should finish in well under a
-- second and holds row locks only on the rows it changes.

drop table if exists m083_qjob;
drop table if exists m083_map;
drop table if exists m083_old_rates;
drop table if exists m083_manual;
drop table if exists m083_night;

-- Every (quote, job) pair: a quote's own estimates and those of its group.
create temp table m083_qjob as
select distinct q.id as quote_id, e.job_key, e.trade, e.lines, e.answers
  from quotes q
  join quotes g on g.group_id = q.group_id
  join job_estimates e on e.quote_id = g.id
 where e.job_key is not null and e.trade is not null;
create index on m083_qjob (quote_id);

-- Every old-format key in use, by quote.
create temp table m083_map as
with used as (
  select quote_id, rate_key as key from quote_lines where rate_key is not null
  union
  select quote_id, key from pro_rate_samples
), old as (
  select u.quote_id, u.key
    from used u
   where u.key !~ '^[a-z_]+\.(stundensatz|entsorgung)$'
     and (array_length(string_to_array(u.key, '.'), 1) = 2
          or (array_length(string_to_array(u.key, '.'), 1) = 3
              and u.key like '%.material'
              and not exists (select 1 from m083_qjob j
                               where j.quote_id = u.quote_id
                                 and u.key like j.job_key || '.%')))
)
select o.quote_id, o.key as old_key,
       case when m.n_line = 1 then m.job_line
            when m.n_line = 0 and m.n_trade = 1 then m.job_trade
       end || '.' || substr(o.key, strpos(o.key, '.') + 1) as new_key
  from old o
  cross join lateral (
    select count(distinct j.job_key) filter (
             where j.lines @> jsonb_build_array(jsonb_build_object('rate_key', o.key)))
             as n_line,
           min(j.job_key) filter (
             where j.lines @> jsonb_build_array(jsonb_build_object('rate_key', o.key)))
             as job_line,
           count(distinct j.job_key) as n_trade,
           min(j.job_key) as job_trade
      from m083_qjob j
     where j.quote_id = o.quote_id
       and j.trade = split_part(o.key, '.', 1)
  ) m;

-- The learned rates under old keys, before their samples move.
create temp table m083_old_rates as
select distinct s.pro_id, s.key from pro_rate_samples s
 where exists (select 1 from m083_map m
                where m.quote_id = s.quote_id and m.old_key = s.key)
    or (s.quote_id is null
        and s.key !~ '^[a-z_]+\.(stundensatz|entsorgung)$'
        and array_length(string_to_array(s.key, '.'), 1) = 2);

-- ── 1a. samples ─────────────────────────────────────────────────────────
update pro_rate_samples s
   set key = m.new_key
  from m083_map m
 where s.quote_id = m.quote_id and s.key = m.old_key
   and m.new_key is not null
   and not exists (select 1 from pro_rate_samples x
                    where x.quote_id = s.quote_id and x.key = m.new_key);

delete from pro_rate_samples s
 using m083_map m
 where s.quote_id = m.quote_id and s.key = m.old_key;

-- Old-format samples whose quote is gone cannot be attributed at all.
delete from pro_rate_samples s
 where s.quote_id is null
   and s.key !~ '^[a-z_]+\.(stundensatz|entsorgung)$'
   and array_length(string_to_array(s.key, '.'), 1) = 2;

-- ── 1b. quote lines, so a quote accepted later teaches the right key ────
update quote_lines l
   set rate_key = m.new_key
  from m083_map m
 where l.quote_id = m.quote_id and l.rate_key = m.old_key
   and m.new_key is not null;

update quote_lines l
   set rate_key = null
  from m083_map m
 where l.quote_id = m.quote_id and l.rate_key = m.old_key
   and m.new_key is null;

-- ── 1c. typed rates follow their samples when they point to one job ─────
create temp table m083_manual as
with moved as (
  -- Each (pro, old key) and the job-scoped keys its samples went to.
  select distinct s.pro_id, m.old_key, m.new_key
    from m083_map m
    join pro_rate_samples s on s.quote_id = m.quote_id and s.key = m.new_key
   where m.new_key is not null
)
select pro_id, old_key, min(new_key) as new_key
  from moved
 group by pro_id, old_key
having count(distinct new_key) = 1;

-- The typed figure outranks a learned one already at the new key.
delete from pro_rates r
 using m083_manual t
 where r.pro_id = t.pro_id and r.key = t.new_key and not r.is_manual
   and exists (select 1 from pro_rates x
                where x.pro_id = t.pro_id and x.key = t.old_key and x.is_manual);

update pro_rates r
   set key = t.new_key,
       updated_at = now()
  from m083_manual t
 where r.pro_id = t.pro_id and r.key = t.old_key and r.is_manual
   and not exists (select 1 from pro_rates x
                    where x.pro_id = r.pro_id and x.key = t.new_key);

-- ── 1d. learned rates under old keys go ─────────────────────────────────
delete from pro_rates r
 using m083_old_rates o
 where r.pro_id = o.pro_id and r.key = o.key and not r.is_manual;

-- ── 2. Notdienst quotes priced before the factor was an uplift ──────────
create temp table m083_night as
select distinct j.quote_id
  from m083_qjob j
 where (lower(trim(coalesce(j.answers ->> 'zeit', ''))) = 'nacht_sonntag'
        or lower(coalesce(j.answers ->> 'emergency', '')) in ('true', '1', 'yes', 'ja', 'on'))
   -- New-code quotes carry the factor on the setup line (uplift above 1).
   and exists (select 1 from quote_lines l
                where l.quote_id = j.quote_id
                  and l.rate_key ~ '^[a-z_]+\.stundensatz$'
                  and (l.uplift is null or l.uplift <= 1.0001));

update quote_lines l
   set uplift = null
  from m083_night n
 where l.quote_id = n.quote_id
   and l.rate_key is not null
   and l.uplift is not null
   and l.rate_key !~ '^[a-z_]+\.entsorgung$'
   and l.rate_key not like '%.material'
   and l.kind in ('labor', 'travel', 'other');

-- The samples of those quotes follow their lines.
update pro_rate_samples s
   set uplift = null
  from m083_night n, quote_lines l
 where s.quote_id = n.quote_id
   and l.quote_id = s.quote_id and l.rate_key = s.key
   and l.uplift is null and s.uplift is not null;

-- ── recompute ───────────────────────────────────────────────────────────
-- Same median as repositories/rates.py (percentile_cont(0.5) = mean of the
-- two middle values for an even count), over samples whose uplift is known.
with base as (
  select pro_id, key,
         round(percentile_cont(0.5) within group
               (order by (amount / uplift)::float8)::numeric, 2) as median,
         count(*) as n,
         min(unit) as unit
    from pro_rate_samples
   where uplift > 0 and amount > 0
   group by pro_id, key
), labelled as (
  select b.*,
         (select l.description from quote_lines l
            join pro_rate_samples s on s.quote_id = l.quote_id and s.key = l.rate_key
           where s.pro_id = b.pro_id and s.key = b.key
           order by s.observed_at desc limit 1) as label
    from base b
)
insert into pro_rates (pro_id, key, label, unit, amount, trade, times_used, last_used_at)
select pro_id, key, left(coalesce(label, 'Gelernter Satz'), 120), coalesce(unit, 'h'),
       median,
       coalesce((select j.trade from m083_qjob j
                  where labelled.key like j.job_key || '.%' limit 1),
                split_part(key, '.', 1)),
       n, now()
  from labelled
on conflict (pro_id, key) do update set
    amount     = excluded.amount,
    times_used = excluded.times_used,
    updated_at = now()
 where not pro_rates.is_manual
   and (pro_rates.amount is distinct from excluded.amount
        or pro_rates.times_used is distinct from excluded.times_used);

-- Learned rates left with no voting sample (the Notdienst ones above) go,
-- and the next accepted quote relearns them, as in migration 082.
delete from pro_rates r
 where not r.is_manual
   and exists (select 1 from pro_rate_samples s
                where s.pro_id = r.pro_id and s.key = r.key)
   and not exists (select 1 from pro_rate_samples s
                    where s.pro_id = r.pro_id and s.key = r.key
                      and s.uplift > 0 and s.amount > 0);

comment on column quote_lines.rate_key is
  'Joins this position to pro_rates. Written by the estimator as {job_key}.{op} '
  '(per job, migration 083), or {trade}.stundensatz / {trade}.entsorgung for the '
  'setup and disposal lines, which are shared across a trade on purpose.';
comment on column quote_lines.uplift is
  'Factor the estimator multiplied onto the base rate for this line (condition, '
  'access, substrate, Notdienst, measured speed). Learning divides it out. NULL = unknown.';

drop table if exists m083_qjob;
drop table if exists m083_map;
drop table if exists m083_old_rates;
drop table if exists m083_manual;
drop table if exists m083_night;
