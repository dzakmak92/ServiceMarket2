-- 102 · From prospect to customer: invite from the campaign file, pre-filled
--       onboarding, the admin-confirmed trade, returned letters
--
-- 1. prospects.invite_campaign_id / invite_created_at: where the current
--    invite link was made (the campaign file, or the Prospector when the
--    campaign is null) and when. Read once, when the business signs up with
--    it, into account_handovers below.
-- 2. account_handovers: one row per business account that was opened
--    through an invite. What the prospect record offered as a pre-fill
--    (`prefill`: business name, address, postcode, city, country, phone,
--    website; `trades`: the catalogue trades taken from the prospect), what
--    the business did with each field at onboarding (`result`: accepted,
--    edited, cleared), where it came from (prospect, campaign, invite date)
--    and the demo it was shown (`demo_id`), kept for the website handover.
--    `prospect_ref` and `campaign_code` are copies, so the admin view still
--    says where a business came from after the prospect or the campaign is
--    deleted. Nothing in here is a tax or legal field.
-- 3. trade_change_requests.source: 'business' (a request with the
--    Gewerbeschein, as before) or 'invite' (the trade taken from the
--    prospect record at onboarding, waiting for the admin's confirmation in
--    the same approval flow). An invite request may come without a
--    Gewerbeschein, so licence_ref may be null for that source only.
-- 4. pro_profiles.website: the business's own website, pre-filled from the
--    prospect and confirmed or edited at onboarding.
-- 5. prospects.letter_returned_at / letter_returned_note: a letter or
--    postcard came back. Every later postal step to this business stops, in
--    every campaign, until the address is corrected in the Prospector
--    (routes/prospector_routes.patch_prospect clears both).
--
-- Additive and idempotent. RLS on and anon/authenticated revoked for the new
-- table, like the other Prospector and campaign tables.

alter table prospects add column if not exists invite_campaign_id uuid
  references campaigns(id) on delete set null;
alter table prospects add column if not exists invite_created_at timestamptz;

alter table prospects add column if not exists letter_returned_at timestamptz;
alter table prospects add column if not exists letter_returned_note text;
do $$ begin
  if not exists (select 1 from pg_constraint where conname = 'prospects_letter_returned_note_len') then
    alter table prospects add constraint prospects_letter_returned_note_len
      check (letter_returned_note is null or char_length(letter_returned_note) <= 1000);
  end if;
end $$;

alter table pro_profiles add column if not exists website text;
do $$ begin
  if not exists (select 1 from pg_constraint where conname = 'pro_profiles_website_len') then
    alter table pro_profiles add constraint pro_profiles_website_len
      check (website is null or char_length(website) <= 500);
  end if;
end $$;

create table if not exists account_handovers (
  id                 uuid primary key default gen_random_uuid(),
  user_id            uuid not null unique references users(id) on delete cascade,
  prospect_id        uuid references prospects(id) on delete set null,
  prospect_ref       text,
  campaign_id        uuid references campaigns(id) on delete set null,
  campaign_code      text,
  campaign_name      text,
  invite_created_at  timestamptz,
  linked_at          timestamptz not null default now(),
  demo_id            uuid references prospect_demos(id) on delete set null,
  prefill            jsonb not null default '{}'::jsonb,
  trades             text[] not null default '{}',
  result             jsonb,
  confirmed_at       timestamptz,
  created_at         timestamptz not null default now()
);
create index if not exists account_handovers_prospect_idx on account_handovers (prospect_id);

comment on table account_handovers is
  'A business account opened through a Prospector invite: what the prospect record pre-filled, what the business accepted or edited at onboarding, the campaign and invite it came from, and the demo kept for the website handover (migration 102).';

alter table account_handovers enable row level security;
revoke all on account_handovers from anon, authenticated;

alter table trade_change_requests add column if not exists source text not null default 'business';
do $$ begin
  if not exists (select 1 from pg_constraint where conname = 'trade_change_requests_source_chk') then
    alter table trade_change_requests add constraint trade_change_requests_source_chk
      check (source in ('business', 'invite'));
  end if;
end $$;
alter table trade_change_requests alter column licence_ref drop not null;
do $$ begin
  if not exists (select 1 from pg_constraint where conname = 'trade_change_requests_licence_or_invite') then
    alter table trade_change_requests add constraint trade_change_requests_licence_or_invite
      check (licence_ref is not null or source = 'invite');
  end if;
end $$;
