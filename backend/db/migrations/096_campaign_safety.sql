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
