-- ═══════════════════════════════════════════════════════════════════════
-- 061 · Payment reminders are recorded, and overdue becomes a state
--
-- The dunning screen only produced clipboard text: nothing remembered that a
-- reminder had gone out, so the "next step" was guessed from the days alone
-- and a customer could be sent the friendly reminder three times. Each
-- reminder now leaves a row: when, which level, by which channel.
--
-- payment_state only turned 'overdue' when a payment row changed. An invoice
-- nobody paid anything on stayed 'unpaid' forever. The backfill below catches
-- up the rows that are already past due; from now on the daily run and every
-- list read do the same (repositories/invoices.mark_overdue).
--
-- Idempotent: safe to run more than once.
-- ═══════════════════════════════════════════════════════════════════════

create table if not exists invoice_reminders (
  id          uuid primary key default gen_random_uuid(),
  invoice_id  uuid not null references invoices(id) on delete cascade,
  pro_id      uuid not null references pro_profiles(id) on delete cascade,
  -- The ladder the screen uses: Zahlungserinnerung, 1. Mahnung, 2. Mahnung.
  level       text not null check (level in ('reminder', 'first', 'second')),
  channel     text not null default 'other'
                check (channel in ('copy', 'email', 'phone', 'letter', 'other')),
  sent_on     date not null default current_date,
  note        text,
  created_at  timestamptz not null default now()
);

create index if not exists invoice_reminders_invoice_idx
  on invoice_reminders (invoice_id, sent_on);

-- Pressing "copy" twice on the same day is one reminder, not two.
create unique index if not exists invoice_reminders_once_a_day
  on invoice_reminders (invoice_id, level, sent_on);

alter table invoice_reminders enable row level security;

comment on table invoice_reminders is
  'Each payment reminder sent for an invoice (date, level, channel). Read by the dunning screen and the invoice list.';

-- Catch up invoices that are already past due with nothing paid. Only
-- payment_state changes, which the immutability trigger allows on an issued
-- invoice.
update invoices
   set payment_state = 'overdue'
 where status not in ('draft', 'cancelled')
   and cancelled_at is null
   and type <> 'storno'
   and payment_state = 'unpaid'
   and due_date is not null
   and due_date < current_date
   and outstanding > 0;
