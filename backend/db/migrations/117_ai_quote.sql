-- 117 · Quote draft from a description and photos: consent and use counting
--
-- The feature is off until the owner switches it on (AI_QUOTE_ENABLED,
-- services/ai_quote.py). Two tables, neither with any content:
--
--   ai_quote_consents  who in the business agreed, when, to which version of
--                      the text about what goes to the AI provider, and when
--                      it was withdrawn. At most one consent per business is
--                      open at a time.
--   ai_quote_uses      one row per request: when, how it ended, how many
--                      photos, the tokens and what they cost. The monthly
--                      number per business and the monthly budget of the
--                      platform are counted from it.
--
-- The description, the photos and the answer are NOT stored here or anywhere
-- else; the answer becomes an ordinary calculation draft (calc_drafts, 087).
--
-- A row counts at its reserved cost until the answer is in, so requests that
-- run side by side cannot pass the budget together. pro_id is nullable: when
-- an account is erased its uses lose the link to it and stay as bare numbers,
-- because the platform's budget still has to count them.
--
-- RLS is on and anon / authenticated are revoked, so only the backend sees
-- it. Additive and idempotent.

create table if not exists ai_quote_consents (
  id            uuid primary key default gen_random_uuid(),
  pro_id        uuid not null references pro_profiles(id) on delete cascade,
  user_id       uuid references users(id) on delete set null,
  version       text not null check (length(version) between 1 and 40),
  agreed_at     timestamptz not null default now(),
  withdrawn_at  timestamptz
);
create unique index if not exists ai_quote_consents_open
  on ai_quote_consents (pro_id) where withdrawn_at is null;
create index if not exists ai_quote_consents_pro on ai_quote_consents (pro_id);

create table if not exists ai_quote_uses (
  id             uuid primary key default gen_random_uuid(),
  pro_id         uuid references pro_profiles(id) on delete set null,
  user_id        uuid references users(id) on delete set null,
  created_at     timestamptz not null default now(),
  finished_at    timestamptz,
  -- running   the request is out (or the server was stopped meanwhile)
  -- done      a usable answer
  -- unusable  an answer that was thrown away; it was paid for
  -- failed    no answer: not counted against the business
  -- timeout   no answer in time; may have been charged, so its cost stays
  status         text not null default 'running'
                   check (status in ('running', 'done', 'unusable', 'failed', 'timeout')),
  photos         smallint not null default 0 check (photos between 0 and 4),
  input_tokens   int not null default 0 check (input_tokens >= 0),
  output_tokens  int not null default 0 check (output_tokens >= 0),
  cost_usd       numeric(10, 5) not null default 0 check (cost_usd >= 0)
);
create index if not exists ai_quote_uses_month on ai_quote_uses (created_at);
create index if not exists ai_quote_uses_pro on ai_quote_uses (pro_id, created_at);

alter table ai_quote_consents enable row level security;
alter table ai_quote_uses enable row level security;

do $$
begin
  if exists (select 1 from pg_roles where rolname = 'anon') then
    revoke all on ai_quote_consents, ai_quote_uses from anon;
  end if;
  if exists (select 1 from pg_roles where rolname = 'authenticated') then
    revoke all on ai_quote_consents, ai_quote_uses from authenticated;
  end if;
end $$;
