-- 096 · Kampagnen: safe defaults, consent per address, one send per step
--
-- 1. campaign_settings.email_enabled (default false): campaign e-mail steps
--    are skipped until the owner switches e-mail on in the campaign
--    settings. Letters and postcards are not affected.
-- 2. campaign_settings.de_presumed_phone (default false): a German business
--    is called only with recorded consent, exactly like an Austrian one.
--    With this switched on, presumed consent (§ 7 UWG) counts for German
--    businesses, and every call made on it is logged with its reason.
-- 3. prospects.email_consent_address: the address an e-mail consent was
--    given for. Campaign e-mail goes to this address only, never to another
--    address stored for the business. Older consents carry no address
--    (nobody knows which address they were for), so they do not allow
--    campaign e-mail until consent is recorded again.
-- 4. One e-mail per business and step: a unique index on the send claim in
--    campaign_events. Two ticks running at the same time cannot both send.
--    Any duplicate that exists already is kept as a note, not deleted.
-- 5. The consented address is part of the business's identity. A website
--    rescore or an import replaces prospects.emails, and the stored address
--    can be edited; the consented address must still be on the block list's
--    side of things. A trigger keeps it in prospects.emails whatever writes
--    the row, so the block-list keys, the block trigger, lifting a block and
--    the erasure hashes (all of which read emails) cover it. It runs before
--    prospects_enforce_block and prospects_identity (triggers fire in name
--    order), so both see the address.
-- 6. A call made on presumed consent (§ 7 UWG) is evidence like a consent:
--    its log entry, which carries the reason, cannot be deleted while the
--    business is stored.
--
-- Additive and idempotent.

alter table campaign_settings add column if not exists email_enabled boolean not null default false;
alter table campaign_settings add column if not exists de_presumed_phone boolean not null default false;

alter table prospects add column if not exists email_consent_address citext;

update campaign_events e
   set kind = 'note', outcome = 'email_duplicate'
 where e.kind = 'email_sent'
   and exists (select 1 from campaign_events f
                where f.kind = 'email_sent' and f.recipient_id = e.recipient_id
                  and f.step_n = e.step_n
                  and (f.created_at, f.id) < (e.created_at, e.id));

create unique index if not exists campaign_events_email_once
  on campaign_events (recipient_id, step_n) where kind = 'email_sent';

create or replace function prospects_consent_address() returns trigger
language plpgsql as $$
begin
  if new.email_consent_address is not null
     and lower(coalesce(new.email::text, '')) <> lower(new.email_consent_address::text)
     and not exists (select 1 from unnest(coalesce(new.emails, '{}'::text[])) e
                      where lower(e) = lower(new.email_consent_address::text)) then
    new.emails := array_append(coalesce(new.emails, '{}'::text[]), new.email_consent_address::text);
  end if;
  return new;
end $$;

drop trigger if exists prospects_consent_address on prospects;
create trigger prospects_consent_address before insert or update on prospects
  for each row execute function prospects_consent_address();

-- Rows written before the trigger existed: one touch each runs it.
update prospects set email_consent_address = email_consent_address
 where email_consent_address is not null
   and lower(coalesce(email::text, '')) <> lower(email_consent_address::text)
   and not exists (select 1 from unnest(coalesce(emails, '{}'::text[])) e
                    where lower(e) = lower(email_consent_address::text));

-- As in 070, plus the log entry of a call on presumed consent.
create or replace function prospect_activities_keep_evidence() returns trigger
language plpgsql as $$
begin
  if (old.kind in ('consent', 'objection')
      or (old.kind = 'call' and position('Mutmaßliche Einwilligung (§ 7 UWG), Anlass:' in coalesce(old.body, '')) > 0))
     and exists (select 1 from prospects where id = old.prospect_id) then
    raise exception 'consent and objection records cannot be deleted'
      using errcode = 'check_violation';
  end if;
  return old;
end $$;
