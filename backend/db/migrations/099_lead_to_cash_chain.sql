-- 099 · Lead to cash: the chain fixes (go-live Wave 2, package W2-CHAIN)
--
-- 1. Spam in the Anfragen inbox (jobs.lead_spam_*). "Als Spam markieren"
--    takes an enquiry out of every list, count and limit: the job is
--    cancelled with lead_spam_at set, so nothing that reads open work
--    sees it, and services/plan_guard leaves it out of the Anfragen count.
--    lead_spam_email / lead_spam_phone hold the sender's address and phone
--    number (lower-cased, phone as international digits) while it is
--    spam: a new website enquiry to the SAME business from either lands
--    in Spam at once, without a notification. Undo ("Kein Spam") clears
--    them. Matching is per business only (pro_id), never across.
--
-- 2. lead_events: who declined, reopened, marked or unmarked an enquiry as
--    spam, and when; an automatic spam filing is recorded too. Read on the
--    Anfrage-Akte.
--
-- 3. Lost and expired quotes (jobs.quote_outcome). A job whose quotes are
--    all decided against it (a quote marked "verloren" or declined by the
--    customer) or past their date, with none open or accepted, leaves
--    'quoted': status 'cancelled' with quote_outcome 'lost' | 'expired'.
--    Reopening a quote, sending a new one or an acceptance brings it back
--    to 'quoted' (repositories/jobs.sync_quote_outcome). quotes.lost_reason
--    is the short reason the business picked ("zu teuer", ...), the free
--    text stays in quotes.reject_reason; quotes.lost_by who marked it.
--
-- 4. Auftrag → Projekt (jobs.project_id): a plain job (Auftrag) can belong
--    to a project of the same business. The composite key keeps the two in
--    one business; deleting the project row clears the link only.
--
-- Idempotent (`if not exists`, constraints only when missing). No
-- backfill: jobs left in 'quoted' by older quotes move on the next nightly
-- run (/api/me/purge-due expires quotes and syncs their jobs) or the next
-- time the business opens its lists. RLS on and anon/authenticated revoked
-- on the new table: only the backend (service role) reads it.

alter table jobs add column if not exists lead_spam_at timestamptz;
alter table jobs add column if not exists lead_spam_by uuid references users(id) on delete set null;
alter table jobs add column if not exists lead_spam_auto boolean not null default false;
alter table jobs add column if not exists lead_spam_email text;
alter table jobs add column if not exists lead_spam_phone text;
alter table jobs add column if not exists quote_outcome text;
alter table jobs add column if not exists quote_outcome_at timestamptz;
alter table jobs add column if not exists project_id uuid;

alter table quotes add column if not exists lost_reason text;
alter table quotes add column if not exists lost_by uuid references users(id) on delete set null;

do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'jobs_lead_spam_chk') then
    alter table jobs add constraint jobs_lead_spam_chk
      check (lead_spam_at is null or status = 'cancelled');
  end if;
  if not exists (select 1 from pg_constraint where conname = 'jobs_lead_spam_contact_len') then
    alter table jobs add constraint jobs_lead_spam_contact_len
      check (char_length(coalesce(lead_spam_email, '')) <= 320
             and char_length(coalesce(lead_spam_phone, '')) <= 32);
  end if;
  if not exists (select 1 from pg_constraint where conname = 'jobs_quote_outcome_chk') then
    alter table jobs add constraint jobs_quote_outcome_chk
      check (quote_outcome is null
             or (quote_outcome in ('lost', 'expired') and status = 'cancelled'));
  end if;
  if not exists (select 1 from pg_constraint where conname = 'jobs_project_not_self') then
    alter table jobs add constraint jobs_project_not_self check (project_id is null or project_id <> id);
  end if;
  if not exists (select 1 from pg_constraint where conname = 'jobs_project_same_pro_fkey') then
    alter table jobs add constraint jobs_project_same_pro_fkey
      foreign key (project_id, pro_id) references jobs (id, pro_id)
      on delete set null (project_id);
  end if;
  if not exists (select 1 from pg_constraint where conname = 'quotes_lost_reason_chk') then
    alter table quotes add constraint quotes_lost_reason_chk
      check (lost_reason is null
             or lost_reason in ('price', 'competitor', 'timing', 'no_reply', 'scope', 'other'));
  end if;
end $$;

create index if not exists jobs_spam_email_idx on jobs (pro_id, lead_spam_email)
  where lead_spam_at is not null and lead_spam_email is not null;
create index if not exists jobs_spam_phone_idx on jobs (pro_id, lead_spam_phone)
  where lead_spam_at is not null and lead_spam_phone is not null;
create index if not exists jobs_project_idx on jobs (project_id) where project_id is not null;

comment on column jobs.lead_spam_at is
  'Marked as spam (migration 099): hidden from the Anfragen inbox, its counts and the plan''s Anfragen limit. Status is cancelled while set.';
comment on column jobs.lead_spam_auto is
  'Filed as spam on arrival because the same sender was already spam at this business (migration 099).';
comment on column jobs.quote_outcome is
  'Why a quoted job left ''quoted'' (migration 099): lost (a quote marked verloren or declined) or expired (past its date). Status is cancelled while set.';
comment on column jobs.project_id is
  'The project (a job in mode project of the same business) this Auftrag belongs to (migration 099).';
comment on column quotes.lost_reason is
  'The short reason a quote was lost, picked by the business (migration 099); the free text is reject_reason.';

create table if not exists lead_events (
  id          bigserial primary key,
  pro_id      uuid not null references pro_profiles(id) on delete cascade,
  job_id      uuid not null,
  action      text not null check (action in ('declined', 'reopened', 'spam', 'unspam', 'auto_spam')),
  by_user     uuid references users(id) on delete set null,
  note        text check (note is null or char_length(note) <= 500),
  created_at  timestamptz not null default now(),
  constraint lead_events_job_same_pro_fkey foreign key (job_id, pro_id)
    references jobs (id, pro_id) on delete cascade
);
create index if not exists lead_events_job_idx on lead_events (job_id, created_at);

comment on table lead_events is
  'Who declined, reopened or marked an enquiry as spam (or took it back out), and when (migration 099).';

alter table lead_events enable row level security;
revoke all on lead_events from anon, authenticated;
revoke all on sequence lead_events_id_seq from anon, authenticated;
