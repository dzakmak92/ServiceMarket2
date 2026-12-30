-- 098 · Plans, the 30-day trial, plan requests and held enquiries
--       (go-live package P5: open registration, trial and paywalls)
--
-- 1. pro_profiles gains the business's plan:
--      plan               explorer (the trial) | solo | team | solo_plus | team_plus
--                         (the software items of the owner catalogue)
--      plan_status        trial | active | ended
--      trial_ends_at      end of the trial: 30 days after the business was
--                         set up (its pro_profiles row)
--      plan_activated_at  when an admin activated the current paid plan
--      plan_activated_by  and who
--      plan_ended_at      when an admin ended the plan
--    A trial past trial_ends_at is read as ended by services/plans.py;
--    nothing has to write that. The legacy plan_tier column ('standard',
--    'pro', 'explorer' from the marketplace era, read by the app's old tier
--    helpers) is kept and follows `plan` (trigger below), so every reader of
--    plan_tier sees the real plan. explorer_started_at / explorer_ends_at /
--    plan_expires_at stay unused, as before.
--
--    Existing businesses at migration time start a trial now, for 30 days
--    (the owner's decision). A new profile's trial ends 30 days after the
--    profile is created, set by the insert trigger: the profile is made at
--    onboarding (or the first upload), and counting from the user row
--    instead would hand someone who finishes onboarding a month after
--    registering a trial that is already over.
--
-- 2. plan_requests: "Plan anfragen" on the plan page. One open request per
--    business (a new one replaces the plan of the open one); an admin marks
--    it done.
--
-- 3. plan_events: every admin action on a plan (activate, extend the trial,
--    end) and every request, with who and when. Read on the admin page.
--
-- 4. held_enquiries: website enquiries (calculator and contact form) that
--    arrived beyond the trial's 10, after the trial ended without a plan,
--    or on a plan without the widget. Stored, but not as a lead: no
--    customer row and no job exist until the enquiry is released, so a held
--    enquiry cannot appear in any list, search, count or notification of
--    the business. `lead` holds what services/web_leads.create needs to
--    write the lead on release (contact as typed, answers, the estimate,
--    the consent record). Released when a plan is activated; deleted by the
--    nightly run (/api/me/purge-due) 30 days after the trial or plan ended
--    without a plan (services/plans.held_purge_due).
--
-- Idempotent (`if not exists`, constraints and triggers only when missing).
-- Size: pro_profiles is small; the backfill touches each row once, only
-- rows without a plan, so a second run changes nothing. RLS on and
-- anon/authenticated revoked on the new tables: only the backend (service
-- role) reads them.

alter table pro_profiles add column if not exists plan text;
alter table pro_profiles add column if not exists plan_status text;
alter table pro_profiles add column if not exists trial_ends_at timestamptz;
alter table pro_profiles add column if not exists plan_activated_at timestamptz;
alter table pro_profiles add column if not exists plan_activated_by uuid
  references users(id) on delete set null;
alter table pro_profiles add column if not exists plan_ended_at timestamptz;

-- Existing businesses: a trial from now, 30 days. Only rows without a plan.
update pro_profiles
   set plan = 'explorer', plan_status = 'trial',
       trial_ends_at = coalesce(trial_ends_at, now() + interval '30 days')
 where plan is null;
update pro_profiles set plan_status = 'trial' where plan_status is null;

alter table pro_profiles alter column plan set default 'explorer';
alter table pro_profiles alter column plan set not null;
alter table pro_profiles alter column plan_status set default 'trial';
alter table pro_profiles alter column plan_status set not null;

do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'pro_profiles_plan_chk') then
    alter table pro_profiles add constraint pro_profiles_plan_chk
      check (plan in ('explorer', 'solo', 'team', 'solo_plus', 'team_plus'));
  end if;
  if not exists (select 1 from pg_constraint where conname = 'pro_profiles_plan_status_chk') then
    alter table pro_profiles add constraint pro_profiles_plan_status_chk
      check (plan_status in ('trial', 'active', 'ended')
             -- the trial is the explorer plan and has an end
             and (plan_status <> 'trial' or (plan = 'explorer' and trial_ends_at is not null))
             -- an active plan is a paid one
             and (plan_status <> 'active' or plan <> 'explorer'));
  end if;
end $$;

-- plan_tier follows plan; the trial ends 30 days after the business is set up.
create or replace function pro_profiles_plan_sync() returns trigger
language plpgsql set search_path = public as $$
begin
  if tg_op = 'INSERT' and new.trial_ends_at is null then
    new.trial_ends_at := now() + interval '30 days';
  end if;
  new.plan_tier := new.plan;
  return new;
end $$;

do $$
begin
  if not exists (select 1 from pg_trigger
                  where tgname = 'pro_profiles_plan_sync'
                    and tgrelid = 'pro_profiles'::regclass) then
    create trigger pro_profiles_plan_sync before insert or update of plan, plan_tier
      on pro_profiles for each row execute function pro_profiles_plan_sync();
  end if;
end $$;

update pro_profiles set plan_tier = plan where plan_tier is distinct from plan;

comment on column pro_profiles.plan is
  'The business''s plan: explorer (the 30-day trial) or a paid plan of the owner catalogue (migration 098). plan_tier follows it.';
comment on column pro_profiles.plan_status is
  'trial | active | ended (migration 098). A trial past trial_ends_at counts as ended (services/plans.py).';
comment on column pro_profiles.trial_ends_at is
  'End of the trial: 30 days after the business was set up; for businesses that existed at migration 098, 30 days after it ran.';

create table if not exists plan_requests (
  id            uuid primary key default gen_random_uuid(),
  pro_id        uuid not null references pro_profiles(id) on delete cascade,
  plan          text not null check (plan in ('solo', 'team', 'solo_plus', 'team_plus')),
  requested_by  uuid references users(id) on delete set null,
  created_at    timestamptz not null default now(),
  done_at       timestamptz,
  done_by       uuid references users(id) on delete set null
);
create unique index if not exists plan_requests_one_open
  on plan_requests (pro_id) where done_at is null;
create index if not exists plan_requests_open_idx
  on plan_requests (created_at desc) where done_at is null;

comment on table plan_requests is
  '"Plan anfragen" on the plan page: which plan a business asked for; an admin marks it done (migration 098).';

create table if not exists plan_events (
  id            bigserial primary key,
  pro_id        uuid not null references pro_profiles(id) on delete cascade,
  actor_id      uuid references users(id) on delete set null,
  actor_email   text check (actor_email is null or char_length(actor_email) <= 320),
  action        text not null check (action in ('activate', 'extend', 'end', 'request',
                                                 'request_done', 'release')),
  detail        jsonb not null default '{}',
  created_at    timestamptz not null default now()
);
create index if not exists plan_events_pro_idx on plan_events (pro_id, created_at desc);

comment on table plan_events is
  'Who changed a business''s plan, when and how (admin actions, plan requests, releases of held enquiries). Migration 098.';

create table if not exists held_enquiries (
  id             uuid primary key default gen_random_uuid(),
  pro_id         uuid not null references pro_profiles(id) on delete cascade,
  calculator_id  uuid references website_calculators(id) on delete set null,
  submission_id  text not null check (submission_id ~ '^[A-Za-z0-9_-]{16,64}$'),
  reference      text not null check (char_length(reference) <= 20),
  kind           text not null check (kind in ('website_calculator', 'website_contact')),
  reason         text not null check (reason in ('trial_limit', 'no_plan', 'no_widget')),
  lead           jsonb not null,
  constraint held_enquiries_lead_size check (pg_column_size(lead) <= 500000),
  received_at    timestamptz not null default now(),
  unique (pro_id, submission_id)
);
create index if not exists held_enquiries_pro_idx on held_enquiries (pro_id, received_at);

comment on table held_enquiries is
  'Website enquiries held back by the plan (beyond the trial''s 10, trial ended, or no widget in the plan). No customer and no job exist until release; deleted 30 days after the trial/plan ended without a plan (migration 098).';

alter table plan_requests enable row level security;
alter table plan_events enable row level security;
alter table held_enquiries enable row level security;
revoke all on plan_requests from anon, authenticated;
revoke all on plan_events from anon, authenticated;
revoke all on held_enquiries from anon, authenticated;
revoke all on sequence plan_events_id_seq from anon, authenticated;
