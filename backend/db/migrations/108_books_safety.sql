-- 108 · Bookkeeping safety (go-live Wave 3, package W3-BOOKS)
--
-- 1. expense_history: every create, change and delete of an expense keeps
--    who (the user the API names for the transaction, see books_actor),
--    when, and the values before and after. A change stores only the
--    fields that moved; a delete stores the whole row as a tombstone, so a
--    deleted receipt can still be shown and explained. The receipt link
--    (storage_ref, filename) is part of the row, and `receipt_changed`
--    marks the entries that attached, replaced or removed it. Written by a
--    trigger, so every write path is covered, the Mongo import and the
--    seed tool included. Append-only: no update or delete path is
--    provided, and the trigger below refuses an update (except the user
--    reference being cleared when a user row goes).
--
-- 2. books_period_locks: a month or a quarter a business has closed (after
--    filing the UVA, for instance). While a lock is active, no invoice,
--    credit note (Storno), payment or expense dated in it can be created,
--    changed or deleted. The triggers below enforce that for every write
--    path; the API checks first and answers in German (repositories/
--    books.py), and the trigger's message is German too (SQLSTATE SMLCK,
--    answered 409 by api/index.py). Corrections go into an open period:
--    a Storno is dated the day it is issued, so cancelling an invoice of a
--    closed month stays possible and leaves that month's figures as filed.
--    An unlock is a row update that keeps who, when and why; the row stays
--    as history, a later lock of the same period is a new row.
--
--    What counts as "dated in" a period:
--      invoices          issue_date (the Soll basis of the UVA). A draft has
--                        none and is not in any period.
--      invoice_payments  paid_on (a refund is a negative payment).
--      expenses          expense_date.
--    The columns a cancellation or a payment moves on an issued invoice
--    (status, cancelled_at, paid_total, payment_state, ... - the same set
--    invoices_enforce_immutability allows) are not bookings and stay
--    changeable, so a payment in an open month can settle an invoice of a
--    closed one.
--
--    Locking and writing are serialised per business by an advisory lock
--    (books_period_mutex / books_refuse_locked), so a write already in
--    flight when a period is closed cannot commit into it afterwards.
--    Deleting a whole business is not refused: the lock triggers let the
--    cascade from pro_profiles through.
--
-- 3. The documents bucket accepts application/zip: the accountant export
--    is stored there and handed out as a short-lived signed link.
--
-- Expenses that exist when this runs get one baseline history row (their
-- values at that moment), so their "Verlauf" is not empty.
--
-- Additive and idempotent.

-- ── 1. expense history ──────────────────────────────────────────────────
create table if not exists expense_history (
  id              bigserial primary key,
  -- No foreign key: the tombstone outlives the expense.
  expense_id      uuid not null,
  pro_id          uuid not null references pro_profiles(id) on delete cascade,
  action          text not null check (action in ('created', 'updated', 'deleted')),
  changed_by      uuid references users(id) on delete set null,
  changed_at      timestamptz not null default now(),
  before          jsonb,
  after           jsonb,
  receipt_changed boolean not null default false,
  -- The starting values of an expense that existed before this migration
  -- (written once, below), not a create the history saw happen.
  baseline        boolean not null default false
);
alter table expense_history add column if not exists baseline boolean not null default false;
create index if not exists expense_history_expense_idx on expense_history (expense_id, id);
create index if not exists expense_history_deleted_idx on expense_history (pro_id, changed_at desc)
  where action = 'deleted';

-- The user the API set for this transaction (set_config('app.user_id', ..,
-- true)); null for a write outside the API (import, seed, console).
create or replace function books_actor() returns uuid
language plpgsql stable set search_path = public, pg_temp as $$
declare v text := nullif(current_setting('app.user_id', true), '');
begin
  if v is null then
    return null;
  end if;
  return v::uuid;
exception when others then
  return null;
end $$;

create or replace function expenses_record_history() returns trigger
language plpgsql set search_path = public, pg_temp as $$
declare
  skip text[] := array['updated_at', 'ocr_raw'];
  o jsonb;
  n jsonb;
  b jsonb := '{}'::jsonb;
  a jsonb := '{}'::jsonb;
  k text;
begin
  if tg_op = 'INSERT' then
    insert into expense_history (expense_id, pro_id, action, changed_by, after, receipt_changed)
    values (new.id, new.pro_id, 'created', books_actor(), to_jsonb(new) - skip,
            new.storage_ref is not null);
    return null;
  end if;
  if tg_op = 'DELETE' then
    -- An expense removed because its business is being deleted leaves no
    -- tombstone behind (it would point at a business that is gone).
    if not exists (select 1 from pro_profiles where id = old.pro_id) then
      return null;
    end if;
    insert into expense_history (expense_id, pro_id, action, changed_by, before, receipt_changed)
    values (old.id, old.pro_id, 'deleted', books_actor(), to_jsonb(old) - skip,
            old.storage_ref is not null);
    return null;
  end if;
  o := to_jsonb(old) - skip;
  n := to_jsonb(new) - skip;
  for k in select jsonb_object_keys(n) loop
    if (o -> k) is distinct from (n -> k) then
      b := b || jsonb_build_object(k, o -> k);
      a := a || jsonb_build_object(k, n -> k);
    end if;
  end loop;
  if a = '{}'::jsonb then
    return null;
  end if;
  insert into expense_history (expense_id, pro_id, action, changed_by, before, after, receipt_changed)
  values (new.id, new.pro_id, 'updated', books_actor(), b, a,
          old.storage_ref is distinct from new.storage_ref
          or old.filename is distinct from new.filename);
  return null;
end $$;

drop trigger if exists expenses_history on expenses;
create trigger expenses_history
  after insert or update or delete on expenses
  for each row execute function expenses_record_history();

create or replace function expense_history_append_only() returns trigger
language plpgsql set search_path = public, pg_temp as $$
begin
  -- `on delete set null` of changed_by, when a user row is removed.
  if (to_jsonb(old) - 'changed_by') = (to_jsonb(new) - 'changed_by')
     and new.changed_by is null then
    return new;
  end if;
  raise exception 'Der Verlauf einer Ausgabe kann nicht geändert werden.'
    using errcode = 'restrict_violation';
end $$;

drop trigger if exists expense_history_append_only on expense_history;
create trigger expense_history_append_only
  before update on expense_history
  for each row execute function expense_history_append_only();

-- Every expense that existed before this migration gets one baseline row:
-- its values as they stand now, dated when the expense was created, with no
-- user (nobody is known). Without it "Verlauf" would have nothing to show
-- for every receipt booked before the history began. Only for an expense
-- without any history row, so a second run adds nothing.
insert into expense_history (expense_id, pro_id, action, changed_by, changed_at, after,
                             receipt_changed, baseline)
select e.id, e.pro_id, 'created', null, coalesce(e.created_at, now()),
       to_jsonb(e) - array['updated_at', 'ocr_raw'], false, true
  from expenses e
 where not exists (select 1 from expense_history h where h.expense_id = e.id);

-- ── 2. period locks ─────────────────────────────────────────────────────
create table if not exists books_period_locks (
  id            uuid primary key default gen_random_uuid(),
  pro_id        uuid not null references pro_profiles(id) on delete cascade,
  period_kind   text not null check (period_kind in ('month', 'quarter')),
  period_start  date not null,
  -- Exclusive: the first day after the period.
  period_end    date not null,
  note          text,
  locked_at     timestamptz not null default now(),
  locked_by     uuid references users(id) on delete set null,
  unlocked_at   timestamptz,
  unlocked_by   uuid references users(id) on delete set null,
  unlock_reason text,
  -- The Kleinunternehmer setting when the period was closed. The tax
  -- screens compute every period with today's setting; the accountant
  -- export warns when it differs from this one.
  kleinunternehmer boolean,
  constraint books_period_locks_range_ck check (period_end > period_start),
  constraint books_period_locks_unlock_ck check (
    (unlocked_at is null and unlock_reason is null)
    or (unlocked_at is not null and unlock_reason is not null))
);
-- One active lock per period; unlocked rows are the history.
create unique index if not exists books_period_locks_active_uq
  on books_period_locks (pro_id, period_kind, period_start) where unlocked_at is null;
create index if not exists books_period_locks_pro_idx
  on books_period_locks (pro_id, period_start);
alter table books_period_locks add column if not exists kleinunternehmer boolean;

-- Locking a period and writing into it are serialised per business. A write
-- takes the shared form of this advisory lock in books_refuse_locked and
-- holds it until it commits; closing a period takes the exclusive form
-- (books_period_mutex, called by repositories/books.lock) before it looks
-- for an existing lock and inserts. So a lock waits for writes already in
-- flight, and a write that starts while a lock is being created waits for
-- it and then sees it: nothing commits into a period that was closed while
-- the write ran.
create or replace function books_period_mutex(p_pro uuid) returns void
language sql volatile set search_path = public, pg_temp as $$
  select pg_advisory_xact_lock(hashtext('books_period_lock'), hashtext(p_pro::text))
$$;

-- A lock row is history: only the one-way unlock may change it.
create or replace function books_period_locks_guard() returns trigger
language plpgsql set search_path = public, pg_temp as $$
begin
  if old.unlocked_at is null and new.unlocked_at is not null
     and (to_jsonb(old) - array['unlocked_at', 'unlocked_by', 'unlock_reason'])
       = (to_jsonb(new) - array['unlocked_at', 'unlocked_by', 'unlock_reason']) then
    return new;
  end if;
  -- `on delete set null` of a user reference.
  if (to_jsonb(old) - array['locked_by', 'unlocked_by'])
       = (to_jsonb(new) - array['locked_by', 'unlocked_by'])
     and (new.locked_by is null or new.locked_by = old.locked_by)
     and (new.unlocked_by is null or new.unlocked_by = old.unlocked_by) then
    return new;
  end if;
  raise exception 'Eine Sperre kann nur entsperrt, nicht geändert werden.'
    using errcode = 'restrict_violation';
end $$;

drop trigger if exists books_period_locks_guard on books_period_locks;
create trigger books_period_locks_guard
  before update on books_period_locks
  for each row execute function books_period_locks_guard();

-- The closed period a day falls in, as the screen names it ("03/2026",
-- "Q1/2026"), or null when it is open.
create or replace function books_lock_label(p_pro uuid, p_day date) returns text
language sql stable set search_path = public, pg_temp as $$
  select case when l.period_kind = 'quarter'
              then 'Q' || extract(quarter from l.period_start)::int || '/'
                   || extract(year from l.period_start)::int
              else to_char(l.period_start, 'MM/YYYY') end
    from books_period_locks l
   where l.pro_id = p_pro and l.unlocked_at is null
     and p_day >= l.period_start and p_day < l.period_end
   order by l.period_end - l.period_start desc, l.period_start
   limit 1
$$;

-- Volatile on purpose: it takes the shared advisory lock, and the lookup
-- after it must run with a fresh snapshot, so a lock committed while this
-- write waited is seen.
create or replace function books_refuse_locked(p_pro uuid, p_day date, p_what text) returns void
language plpgsql volatile set search_path = public, pg_temp as $$
declare lbl text;
begin
  if p_pro is null or p_day is null then
    return;
  end if;
  perform pg_advisory_xact_lock_shared(hashtext('books_period_lock'), hashtext(p_pro::text));
  lbl := books_lock_label(p_pro, p_day);
  if lbl is not null then
    raise exception using errcode = 'SMLCK',
      message = format(
        '%s vom %s fällt in den gesperrten Zeitraum %s. In einem gesperrten '
        'Zeitraum kann nichts angelegt, geändert oder gelöscht werden. Bitte die '
        'Korrektur in einem offenen Zeitraum erfassen (Storno oder neuer Eintrag).',
        p_what, to_char(p_day, 'DD.MM.YYYY'), lbl);
  end if;
end $$;

create or replace function expenses_period_lock() returns trigger
language plpgsql set search_path = public, pg_temp as $$
declare
  -- Not bookings: the job link (cleared when a job is removed), the review
  -- flag and the OCR output.
  skip text[] := array['updated_at', 'needs_review', 'job_id', 'ocr_raw', 'ocr_confidence'];
begin
  if tg_op = 'INSERT' then
    perform books_refuse_locked(new.pro_id, new.expense_date, 'Die Ausgabe');
    return new;
  end if;
  if tg_op = 'DELETE' then
    -- The business itself is being deleted (the cascade from pro_profiles
    -- removes its expenses before its locks): nothing of it stays to protect.
    if not exists (select 1 from pro_profiles where id = old.pro_id) then
      return old;
    end if;
    perform books_refuse_locked(old.pro_id, old.expense_date, 'Die Ausgabe');
    return old;
  end if;
  if (to_jsonb(old) - skip) is distinct from (to_jsonb(new) - skip) then
    perform books_refuse_locked(old.pro_id, old.expense_date, 'Die Ausgabe');
    perform books_refuse_locked(new.pro_id, new.expense_date, 'Die Ausgabe');
  end if;
  return new;
end $$;

drop trigger if exists expenses_period_lock on expenses;
create trigger expenses_period_lock
  before insert or update or delete on expenses
  for each row execute function expenses_period_lock();

create or replace function invoice_payments_period_lock() returns trigger
language plpgsql set search_path = public, pg_temp as $$
declare
  v_pro uuid;
  what text;
begin
  select pro_id into v_pro from invoices where id = coalesce(new.invoice_id, old.invoice_id);
  if tg_op = 'INSERT' then
    what := case when new.amount < 0 then 'Die Rückzahlung' else 'Die Zahlung' end;
    perform books_refuse_locked(v_pro, new.paid_on, what);
    return new;
  end if;
  what := case when old.amount < 0 then 'Die Rückzahlung' else 'Die Zahlung' end;
  if tg_op = 'DELETE' then
    -- Its invoice or its business is being deleted (a cascade): see above.
    if v_pro is null or not exists (select 1 from pro_profiles where id = v_pro) then
      return old;
    end if;
    perform books_refuse_locked(v_pro, old.paid_on, what);
    return old;
  end if;
  if to_jsonb(old) is distinct from to_jsonb(new) then
    perform books_refuse_locked(v_pro, old.paid_on, what);
    perform books_refuse_locked(v_pro, new.paid_on, what);
  end if;
  return new;
end $$;

drop trigger if exists invoice_payments_period_lock on invoice_payments;
create trigger invoice_payments_period_lock
  before insert or update or delete on invoice_payments
  for each row execute function invoice_payments_period_lock();

create or replace function invoices_period_lock() returns trigger
language plpgsql set search_path = public, pg_temp as $$
declare
  -- What a cancellation or a payment moves on an issued invoice: the same
  -- columns invoices_enforce_immutability leaves changeable.
  moving text[] := array['status', 'delivered_at', 'cancelled_at', 'payment_state',
                         'paid_total', 'outstanding', 'pdf_ref',
                         'cancelled_by_storno_id', 'storno_reason', 'updated_at'];
  what text;
begin
  if tg_op = 'INSERT' then
    what := case when new.type = 'storno' then 'Die Stornorechnung' else 'Die Rechnung' end;
    perform books_refuse_locked(new.pro_id, new.issue_date, what);
    return new;
  end if;
  what := case when old.type = 'storno' then 'Die Stornorechnung' else 'Die Rechnung' end;
  if tg_op = 'DELETE' then
    if not exists (select 1 from pro_profiles where id = old.pro_id) then
      return old;
    end if;
    perform books_refuse_locked(old.pro_id, old.issue_date, what);
    return old;
  end if;
  if (to_jsonb(old) - moving) is distinct from (to_jsonb(new) - moving)
     or (old.status = 'draft' and new.status <> 'draft') then
    perform books_refuse_locked(old.pro_id, old.issue_date, what);
    perform books_refuse_locked(new.pro_id, new.issue_date, what);
  end if;
  return new;
end $$;

drop trigger if exists invoices_period_lock on invoices;
create trigger invoices_period_lock
  before insert or update or delete on invoices
  for each row execute function invoices_period_lock();

-- ── 3. the accountant export is handed out from the documents bucket ───
-- The ZIP is written to documents/{pro_id}/exports/ and downloaded through
-- a short-lived signed link (routes/books_routes.py): a response body of
-- the function is capped at a few megabytes, a month of receipt photos is
-- not. The bucket must accept the ZIP's type.
do $$
begin
  if to_regclass('storage.buckets') is not null then
    update storage.buckets
       set allowed_mime_types = allowed_mime_types || array['application/zip']
     where id = 'documents' and allowed_mime_types is not null
       and not ('application/zip' = any(allowed_mime_types));
  end if;
end $$;

alter table expense_history enable row level security;
alter table books_period_locks enable row level security;

do $$
begin
  if exists (select 1 from pg_roles where rolname = 'anon') then
    revoke all on expense_history from anon;
    revoke all on books_period_locks from anon;
  end if;
  if exists (select 1 from pg_roles where rolname = 'authenticated') then
    revoke all on expense_history from authenticated;
    revoke all on books_period_locks from authenticated;
  end if;
end $$;
