-- 028 — a way to end sessions.
--
-- Auth is stateless JWT, so a token stayed valid until it expired: changing
-- or resetting the password left every other device signed in, and a
-- refresh token renewed itself for ever. Every token now carries the
-- account's token_version; bumping the column (password change, reset, "log
-- out everywhere") makes all tokens minted before it worthless.
--
-- Apply before deploying the code that reads it: /api/auth selects the column.

alter table users add column if not exists token_version integer not null default 0;
