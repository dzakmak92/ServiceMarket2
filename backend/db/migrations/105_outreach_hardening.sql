-- 105 · Outreach hardening: double opt-in, objection grace, retention,
--       bulk preview builds
--
-- 1. prospect_email_optins: one row per e-mail consent that was given (the
--    call-back form of the preview page, or recorded by the owner in the
--    Prospector). The consent counts for campaign e-mail only once the
--    business clicked the confirmation link that went to exactly that
--    address (double opt-in). Kept per request: the wording shown and its
--    version, when it was asked for and from which (hashed) address, when
--    the confirmation mail went out, when it was confirmed and from which
--    (hashed) address. The link's token is stored only as its SHA-256, is
--    single use (nulled when redeemed) and expires (expires_at).
-- 2. prospects.email_optin_confirmed_at: the confirmation of the consent
--    stored now (prospects.consent_email_at, email_consent_address). A new
--    consent for another address, or a withdrawn one, clears it; a trigger
--    clears it on any change of the consent address, whichever code path
--    makes it, so a confirmation never carries over to another address. Consents
--    recorded before this migration have none: they stay recorded but do
--    not allow campaign e-mail until confirmed.
-- 3. Objection with a grace period (OBJECTION_GRACE_DAYS, off when unset):
--    prospects.objection_erase_after is when a business that objected
--    through its campaign link is erased (the objection_erasure job); it is
--    blocked at once. A business with an account or that is a customer is
--    never erased automatically: objection_review_at/_note flag it for the
--    owner (campaign file and Prospector). objection_kept_stage keeps the
--    stage it had before the block ('customer' for a customer): the block
--    trigger sets the stage to do_not_contact, and a customer's demo stays
--    exempt from the 60-day limit through this column
--    (services/prospect_sales.demo_kept_sql).
-- 4. prospect_build_queue: preview builds queued from a campaign file for
--    every business without a live preview, started by the demo_build_queue
--    job within the monthly build budget. One open entry per business.
--
-- The send claim of campaign e-mail stays unique (campaign_events_email_once,
-- migration 096); tests/test_outreach_db.py checks the index exists.
--
-- Additive and idempotent. RLS on, anon/authenticated revoked.

alter table prospects add column if not exists email_optin_confirmed_at timestamptz;
alter table prospects add column if not exists objection_erase_after timestamptz;
alter table prospects add column if not exists objection_review_at timestamptz;
alter table prospects add column if not exists objection_review_note text;
alter table prospects add column if not exists objection_kept_stage text;
-- Businesses the retention job deleted, per campaign: the campaign's figures
-- are counted from its live rows, so this keeps the count (as
-- objections_erased does for objections).
alter table campaigns add column if not exists retention_deleted integer not null default 0;

create or replace function prospects_optin_follows_address() returns trigger
language plpgsql set search_path = public, pg_temp as $$
begin
  if lower(coalesce(new.email_consent_address::text, '')) is distinct from
     lower(coalesce(old.email_consent_address::text, ''))
     and new.email_optin_confirmed_at is not distinct from old.email_optin_confirmed_at then
    new.email_optin_confirmed_at := null;
  end if;
  return new;
end $$;

drop trigger if exists prospects_optin_follows_address on prospects;
create trigger prospects_optin_follows_address before update of email_consent_address on prospects
  for each row execute function prospects_optin_follows_address();

create table if not exists prospect_email_optins (
  id                 uuid primary key default gen_random_uuid(),
  prospect_id        uuid not null references prospects(id) on delete cascade,
  address            citext not null,
  source             text not null check (source in ('campaign_form', 'owner', 'legacy')),
  recipient_id       uuid references campaign_recipients(id) on delete set null,
  wording_version    text,
  wording            text,
  requested_at       timestamptz not null default now(),
  requested_ip_hash  text,
  requested_by       uuid references users(id) on delete set null,
  token_hash         text unique,
  expires_at         timestamptz,
  mail_sent_at       timestamptz,
  mail_status        text,
  mail_version       text,
  confirmed_at       timestamptz,
  confirmed_ip_hash  text,
  superseded_at      timestamptz
);
-- 'legacy': a consent recorded before this migration whose way in is not
-- known from the log (the call-back form is: 'campaign_form', wording v1).
alter table prospect_email_optins drop constraint if exists prospect_email_optins_source_check;
alter table prospect_email_optins add constraint prospect_email_optins_source_check
  check (source in ('campaign_form', 'owner', 'legacy'));
create index if not exists prospect_email_optins_p_idx on prospect_email_optins (prospect_id, requested_at desc);

create table if not exists prospect_build_queue (
  id           uuid primary key default gen_random_uuid(),
  campaign_id  uuid references campaigns(id) on delete set null,
  prospect_id  uuid not null references prospects(id) on delete cascade,
  status       text not null default 'queued'
               check (status in ('queued', 'started', 'done', 'failed', 'skipped', 'cancelled')),
  reason       text,
  build_id     uuid references prospect_builds(id) on delete set null,
  queued_by    uuid references users(id) on delete set null,
  queued_at    timestamptz not null default now(),
  started_at   timestamptz,
  finished_at  timestamptz
);
create unique index if not exists prospect_build_queue_open
  on prospect_build_queue (prospect_id) where status in ('queued', 'started');
create index if not exists prospect_build_queue_c_idx on prospect_build_queue (campaign_id, status);
create index if not exists prospect_build_queue_s_idx on prospect_build_queue (status, queued_at);

alter table prospect_email_optins enable row level security;
alter table prospect_build_queue enable row level security;
revoke all on prospect_email_optins, prospect_build_queue from anon, authenticated;
