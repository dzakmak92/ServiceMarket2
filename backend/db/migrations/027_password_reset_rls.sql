-- 027 — row-level security on password_reset_tokens.
--
-- Migration 016 created the table without it, the only table in `public`
-- left that way. On Supabase the `anon` and `authenticated` roles reach the
-- public schema through the REST API with the publishable key; if the
-- default grants applied, anyone could insert a token for any user — the
-- admin included — and redeem it through /api/auth/reset-password.
--
-- RLS on with no policies denies both roles every row. The backend connects
-- as the table owner, which RLS does not restrict, so reset keeps working.
-- The revoke is belt and braces, as in 022: the grants go too.

alter table password_reset_tokens enable row level security;

do $$
begin
  if exists (select 1 from pg_roles where rolname = 'anon') then
    revoke all on password_reset_tokens from anon;
  end if;
  if exists (select 1 from pg_roles where rolname = 'authenticated') then
    revoke all on password_reset_tokens from authenticated;
  end if;
end $$;
