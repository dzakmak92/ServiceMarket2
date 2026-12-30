-- 100 · Speed to lead (go-live Wave 2, package W2-LEAD)
--
-- 1. email_verification_tokens: the link in the "Bitte bestätigen Sie Ihre
--    E-Mail-Adresse" mail. Like password_reset_tokens (016, 027): only the
--    SHA-256 of the token is stored, never the token; single use (used_at,
--    checked in the statement that redeems it) and short lived (expires_at).
--    `email` is the address the link was sent to: redeeming it verifies the
--    account only while the account still has that address.
--    Existing accounts keep their is_email_verified as it is: nothing here
--    writes to `users`.
--
-- 2. pro_profiles.rates_confirmed_at: "Preise bestätigt am". The website
--    calculator prices from the business's own rates (hourly rate, the rate
--    card, the catalogue defaults where nothing is set); before it may be
--    switched on, the business confirms once that those are the prices it
--    wants visitors to see. Null until then, for every existing business.
--
-- 3. enquiry_confirmations: one row per confirmation mail sent to someone
--    who enquired through a website (calculator or contact form). Only a
--    salted hash of the recipient address is kept (never the address), for
--    the per-recipient rate limit; rows older than two days are removed by
--    the daily run (/api/me/purge-due).
--
-- Idempotent (`if not exists`). Additive only. RLS on and anon /
-- authenticated revoked on the new tables: only the backend reads them.

create table if not exists email_verification_tokens (
  id            uuid primary key default gen_random_uuid(),
  user_id       uuid not null references users(id) on delete cascade,
  email         text not null,
  -- SHA-256 of the token. Not the token.
  token_hash    text not null unique,
  expires_at    timestamptz not null,
  used_at       timestamptz,
  requested_ip  inet,
  created_at    timestamptz not null default now()
);

create index if not exists email_verification_user_idx
  on email_verification_tokens (user_id, created_at desc);

alter table pro_profiles add column if not exists rates_confirmed_at timestamptz;

comment on column pro_profiles.rates_confirmed_at is
  'When the business confirmed the prices its website calculator shows (Preise bestaetigt am). Needed to switch the calculator on.';

create table if not exists enquiry_confirmations (
  id              uuid primary key default gen_random_uuid(),
  pro_id          uuid not null references pro_profiles(id) on delete cascade,
  -- HMAC of the lower-cased recipient address. Not the address.
  recipient_hash  text not null,
  created_at      timestamptz not null default now()
);

create index if not exists enquiry_confirmations_recipient_idx
  on enquiry_confirmations (recipient_hash, created_at desc);

alter table email_verification_tokens enable row level security;
alter table enquiry_confirmations enable row level security;

do $$
begin
  if exists (select 1 from pg_roles where rolname = 'anon') then
    revoke all on email_verification_tokens from anon;
    revoke all on enquiry_confirmations from anon;
  end if;
  if exists (select 1 from pg_roles where rolname = 'authenticated') then
    revoke all on email_verification_tokens from authenticated;
    revoke all on enquiry_confirmations from authenticated;
  end if;
end $$;
