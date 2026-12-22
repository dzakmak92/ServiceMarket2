-- Feedback, answerable from the admin panel.
--
-- 007 created the table for the import, but nothing in the Postgres API wrote
-- or read it: /feedback answered 404 and the admin Feedback tab sat on an
-- empty list. The page and the tab both expect a star rating and an admin
-- reply, so those columns come here. Idempotent, like every migration since
-- 012, so it is safe to run twice.

alter table feedback add column if not exists rating smallint;
alter table feedback add column if not exists admin_response text;
alter table feedback add column if not exists updated_at timestamptz not null default now();

do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'feedback_rating_range') then
    alter table feedback add constraint feedback_rating_range
      check (rating is null or rating between 1 and 5);
  end if;
  if not exists (select 1 from pg_constraint where conname = 'feedback_status_known') then
    alter table feedback add constraint feedback_status_known
      check (status in ('open', 'in_progress', 'resolved', 'closed'));
  end if;
end $$;

create index if not exists feedback_user_idx on feedback (user_id, created_at desc);
