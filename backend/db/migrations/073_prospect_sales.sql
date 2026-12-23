-- 073 · Prospector: from prospect to account
--
-- "trial" and "customer" were labels only: no prospect was ever linked to the
-- account it became, and a demo could only be shown to the owner himself.
--
--   prospects.user_id        the ServiceMarket account this business opened
--                            (by invite link, or linked by the owner)
--   prospects.invite_*       an invite link that pre-fills the sign-up and
--                            links the new account; only the token's SHA-256
--                            is stored
--   prospect_demos.share_*   an expiring link that shows one demo to the
--                            business (sandboxed, noindex), and when it was
--                            first opened

alter table prospects add column if not exists user_id uuid references users(id) on delete set null;
alter table prospects add column if not exists invite_hash text;
alter table prospects add column if not exists invite_expires_at timestamptz;
alter table prospects add column if not exists linked_at timestamptz;
create index if not exists prospects_user_idx on prospects (user_id) where user_id is not null;
create unique index if not exists prospects_invite_hash_idx on prospects (invite_hash) where invite_hash is not null;

alter table prospect_demos add column if not exists share_hash text;
alter table prospect_demos add column if not exists share_expires_at timestamptz;
alter table prospect_demos add column if not exists share_viewed_at timestamptz;
create unique index if not exists prospect_demos_share_hash_idx on prospect_demos (share_hash)
  where share_hash is not null;
