-- Bautagebuch entries were all published on the customer page (/p/:token):
-- the pro's private notes ("INTERN: Kunde zahlt schlecht …") and the
-- sub-contractors' notes from /sub/:token alike, with nothing on either
-- screen saying so. The portal query even carried the comment "job_diary has
-- no visibility flag, so nothing here is filtered by one".
--
-- From now on an entry is internal unless the pro ticks "Für Kunden sichtbar"
-- on it. Every existing entry becomes internal as well: nobody chose to
-- publish them, and the safe direction for a note that may hold a price,
-- a complaint or a name is "not shown". Pros can switch single entries back
-- on in the diary.
--
-- Cost on a live database: adding a column with a constant default is a
-- catalogue-only change since PostgreSQL 11 (no table rewrite, no backfill),
-- so this takes a brief ACCESS EXCLUSIVE lock for milliseconds regardless of
-- how many diary rows exist. No index: the portal reads at most ten rows of
-- one job through job_diary_job_idx and filters those.

alter table job_diary
  add column if not exists customer_visible boolean not null default false;

comment on column job_diary.customer_visible is
  'Shown on the customer page /p/:token only when true. Default false: '
  'diary notes are internal unless the pro publishes them one by one.';
