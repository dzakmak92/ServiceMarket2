-- Evidence for what a customer decided on their link.
--
-- Accepting a quote stored a status and a timestamp and nothing else: no
-- name, no address, no record of which version of the document was on the
-- screen. Approving a Nachtrag with an empty name recorded "Kunde". When the
-- pro and the customer later disagree about whether an extra was ever agreed,
-- that is not evidence of anything.
--
-- One row per decision, append-only from the application's side: who typed
-- which name, when, from which address and browser, and a SHA-256 of the
-- document as it stood at that moment, so a later edit cannot quietly change
-- what was agreed to. The IP address and user agent are personal data kept
-- for the contract (Art. 6(1)(b)); account erasure removes them together with
-- everything else not required for an invoice.

create table if not exists customer_decisions (
  id            uuid primary key default gen_random_uuid(),
  job_id        uuid not null references jobs(id) on delete cascade,
  subject       text not null check (subject in ('quote', 'change_order', 'abnahme')),
  subject_id    uuid not null,
  decision      text not null check (decision in ('accepted', 'rejected', 'approved', 'signed')),
  -- Who acted: the customer on the share link, or the pro recording a
  -- verbal acceptance on site.
  channel       text not null default 'portal' check (channel in ('portal', 'pro')),
  typed_name    text,
  ip            inet,
  user_agent    text,
  document_ref  text,
  document_hash text,
  decided_at    timestamptz not null default now()
);

create index if not exists customer_decisions_job_idx
  on customer_decisions (job_id, decided_at desc);
create index if not exists customer_decisions_subject_idx
  on customer_decisions (subject, subject_id);

alter table customer_decisions enable row level security;

comment on table customer_decisions is
  'Typed name, time, IP, user agent and document hash for each customer decision on the share link (quote, Nachtrag, Abnahme).';
