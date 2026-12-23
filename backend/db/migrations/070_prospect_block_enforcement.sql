-- 070 · Prospector: one block that every path obeys
--
-- Before this, an objection was enforced by whichever route happened to
-- remember it. Manual add, PATCH and the website check could bring a
-- suppressed e-mail, phone or domain back as "contactable"; a status of
-- do_not_contact could sit next to do_not_contact = false (and so stay in
-- the export); a bulk status change could move an objector out of the
-- block. The rules now live in the database, so the API, the import tools
-- and the bulk RPCs all meet the same ones:
--
--   * status 'do_not_contact' and do_not_contact = true always go together;
--     lifting a block means changing both at once (only the PATCH does);
--   * a prospect whose place id, domain, phone or e-mail is on the block
--     list is blocked on insert and whenever those fields change;
--   * a new block-list entry blocks every prospect it matches at once;
--   * an entry stored as a hash ('h:' + sha256, written by an erasure)
--     keeps the business out entirely: the row is not inserted again.
--
-- Consent and objection log entries cannot be deleted while their prospect
-- exists (they are the proof § 174 TKG / § 7 UWG and Art. 21 ask for).
--
-- Idempotent: functions are replaced, triggers dropped and recreated, the
-- backfill only touches rows that break the rules.

create or replace function prospect_hash(v text) returns text
language sql immutable as $$
  select 'h:' || encode(sha256(convert_to(v, 'UTF8')), 'hex')
$$;

-- Every block-list key a prospect carries, plain and hashed. Normalised the
-- way the block list stores them: lower case, phone as digits only.
create or replace function prospect_suppression_keys(p_place_id text, p_domain text, p_phone text,
                                                     p_email text, p_emails text[])
returns table (kind text, value text)
language sql immutable as $$
  with raw(kind, v) as (
    select 'place_id', nullif(btrim(p_place_id), '')
    union all select 'domain', nullif(lower(btrim(p_domain)), '')
    union all select 'phone', nullif(regexp_replace(coalesce(p_phone, ''), '\D', '', 'g'), '')
    union all select 'email', nullif(lower(btrim(p_email)), '')
    union all select 'domain', nullif(lower(split_part(btrim(p_email), '@', 2)), '')
    union all select 'email', nullif(lower(btrim(e)), '') from unnest(coalesce(p_emails, '{}'::text[])) e
    union all select 'domain', nullif(lower(split_part(btrim(e), '@', 2)), '')
      from unnest(coalesce(p_emails, '{}'::text[])) e
  ), ok as (
    select distinct kind, v from raw where v is not null and length(v) >= 3
  )
  select kind, v from ok
  union all
  select kind, prospect_hash(v) from ok
$$;

-- The prospects one block-list entry matches. The plain kinds use the
-- indexes where there are any; hashed entries (erasures, rare) compare keys.
create or replace function prospect_suppression_targets(p_kind text, p_value text)
returns setof uuid
language sql stable as $$
  select p.id from prospects p
   where p_value not like 'h:%' and (
         (p_kind = 'place_id' and p.place_id = p_value)
      or (p_kind = 'domain' and (p.domain = p_value
            or lower(split_part(p.email::text, '@', 2)) = p_value
            or exists (select 1 from unnest(coalesce(p.emails, '{}'::text[])) e
                        where lower(split_part(e, '@', 2)) = p_value)))
      or (p_kind = 'email' and (p.email = p_value::citext
            or exists (select 1 from unnest(coalesce(p.emails, '{}'::text[])) e where lower(e) = p_value)))
      or (p_kind = 'phone' and regexp_replace(coalesce(p.phone, ''), '\D', '', 'g') = p_value))
  union
  -- One hash per row and kind keeps this a single cheap scan.
  select p.id from prospects p
   where p_value like 'h:%' and (
         (p_kind = 'place_id' and prospect_hash(p.place_id) = p_value)
      or (p_kind = 'domain' and (prospect_hash(lower(p.domain)) = p_value
            or prospect_hash(lower(split_part(p.email::text, '@', 2))) = p_value))
      or (p_kind = 'email' and (prospect_hash(lower(p.email::text)) = p_value
            or exists (select 1 from unnest(coalesce(p.emails, '{}'::text[])) e
                        where prospect_hash(lower(btrim(e))) = p_value)))
      or (p_kind = 'phone' and prospect_hash(regexp_replace(coalesce(p.phone, ''), '\D', '', 'g')) = p_value))
$$;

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
     or new.emails is distinct from old.emails then
    select s.value into hit
      from prospect_suppressions s
      join prospect_suppression_keys(new.place_id, new.domain, new.phone, new.email::text, new.emails) k
        on k.kind = s.kind and k.value = s.value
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

drop trigger if exists prospects_enforce_block on prospects;
create trigger prospects_enforce_block before insert or update on prospects
  for each row execute function prospects_enforce_block();

create or replace function prospect_suppressions_apply() returns trigger
language plpgsql as $$
begin
  update prospects set do_not_contact = true, status = 'do_not_contact'
   where not do_not_contact and id in (select prospect_suppression_targets(new.kind, new.value));
  return null;
end $$;

drop trigger if exists prospect_suppressions_apply on prospect_suppressions;
create trigger prospect_suppressions_apply after insert on prospect_suppressions
  for each row execute function prospect_suppressions_apply();

-- Consent and objection entries are evidence. They go only with the prospect
-- itself (an erasure); by then the parent row is already gone.
create or replace function prospect_activities_keep_evidence() returns trigger
language plpgsql as $$
begin
  if old.kind in ('consent', 'objection')
     and exists (select 1 from prospects where id = old.prospect_id) then
    raise exception 'consent and objection records cannot be deleted'
      using errcode = 'check_violation';
  end if;
  return old;
end $$;

drop trigger if exists prospect_activities_keep_evidence on prospect_activities;
create trigger prospect_activities_keep_evidence before delete on prospect_activities
  for each row execute function prospect_activities_keep_evidence();

-- Backfill: rows already in limbo, and rows the block list should have
-- caught. The trigger above does the work; these only pick the rows.
-- A stage the backfill replaces (the old /remove set only the flag, so a
-- "customer" could carry it) is written to the row's history first, so the
-- pipeline label is not lost without a trace. Re-runs find no such rows.
update prospects set do_not_contact = true
 where status = 'do_not_contact' and not do_not_contact;
insert into prospect_activities (prospect_id, kind, outcome, body)
select id, 'status', 'do_not_contact',
       'Stage ' || status || ' → do_not_contact: an objection was already on record (migration 070)'
  from prospects where do_not_contact and status <> 'do_not_contact';
update prospects set status = 'do_not_contact'
 where do_not_contact and status <> 'do_not_contact';
with hit as (
  select p.id, p.status from prospects p
   where not p.do_not_contact
     and exists (select 1 from prospect_suppressions s
                   join prospect_suppression_keys(p.place_id, p.domain, p.phone, p.email::text, p.emails) k
                     on k.kind = s.kind and k.value = s.value)),
logged as (
  insert into prospect_activities (prospect_id, kind, outcome, body)
  select id, 'objection', 'do_not_contact',
         'Blocked: matches the block list (migration 070); stage was ' || status
    from hit returning prospect_id)
update prospects p set do_not_contact = true from hit where p.id = hit.id;
