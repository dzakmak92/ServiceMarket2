-- 104 · Own error tracking, the anon RPC clean-up, declined-enquiry retention
--
-- 1. error_events: unhandled backend exceptions, 5xx answers and frontend
--    crashes, one row per fingerprint (sha-256 of source, exception type,
--    route template and top frame; services/error_log.py). What is kept is
--    scrubbed before it is written (no e-mail addresses, phone numbers,
--    tokens, IBANs, IP addresses or query strings) and capped in length;
--    the user is recorded by role, never by id. muted_at / resolved_at are
--    set from the admin's "Fehler" section; a resolved fingerprint that
--    comes back is reopened (resolved_at cleared, reopened_at set).
--    alert_due marks what the nightly error_digest has not mailed yet. Rows
--    not seen for 90 days are deleted by the same job. Platform data, not a
--    tenant's: read and changed only through /api/admin/errors.
--
-- 2. Anon RPC clean-up (go-live plan, "Production readiness" row 9). On
--    Supabase every function in `public` is executable by anon and
--    authenticated through PostgREST (PUBLIC has EXECUTE by default, and
--    the project's default privileges grant it to both roles again). The
--    only callers outside the backend are the Prospector tools
--    (backend/tools/prospector/source.py, webscore.py, retry.py), which
--    call prospector_ingest, prospector_web_batch, prospector_retry_batch
--    and prospector_web_update with the anon key. Every other function here
--    is called only by the backend, which connects as the owner of the
--    functions (owners keep EXECUTE whatever is revoked), or fires as a
--    trigger (no EXECUTE check at fire time).
--
--    Production's four Prospector RPCs are its own (074 created its
--    reconstructions only where none existed), and their definitions are
--    not in the repo. A revoke is safe for them only when each one runs as
--    its owner (SECURITY DEFINER) and that owner is the role running this
--    migration: then whatever they call in `public` is called by its owner.
--    So that is checked first. If any of the four that exists is SECURITY
--    INVOKER or belongs to another role, NOTHING in this section is changed
--    and a NOTICE names it (DEPLOY.md, "Anon RPC clean-up", says what to do).
--
--    Otherwise: EXECUTE is revoked from PUBLIC, anon and authenticated on
--    every function in `public` that this role owns and that does not
--    belong to an extension (functions of other roles are left alone: their
--    callers are unknown here); the four Prospector RPCs are granted to anon
--    again, and to anon only. New functions created by this role no longer
--    get EXECUTE for PUBLIC by default, IN EVERY SCHEMA (PostgreSQL has no
--    per-schema revoke of the global PUBLIC default), and no longer get it
--    for anon and authenticated in `public`; one that must be callable
--    through PostgREST is granted in its own migration.

-- 3. Declined enquiries: an index for the nightly declined_enquiries job,
--    which deletes them DECLINED_ENQUIRY_RETENTION_DAYS after the decline
--    (unset: kept, the job does nothing; services/retention.py).

create table if not exists error_events (
  id            bigserial primary key,
  fingerprint   text not null unique check (char_length(fingerprint) <= 64),
  source        text not null check (source in ('backend', 'frontend')),
  exc_type      text not null check (char_length(exc_type) <= 120),
  route         text not null check (char_length(route) <= 200),
  top_frame     text check (top_frame is null or char_length(top_frame) <= 200),
  count         bigint not null default 1 check (count >= 1),
  first_seen    timestamptz not null default now(),
  last_seen     timestamptz not null default now(),
  release       text check (release is null or char_length(release) <= 40),
  message       text check (message is null or char_length(message) <= 500),
  frames        jsonb not null default '[]'::jsonb,
  last_status   int,
  last_method   text check (last_method is null or char_length(last_method) <= 10),
  last_role     text check (last_role is null or char_length(last_role) <= 20),
  muted_at      timestamptz,
  resolved_at   timestamptz,
  reopened_at   timestamptz,
  alert_due     boolean not null default true,
  alerted_at    timestamptz
);
create index if not exists error_events_last_seen_idx on error_events (last_seen desc);
create index if not exists error_events_alert_idx on error_events (first_seen) where alert_due;

comment on table error_events is
  'Errors grouped by fingerprint, scrubbed, with counts (migration 104). Admin only.';

alter table error_events enable row level security;

do $$
begin
  if exists (select 1 from pg_roles where rolname = 'anon') then
    revoke all on error_events from anon;
    revoke all on sequence error_events_id_seq from anon;
  end if;
  if exists (select 1 from pg_roles where rolname = 'authenticated') then
    revoke all on error_events from authenticated;
    revoke all on sequence error_events_id_seq from authenticated;
  end if;
end $$;

-- 2. The anon RPC clean-up.
do $$
declare
  f record;
  rpc constant text[] := array['prospector_ingest', 'prospector_web_batch',
                               'prospector_retry_batch', 'prospector_web_update'];
  has_anon boolean := exists (select 1 from pg_roles where rolname = 'anon');
  has_auth boolean := exists (select 1 from pg_roles where rolname = 'authenticated');
  unsafe text;
begin
  select string_agg(format('%s (%s, owner %s)', p.oid::regprocedure,
                           case when p.prosecdef then 'security definer' else 'security invoker' end,
                           pg_get_userbyid(p.proowner)), '; ')
    into unsafe
    from pg_proc p
    join pg_namespace n on n.oid = p.pronamespace
   where n.nspname = 'public'
     and p.proname = any(rpc)
     and (not p.prosecdef or p.proowner <> (select oid from pg_roles where rolname = current_user));
  if unsafe is not null then
    raise notice '104: anon RPC clean-up SKIPPED, nothing revoked: % (each Prospector RPC must be '
                 'SECURITY DEFINER and owned by %; see DEPLOY.md, "Anon RPC clean-up")',
                 unsafe, current_user;
    return;
  end if;

  for f in
    select p.oid::regprocedure::text as sig, p.proname::text as name
      from pg_proc p
      join pg_namespace n on n.oid = p.pronamespace
     where n.nspname = 'public'
       and p.prokind = 'f'
       and p.proowner = (select oid from pg_roles where rolname = current_user)
       and not exists (select 1 from pg_depend d
                        where d.classid = 'pg_proc'::regclass and d.objid = p.oid
                          and d.deptype = 'e')
  loop
    execute format('revoke execute on function %s from public', f.sig);
    if has_anon then
      execute format('revoke execute on function %s from anon', f.sig);
    end if;
    if has_auth then
      execute format('revoke execute on function %s from authenticated', f.sig);
    end if;
    if has_anon and f.name = any(rpc) then
      execute format('grant execute on function %s to anon', f.sig);
    end if;
  end loop;

  -- Global for this role, in every schema: a per-schema default can only
  -- add to the global one, so PUBLIC's EXECUTE cannot be taken off for
  -- `public` alone. An extension this role creates later gets no PUBLIC
  -- EXECUTE on its functions either; grant it in that migration if needed.
  execute 'alter default privileges revoke execute on functions from public';
  if has_anon then
    execute 'alter default privileges in schema public revoke execute on functions from anon';
  end if;
  if has_auth then
    execute 'alter default privileges in schema public revoke execute on functions from authenticated';
  end if;
end $$;
-- end of the anon RPC clean-up

-- 3. Declined enquiries, for the retention job.
create index if not exists jobs_lead_declined_idx on jobs (lead_declined_at)
  where lead_declined_at is not null;
