-- 075 · Prospector: one identity per business, matched by index
--
-- Three things were wrong with how the block list (migration 070) matched a
-- business:
--
--   * Phone numbers were compared as the digits they were written with.
--     Google stores "+43 1 555 0009", an objection on the phone arrives as
--     "01 555 0009" or "0043 1 555 0009": three different digit strings, so
--     the objection blocked nothing. Every phone is now read as E.164
--     ("+4315550009"): "00" becomes "+", a leading national "0" becomes the
--     country code of the business (AT +43, DE +49), "(0)" is dropped.
--     prospects.phone_e164 keeps that form, indexed, next to the phone as
--     written.
--
--   * Every new block-list row scanned all ~209,000 prospects (an OR of
--     function expressions no index can serve, and a SHA-256 per row for the
--     hashed entries an erasure writes). Each prospect now carries
--     prospects.id_keys: the first 64 bits of the SHA-256 of each of its
--     identifiers (place id, domain, e-mail and e-mail domains, phone), with
--     a GIN index. A plain entry and its hashed form reduce to the same key,
--     so one index lookup finds the candidates for either; the exact
--     comparison then runs on those few rows only.
--
--   * Duplicate twins (duplicate_of) had no index, so finding them – and the
--     ON DELETE SET NULL of every erasure – scanned the table too.
--
-- Hashes. A phone's hash is now taken over its E.164 digits without the plus.
-- For a number written internationally ("+43 1 555 0009") those are exactly
-- the digits 070 hashed, so erasures made before this migration keep
-- matching. A number that was written nationally when it was erased was
-- hashed as "015550009"; a hash cannot be re-normalised, so those entries
-- are kept as they are and each prospect also carries the hash of its phone
-- digits as written (the old rule), which keeps them working exactly as well
-- as before. New hashes are always of the normalised form.
--
-- Plain phone entries on the block list are rewritten to E.164. They were
-- stored without a country; a national number ("015550009") is read as
-- Austrian unless only the German reading matches a known business. Entries
-- that become equal collapse into one. Prospects an entry now matches for
-- the first time are blocked, with a log entry each.
--
-- Cost on a live database (~209,000 prospects): one set-based UPDATE that
-- fills the two columns, row locks only, the table stays readable
-- throughout; then three CREATE INDEX, each holding a SHARE lock (reads go
-- on, writes wait) while it builds. Measured on a local PGlite copy with
-- 209,000 fictional prospects (single-threaded WebAssembly, far slower than
-- Supabase's Postgres): 110 s for the whole file, 37 s of it computing the
-- keys. Budget up to 2 minutes on Supabase, outside working hours; the
-- statement timeout is raised for this transaction only. A second run takes
-- seconds: functions are replaced, triggers recreated, the backfill only
-- touches rows without keys.
--
-- Afterwards (measured on the same copy): one block-list row 254 ms → 2 ms,
-- a hashed one 942 ms → 2 ms, the block-list rows of 50 businesses in one
-- statement 19.0 s → 0.05 s, a bulk objection of 500 businesses via the API
-- 0.8 s.

set local statement_timeout = '15min';

-- ── Phone numbers as E.164 ──────────────────────────────────────────────
-- Mirrored in backend/services/prospect_guard.py phone_e164(); a test runs
-- both on the same numbers.
create or replace function prospect_phone_e164(p_phone text, p_country text default 'AT')
returns text
language sql immutable as $$
  with s as (
    select regexp_replace(regexp_replace(coalesce(p_phone, ''), '\(0\)', '', 'g'), '^\s+|\s+$', '', 'g') as raw,
           case upper(coalesce(nullif(btrim(p_country), ''), 'AT')) when 'AT' then '43' when 'DE' then '49' end as cc
  ), d as (
    select raw, cc, regexp_replace(raw, '[^0-9]', '', 'g') as d from s
  ), e as (
    select case
             when length(d) < 3 then null
             when raw like '+%' then '+' || d
             when d like '00%' then '+' || substr(d, 3)
             when d like '0%' and cc is not null then '+' || cc || substr(d, 2)
             -- digits only, already international (how 070 stored "+43 …")
             when d like '43%' or d like '49%' then '+' || d
             when cc is not null then '+' || cc || d
             else '+' || d
           end as v
      from d
  )
  -- "+43 0664 …": the national 0 never follows the country code.
  select regexp_replace(v, '^\+(43|49)0', '+\1') from e
$$;

-- A block-list value in its stored form: phones as E.164, e-mails and
-- domains in lower case, hashes as they are.
create or replace function prospect_suppression_value(p_kind text, p_value text, p_country text default 'AT')
returns text
language sql immutable as $$
  select case
           when p_value like 'h:%' then p_value
           when p_kind = 'phone' then prospect_phone_e164(p_value, p_country)
           when p_kind in ('email', 'domain') then lower(btrim(p_value))
           else btrim(p_value)
         end
$$;

-- Every block-list key a prospect carries, plain and hashed.
create or replace function prospect_suppression_keys(p_place_id text, p_domain text, p_phone text,
                                                     p_email text, p_emails text[], p_country text)
returns table (kind text, value text)
language sql immutable as $$
  with raw(kind, v) as (
    select 'place_id', nullif(btrim(p_place_id), '')
    union all select 'domain', nullif(lower(btrim(p_domain)), '')
    union all select 'phone', prospect_phone_e164(p_phone, p_country)
    union all select 'email', nullif(lower(btrim(p_email)), '')
    union all select 'domain', nullif(lower(split_part(btrim(p_email), '@', 2)), '')
    union all select 'email', nullif(lower(btrim(e)), '') from unnest(coalesce(p_emails, '{}'::text[])) e
    union all select 'domain', nullif(lower(split_part(btrim(e), '@', 2)), '')
      from unnest(coalesce(p_emails, '{}'::text[])) e
  ), ok as (
    select distinct kind, v from raw where v is not null and length(v) >= 3
  ), legacy as (
    -- The 070 hash of a phone: its digits as written.
    select regexp_replace(coalesce(p_phone, ''), '[^0-9]', '', 'g') as d
  )
  select kind, v from ok
  union all
  select kind, prospect_hash(case when kind = 'phone' then ltrim(v, '+') else v end) from ok
  union all
  select 'phone', prospect_hash(d) from legacy
   where length(d) >= 3 and d <> ltrim(coalesce(prospect_phone_e164(p_phone, p_country), ''), '+')
$$;

-- The five-argument form older code calls: the country defaults to Austria.
create or replace function prospect_suppression_keys(p_place_id text, p_domain text, p_phone text,
                                                     p_email text, p_emails text[])
returns table (kind text, value text)
language sql immutable as $$
  select * from prospect_suppression_keys(p_place_id, p_domain, p_phone, p_email, p_emails, 'AT')
$$;

-- 64 bits of a block-list value's SHA-256: the same for a plain value and its
-- hash, so one index serves both.
create or replace function prospect_block_key(p_kind text, p_value text)
returns bigint
language sql immutable as $$
  select ('x' || substr(case when p_value like 'h:%' then p_value
                             else prospect_hash(case when p_kind = 'phone' then ltrim(p_value, '+')
                                                     else p_value end) end, 3, 16))::bit(64)::bigint
$$;

create or replace function prospect_id_keys(p_place_id text, p_domain text, p_phone text,
                                            p_email text, p_emails text[], p_country text)
returns bigint[]
language sql immutable as $$
  select coalesce(array_agg(distinct prospect_block_key(k.kind, k.value)), '{}'::bigint[])
    from prospect_suppression_keys(p_place_id, p_domain, p_phone, p_email, p_emails, p_country) k
   where k.value like 'h:%'
$$;

-- ── The columns, kept by a trigger on every write ───────────────────────
alter table prospects add column if not exists phone_e164 text;
alter table prospects add column if not exists id_keys bigint[];

create or replace function prospects_identity() returns trigger
language plpgsql as $$
begin
  if tg_op = 'INSERT' or new.id_keys is null
     or new.place_id is distinct from old.place_id or new.domain is distinct from old.domain
     or new.phone is distinct from old.phone or new.email is distinct from old.email
     or new.emails is distinct from old.emails or new.country is distinct from old.country then
    new.phone_e164 := prospect_phone_e164(new.phone, new.country);
    new.id_keys := prospect_id_keys(new.place_id, new.domain, new.phone, new.email::text, new.emails, new.country);
  end if;
  return new;
end $$;

-- Backfill before the trigger exists, in one set-based statement.
update prospects
   set phone_e164 = prospect_phone_e164(phone, country),
       id_keys = prospect_id_keys(place_id, domain, phone, email::text, emails, country)
 where id_keys is null;

drop trigger if exists prospects_identity on prospects;
create trigger prospects_identity before insert or update on prospects
  for each row execute function prospects_identity();

create index if not exists prospects_id_keys_gin on prospects using gin (id_keys);
create index if not exists prospects_phone_e164_idx on prospects (phone_e164) where phone_e164 is not null;
create index if not exists prospects_duplicate_of_idx on prospects (duplicate_of) where duplicate_of is not null;

-- ── Matching through the index ──────────────────────────────────────────
create or replace function prospect_suppression_targets(p_kind text, p_value text)
returns setof uuid
language sql stable as $$
  select p.id from prospects p
   where p.id_keys @> array[prospect_block_key(p_kind, prospect_suppression_value(p_kind, p_value))]
     and exists (select 1
                   from prospect_suppression_keys(p.place_id, p.domain, p.phone, p.email::text, p.emails, p.country) k
                  where k.kind = p_kind and k.value = prospect_suppression_value(p_kind, p_value))
$$;

-- As in 070, with the country (a phone's key depends on it).
create or replace function prospects_enforce_block() returns trigger
language plpgsql as $$
declare
  hit text;
begin
  if new.status = 'do_not_contact' then
    new.do_not_contact := true;
  end if;
  if new.do_not_contact then
    new.status := 'do_not_contact';
  end if;
  if tg_op = 'INSERT'
     or old.do_not_contact <> new.do_not_contact
     or new.place_id is distinct from old.place_id or new.domain is distinct from old.domain
     or new.phone is distinct from old.phone or new.email is distinct from old.email
     or new.emails is distinct from old.emails or new.country is distinct from old.country then
    select s.value into hit
      from prospect_suppression_keys(new.place_id, new.domain, new.phone, new.email::text, new.emails, new.country) k
      join prospect_suppressions s on s.kind = k.kind and s.value = k.value
     order by (s.value like 'h:%') desc
     limit 1;
    if hit is not null then
      -- Erased at the business's request: do not store it again.
      if tg_op = 'INSERT' and hit like 'h:%' then
        return null;
      end if;
      new.do_not_contact := true;
      new.status := 'do_not_contact';
    end if;
  end if;
  return new;
end $$;

-- Block-list values are stored normalised, whoever writes them.
create or replace function prospect_suppressions_normalise() returns trigger
language plpgsql as $$
begin
  new.value := coalesce(prospect_suppression_value(new.kind, new.value), new.value);
  return new;
end $$;

-- One UPDATE per statement instead of one table scan per inserted row: a
-- bulk objection of 500 businesses is one statement.
create or replace function prospect_suppressions_apply() returns trigger
language plpgsql as $$
declare
  ids uuid[];
begin
  -- Collected first: an IN (subquery) over the transition table gets a
  -- generic plan that scans the whole table; an array goes through the
  -- primary key.
  select array_agg(distinct t.id) into ids
    from added a cross join lateral prospect_suppression_targets(a.kind, a.value) as t(id);
  if ids is not null then
    update prospects set do_not_contact = true, status = 'do_not_contact'
     where id = any(ids) and not do_not_contact;
  end if;
  return null;
end $$;

-- ── Existing block-list rows in the stored form ─────────────────────────
do $$
declare
  r record;
  v text;
begin
  for r in select id, value from prospect_suppressions
            where kind = 'phone' and value not like 'h:%' and value not like '+%' loop
    v := case
           when r.value ~ '^0[1-9]'
                and not exists (select 1 from prospects where phone_e164 = '+43' || substr(r.value, 2))
                and exists (select 1 from prospects where phone_e164 = '+49' || substr(r.value, 2))
             then '+49' || substr(r.value, 2)
           else prospect_phone_e164(r.value, 'AT')
         end;
    if v is null or v = r.value then
      continue;
    end if;
    if exists (select 1 from prospect_suppressions where kind = 'phone' and value = v) then
      delete from prospect_suppressions where id = r.id;
    else
      update prospect_suppressions set value = v where id = r.id;
    end if;
  end loop;
end $$;

update prospect_suppressions set value = lower(btrim(value))
 where kind in ('email', 'domain') and value not like 'h:%' and value <> lower(btrim(value))
   and not exists (select 1 from prospect_suppressions x
                    where x.kind = prospect_suppressions.kind and x.value = lower(btrim(prospect_suppressions.value)));

drop trigger if exists prospect_suppressions_normalise on prospect_suppressions;
create trigger prospect_suppressions_normalise before insert or update on prospect_suppressions
  for each row execute function prospect_suppressions_normalise();

drop trigger if exists prospect_suppressions_apply on prospect_suppressions;
create trigger prospect_suppressions_apply after insert on prospect_suppressions
  referencing new table as added
  for each statement execute function prospect_suppressions_apply();

-- Entries that only now match (a national number against Google's
-- international one): block those businesses, and say why in their log.
with hit as (
  select distinct p.id, p.status
    from prospect_suppressions s
   cross join lateral prospect_suppression_targets(s.kind, s.value) as t(id)
    join prospects p on p.id = t.id
   where not p.do_not_contact),
logged as (
  insert into prospect_activities (prospect_id, kind, outcome, body)
  select id, 'objection', 'do_not_contact',
         'Blocked: matches the block list once phone numbers are compared as E.164 (migration 075); stage was '
         || status
    from hit returning prospect_id)
update prospects p set do_not_contact = true from hit where p.id = hit.id;

-- ── /remove: what the person gave, and whether it found the business ────
-- An objection by letter quotes the number printed on it (ref_code) or a
-- phone; prospect_match says whether that found a business, so an
-- unmatched one is resolved by hand before the next contact.
alter table data_rights_requests add column if not exists ref_code text;
alter table data_rights_requests add column if not exists phone text;
alter table data_rights_requests add column if not exists prospect_match text;
alter table data_rights_requests add column if not exists matched_refs text[];
do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'data_rights_requests_prospect_match_check') then
    alter table data_rights_requests add constraint data_rights_requests_prospect_match_check
      check (prospect_match in ('matched', 'unmatched'));
  end if;
end $$;
