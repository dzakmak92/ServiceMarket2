-- 093 · Anfragen-Rechner: an instant-price and enquiry widget for the
--       Betrieb's own website, and the Anfragen inbox it feeds
--
-- A Betrieb puts one script tag on any website. A visitor picks a job from
-- that Betrieb's own trades, answers the same short questions the app's
-- calculator asks, sees an unverbindliche Schätzung (gross range) from the
-- Betrieb's own rates and can send an enquiry. The enquiry becomes a job with
-- status 'lead' and source 'web' (already allowed since 002), with a NEW
-- customer record, a job_estimates row and the consent record.
--
-- 1. website_calculators: one per business. `public_key` is what the embed
--    carries (24 url-safe characters, regenerable: a rotated key makes every
--    old embed answer 404). `allowed_origins` are normalised origins
--    (`https://host[:port]`), at most 10. `job_keys` empty means every job
--    of the business's enabled trades; the trade lock is re-checked on every
--    request, so a key stored here never widens it. `contact_email` /
--    `contact_phone` are what the widget and the embed snippet show a
--    visitor ("Kontakt für Besucher"): only what the Betrieb saved here,
--    never the login e-mail or the user's phone. Empty = not shown.
--    `contact_saved_at` tells "never saved" (the settings page suggests the
--    profile's details) from "saved empty on purpose".
-- 2. calculator_hits: the DB-backed rate limit (serverless: no memory).
--    Only a salted SHA-256 of the client address is stored, never the
--    address (an IPv6 client counts by its /64 network). One row per
--    accepted request: an enquiry's row is written in the same transaction
--    as its lead, under an advisory lock per calculator + kind + address,
--    so parallel requests cannot all slip under the limit. Rows older than
--    2 days are deleted by the daily /api/me/purge-due run.
-- 3. jobs gains the lead inbox fields: lead_payload (answers, shown and
--    recomputed range, consent record, contact as typed; jsonb because the
--    answers are per job type), lead_seen_at ("neu" until the Betrieb opens
--    it; leads that already exist when the column is added count as seen,
--    so an old backlog does not all turn up as new), lead_declined_at /
--    lead_decline_reason, lead_merge_customer_id (an
--    existing customer the enquiry probably belongs to: a suggestion, never
--    merged automatically) and lead_submission_id (the widget's idempotency
--    key; a resubmit returns the same job).
-- 4. job_estimates.source: 'web' for the estimate a website enquiry was
--    priced with. Excluded from the speed calibration, which learns from the
--    Betrieb's own estimates only (repositories/estimates.measured).
--
-- Additive and idempotent: `if not exists` everywhere, constraints added
-- only when missing. RLS on, anon/authenticated revoked: only the backend
-- (service role) touches these tables. Size: one calculator row per business,
-- a few hundred hit rows per business per day at most.

create table if not exists website_calculators (
  id              uuid primary key default gen_random_uuid(),
  pro_id          uuid not null unique references pro_profiles(id) on delete cascade,
  public_key      text not null unique
                  check (public_key ~ '^[A-Za-z0-9_-]{24}$'),
  enabled         boolean not null default false,
  allowed_origins text[] not null default '{}'
                  check (cardinality(allowed_origins) <= 10),
  job_keys        text[] not null default '{}'
                  check (cardinality(job_keys) <= 500),
  headline        text check (headline is null or char_length(headline) <= 120),
  privacy_url     text check (privacy_url is null
                              or (char_length(privacy_url) <= 500
                                  and privacy_url ~* '^https?://')),
  accent          text check (accent is null or accent ~ '^#[0-9a-f]{6}$'),
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now()
);

do $$
begin
  if not exists (select 1 from pg_trigger
                  where tgname = 'website_calculators_updated_at'
                    and tgrelid = 'website_calculators'::regclass) then
    create trigger website_calculators_updated_at before update on website_calculators
      for each row execute function set_updated_at();
  end if;
end $$;

alter table website_calculators add column if not exists contact_email text;
alter table website_calculators add column if not exists contact_phone text;
alter table website_calculators add column if not exists contact_saved_at timestamptz;

do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'website_calculators_contact_email_chk') then
    alter table website_calculators add constraint website_calculators_contact_email_chk
      check (contact_email is null
             or (char_length(contact_email) <= 200 and contact_email ~ '^[^@[:space:]]+@[^@[:space:]]+$'));
  end if;
  if not exists (select 1 from pg_constraint where conname = 'website_calculators_contact_phone_chk') then
    alter table website_calculators add constraint website_calculators_contact_phone_chk
      check (contact_phone is null or char_length(contact_phone) <= 40);
  end if;
end $$;

comment on table website_calculators is
  'Anfragen-Rechner: the website widget of one business (public key, allowed origins, job selection, privacy URL). Migration 093.';

create table if not exists calculator_hits (
  id             bigserial primary key,
  calculator_id  uuid not null references website_calculators(id) on delete cascade,
  kind           text not null check (kind in ('estimate', 'inquiry')),
  ip_hash        text not null,
  created_at     timestamptz not null default now()
);
create index if not exists calculator_hits_lookup_idx
  on calculator_hits (calculator_id, kind, created_at);
create index if not exists calculator_hits_created_idx
  on calculator_hits (created_at);

comment on column website_calculators.contact_email is
  'E-mail the widget and the embed snippet show visitors. Only what the Betrieb saved; never the login e-mail. Null = not shown (migration 093).';
comment on column website_calculators.contact_phone is
  'Phone the widget and the embed snippet show visitors. Only what the Betrieb saved. Null = not shown (migration 093).';

comment on table calculator_hits is
  'Rate limit of the Anfragen-Rechner. ip_hash is a salted SHA-256, never the address. Purged after 2 days (migration 093).';

alter table jobs add column if not exists lead_payload jsonb;
-- lead_seen_at: added once, and the leads that exist at that moment are
-- marked seen (when they came in), so the inbox does not open with an old
-- backlog all flagged "neu". Only when the column is new: a second run never
-- touches a lead that arrived since. The jobs_updated trigger is held for
-- that one update, so the backfill does not make every old lead look edited.
do $$
begin
  if not exists (select 1 from information_schema.columns
                  where table_schema = current_schema() and table_name = 'jobs'
                    and column_name = 'lead_seen_at') then
    alter table jobs add column lead_seen_at timestamptz;
    alter table jobs disable trigger jobs_updated;
    update jobs set lead_seen_at = coalesce(lead_captured_at, created_at)
     where status = 'lead' and lead_seen_at is null;
    alter table jobs enable trigger jobs_updated;
  end if;
end $$;
alter table jobs add column if not exists lead_declined_at timestamptz;
alter table jobs add column if not exists lead_decline_reason text;
alter table jobs add column if not exists lead_merge_customer_id uuid
  references customers(id) on delete set null;
alter table jobs add column if not exists lead_submission_id text;

do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'jobs_lead_decline_reason_len') then
    alter table jobs add constraint jobs_lead_decline_reason_len
      check (lead_decline_reason is null or char_length(lead_decline_reason) <= 500);
  end if;
  if not exists (select 1 from pg_constraint where conname = 'jobs_lead_submission_id_fmt') then
    alter table jobs add constraint jobs_lead_submission_id_fmt
      check (lead_submission_id is null or lead_submission_id ~ '^[A-Za-z0-9_-]{16,64}$');
  end if;
end $$;

-- One job per widget submission per business (one calculator per business).
create unique index if not exists jobs_lead_submission_idx
  on jobs (pro_id, lead_submission_id) where lead_submission_id is not null;
-- The inbox: a business's leads, newest first.
create index if not exists jobs_leads_idx
  on jobs (pro_id, created_at desc) where status = 'lead' and deleted_at is null;

comment on column jobs.lead_payload is
  'Enquiry details as received (Anfragen-Rechner): job_key, answers with their labels, contact as typed, message, the range shown and the range recomputed on the server, consent version and time. No IP. Migration 093.';
comment on column jobs.lead_merge_customer_id is
  'An existing customer this lead probably belongs to (same e-mail, or phone and name). A suggestion only; the Betrieb decides (migration 093).';

alter table job_estimates add column if not exists source text;
do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'job_estimates_source_check') then
    alter table job_estimates add constraint job_estimates_source_check
      check (source is null or source in ('web'));
  end if;
end $$;

alter table website_calculators enable row level security;
alter table calculator_hits enable row level security;
revoke all on website_calculators from anon, authenticated;
revoke all on calculator_hits from anon, authenticated;
revoke all on sequence calculator_hits_id_seq from anon, authenticated;
