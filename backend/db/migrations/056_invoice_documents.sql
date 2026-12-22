-- ═══════════════════════════════════════════════════════════════════════
-- 056 · The archived copy of each issued invoice
--
-- GoBD asks that the document a customer received can be reproduced as it
-- was. Every download re-rendered the PDF with the current code, so a change
-- to the layout or a legal note silently changed every past invoice; none of
-- the issued invoices had a pdf_ref. The PDF (and any e-invoice XML) is now
-- rendered once, hashed, and kept here — bytes in Storage when it is
-- configured (storage_ref, mirrored to invoices.pdf_ref), otherwise in the
-- row itself — and every later download serves this copy.
--
-- Write-once: an update is refused. Deletion follows the invoice (which the
-- database already refuses to delete once issued).
-- ═══════════════════════════════════════════════════════════════════════

create table if not exists invoice_documents (
  id          uuid primary key default gen_random_uuid(),
  invoice_id  uuid not null references invoices(id) on delete cascade,
  pro_id      uuid not null references pro_profiles(id) on delete cascade,
  kind        text not null check (kind in ('pdf', 'xrechnung', 'cii', 'ebinterface')),
  sha256      text not null check (sha256 ~ '^[0-9a-f]{64}$'),
  size_bytes  int  not null,
  storage_ref text,
  content     bytea,
  -- True when the copy was made after the fact (on the first download of an
  -- invoice issued before this table existed), not at the moment of issue.
  backfilled  boolean not null default false,
  created_at  timestamptz not null default now(),
  unique (invoice_id, kind),
  constraint invoice_documents_has_bytes_ck check (storage_ref is not null or content is not null)
);
create index if not exists invoice_documents_pro_idx on invoice_documents (pro_id, created_at desc);

create or replace function invoice_documents_write_once() returns trigger
language plpgsql set search_path = public, pg_temp as $$
begin
  raise exception 'Archived invoice documents are write-once (GoBD).'
    using errcode = 'restrict_violation';
end $$;

drop trigger if exists invoice_documents_no_update on invoice_documents;
create trigger invoice_documents_no_update
  before update on invoice_documents
  for each row execute function invoice_documents_write_once();

alter table invoice_documents enable row level security;
