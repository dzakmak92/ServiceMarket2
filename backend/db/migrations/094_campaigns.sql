-- 094 · Kampagnen: outreach to businesses from the Prospector, step by step
--
-- The owner picks businesses in the Prospector and sends them a campaign:
-- a letter with a QR code to the business's own preview page first, then
-- (optionally) a postcard, a call and e-mails. Each step reaches only the
-- businesses the contact rules allow (routes/prospector_routes.channels:
-- e-mail only with recorded consent, phone in AT only with consent), and
-- the block list is checked before every step.
--
-- 1. prospects.owner_name: the owner's name for the salutation (optional).
-- 2. campaign_settings: one row, the sender shown in letters and e-mails.
-- 3. campaign_templates: letter, postcard, e-mail and call-script texts with
--    {{variables}}. Standard texts are seeded below; `variant_of` links a
--    version B to its original for an A/B comparison.
-- 4. campaigns: name, area, status (draft → running ⇄ paused → done), the
--    start, and the outcomes that end a campaign for one business.
--    `objections_erased` counts businesses that objected through the public
--    link and were deleted (Art. 17): their rows are gone, the count stays.
-- 5. campaign_steps: day offset, channel, template (and an optional B
--    template), audience (everyone, no visit yet, no answer yet).
-- 6. campaign_recipients: one business in one campaign. `code` is the
--    public part of its preview link (/v/<code>); `variant` picks A or B.
--    Deleting the business (erasure) deletes these rows and their events.
-- 7. campaign_events: what happened, per recipient and step: letters
--    printed, e-mails sent, calls, visits of the preview page, call-back
--    requests, appointments, outcomes. Counts on screen come from here.
--
-- Additive and idempotent. RLS on, anon/authenticated revoked: only the
-- backend (service role) reads and writes these tables.

alter table prospects add column if not exists owner_name text;

create table if not exists campaign_settings (
  id             smallint primary key default 1 check (id = 1),
  sender_name    text,
  sender_company text,
  sender_address text,
  sender_email   text,
  sender_phone   text,
  updated_at     timestamptz not null default now()
);
insert into campaign_settings (id) values (1) on conflict (id) do nothing;

create table if not exists campaign_templates (
  id           uuid primary key default gen_random_uuid(),
  std_key      text unique,                         -- seeded standard texts
  channel      text not null check (channel in ('letter', 'postcard', 'email', 'call')),
  name         text not null,
  purpose      text,
  subject      text,
  body         text not null,
  is_standard  boolean not null default false,
  variant_of   uuid references campaign_templates(id) on delete set null,
  archived_at  timestamptz,
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now()
);

create sequence if not exists campaign_code_seq;

create table if not exists campaigns (
  id                 uuid primary key default gen_random_uuid(),
  code               text not null unique default ('K-' || lpad(nextval('campaign_code_seq')::text, 2, '0')),
  name               text not null,
  area               text,
  country            text check (country is null or country in ('AT', 'DE')),
  status             text not null default 'draft'
                     check (status in ('draft', 'running', 'paused', 'done')),
  start_at           timestamptz,
  end_on             text[] not null default '{termin,customer,no_interest}',
  objections_erased  integer not null default 0,
  created_by         uuid references users(id) on delete set null,
  started_at         timestamptz,
  finished_at        timestamptz,
  created_at         timestamptz not null default now(),
  updated_at         timestamptz not null default now()
);
create index if not exists campaigns_status_idx on campaigns (status, created_at desc);

create table if not exists campaign_steps (
  id             uuid primary key default gen_random_uuid(),
  campaign_id    uuid not null references campaigns(id) on delete cascade,
  n              smallint not null,
  day_offset     smallint not null check (day_offset between 0 and 365),
  channel        text not null check (channel in ('letter', 'postcard', 'email', 'call')),
  template_id    uuid references campaign_templates(id) on delete set null,
  template_b_id  uuid references campaign_templates(id) on delete set null,
  audience       text not null default 'all' check (audience in ('all', 'no_visit', 'no_reply')),
  send_time      time not null default '08:30',
  enabled        boolean not null default true,
  unique (campaign_id, n)
);

create table if not exists campaign_recipients (
  id              uuid primary key default gen_random_uuid(),
  campaign_id     uuid not null references campaigns(id) on delete cascade,
  prospect_id     uuid not null references prospects(id) on delete cascade,
  code            text not null unique,
  variant         char(1) not null default 'A' check (variant in ('A', 'B')),
  state           text not null default 'active' check (state in
                  ('active', 'callback', 'termin', 'customer', 'no_interest',
                   'unreachable', 'removed', 'ended')),
  ended_reason    text,
  visits          integer not null default 0,
  first_visit_at  timestamptz,
  last_visit_at   timestamptz,
  replied_at      timestamptz,
  callback_at     timestamptz,
  callback_note   text,
  termin_at       timestamptz,
  added_at        timestamptz not null default now(),
  updated_at      timestamptz not null default now(),
  unique (campaign_id, prospect_id)
);
create index if not exists campaign_recipients_c_idx on campaign_recipients (campaign_id, state);
create index if not exists campaign_recipients_p_idx on campaign_recipients (prospect_id);

create table if not exists campaign_events (
  id            uuid primary key default gen_random_uuid(),
  campaign_id   uuid not null references campaigns(id) on delete cascade,
  recipient_id  uuid references campaign_recipients(id) on delete cascade,
  step_n        smallint,
  kind          text not null check (kind in
                ('letter_printed', 'email_sent', 'step_skipped', 'call', 'visit',
                 'callback', 'reply', 'termin', 'customer', 'no_interest',
                 'unreachable', 'returned', 'note', 'state', 'campaign')),
  channel       text,
  outcome       text,
  body          text,
  template_id   uuid references campaign_templates(id) on delete set null,
  ip_hash       text,
  created_by    uuid references users(id) on delete set null,
  created_at    timestamptz not null default now()
);
create index if not exists campaign_events_c_idx on campaign_events (campaign_id, created_at desc);
create index if not exists campaign_events_r_idx on campaign_events (recipient_id, step_n, kind);
-- The public limits count requests per address over the last hour.
create index if not exists campaign_events_ip_idx on campaign_events (ip_hash, created_at)
  where ip_hash is not null;

-- ── Standard texts ────────────────────────────────────────────────────
-- Variables: {{anrede}} {{firma}} {{ort}} {{gewerk}} {{demo_url}}
-- {{gueltig_bis}} {{preis_website}} {{preis_solo_plus}} {{absender}}.
-- The privacy note (Art. 14 / Art. 21, with {{widerspruch_url}}) is added
-- to every letter, postcard and e-mail automatically, not kept per text.
insert into campaign_templates (std_key, channel, name, purpose, subject, body, is_standard) values
('letter_a', 'letter', 'Brief A · Ihre Website als Vorschau',
 'Erstkontakt per Brief mit QR-Code zur eigenen Vorschau-Seite.', null,
 E'{{anrede}},\n\nwir haben für {{firma}} in {{ort}} eine Website-Vorschau gebaut – mit Ihren Leistungen als {{gewerk}}, Ihren Bewertungen und einem Sofort-Preis, mit dem Ihre Kunden in einer Minute eine Preisspanne sehen.\n\nSie finden die Vorschau unter {{demo_url}} oder über den QR-Code. Sie ist bis {{gueltig_bis}} online und nicht öffentlich auffindbar.\n\nWenn Sie sie behalten möchten: Die Website allein kostet {{preis_website}} € im Monat, die Erstellung übernehmen wir. Mit Sofort-Preis und der Büro-Software für Angebote, Aufträge und Rechnungen (Solo Plus) sind es {{preis_solo_plus}} € im Monat.\n\nMöchten Sie einen kurzen Termin? Auf der Vorschau-Seite können Sie einen Rückruf anfordern.\n\nMit freundlichen Grüßen\n{{absender}}',
 true),
('postcard', 'postcard', 'Postkarte · Erinnerung',
 'Kurze Erinnerung, wenn die Vorschau noch nicht besucht wurde.', null,
 E'{{anrede}},\n\nIhre Website-Vorschau für {{firma}} ist noch bis {{gueltig_bis}} online: {{demo_url}} – einfach den QR-Code scannen. Auf der Seite können Sie einen Rückruf anfordern.\n\n{{absender}}',
 true),
('email_first', 'email', 'Erstkontakt mit Demo-Link',
 'E-Mail mit Vorschau-Link und Preis – nur an Betriebe mit Einwilligung.',
 'Website-Vorschau für {{firma}}',
 E'{{anrede}},\n\nich habe für {{firma}} in {{ort}} eine Website-Vorschau gebaut – mit Ihren Leistungen, Ihren Google-Bewertungen und einem Sofort-Preis, mit dem Ihre Kunden in einer Minute eine Preisspanne sehen:\n{{demo_url}}\n\nDie Vorschau ist bis {{gueltig_bis}} online und nicht öffentlich auffindbar. Wenn Sie sie behalten möchten: Die Website allein kostet {{preis_website}} € im Monat. Mit dem Sofort-Preis und unserer Büro-Software sind es als „Solo Plus“ {{preis_solo_plus}} € im Monat – die Erstellung übernehmen wir in beiden Fällen.\n\nAntworten Sie einfach auf diese E-Mail oder fordern Sie auf der Vorschau-Seite einen Rückruf an.\n\nMit freundlichen Grüßen\n{{absender}}',
 true),
('email_follow', 'email', 'Nachfassen',
 'Erinnerung mit der Bitte um einen Wunschtermin – nur mit Einwilligung.',
 'Ihre Website-Vorschau, {{firma}}',
 E'{{anrede}},\n\nvor einigen Tagen haben wir Ihnen die Website-Vorschau für {{firma}} geschickt: {{demo_url}}\n\nPasst Ihnen ein kurzer Termin von 20 Minuten am Bildschirm? Nennen Sie mir einfach einen Wunschtermin oder fordern Sie auf der Vorschau-Seite einen Rückruf an.\n\nMit freundlichen Grüßen\n{{absender}}',
 true),
('email_termin', 'email', 'Terminbestätigung',
 'Bestätigt einen vereinbarten Termin, mit Link zur Vorschau.',
 'Unser Termin – Website für {{firma}}',
 E'{{anrede}},\n\ndanke für Ihre Zeit. Hiermit bestätige ich unseren Termin. Wir sehen uns die Vorschau gemeinsam am Bildschirm an: {{demo_url}}\n\nMit freundlichen Grüßen\n{{absender}}',
 true),
('call_first', 'call', 'Gesprächsleitfaden Erstanruf',
 'Leitfaden für den Anruf – nur an Betriebe, bei denen der Anruf erlaubt ist.', null,
 E'1. Begrüßung, Name und Grund des Anrufs: die Website-Vorschau für {{firma}}.\n2. Fragen, ob der Brief mit der Vorschau angekommen ist.\n3. Die Vorschau kurz beschreiben: Leistungen, Bewertungen, Sofort-Preis.\n4. Fragen, wie Kunden den Betrieb heute finden.\n5. Preis nennen: Website {{preis_website}} € im Monat, Solo Plus {{preis_solo_plus}} € im Monat.\n6. Einen Termin von 20 Minuten am Bildschirm anbieten.\n7. Bei Interesse: Einwilligung für E-Mail und Telefon festhalten.\n8. Bei Nein: freundlich beenden und „kein Interesse“ eintragen. Bei Widerspruch: sperren.',
 true)
on conflict (std_key) do nothing;

alter table campaign_settings enable row level security;
alter table campaign_templates enable row level security;
alter table campaigns enable row level security;
alter table campaign_steps enable row level security;
alter table campaign_recipients enable row level security;
alter table campaign_events enable row level security;
revoke all on campaign_settings, campaign_templates, campaigns, campaign_steps,
              campaign_recipients, campaign_events from anon, authenticated;
revoke all on sequence campaign_code_seq from anon, authenticated;
