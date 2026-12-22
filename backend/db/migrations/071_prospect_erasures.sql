-- 071 · Prospector: proof of erasure
--
-- An Art. 17 erasure deletes the prospect with its log, demos and builds.
-- What stays is what the law lets us keep and what we need to honour the
-- request: the business's identifiers as SHA-256 hashes on the block list
-- (prospect_suppressions, 'h:' values, so a re-import cannot bring it back;
-- migration 070) and this row, which records that, when and why an erasure
-- happened without saying who it was about. ref_code is our own running
-- number (43/WI/00001) and names nobody.

create table if not exists prospect_erasures (
  id          uuid primary key default gen_random_uuid(),
  ref_code    text,
  reason      text not null,
  keys_hashed smallint not null default 0,
  erased_by   uuid references users(id) on delete set null,
  erased_at   timestamptz not null default now()
);

create index if not exists prospect_erasures_at_idx on prospect_erasures (erased_at desc);

alter table prospect_erasures enable row level security;
-- Only the backend (service role) touches this table.
revoke all on prospect_erasures from anon, authenticated;
