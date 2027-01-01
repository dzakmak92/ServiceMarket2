-- 113 · Employees with their own login (batch 5, package B5-STAFF)
--
-- 1. users.role gets a third value, 'staff': the login of an employee. Such
--    an account never owns a business (trigger on pro_profiles), is never an
--    admin (auth.is_admin) and never becomes another kind of account, nor
--    another kind of account this one (trigger on users.role). A new enum
--    value cannot be USED in the transaction that adds it, and
--    tools/migrate.py runs each file in one transaction; so nothing below
--    names the value as user_role, it is always compared as text.
-- 2. staff_members: one row per employee of a business. Exists from the
--    invitation on; user_id is set when the person accepts it, once, and
--    belongs to exactly one business (unique). 'office' does the daily
--    office work, 'worker' sees only the own work (services/staff_access).
-- 3. staff_invitations: the links. Only the SHA-256 of the token is stored,
--    each is spent once and expires.
-- 4. job_assignments: who is on which job, or on which phase of a project
--    (job_tasks), for the whole job or at an own time or day.
-- 5. job_time_logs.staff_id: whose time it is. Null is the owner, as every
--    row before this migration is. One running timer per PERSON now, no
--    longer one per job.
-- 6. job_diary.created_by / job_documents.created_by: the person (users.id)
--    who wrote the note or took the photo. Null where not known.
--
-- The business of a staff member, a job, an assignment and a time log is the
-- same one: composite foreign keys and a trigger say so, not only the code.
-- Additive and idempotent.

alter type user_role add value if not exists 'staff';

create table if not exists staff_members (
  id              uuid primary key default gen_random_uuid(),
  pro_id          uuid not null references pro_profiles(id) on delete cascade,
  user_id         uuid unique references users(id) on delete set null,
  display_name    text not null check (length(btrim(display_name)) between 1 and 120),
  email           citext check (length(email::text) <= 254),
  phone           text check (length(phone) <= 40),
  role            text not null default 'worker' check (role in ('office', 'worker')),
  active          boolean not null default true,
  color           text not null default '#0F766E' check (color ~ '^#[0-9A-Fa-f]{6}$'),
  invited_by      uuid references users(id) on delete set null,
  invited_at      timestamptz not null default now(),
  accepted_at     timestamptz,
  deactivated_at  timestamptz,
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now(),
  constraint staff_members_id_pro_key unique (id, pro_id)
);
create index if not exists staff_members_pro_idx on staff_members (pro_id, active);
drop trigger if exists staff_members_updated on staff_members;
create trigger staff_members_updated before update on staff_members
  for each row execute function set_updated_at();

create table if not exists staff_invitations (
  id          uuid primary key default gen_random_uuid(),
  staff_id    uuid not null references staff_members(id) on delete cascade,
  token_hash  text not null unique,
  created_by  uuid references users(id) on delete set null,
  created_at  timestamptz not null default now(),
  expires_at  timestamptz not null,
  used_at     timestamptz,
  revoked_at  timestamptz
);
create index if not exists staff_invitations_staff_idx on staff_invitations (staff_id, created_at desc);

-- jobs (id, pro_id) is unique since migration 026.
create unique index if not exists job_tasks_id_job_key on job_tasks (id, job_id);

create table if not exists job_assignments (
  id          uuid primary key default gen_random_uuid(),
  pro_id      uuid not null references pro_profiles(id) on delete cascade,
  job_id      uuid not null,
  task_id     uuid,
  staff_id    uuid not null,
  -- All null: the whole job (or phase), whenever it is planned. A day, or a
  -- start (with an end): the person is there then.
  on_day      date,
  starts_at   timestamptz,
  ends_at     timestamptz,
  created_by  uuid references users(id) on delete set null,
  created_at  timestamptz not null default now(),
  constraint job_assignments_job_fkey foreign key (job_id, pro_id)
    references jobs (id, pro_id) on delete cascade,
  constraint job_assignments_task_fkey foreign key (task_id, job_id)
    references job_tasks (id, job_id) on delete cascade,
  constraint job_assignments_staff_fkey foreign key (staff_id, pro_id)
    references staff_members (id, pro_id) on delete cascade,
  constraint job_assignments_time_ck check (
    (ends_at is null or (starts_at is not null and ends_at > starts_at))
    and (on_day is null or starts_at is null))
);
create unique index if not exists job_assignments_once on job_assignments (
  staff_id, job_id,
  coalesce(task_id, '00000000-0000-0000-0000-000000000000'::uuid),
  coalesce(on_day, '0001-01-01'::date),
  coalesce(starts_at, '0001-01-01 00:00:00+00'::timestamptz));
create index if not exists job_assignments_job_idx on job_assignments (job_id);
create index if not exists job_assignments_pro_idx on job_assignments (pro_id, starts_at);

alter table job_time_logs add column if not exists staff_id uuid
  references staff_members(id) on delete set null;
create index if not exists job_time_logs_staff_idx on job_time_logs (staff_id, started_at desc)
  where staff_id is not null;
-- One running timer per person. The owner's rows name nobody; for them the
-- old rule (one per job) stays in the index and starting a timer stops the
-- owner's others (repositories/pm.start_timer).
drop index if exists job_time_logs_one_running;
create unique index if not exists job_time_logs_one_running_owner on job_time_logs (job_id)
  where stopped_at is null and staff_id is null;
create unique index if not exists job_time_logs_one_running_staff on job_time_logs (staff_id)
  where stopped_at is null and staff_id is not null;

alter table job_diary add column if not exists created_by uuid references users(id) on delete set null;
alter table job_documents add column if not exists created_by uuid references users(id) on delete set null;

-- ── the rules the database keeps by itself ─────────────────────────────

create or replace function staff_user_role_fixed() returns trigger
language plpgsql set search_path = public, pg_temp as $$
begin
  if new.role::text is distinct from old.role::text
     and 'staff' in (new.role::text, old.role::text) then
    raise exception 'an employee account keeps its kind (users.role)'
      using errcode = 'check_violation';
  end if;
  return new;
end $$;
drop trigger if exists users_staff_role_fixed on users;
create trigger users_staff_role_fixed before update of role on users
  for each row execute function staff_user_role_fixed();

create or replace function staff_owns_no_business() returns trigger
language plpgsql set search_path = public, pg_temp as $$
begin
  if exists (select 1 from users u where u.id = new.user_id and u.role::text = 'staff') then
    raise exception 'an employee account cannot own a business'
      using errcode = 'check_violation';
  end if;
  return new;
end $$;
drop trigger if exists pro_profiles_no_staff_owner on pro_profiles;
create trigger pro_profiles_no_staff_owner before insert or update of user_id on pro_profiles
  for each row execute function staff_owns_no_business();

create or replace function staff_member_user_ok() returns trigger
language plpgsql set search_path = public, pg_temp as $$
begin
  if new.user_id is not null and not exists (
       select 1 from users u where u.id = new.user_id and u.role::text = 'staff') then
    raise exception 'only an employee account can be linked to a staff member'
      using errcode = 'check_violation';
  end if;
  if tg_op = 'UPDATE' and new.pro_id is distinct from old.pro_id then
    raise exception 'a staff member belongs to one business'
      using errcode = 'check_violation';
  end if;
  return new;
end $$;
drop trigger if exists staff_members_user_ok on staff_members;
create trigger staff_members_user_ok before insert or update of user_id, pro_id on staff_members
  for each row execute function staff_member_user_ok();

create or replace function job_time_log_same_business() returns trigger
language plpgsql set search_path = public, pg_temp as $$
begin
  if new.staff_id is not null and not exists (
       select 1 from jobs j join staff_members s on s.pro_id = j.pro_id
        where j.id = new.job_id and s.id = new.staff_id) then
    raise exception 'the time log''s person and job belong to different businesses'
      using errcode = 'check_violation';
  end if;
  return new;
end $$;
drop trigger if exists job_time_logs_same_business on job_time_logs;
create trigger job_time_logs_same_business before insert or update of staff_id, job_id on job_time_logs
  for each row execute function job_time_log_same_business();

alter table staff_members     enable row level security;
alter table staff_invitations enable row level security;
alter table job_assignments   enable row level security;

do $$
begin
  if exists (select 1 from pg_roles where rolname = 'anon') then
    revoke all on staff_members, staff_invitations, job_assignments from anon;
  end if;
  if exists (select 1 from pg_roles where rolname = 'authenticated') then
    revoke all on staff_members, staff_invitations, job_assignments from authenticated;
  end if;
end $$;
