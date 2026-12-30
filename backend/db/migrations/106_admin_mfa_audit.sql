-- 106 · Admin two-factor login and audit trail (go-live Wave 3, package W3-ADMINSEC)
--
-- 1. admin_mfa: an admin's authenticator (TOTP, RFC 6238). `pending_secret`
--    holds the secret while the admin is setting it up; the first correct
--    code moves it to `secret` and sets `enabled_at`. `last_step` is the
--    30-second step of the last code accepted: a code at or before it is
--    refused, so a code cannot be used twice. `last_ticket_ms` is when the
--    login ticket last spent was issued (ms): a ticket issued at or before it
--    is refused, so the five-minute ticket of a login works once. One row per
--    account; deleting the row switches two-factor off (the owner's
--    recovery, DEPLOY.md).
--
-- 2. admin_mfa_recovery_codes: ten single-use codes per enrolment, shown
--    once and stored only as a SHA-256 hash (salted with the account id).
--    `used_at` is set when one is spent; a new set replaces the old one.
--
-- 3. admin_audit: one row per change made through an admin or owner route
--    (services/admin_audit): who (actor_id), what (action, route), on what
--    (target_type, target_id), a short details object with secrets and
--    personal data removed, a keyed hash of the caller's address, and when.
--    Kept until AUDIT_RETENTION_DAYS says otherwise (the security_traces
--    job). An account that is deleted leaves its rows without a name.
--
-- Admin only: no tenant route reads these tables, RLS is on and anon /
-- authenticated are revoked, so only the backend sees them.
-- Additive and idempotent.

create table if not exists admin_mfa (
  user_id             uuid primary key references users(id) on delete cascade,
  secret              text,
  pending_secret      text,
  pending_created_at  timestamptz,
  enabled_at          timestamptz,
  last_step           bigint,
  last_ticket_ms      bigint,
  created_at          timestamptz not null default now(),
  updated_at          timestamptz not null default now()
);

alter table admin_mfa add column if not exists last_ticket_ms bigint;

create table if not exists admin_mfa_recovery_codes (
  id          uuid primary key default gen_random_uuid(),
  user_id     uuid not null references users(id) on delete cascade,
  code_hash   text not null,
  created_at  timestamptz not null default now(),
  used_at     timestamptz,
  unique (user_id, code_hash)
);

create index if not exists admin_mfa_recovery_codes_user_idx
  on admin_mfa_recovery_codes (user_id) where used_at is null;

create table if not exists admin_audit (
  id           bigserial primary key,
  actor_id     uuid references users(id) on delete set null,
  action       text not null,
  method       text not null,
  route        text,
  target_type  text,
  target_id    text,
  details      jsonb not null default '{}'::jsonb,
  ip_hash      text,
  created_at   timestamptz not null default now()
);

create index if not exists admin_audit_created_idx on admin_audit (created_at desc);
create index if not exists admin_audit_actor_idx on admin_audit (actor_id, created_at desc);
create index if not exists admin_audit_action_idx on admin_audit (action, created_at desc);
create index if not exists admin_audit_target_idx on admin_audit (target_type, target_id);

drop trigger if exists admin_mfa_updated on admin_mfa;
create trigger admin_mfa_updated before update on admin_mfa
  for each row execute function set_updated_at();

alter table admin_mfa enable row level security;
alter table admin_mfa_recovery_codes enable row level security;
alter table admin_audit enable row level security;

do $$
begin
  if exists (select 1 from pg_roles where rolname = 'anon') then
    revoke all on admin_mfa from anon;
    revoke all on admin_mfa_recovery_codes from anon;
    revoke all on admin_audit from anon;
    revoke all on sequence admin_audit_id_seq from anon;
  end if;
  if exists (select 1 from pg_roles where rolname = 'authenticated') then
    revoke all on admin_mfa from authenticated;
    revoke all on admin_mfa_recovery_codes from authenticated;
    revoke all on admin_audit from authenticated;
    revoke all on sequence admin_audit_id_seq from authenticated;
  end if;
end $$;
