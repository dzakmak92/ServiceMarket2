-- 101 · Documents sent by the platform (go-live Wave 2, package W2-DOCS)
--
-- document_deliveries: one row per e-mail the platform sent (or tried to
-- send) for a business's document: a quote, an invoice (also a Storno or a
-- Schlussrechnung) or a payment reminder of an invoice. Who sent it, to
-- which address, with which subject and text, and what came of it:
--
--   sending     reserved, the provider has not answered yet
--   sent        the provider accepted the message
--   delivered   the provider reported delivery (webhook, Resend only)
--   failed      certainly not sent; `error` says why (no address in it)
--   unclear     the provider may have accepted it (a timeout after sending)
--   bounced     the provider reported a bounce (webhook, Resend only)
--   complained  the recipient marked it as spam (webhook, Resend only)
--
-- Sending again is a new row. `idempotency_key` is the browser's key for one
-- press of "Senden": a double click or a retried request finds the row of
-- the first one instead of sending twice (unique per business).
--
-- Exactly one of quote_id / invoice_id is set; a reminder points at its
-- invoice and names its level. Both cascade, so a deleted draft's log goes
-- with it (issued invoices are never deleted). Tenant data: the business's
-- data export lists it and account erasure deletes it
-- (repositories/privacy.py).
--
-- Idempotent (`if not exists`). Additive only. RLS on and anon /
-- authenticated revoked: only the backend reads it.

create table if not exists document_deliveries (
  id                   uuid primary key default gen_random_uuid(),
  pro_id               uuid not null references pro_profiles(id) on delete cascade,
  doc_type             text not null check (doc_type in ('quote', 'invoice', 'reminder')),
  quote_id             uuid references quotes(id) on delete cascade,
  invoice_id           uuid references invoices(id) on delete cascade,
  reminder_level       text check (reminder_level in ('reminder', 'first', 'second')),
  doc_number           text,
  recipient            text not null,
  reply_to             text,
  subject              text not null,
  body                 text not null,
  attachment_name      text,
  sent_by              uuid references users(id) on delete set null,
  idempotency_key      text not null,
  status               text not null default 'sending'
                         check (status in ('sending', 'sent', 'delivered', 'failed',
                                           'unclear', 'bounced', 'complained')),
  error                text,
  provider             text,
  provider_message_id  text,
  message_id           text,
  event_at             timestamptz,
  created_at           timestamptz not null default now(),
  finished_at          timestamptz,
  constraint document_deliveries_one_doc check (
    (doc_type = 'quote' and quote_id is not null and invoice_id is null and reminder_level is null)
    or (doc_type = 'invoice' and invoice_id is not null and quote_id is null and reminder_level is null)
    or (doc_type = 'reminder' and invoice_id is not null and quote_id is null and reminder_level is not null))
);

-- One press of "Senden" is one row (double click, retried request).
create unique index if not exists document_deliveries_idem
  on document_deliveries (pro_id, idempotency_key);

-- The log on the quote and invoice screens.
create index if not exists document_deliveries_quote_idx
  on document_deliveries (quote_id, created_at desc) where quote_id is not null;
create index if not exists document_deliveries_invoice_idx
  on document_deliveries (invoice_id, created_at desc) where invoice_id is not null;

-- The hourly limit per business.
create index if not exists document_deliveries_pro_idx
  on document_deliveries (pro_id, created_at desc);

-- A bounce or complaint reported by the provider finds its row.
create index if not exists document_deliveries_provider_idx
  on document_deliveries (provider_message_id) where provider_message_id is not null;

comment on table document_deliveries is
  'E-mails the platform sent for a quote, an invoice or a payment reminder: recipient, subject, text, result (W2-DOCS). Exported with the business, deleted with the account.';

alter table document_deliveries enable row level security;

do $$
begin
  if exists (select 1 from pg_roles where rolname = 'anon') then
    revoke all on document_deliveries from anon;
  end if;
  if exists (select 1 from pg_roles where rolname = 'authenticated') then
    revoke all on document_deliveries from authenticated;
  end if;
end $$;
