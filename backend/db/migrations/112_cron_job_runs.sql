-- 112 · Last run of every scheduled job (batch 4, package B4-SETUP)
--
-- Failed jobs were recorded (error_events, 104), successful ones nowhere, and
-- a job that was never started at all left no trace: production answered 503
-- "PURGE_SECRET is not configured." every night for weeks and nothing in the
-- app said so. This table holds ONE row per job, updated in place:
--
--   last_run_at, last_ok, last_error, last_seconds  the latest run
--   last_ok_at                                      the latest run that succeeded
--   refused_at, refused_reason                      the latest call refused before
--                                                   the job ran, and why
--
-- The rows are keyed by the job names in services/cron_jobs.JOBS (a closed
-- set, checked in services/cron_runs before anything is written), and a
-- refusal is written at most once a minute per job. So a caller without the
-- secret can update a timestamp, never add rows.
--
-- The row '_since' is written here once: its created_at is when the recording
-- began. A job without a successful run counts as late only once that is more
-- than 26 hours ago, not on the evening of the deploy.
--
-- No personal data: last_error is scrubbed before it is stored. Admin only:
-- RLS is on and anon / authenticated are revoked, so only the backend sees it.
-- Additive and idempotent.

create table if not exists cron_job_runs (
  job             text primary key check (length(job) between 1 and 60),
  created_at      timestamptz not null default now(),
  last_run_at     timestamptz,
  last_ok         boolean,
  last_ok_at      timestamptz,
  last_error      text check (length(last_error) <= 300),
  last_seconds    numeric(8, 3),
  refused_at      timestamptz,
  refused_reason  text check (refused_reason in ('not_configured', 'no_secret', 'wrong_secret'))
);

insert into cron_job_runs (job) values ('_since') on conflict (job) do nothing;

alter table cron_job_runs enable row level security;

do $$
begin
  if exists (select 1 from pg_roles where rolname = 'anon') then
    revoke all on cron_job_runs from anon;
  end if;
  if exists (select 1 from pg_roles where rolname = 'authenticated') then
    revoke all on cron_job_runs from authenticated;
  end if;
end $$;
