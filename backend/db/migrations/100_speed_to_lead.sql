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
--    Cleared again (triggers below) when the hourly rate changes or a rate
--    the business typed itself (pro_rates.is_manual) is set, changed or
--    removed, so "bestätigt am" never stands for prices that were not
--    confirmed. Rates learnt from accepted quotes do not clear it: those are
--    prices the business itself offered and its customer accepted.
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

-- The per-business daily cap on confirmations.
create index if not exists enquiry_confirmations_pro_idx
  on enquiry_confirmations (pro_id, created_at desc);

-- "Preise bestätigt" stands only for the prices that were confirmed.
create or replace function pro_rates_confirmation_reset_on_rate() returns trigger
language plpgsql as $$
begin
  if new.hourly_rate is distinct from old.hourly_rate
     and new.rates_confirmed_at is not distinct from old.rates_confirmed_at then
    new.rates_confirmed_at := null;
  end if;
  return new;
end $$;

drop trigger if exists pro_profiles_rates_confirmation_reset on pro_profiles;
create trigger pro_profiles_rates_confirmation_reset
  before update of hourly_rate on pro_profiles
  for each row execute function pro_rates_confirmation_reset_on_rate();

create or replace function pro_rates_confirmation_reset_on_card() returns trigger
language plpgsql as $$
declare
  pid uuid;
begin
  if tg_op = 'DELETE' then
    if not old.is_manual then return old; end if;
    pid := old.pro_id;
  elsif tg_op = 'UPDATE' then
    if not (new.is_manual or old.is_manual)
       or (new.amount is not distinct from old.amount
           and new.unit is not distinct from old.unit
           and new.is_manual = old.is_manual) then
      return new;
    end if;
    pid := new.pro_id;
  else
    if not new.is_manual then return new; end if;
    pid := new.pro_id;
  end if;
  update pro_profiles set rates_confirmed_at = null
   where id = pid and rates_confirmed_at is not null;
  return coalesce(new, old);
end $$;

drop trigger if exists pro_rates_confirmation_reset on pro_rates;
create trigger pro_rates_confirmation_reset
  after insert or update or delete on pro_rates
  for each row execute function pro_rates_confirmation_reset_on_card();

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
